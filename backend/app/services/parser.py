from __future__ import annotations

import io
import re
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from ..domain import ParsedChapter, ParsedDocument


HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+|(?:\d+(?:\.\d+)*)[.)]?\s+|"
    r"(?:abstract|introduction|background|related work|method(?:ology)?|"
    r"experiments?|results?|discussion|conclusion|references)\s*$)",
    re.IGNORECASE,
)
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{2,}")
STOPWORDS = {
    "about", "after", "also", "among", "and", "are", "been", "being",
    "between", "both", "could", "each", "from", "have", "into", "more",
    "most", "other", "our", "paper", "results", "shown", "such", "than",
    "that", "the", "their", "there", "these", "they", "this", "through",
    "using", "was", "were", "which", "while", "with", "would",
}


def _clean(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _looks_like_heading(line: str) -> bool:
    line = line.strip().strip("*_")
    if not line or len(line) > 120:
        return False
    if HEADING_RE.match(line):
        return True
    words = line.split()
    return 1 <= len(words) <= 10 and line.isupper() and any(ch.isalpha() for ch in line)


def _title_from_text(text: str, fallback: str) -> str:
    for line in text.splitlines():
        candidate = re.sub(r"^#+\s*", "", line).strip()
        if 5 <= len(candidate) <= 180:
            return candidate
    return fallback


def parse_text(text: str, fallback_title: str = "Untitled document") -> ParsedDocument:
    text = _clean(text)
    if not text:
        raise ValueError("文档中没有可解析的文本")
    title = _title_from_text(text, fallback_title)
    chapters: list[ParsedChapter] = []
    current_title = "Overview"
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_lines
        body = "\n".join(current_lines).strip()
        paragraphs = [
            re.sub(r"\s*\n\s*", " ", item).strip()
            for item in re.split(r"\n\s*\n", body)
            if item.strip()
        ]
        if paragraphs:
            chapters.append(ParsedChapter(current_title, paragraphs))
        current_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if _looks_like_heading(line):
            flush()
            current_title = re.sub(r"^#+\s*", "", line).strip()
        else:
            current_lines.append(raw_line)
    flush()
    if not chapters:
        chapters = [ParsedChapter("Overview", [text])]
    return ParsedDocument(title=title, chapters=chapters)


def parse_pdf(content: bytes, filename: str) -> ParsedDocument:
    reader = PdfReader(io.BytesIO(content))
    pages = [page.extract_text() or "" for page in reader.pages]
    return parse_text("\n\n".join(pages), Path(filename).stem)


def parse_html(content: str, source_name: str) -> ParsedDocument:
    soup = BeautifulSoup(content, "html.parser")
    for node in soup(["script", "style", "nav", "footer", "aside"]):
        node.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else source_name
    root = soup.find("article") or soup.find("main") or soup.body or soup
    lines: list[str] = []
    for node in root.find_all(["h1", "h2", "h3", "h4", "p", "pre", "li"]):
        value = node.get_text(" ", strip=True)
        if value:
            lines.append(f"## {value}" if node.name.startswith("h") else value)
    return parse_text("\n\n".join(lines), title)


def split_chunks(paragraphs: list[str], max_chars: int = 900) -> list[str]:
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > max_chars:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip()
    if current:
        chunks.append(current)
    return chunks


def sentences(text: str) -> list[str]:
    return [
        item.strip()
        for item in re.split(r"(?<=[.!?。！？])\s+", re.sub(r"\s+", " ", text))
        if len(item.strip()) >= 20
    ]


def concepts(text: str, limit: int = 8) -> list[str]:
    counts = Counter(
        word.lower()
        for word in WORD_RE.findall(text)
        if word.lower() not in STOPWORDS
    )
    return [word for word, _ in counts.most_common(limit)]


def summarize(title: str, text: str) -> dict[str, object]:
    items = sentences(text)
    key_terms = concepts(text, 6)
    return {
        "one_sentence": items[0][:360] if items else text[:360],
        "three_minute": " ".join(items[:5])[:1800],
        "key_points": key_terms,
        "title": title,
    }


def learning_objectives(title: str, terms: list[str]) -> list[str]:
    focus = "、".join(terms[:3]) if terms else title
    return [
        f"能够概述“{title}”这一节解决的问题和主要方法",
        f"能够解释 {focus} 之间的关系",
        "能够根据原文证据说明该方法的条件或限制",
    ]
