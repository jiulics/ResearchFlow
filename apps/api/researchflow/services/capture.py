"""Import locally queued browser metadata without contacting the source sites."""

import json
import sqlite3
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException

from ..library.models import PaperData
from ..library.papers import create_paper
from ..library.pdf_links import public_pdf_url
from ..store import database, database_path

router = APIRouter(prefix="/api/capture", tags=["Browser"])
IMPORT_LOCK = Lock()
MAX_ITEM_BYTES = 512 * 1024
PAPER_FIELDS = ("title", "authors", "doi", "arxiv_id", "year", "url", "abstract", "journal")


def read_item(path: Path) -> tuple[PaperData, str]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Not a regular inbox item")
    with path.open("rb") as stream:
        raw = stream.read(MAX_ITEM_BYTES + 1)
    if len(raw) > MAX_ITEM_BYTES:
        raise ValueError("Inbox item exceeds the size limit")
    item = json.loads(raw.decode("utf-8"))
    if not isinstance(item, dict) or not isinstance(item.get("metadata", {}), dict):
        raise ValueError("Expected a paper object")
    fields = {**item.get("metadata", {}), **item}
    # Only allow bibliographic fields. A capture cannot change project or run associations.
    values = {key: fields[key] for key in PAPER_FIELDS if fields.get(key) is not None}
    if isinstance(values.get("authors"), str):
        values["authors"] = [values["authors"]]
    if not values.get("journal") and fields.get("venue"):
        values["journal"] = fields["venue"]
    if not values.get("title"):
        values["title"] = values.get("doi") or values.get("arxiv_id") or values.get("url")
    return PaperData.model_validate(values), public_pdf_url(fields.get("pdf_url"))


def previous_capture(db: sqlite3.Connection, data: PaperData) -> dict | None:
    if data.doi or data.arxiv_id:
        return None  # create_paper already reconciles identifiers and merged records.
    record = db.execute(
        """SELECT p.id,current.deleted_at FROM papers p
           LEFT JOIN paper_merges m ON m.source_id=p.id
           JOIN papers current ON current.id=coalesce(m.keep_id,p.id)
           WHERE (? != '' AND p.url=?) OR
                 (? = '' AND p.url='' AND p.doi='' AND p.arxiv_id='' AND p.title=?
                  AND p.authors=? AND p.year IS ? AND p.journal=? AND p.abstract=?)
           ORDER BY current.deleted_at IS NOT NULL,p.id LIMIT 1""",
        (
            data.url,
            data.url,
            data.url,
            data.title,
            json.dumps(data.authors, ensure_ascii=False),
            data.year,
            data.journal,
            data.abstract,
        ),
    ).fetchone()
    return dict(record) | {"duplicate": True} if record else None


def save_item(data: PaperData, pdf_url: str = "") -> bool:
    with database() as db:
        paper = previous_capture(db, data) or create_paper(db, data)
        if paper.get("deleted_at"):
            raise ValueError("Restore this reference from the trash before importing")
        if pdf_url:
            db.execute(
                "INSERT OR IGNORE INTO paper_pdf_links(paper_id,url) VALUES (?,?)",
                (paper["id"], pdf_url),
            )
        if paper["duplicate"] and data.url:
            db.execute(
                "UPDATE papers SET url=? WHERE id=? AND coalesce(url,'')=''",
                (data.url, paper["id"]),
            )
        return not paper["duplicate"]


@router.post("/import")
def import_captures() -> dict[str, int]:
    root = database_path().parent / "inbox"
    if root.is_symlink() or root.is_junction():
        raise HTTPException(400, "收件目录不能是链接")
    count = failed = 0
    with IMPORT_LOCK:
        for path in sorted(root.glob("*.json")):
            try:
                count += int(save_item(*read_item(path)))
                # A failed database commit must leave the original file intact for a retry.
                path.unlink(missing_ok=True)
            except (ValueError, OSError, sqlite3.Error, RecursionError):
                failed += 1
    return {"count": count, "failed": failed}
