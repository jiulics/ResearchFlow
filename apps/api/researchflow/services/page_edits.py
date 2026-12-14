"""Compare the exact local text the reader saw before replacing a cached page."""

from hashlib import sha256
from sqlite3 import Connection

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .database import workspace

REVISION = r"^[a-f0-9]{64}$"


class Text(BaseModel):
    body: str = Field(min_length=1, max_length=200000)
    expected_revision: str | None = Field(default=None, pattern=REVISION)


class RestoreText(BaseModel):
    expected_revision: str = Field(pattern=REVISION)


def check_pdf(db: Connection, doc: dict, page: int) -> None:
    # A reader can target an older version or a merged paper's PDF.
    valid = db.execute(
        """SELECT 1 FROM papers p LEFT JOIN paper_merges m ON m.keep_id=p.id
           JOIN paper_versions v ON v.paper_id IN (p.id,m.source_id)
           WHERE p.id=? AND p.deleted_at IS NULL AND v.id=? AND v.sha256=?
           AND v.page_count>=?""",
        (doc["paper_id"], doc["id"], doc["sha256"], page),
    ).fetchone()
    if not valid:
        raise HTTPException(409, f"第 {page} 页所属的 PDF 已移除或变更，请重新打开文献。")


def cached_text(db: Connection, doc: dict, page: int) -> dict | None:
    row = db.execute(
        "SELECT body,ocr FROM paper_text WHERE sha=? AND page=?", (doc["sha256"], page)
    ).fetchone()
    return dict(row) if row else None


def with_revision(doc: dict, page: int, text: dict) -> dict:
    value = f"{doc['sha256']}:{page}:{text['ocr']}:{text['body']}"
    return {**text, "revision": sha256(value.encode()).hexdigest()}


def check_text(db: Connection, doc: dict, page: int, expected: str | None) -> dict | None:
    check_pdf(db, doc, page)
    current = cached_text(db, doc, page)
    if expected and (not current or with_revision(doc, page, current)["revision"] != expected):
        raise HTTPException(409, "本页文字已更新，请重新载入后核对。")
    return current


def save_text(doc: dict, page: int, body: str, ocr: int, expected: str | None) -> dict:
    updated = {"body": body, "ocr": ocr}
    with workspace() as db:
        current = check_text(db, doc, page, expected)
        if current != updated:
            db.execute(
                "INSERT OR REPLACE INTO paper_text(sha,page,body,ocr) VALUES(?,?,?,?)",
                (doc["sha256"], page, body, ocr),
            )
    return with_revision(doc, page, updated) if expected else updated
