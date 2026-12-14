"""A short editor index, a single open draft and ordered, on-demand citations."""

import json
import re
from sqlite3 import Connection
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..library.keywords import folded
from ..store import database
from ..workspace.project_pages import Page, Text, window
from ..workspace.projects import Key
from . import document_history as history

router = APIRouter()
COLUMNS = """d.id,d.title,d.updated_at,substr(d.body,1,160) AS preview,
    coalesce((SELECT max(version) FROM document_versions WHERE document_id=d.id),1) AS version"""
ORDER = "d.updated_at DESC,d.id DESC"


def snippet(text: str) -> str:
    plain = re.sub(r"(?m)^\s*(?:#{1,6}|>|[-*])\s+", "", text)
    plain = re.sub(r"!?\[([^]]+)]\([^)]+\)", r"\1", plain)
    plain = plain.replace("**", "").replace("`", "")
    return " ".join(plain.split())[:76]


def active(db: Connection, kind: str, focus: int, rows: list[dict]) -> dict | None:
    key = focus or (rows[0]["id"] if rows else None)
    if (
        not key
        or not db.execute("SELECT 1 FROM documents WHERE id=? AND kind=?", (key, kind)).fetchone()
    ):
        return None
    doc = history.sync(db, key)
    for row in rows:
        if row["id"] == key:
            row["version"] = doc["version"]
    return doc


@router.get("/catalog")
def catalog(
    kind: Literal["note", "report"],
    q: Text = "",
    page: Page = 1,
    project_id: Key | None = None,
    tag_id: Key | None = None,
    focus: int | None = Query(None, ge=0, le=2**53 - 1),
):
    args = {"kind": kind, "q": folded(q.strip()), "project": project_id, "tag": tag_id}
    where = "FROM documents d WHERE kind=:kind"
    if project_id:
        where += " AND project_id=:project"
    if tag_id:
        where += " AND :tag IN (SELECT value FROM json_each(d.tags))"
    if args["q"]:
        where += " AND (instr(rf_fold(d.title),:q) OR instr(rf_fold(d.body),:q))"
    with database() as db:
        db.create_function("rf_fold", 1, folded, deterministic=True)
        result = window(db, COLUMNS, where, args, ORDER, page, size=20)
        for row in result["items"]:
            row["preview"] = snippet(row["preview"])
        if focus is not None:
            result["active"] = active(db, kind, focus, result["items"])
    return result


class References(BaseModel):
    ids: list[Key] = Field(min_length=1, max_length=10000)


def citation(row) -> str:
    fields = (
        ", ".join(json.loads(row["authors"])),
        row["title"],
        row["journal"],
        row["year"],
        row["doi"] or row["arxiv_id"] or row["url"],
    )
    return ". ".join(str(value) for value in fields if value)


@router.post("/references")
def references(body: References) -> list[str]:
    ids = list(dict.fromkeys(body.ids))
    with database() as db:
        entries = db.execute(
            """SELECT id,title,authors,journal,year,doi,arxiv_id,url FROM papers
               WHERE deleted_at IS NULL AND id IN (SELECT value FROM json_each(?))""",
            (json.dumps(ids),),
        )
        selected = {row["id"]: citation(row) for row in entries}
    if len(selected) != len(ids):
        raise HTTPException(409, "部分文献已合并或移入回收站，请更新关联后插入参考文献。")
    return [selected[key] for key in ids]
