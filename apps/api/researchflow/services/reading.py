"""Cache page text and OCR against immutable PDF bytes."""

from io import BytesIO

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from pypdf import PdfReader

from ..library.files import get_pdf, version_info
from ..library.papers import get_paper
from .columns import read_columns
from .database import workspace

router = APIRouter(prefix="/api/reading/{paper_id}/{version_id}")


def document(paper_id, version_id):
    with workspace() as db:
        version = version_info(db, paper_id, version_id)
        return {**version, "title": get_paper(db, paper_id)["title"], "paper_id": paper_id}


def source(doc):
    with workspace() as db:
        return get_pdf(db, doc["paper_id"], doc["id"])


def check_page(doc, page):
    if not 1 <= page <= doc["page_count"]:
        raise HTTPException(422, "页码超出范围")


def page_text(doc, page, reader=None):
    check_page(doc, page)
    with workspace() as db:
        found = db.execute(
            "SELECT body,ocr FROM paper_text WHERE sha=? AND page=?", (doc["sha256"], page)
        ).fetchone()
    if found:
        return dict(found)
    try:
        reader = reader or PdfReader(BytesIO(source(doc)))
        text = read_columns(reader.pages[page - 1])
    except Exception as exc:
        raise HTTPException(422, f"第 {page} 页文本提取失败，可尝试 OCR。") from exc
    with workspace() as db:
        db.execute("INSERT OR IGNORE INTO paper_text VALUES(?,?,?,0)", (doc["sha256"], page, text))
    return {"body": text, "ocr": 0}


@router.get("/pages/{page}")
def get_text(paper_id: int, version_id: int, page: int):
    return page_text(document(paper_id, version_id), page)


class Text(BaseModel):
    body: str = Field(min_length=1, max_length=200000)


@router.put("/pages/{page}")
def ocr(paper_id: int, version_id: int, page: int, data: Text):
    doc = document(paper_id, version_id)
    check_page(doc, page)
    if not data.body.strip():
        raise HTTPException(422, "未识别到文字")
    with workspace() as db:
        db.execute(
            "INSERT OR REPLACE INTO paper_text VALUES(?,?,?,1)",
            (doc["sha256"], page, data.body.strip()),
        )
    return {"body": data.body.strip(), "ocr": 1}


@router.get("/search")
def search(paper_id: int, version_id: int, q: str):
    doc = document(paper_id, version_id)
    pdf = PdfReader(BytesIO(source(doc)))
    query = q.strip().lower()
    matches = []
    if query:
        for page in range(1, doc["page_count"] + 1):
            text = page_text(doc, page, pdf)["body"]
            i = text.lower().find(query)
            if i >= 0:
                matches.append({"page": page, "snippet": text[max(0, i - 42) : i + len(q) + 60]})
    return matches
