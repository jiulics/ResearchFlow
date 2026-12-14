"""Library-wide operations that alter tags, references or saved filters."""

import json
from sqlite3 import IntegrityError
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from ..store import database
from ..workspace.links import now, require
from ..workspace.projects import Key, Name
from .duplicates import candidates
from .merges import merge

router = APIRouter()


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str = Field("", max_length=1000)
    view: Literal["all", "favorite", "inbox", "unread", "reading", "read"] = "all"
    order: Literal["recent", "title", "year"] = "recent"
    project: Key | None = None
    folder: Key | None = None
    tag: Key | None = None
    tags: list[Key] | None = Field(None, max_length=1000)
    author: str | None = Field(None, max_length=500)
    year_from: int | None = Field(None, ge=1, le=9999)
    year_to: int | None = Field(None, ge=1, le=9999)
    status: Literal["unread", "reading", "read"] | None = None

    @model_validator(mode="after")
    def chronological(self):
        if self.year_from and self.year_to and self.year_from > self.year_to:
            raise ValueError("起始年份应早于或等于结束年份")
        return self


class Collection(BaseModel):
    name: Name
    filters: Filters


class TagChange(BaseModel):
    tag_id: Key
    paper_ids: list[Key] = Field(min_length=1, max_length=10000)
    mode: Literal["add", "remove"]


class Merge(BaseModel):
    keep_id: Key
    source_id: Key
    confirmed: StrictBool


@router.get("/collections")
def collections() -> list[dict]:
    with database() as db:
        rows = db.execute("SELECT id,name,filters FROM smart_collections ORDER BY id DESC")
        return [{"id": key, "name": name, "filters": json.loads(data)} for key, name, data in rows]


@router.post("/collections", status_code=201)
def save_collection(body: Collection) -> dict:
    filters = body.filters.model_dump(exclude_none=True)
    with database() as db:
        for target in ("project", "folder", "tag"):
            if target in filters:
                require(db, target + "s", filters[target])
        for key in set(body.filters.tags or []):
            require(db, "tags", key)
        try:
            key = db.execute(
                """INSERT INTO smart_collections (name,filters,created_at)
                VALUES (?,?,?)""",
                (body.name, json.dumps(filters, ensure_ascii=False), now()),
            ).lastrowid
        except IntegrityError as exc:
            raise HTTPException(409, "智能收藏夹名称已存在") from exc
        return {"id": key, "name": body.name, "filters": filters}


@router.delete("/collections/{key}", status_code=204)
def remove_collection(key: int) -> Response:
    with database() as db:
        require(db, "smart_collections", key)
        db.execute("DELETE FROM smart_collections WHERE id=?", (key,))
    return Response(status_code=204)


@router.post("/batch-tags")
def batch_tags(body: TagChange) -> dict:
    ids = list(dict.fromkeys(body.paper_ids))
    with database() as db:
        require(db, "tags", body.tag_id)
        keys = json.dumps(ids)
        available = db.execute(
            """SELECT count(*) FROM papers WHERE deleted_at IS NULL
                 AND id IN (SELECT value FROM json_each(?))""",
            (keys,),
        ).fetchone()[0]
        if available != len(ids):
            raise HTTPException(409, "部分文献已移除，请刷新后重新选择")
        sql = (
            "INSERT OR IGNORE INTO paper_tags (paper_id,tag_id) VALUES (?,?)"
            if body.mode == "add"
            else "DELETE FROM paper_tags WHERE paper_id=? AND tag_id=?"
        )
        count = db.executemany(sql, [(paper, body.tag_id) for paper in ids]).rowcount
        return {"changed": count}


@router.get("/duplicates")
def duplicates() -> list[dict]:
    with database() as db:
        return candidates(db)


@router.post("/merge")
def merge_papers(body: Merge) -> dict:
    if not body.confirmed:
        raise HTTPException(409, "请核对并确认合并两条文献记录")
    with database() as db:
        return merge(db, body.keep_id, body.source_id)
