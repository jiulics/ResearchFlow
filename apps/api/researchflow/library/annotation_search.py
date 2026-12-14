"""Browse all visible paper versions and apply one tag to a set of annotations."""

import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from ..store import database
from ..workspace.links import now, require
from ..workspace.projects import Key
from .annotation_records import VISIBLE, hydrate
from .keywords import folded

router = APIRouter()
PAGE_SIZE = 30
SEARCH = """rf_annotation(p.title,a.quote,a.text,
    (SELECT group_concat(t.name,' ') FROM annotation_tags x JOIN tags t ON t.id=x.tag_id
     WHERE x.annotation_id=a.id))"""
ORDERS = {
    "recent": "a.updated_at DESC,a.id DESC",
    "paper": "p.title COLLATE NOCASE,p.id,a.version_id DESC,a.page,a.id",
}


@router.get("/annotations")
def browse(
    q: str = Query("", max_length=1000),
    kind: Literal["highlight", "note", "underline"] | None = None,
    tag_id: Key | None = None,
    untagged: bool = False,
    project_id: Key | None = None,
    paper_id: Key | None = None,
    order: Literal["recent", "paper"] = "recent",
    page: int = Query(1, ge=1),
) -> dict:
    sql, params = VISIBLE, []
    if kind:
        sql += " AND a.kind=?"
        params.append(kind)
    if tag_id:
        sql += " AND a.id IN (SELECT annotation_id FROM annotation_tags WHERE tag_id=?)"
        params.append(tag_id)
    if untagged:
        sql += " AND NOT EXISTS (SELECT 1 FROM annotation_tags WHERE annotation_id=a.id)"
    if paper_id:
        sql += " AND p.id=?"
        params.append(paper_id)
    if project_id:
        sql += " AND p.id IN (SELECT paper_id FROM paper_projects WHERE project_id=?)"
        params.append(project_id)
    with database() as db:
        if terms := folded(q).split():

            def matches(*values):
                text = folded(" ".join(value for value in values if value))
                return all(word in text for word in terms)

            db.create_function("rf_annotation", 4, matches, deterministic=True)
            sql += " AND " + SEARCH
        total, papers = db.execute("SELECT count(*),count(DISTINCT p.id) " + sql, params).fetchone()
        page = min(page, max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE))
        columns = "SELECT a.*,p.id AS reader_id,p.title,p.version_id AS current_version_id "
        rows = db.execute(
            columns + sql + " ORDER BY " + ORDERS[order] + " LIMIT ? OFFSET ?",
            [*params, PAGE_SIZE, (page - 1) * PAGE_SIZE],
        )
        return {
            "page": page,
            "page_size": PAGE_SIZE,
            "total": total,
            "paper_count": papers,
            "items": hydrate(db, rows),
        }


class TagChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tag_id: Key
    annotation_ids: list[Key] = Field(min_length=1, max_length=10000)
    mode: Literal["add", "remove"]


@router.post("/annotations/batch-tags")
def batch_tags(body: TagChange) -> dict:
    keys = set(body.annotation_ids)
    ids = json.dumps(list(keys))
    selected = " AND a.id IN (SELECT value FROM json_each(?))"
    with database() as db:
        require(db, "tags", body.tag_id)
        available = db.execute("SELECT count(*) " + VISIBLE + selected, (ids,)).fetchone()[0]
        if available != len(keys):
            raise HTTPException(409, "部分批注已移除，请刷新后重新选择")
        statement = (
            """INSERT OR IGNORE INTO annotation_tags (annotation_id,tag_id)
               SELECT value,? FROM json_each(?) RETURNING annotation_id"""
            if body.mode == "add"
            else """DELETE FROM annotation_tags WHERE tag_id=?
                    AND annotation_id IN (SELECT value FROM json_each(?)) RETURNING annotation_id"""
        )
        changed = [row[0] for row in db.execute(statement, (body.tag_id, ids))]
        if changed:
            db.execute(
                "UPDATE annotations SET updated_at=? WHERE id IN (SELECT value FROM json_each(?))",
                (now(), json.dumps(changed)),
            )
        return {"changed": len(changed)}
