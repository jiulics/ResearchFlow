"""Import locally queued browser metadata without contacting the source sites."""

import json
import sqlite3
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException

from ..library.models import PaperData
from ..library.papers import create_paper
from ..store import database, database_path

router = APIRouter(prefix="/api/capture", tags=["Browser"])
IMPORT_LOCK = Lock()
MAX_ITEM_BYTES = 512 * 1024
PAPER_FIELDS = ("title", "authors", "doi", "arxiv_id", "year", "url", "abstract", "journal")


def read_item(path: Path) -> PaperData:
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
    return PaperData.model_validate(values)


def save_item(data: PaperData) -> bool:
    with database() as db:
        # Use the library's DOI/arXiv matching first. For ordinary pages compare exact URLs.
        if not data.doi and not data.arxiv_id:
            existing = db.execute(
                """SELECT id FROM papers WHERE deleted_at IS NULL AND
                ((? != '' AND url=?) OR
                 (? = '' AND url='' AND doi='' AND arxiv_id='' AND title=?
                  AND authors=? AND year IS ? AND journal=? AND abstract=?))""",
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
            if existing:
                return False
        paper = create_paper(db, data)
        if paper.get("deleted_at"):
            raise ValueError("Restore this reference from the trash before importing")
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
                count += int(save_item(read_item(path)))
                # A failed database commit must leave the original file intact for a retry.
                path.unlink(missing_ok=True)
            except (ValueError, OSError, sqlite3.Error, RecursionError):
                failed += 1
    return {"count": count, "failed": failed}
