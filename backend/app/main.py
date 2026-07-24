from __future__ import annotations

import ipaddress
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import ROOT, settings
from .database import init_db, json_load
from .repository import (
    chunks_for_document,
    document_report,
    get_chapter,
    get_document,
    get_question,
    list_documents,
    quiz_for_chapter,
    save_attempt,
    save_document,
)
from .schemas import ExplainRequest, QuestionRequest, QuizSubmission, UrlImport
from .services.assessment import grade
from .services.parser import parse_html, parse_pdf, parse_text
from .services.retrieval import search
from .services.tutor import answer, explain_selection


FRONTEND = ROOT / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Paper Learning Assistant",
    version="0.1.0",
    lifespan=lifespan,
)


def _ensure_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(400, "仅支持 http/https 网页")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise HTTPException(400, "无法解析网页域名") from exc
    for item in addresses:
        address = ipaddress.ip_address(item[4][0])
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
        ):
            raise HTTPException(400, "不允许导入内网或本机地址")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/documents")
def documents():
    return list_documents()


@app.get("/api/documents/{document_id}")
def document(document_id: int):
    value = get_document(document_id)
    if not value:
        raise HTTPException(404, "文档不存在")
    return value


@app.get("/api/chapters/{chapter_id}")
def chapter(chapter_id: int):
    value = get_chapter(chapter_id)
    if not value:
        raise HTTPException(404, "章节不存在")
    return value


@app.post("/api/documents/upload", status_code=201)
async def upload(file: UploadFile = File(...)):
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "文件超过 12 MB 限制")
    filename = file.filename or "document"
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            parsed = parse_pdf(content, filename)
            source_type = "pdf"
        elif suffix in {".md", ".markdown", ".txt"}:
            parsed = parse_text(content.decode("utf-8-sig"), Path(filename).stem)
            source_type = "markdown" if suffix != ".txt" else "text"
        else:
            raise HTTPException(415, "MVP 仅支持 PDF、Markdown 和纯文本")
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    document_id = save_document(parsed, source_type, filename)
    return get_document(document_id)


@app.post("/api/documents/import-url", status_code=201)
async def import_url(payload: UrlImport):
    url = str(payload.url)
    _ensure_public_url(url)
    try:
        async with httpx.AsyncClient(follow_redirects=False, timeout=15) as client:
            response = await client.get(
                url,
                headers={"User-Agent": "PaperLearningAssistant/0.1"},
            )
            if response.is_redirect:
                raise HTTPException(422, "网页发生重定向；请粘贴最终 HTTPS 地址")
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(422, f"网页抓取失败：{exc}") from exc
    if len(response.content) > settings.max_web_bytes:
        raise HTTPException(413, "网页超过 4 MB 限制")
    parsed = parse_html(response.text, url)
    document_id = save_document(parsed, "web", url)
    return get_document(document_id)


@app.post("/api/demo", status_code=201)
def demo():
    path = ROOT / "examples" / "attention-mini-paper.md"
    parsed = parse_text(path.read_text(encoding="utf-8"), "Attention Mini Paper")
    document_id = save_document(parsed, "example", path.name)
    return get_document(document_id)


@app.post("/api/qa")
def qa(payload: QuestionRequest):
    if not get_document(payload.document_id):
        raise HTTPException(404, "文档不存在")
    rows = chunks_for_document(payload.document_id)
    hits = search(payload.question, rows)
    return answer(payload.question, hits)


@app.post("/api/explain")
def explain(payload: ExplainRequest):
    return explain_selection(payload.selection)


@app.get("/api/chapters/{chapter_id}/quiz")
def quiz(chapter_id: int):
    if not get_chapter(chapter_id):
        raise HTTPException(404, "章节不存在")
    return quiz_for_chapter(chapter_id)


@app.post("/api/quiz/submit", status_code=201)
def submit_quiz(payload: QuizSubmission):
    question = get_question(payload.question_id)
    if not question:
        raise HTTPException(404, "题目不存在")
    result = grade(payload.answer, json_load(question["expected_terms_json"]))
    attempt_id = save_attempt(
        payload.question_id,
        payload.answer,
        result["score"],
        result["status"],
        result["missing_terms"],
        result["feedback"],
    )
    return {"attempt_id": attempt_id, **result}


@app.get("/api/documents/{document_id}/report")
def report(document_id: int):
    value = document_report(document_id)
    if not value:
        raise HTTPException(404, "文档不存在")
    return value


app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND / "index.html")
