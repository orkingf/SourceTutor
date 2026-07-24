from __future__ import annotations

from .retrieval import tokens


def build_questions(chapter_title: str, terms: list[str]) -> list[dict[str, object]]:
    core = terms[:4] or [chapter_title]
    return [
        {
            "kind": "recall",
            "prompt": f"不查看原文，用自己的话概述“{chapter_title}”这一节的核心内容。",
            "expected_terms": core[:3],
        },
        {
            "kind": "why",
            "prompt": f"为什么这一节需要讨论 {core[0]}？请说明它与方法目标的关系。",
            "expected_terms": core[:2],
        },
        {
            "kind": "boundary",
            "prompt": f"根据本节内容，使用 {core[0]} 时需要注意哪些条件或限制？",
            "expected_terms": core[:3],
        },
    ]


def grade(answer: str, expected_terms: list[str]) -> dict[str, object]:
    answer_tokens = set(tokens(answer))
    normalized = [term.lower() for term in expected_terms]
    hits = [term for term in normalized if term in answer_tokens or term in answer.lower()]
    missing = [term for term in expected_terms if term.lower() not in hits]
    score = len(hits) / max(len(expected_terms), 1)
    if score >= 0.8:
        status = "understood"
        feedback = "回答覆盖了主要概念。下一步可以尝试迁移到新场景。"
    elif score >= 0.4:
        status = "recalled"
        feedback = "已回忆起部分核心概念，但论证仍不完整。"
    else:
        status = "weak"
        feedback = "回答尚未覆盖足够的核心概念，建议回看对应原文证据。"
    if missing:
        feedback += f" 建议补充：{'、'.join(missing)}。"
    return {
        "score": round(score, 2),
        "status": status,
        "missing_terms": missing,
        "feedback": feedback,
    }
