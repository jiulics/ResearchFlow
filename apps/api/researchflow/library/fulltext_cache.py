"""Fill gaps in existing PDF text, one bounded batch per explicit client request."""

import json
from collections.abc import Iterator
from itertools import islice
from sqlite3 import Connection

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from ..services import reading
from ..store import NotFound, database
from ..workspace.projects import Key
from .fulltext_scope import PDF, current, documents
from .organize import Filters

BATCH_SIZE = 32


class Cursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    paper_id: Key
    page: Key


def gaps(db: Connection, doc: PDF, start: int) -> Iterator[int]:
    if start > doc.pages:
        return
    cached = db.execute(
        "SELECT page FROM paper_text WHERE sha=? AND page BETWEEN ? AND ? ORDER BY page",
        (doc.sha, start, doc.pages),
    )
    for (page,) in cached:
        yield from range(start, page)
        start = page + 1
    yield from range(start, doc.pages + 1)


def pending(db: Connection, filters: Filters, after: Cursor | None) -> tuple[PDF, list[int]] | None:
    for doc in documents(db, filters, after.paper_id if after else 0):
        start = after.page + 1 if after and doc.paper_id == after.paper_id else 1
        pages = list(islice(gaps(db, doc, start), BATCH_SIZE))
        if pages:
            return doc, pages
    return None


def extract(doc: PDF, pages: list[int]) -> list[tuple[str, int, str]]:
    try:
        reader = reading.open_reader({"paper_id": doc.paper_id, "id": doc.version_id})
    except (HTTPException, NotFound):
        return []
    rows = []
    for page in pages:
        try:
            rows.append((doc.sha, page, reading.extract_text(reader, page)))
        except HTTPException:
            # A damaged page can be retried on a later pass or supplied by manual OCR.
            continue
    return rows


def fill(filters: Filters, after: Cursor | None) -> dict:
    with database() as db:
        batch = pending(db, filters, after)
    if not batch:
        return {"next": None, "processed": 0, "failed": 0}
    doc, pages = batch
    rows = extract(doc, pages)
    cursor = Cursor(paper_id=doc.paper_id, page=pages[-1])
    processed = 0
    with database() as db:
        if current(db, filters, doc):
            # A concurrent reader or OCR correction owns the page if it got there first.
            db.executemany(
                "INSERT OR IGNORE INTO paper_text(sha,page,body,ocr) VALUES(?,?,?,0)", rows
            )
            processed = db.execute(
                """SELECT count(*) FROM paper_text WHERE sha=?
                   AND page IN (SELECT value FROM json_each(?))""",
                (doc.sha, json.dumps(pages)),
            ).fetchone()[0]
        more = pending(db, filters, cursor) is not None
    return {
        "next": cursor if more else None,
        "processed": processed,
        "failed": len(pages) - processed,
    }
