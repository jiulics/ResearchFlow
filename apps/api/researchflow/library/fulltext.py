"""Cross-document literal search over cached pages or saved translations."""

import re
from hashlib import sha256
from sqlite3 import Connection
from typing import Literal

from fastapi import APIRouter
from pydantic import Field

from ..services.reading import searchable
from ..services.translation import Language
from ..store import database
from .fulltext_cache import Cursor, fill
from .fulltext_scope import PDF, documents
from .fulltext_translations import translated_pages
from .search import Criteria

router = APIRouter(prefix="/fulltext")
PAGE_SIZE = 20
PAGES = "FROM paper_text WHERE sha=? AND page BETWEEN 1 AND ?"


class Query(Criteria):
    q: str = Field("", max_length=1000)
    page: int = Field(1, ge=1, le=2**31 - 1, strict=True)
    source: Literal["original", "translation"] = "original"
    language: Language = "中文"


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


class Matches:
    """Keep at most one window and clamp an out-of-range request to the last page."""

    def __init__(self, body: Query):
        query = searchable(body.q)
        self.body = body
        self.pattern = re.compile(re.escape(query), re.IGNORECASE) if query else None
        self.items = []
        self.total = 0
        self.page = 1

    def add(self, doc: PDF, number: int, ocr: bool, text: str) -> None:
        if not self.pattern or not (found := self.pattern.search(normalize_page(text))):
            return
        window = self.total // PAGE_SIZE + 1
        self.total += 1
        if window > self.body.page:
            return
        if window != self.page:
            self.page = window
            self.items.clear()
        item = snippet(doc, number, ocr, found)
        if self.body.source == "translation":
            item.update(
                language=self.body.language, translation_hash=sha256(text.encode()).hexdigest()
            )
        self.items.append(item)


def scan_original(db: Connection, doc: PDF, matches: Matches, coverage: dict) -> None:
    args = (doc.sha, doc.pages)
    if not matches.pattern:
        cached, empty = db.execute(
            "SELECT count(*),count(*) FILTER(WHERE rf_empty_page(body)) " + PAGES, args
        ).fetchone()
        coverage["cached"] += cached
        coverage["empty"] += empty
        return
    rows = db.execute("SELECT page,ocr,body " + PAGES + " ORDER BY page", args)
    for number, ocr, text in rows:
        coverage["cached"] += 1
        if empty_page(text):
            coverage["empty"] += 1
        else:
            matches.add(doc, number, bool(ocr), text)


def scan(db: Connection, body: Query) -> dict:
    matches = Matches(body)
    coverage = {"papers": 0, "pages": 0, "cached": 0, "empty": 0}
    if body.source == "translation":
        coverage["stale"] = 0
    elif not matches.pattern:
        db.create_function("rf_empty_page", 1, empty_page, deterministic=True)
    for doc in documents(db, body.filters):
        coverage["papers"] += 1
        coverage["pages"] += doc.pages
        if body.source == "original":
            scan_original(db, doc, matches, coverage)
            continue
        for number, ocr, text in translated_pages(db, doc, body.language):
            if text is None:
                coverage["stale"] += 1
            else:
                coverage["cached"] += 1
                matches.add(doc, number, ocr, text)
    return {
        "coverage": coverage,
        "total": matches.total,
        "page": matches.page,
        "page_size": PAGE_SIZE,
        "items": matches.items,
    }


@router.post("/search")
def search(body: Query) -> dict:
    with database() as db:
        return scan(db, body)


@router.post("/cache")
def cache(body: Cache) -> dict:
    return fill(body.filters, body.after)
