"""Cache page text and OCR against immutable PDF bytes."""

import re
from io import BytesIO
from unicodedata import normalize

from fastapi import APIRouter, HTTPException
from pypdf import PdfReader

from ..library.files import get_pdf, version_info
from ..library.papers import get_paper
from .columns import read_columns
from .database import workspace
from .page_edits import (
    RestoreText,
    Text,
    cached_text,
    check_pdf,
    check_text,
    save_text,
    with_revision,
)

router = APIRouter(prefix="/api/reading/{paper_id}/{version_id}")


def document(paper_id, version_id):
    with workspace() as db:
        version = version_info(db, paper_id, version_id)
        return {**version, "title": get_paper(db, paper_id)["title"], "paper_id": paper_id}


def source(doc):
    with workspace() as db:
        return get_pdf(db, doc["paper_id"], doc["id"])


def open_reader(doc):
    payload = source(doc)
    try:
        return PdfReader(BytesIO(payload))
    except Exception as exc:
        raise HTTPException(422, "无法打开此 PDF，请检查文献版本。") from exc


def check_page(doc, page):
    if not 1 <= page <= doc["page_count"]:
        raise HTTPException(422, "页码超出范围")


def extract_text(reader, page):
    try:
        return read_columns(reader.pages[page - 1])
    except Exception as exc:
        raise HTTPException(422, f"第 {page} 页文本提取失败，可尝试 OCR。") from exc


def page_text(doc, page, reader=None):
    check_page(doc, page)
    with workspace() as db:
        found = cached_text(db, doc, page)
    if found:
        return found
    reader = reader or open_reader(doc)
    text = extract_text(reader, page)
    with workspace() as db:
        check_pdf(db, doc, page)
        stored = db.execute(
            "INSERT OR IGNORE INTO paper_text VALUES(?,?,?,0)", (doc["sha256"], page, text)
        )
        if not stored.rowcount:
            return cached_text(db, doc, page)
    return {"body": text, "ocr": 0}


@router.get("/pages/{page}")
def get_text(paper_id: int, version_id: int, page: int, editing: bool = False):
    doc = document(paper_id, version_id)
    text = page_text(doc, page)
    return with_revision(doc, page, text) if editing else text


@router.put("/pages/{page}")
def ocr(paper_id: int, version_id: int, page: int, data: Text):
    doc = document(paper_id, version_id)
    check_page(doc, page)
    if not data.body.strip():
        raise HTTPException(422, "未识别到文字")
    return save_text(doc, page, data.body.strip(), 1, data.expected_revision)


@router.post("/pages/{page}/restore-text")
def restore_text(paper_id: int, version_id: int, page: int, data: RestoreText):
    doc = document(paper_id, version_id)
    check_page(doc, page)
    with workspace() as db:
        check_text(db, doc, page, data.expected_revision)
    # Extraction can be slow. Release the database and recheck before saving.
    native = extract_text(open_reader(doc), page)
    return save_text(doc, page, native, 0, data.expected_revision)


def cached_pages(db, sha):
    entries = db.execute("SELECT page,body FROM paper_text WHERE sha=? ORDER BY page", (sha,))
    return {row[0]: row[1] for row in entries}


def page_texts(doc: dict, reader: PdfReader | None = None) -> dict[int, str]:
    """Read the version once and fill missing pages without holding a SQLite write lock."""
    sha = doc["sha256"]
    with workspace() as db:
        pages = cached_pages(db, sha)
    missing = [n for n in range(1, doc["page_count"] + 1) if n not in pages]
    if not missing:
        return pages
    reader = reader or open_reader(doc)
    rows = [(sha, number, extract_text(reader, number)) for number in missing]
    with workspace() as db:
        check_pdf(db, doc, missing[-1])
        # A concurrent OCR result takes precedence over native extracted text.
        db.executemany("INSERT OR IGNORE INTO paper_text VALUES(?,?,?,0)", rows)
        return cached_pages(db, sha)


def searchable(text: str) -> str:
    text = normalize("NFKC", text).replace("\u00ad", "")
    text = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", text)
    return " ".join(text.split())


@router.get("/search")
def search(paper_id: int, version_id: int, q: str):
    doc = document(paper_id, version_id)
    query = searchable(q)
    if not query:
        return []
    pattern = re.compile(re.escape(query), re.IGNORECASE)
    matches = []
    for page, body in page_texts(doc).items():
        text = searchable(body)
        if found := pattern.search(text):
            snippet = text[max(0, found.start() - 42) : found.end() + 60]
            matches.append({"page": page, "snippet": snippet})
    return matches
