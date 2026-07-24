from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ParsedChapter:
    title: str
    paragraphs: list[str]


@dataclass
class ParsedDocument:
    title: str
    chapters: list[ParsedChapter]
