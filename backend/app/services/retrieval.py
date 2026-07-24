from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .parser import STOPWORDS


TOKEN_RE = re.compile(r"[A-Za-z0-9_\-]+|[\u4e00-\u9fff]")


def tokens(text: str) -> list[str]:
    return [
        token.lower()
        for token in TOKEN_RE.findall(text)
        if len(token) > 1 and token.lower() not in STOPWORDS
    ]


@dataclass
class Hit:
    chunk_id: int
    chapter_id: int
    chapter_title: str
    position: int
    body: str
    score: float


def search(question: str, rows: list[dict], limit: int = 4) -> list[Hit]:
    query = Counter(tokens(question))
    if not query:
        return []
    document_frequency = Counter()
    row_tokens: list[list[str]] = []
    for row in rows:
        values = tokens(f"{row['chapter_title']} {row['body']}")
        row_tokens.append(values)
        document_frequency.update(set(values))

    results: list[Hit] = []
    total = max(len(rows), 1)
    for row, values in zip(rows, row_tokens, strict=True):
        frequency = Counter(values)
        length = max(len(values), 1)
        score = 0.0
        for term, query_weight in query.items():
            if not frequency[term]:
                continue
            inverse = math.log(1 + total / (1 + document_frequency[term]))
            score += query_weight * inverse * (1 + math.log(frequency[term])) / math.sqrt(length)
            if term in tokens(row["chapter_title"]):
                score += 0.4
        if score > 0:
            results.append(
                Hit(
                    chunk_id=row["chunk_id"],
                    chapter_id=row["chapter_id"],
                    chapter_title=row["chapter_title"],
                    position=row["position"],
                    body=row["body"],
                    score=round(score, 4),
                )
            )
    return sorted(results, key=lambda item: item.score, reverse=True)[:limit]
