"""Cross-document literal search over cached native text and OCR, with coverage."""

import re
from sqlite3 import Connection

from fastapi import APIRouter
from pydantic import Field

from ..services.reading import searchable
from ..store import database
from .fulltext_cache import Cursor, fill
from .fulltext_scope import PDF, documents
from .search import Criteria

router = APIRouter(prefix="/fulltext")
PAGE_SIZE = 20
PAGES = "FROM paper_text WHERE sha=? AND page BETWEEN 1 AND ?"


class Query(Criteria):
    q: str = Field("", max_length=1000)
    page: int = Field(1, ge=1, le=2**31 - 1, strict=True)


class Cache(Criteria):
    after: Cursor | None = None


def empty_page(text: str) -> bool:
    return not text or text.isspace()


def normalize_page(text: str) -> str:
    # ASCII has no compatibility glyphs, soft hyphens or Chinese inter-character spaces.
    return " ".join(text.split()) if text.isascii() else searchable(text)


def snippet(doc: PDF, page: int, ocr: bool, match: re.Match[str]) -> dict:
    return {
        "paper_id": doc.paper_id,
        "version_id": doc.version_id,
        "title": doc.title,
        "page": page,
        "ocr": ocr,
        "before": match.string[max(0, match.start() - 42) : match.start()],
        "match": match.group(),
        "after": match.string[match.end() : match.end() + 60],
    }


def scan(db: Connection, body: Query) -> dict:
    query = searchable(body.q)
    pattern = re.compile(re.escape(query), re.IGNORECASE) if query else None
    if not pattern:
        db.create_function("rf_empty_page", 1, empty_page, deterministic=True)
    coverage = {"papers": 0, "pages": 0, "cached": 0, "empty": 0}
    items = []
    total = 0
    page = 1
    for doc in documents(db, body.filters):
        coverage["papers"] += 1
        coverage["pages"] += doc.pages
        args = (doc.sha, doc.pages)
        if not pattern:
            cached, empty = db.execute(
                "SELECT count(*),count(*) FILTER(WHERE rf_empty_page(body)) " + PAGES, args
            ).fetchone()
            coverage["cached"] += cached
            coverage["empty"] += empty
            continue
        rows = db.execute("SELECT page,ocr,body " + PAGES + " ORDER BY page", args)
        for number, ocr, text in rows:
            coverage["cached"] += 1
            if empty_page(text):
                coverage["empty"] += 1
                continue
            if found := pattern.search(normalize_page(text)):
                # Retain only the requested window, clamping out-of-range requests like /search.
                window = total // PAGE_SIZE + 1
                if window <= body.page:
                    if window != page:
                        page = window
                        items.clear()
                    items.append(snippet(doc, number, bool(ocr), found))
                total += 1
    return {
        "coverage": coverage,
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
        "items": items,
    }


@router.post("/search")
def search(body: Query) -> dict:
    with database() as db:
        return scan(db, body)


@router.post("/cache")
def cache(body: Cache) -> dict:
    return fill(body.filters, body.after)
