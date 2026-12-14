"""Read-only library queries. Fetch full records only when users open or edit a reference."""

import json
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..store import database
from .filter_sql import INBOX, count_matches, matching_ids, selection
from .listing import JOINS
from .organize import Filters
from .pdf_links import attach_pdf_links

router = APIRouter(prefix="/search")
PAGE_SIZE = 50
MAX_SELECTION = 10000


class Criteria(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filters: Filters = Field(default_factory=Filters)


class Query(Criteria):
    trash: bool = False


class Page(Query):
    page: int = Field(default=1, ge=1, le=2**31 - 1)


def _totals(db: Connection) -> dict:
    return dict(
        db.execute(f"""
        SELECT count(*) FILTER (WHERE p.deleted_at IS NULL) AS 'all',
               count(*) FILTER (WHERE p.deleted_at IS NULL AND {INBOX}) AS inbox,
               count(*) FILTER (WHERE p.deleted_at IS NULL AND p.favorite=1) AS favorite,
               count(*) FILTER (WHERE p.deleted_at IS NOT NULL) AS trash
        FROM papers p""").fetchone()
    )


def _summaries(db: Connection, ids: list[int]) -> list[dict]:
    if not ids:
        return []
    fields = """SELECT p.id,p.title,p.authors,p.year,p.journal,p.doi,p.arxiv_id,
        p.status,p.page,p.favorite,p.deleted_at,p.version_id,own.source_id AS merged_from,
        archived.keep_id AS merged_into,
        coalesce((SELECT v.page_count FROM paper_versions v WHERE v.id=p.version_id),0) AS page_count,
        (SELECT json_group_array(tag_id) FROM paper_tags pt WHERE pt.paper_id=p.id) AS tag_ids """
    sql = fields + JOINS + "p.id IN (SELECT value FROM json_each(?))"
    records = {}
    for row in db.execute(sql, (json.dumps(ids),)):
        records[row["id"]] = dict(row) | {
            "authors": json.loads(row["authors"]),
            "favorite": bool(row["favorite"]),
            "tag_ids": json.loads(row["tag_ids"]),
        }
    return attach_pdf_links(db, [records[key] for key in ids])


def _page(db: Connection, body: Page) -> tuple[int, int, list[int]]:
    where, params = selection(db, body.filters, body.trash)
    sql = "SELECT p.id,count(*) OVER () " + where + " LIMIT ? OFFSET ?"
    page = body.page
    rows = db.execute(sql, [*params, PAGE_SIZE, (page - 1) * PAGE_SIZE]).fetchall()
    if not rows and page > 1:
        # Removing the last paper on a page can shorten the list during a refresh.
        total = count_matches(db, body.filters, body.trash)
        page = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        if total:
            rows = db.execute(sql, [*params, PAGE_SIZE, (page - 1) * PAGE_SIZE]).fetchall()
    return page, rows[0][1] if rows else 0, [row[0] for row in rows]


@router.post("")
def search(body: Page) -> dict:
    with database() as db:
        page, total, ids = _page(db, body)
        return {
            "page": page,
            "page_size": PAGE_SIZE,
            "total": total,
            "stats": _totals(db),
            "items": _summaries(db, ids),
        }


@router.post("/count")
def count(body: Query) -> dict:
    with database() as db:
        return {"total": count_matches(db, body.filters, body.trash)}


@router.post("/ids")
def select_all(body: Criteria) -> dict:
    with database() as db:
        ids = matching_ids(db, body.filters, MAX_SELECTION + 1)
    if len(ids) > MAX_SELECTION:
        raise HTTPException(422, "单次批量操作最多 10,000 篇，请增加筛选条件")
    return {"ids": ids}
