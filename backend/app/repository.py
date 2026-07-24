from __future__ import annotations

from typing import Any

from .database import connect, json_dump, json_load, now_iso
from .domain import ParsedDocument
from .services.assessment import build_questions
from .services.parser import concepts, learning_objectives, split_chunks, summarize


def save_document(parsed: ParsedDocument, source_type: str, source_name: str) -> int:
    all_text = "\n\n".join(
        paragraph
        for chapter in parsed.chapters
        for paragraph in chapter.paragraphs
    )
    overview = summarize(parsed.title, all_text)
    with connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO documents(title, source_type, source_name, overview_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (parsed.title, source_type, source_name, json_dump(overview), now_iso()),
        )
        document_id = int(cursor.lastrowid)
        for chapter_position, chapter in enumerate(parsed.chapters):
            body = "\n\n".join(chapter.paragraphs)
            terms = concepts(body)
            chapter_summary = summarize(chapter.title, body)
            cursor = connection.execute(
                """
                INSERT INTO chapters(
                    document_id, position, title, summary_json, objectives_json, concepts_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    chapter_position,
                    chapter.title,
                    json_dump(chapter_summary),
                    json_dump(learning_objectives(chapter.title, terms)),
                    json_dump(terms),
                ),
            )
            chapter_id = int(cursor.lastrowid)
            for chunk_position, chunk in enumerate(split_chunks(chapter.paragraphs)):
                connection.execute(
                    "INSERT INTO chunks(chapter_id, position, body) VALUES (?, ?, ?)",
                    (chapter_id, chunk_position, chunk),
                )
            for question_position, question in enumerate(
                build_questions(chapter.title, terms)
            ):
                connection.execute(
                    """
                    INSERT INTO questions(
                        chapter_id, position, kind, prompt, expected_terms_json
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        chapter_id,
                        question_position,
                        question["kind"],
                        question["prompt"],
                        json_dump(question["expected_terms"]),
                    ),
                )
    return document_id


def list_documents() -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM documents ORDER BY created_at DESC"
        ).fetchall()
    return [
        {
            **dict(row),
            "overview": json_load(row["overview_json"]),
            "overview_json": None,
        }
        for row in rows
    ]


def get_document(document_id: int) -> dict[str, Any] | None:
    with connect() as connection:
        document = connection.execute(
            "SELECT * FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
        if not document:
            return None
        chapters = connection.execute(
            "SELECT * FROM chapters WHERE document_id = ? ORDER BY position",
            (document_id,),
        ).fetchall()
    return {
        "id": document["id"],
        "title": document["title"],
        "source_type": document["source_type"],
        "source_name": document["source_name"],
        "created_at": document["created_at"],
        "overview": json_load(document["overview_json"]),
        "chapters": [
            {
                "id": row["id"],
                "position": row["position"],
                "title": row["title"],
                "summary": json_load(row["summary_json"]),
                "objectives": json_load(row["objectives_json"]),
                "concepts": json_load(row["concepts_json"]),
            }
            for row in chapters
        ],
    }


def get_chapter(chapter_id: int) -> dict[str, Any] | None:
    with connect() as connection:
        chapter = connection.execute(
            "SELECT * FROM chapters WHERE id = ?", (chapter_id,)
        ).fetchone()
        if not chapter:
            return None
        chunks = connection.execute(
            "SELECT id, position, body FROM chunks WHERE chapter_id = ? ORDER BY position",
            (chapter_id,),
        ).fetchall()
    return {
        "id": chapter["id"],
        "document_id": chapter["document_id"],
        "title": chapter["title"],
        "summary": json_load(chapter["summary_json"]),
        "objectives": json_load(chapter["objectives_json"]),
        "concepts": json_load(chapter["concepts_json"]),
        "chunks": [dict(row) for row in chunks],
    }


def chunks_for_document(document_id: int) -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT chunks.id AS chunk_id, chunks.position, chunks.body,
                   chapters.id AS chapter_id, chapters.title AS chapter_title
            FROM chunks
            JOIN chapters ON chapters.id = chunks.chapter_id
            WHERE chapters.document_id = ?
            ORDER BY chapters.position, chunks.position
            """,
            (document_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def quiz_for_chapter(chapter_id: int) -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT id, position, kind, prompt FROM questions
            WHERE chapter_id = ? ORDER BY position
            """,
            (chapter_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_question(question_id: int):
    with connect() as connection:
        return connection.execute(
            "SELECT * FROM questions WHERE id = ?", (question_id,)
        ).fetchone()


def save_attempt(
    question_id: int,
    answer: str,
    score: float,
    status: str,
    missing_terms: list[str],
    feedback: str,
) -> int:
    with connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO attempts(
                question_id, answer, score, status, missing_terms_json, feedback, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                question_id,
                answer,
                score,
                status,
                json_dump(missing_terms),
                feedback,
                now_iso(),
            ),
        )
    return int(cursor.lastrowid)


def document_report(document_id: int) -> dict[str, Any] | None:
    document = get_document(document_id)
    if not document:
        return None
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT chapters.id AS chapter_id, chapters.title,
                   questions.id AS question_id, attempts.score, attempts.status,
                   attempts.missing_terms_json, attempts.created_at
            FROM chapters
            JOIN questions ON questions.chapter_id = chapters.id
            LEFT JOIN attempts ON attempts.id = (
                SELECT id FROM attempts
                WHERE attempts.question_id = questions.id
                ORDER BY attempts.created_at DESC LIMIT 1
            )
            WHERE chapters.document_id = ?
            ORDER BY chapters.position, questions.position
            """,
            (document_id,),
        ).fetchall()
    attempted = [row for row in rows if row["score"] is not None]
    average = (
        round(sum(row["score"] for row in attempted) / len(attempted), 2)
        if attempted
        else 0
    )
    weak_terms: list[str] = []
    for row in attempted:
        weak_terms.extend(json_load(row["missing_terms_json"]))
    return {
        "document_id": document_id,
        "title": document["title"],
        "questions_total": len(rows),
        "questions_attempted": len(attempted),
        "mastery_score": average,
        "status": (
            "applied" if average >= 0.85 else
            "understood" if average >= 0.65 else
            "recalled" if average >= 0.4 else
            "weak"
        ),
        "weak_concepts": list(dict.fromkeys(weak_terms))[:10],
        "next_action": (
            "尝试应用题并用原文证据解释边界条件"
            if average >= 0.65
            else "回看薄弱概念对应的章节证据后重新作答"
        ),
        "chapters": [
            {
                "chapter_id": chapter["id"],
                "title": chapter["title"],
                "concepts": chapter["concepts"],
            }
            for chapter in document["chapters"]
        ],
    }
