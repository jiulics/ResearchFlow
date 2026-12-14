"""Tags and hierarchical folders shared by the local library."""

import sqlite3

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from ..store import database
from . import tag_merge
from .links import require, update
from .projects import Key, Name
from .tag_redirects import retire

router = APIRouter(prefix="/api", tags=["Organization"])
router.include_router(tag_merge.router)


class Tag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    color: str = "#2855eb"


class TagEdit(Tag):
    name: Name | None = None
    color: str | None = None


class Folder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    parent_id: Key | None = None


class FolderEdit(Folder):
    name: Name | None = None


@router.get("/tags")
def list_tags() -> list[dict]:
    with database() as db:
        return [dict(item) for item in db.execute("SELECT * FROM tags ORDER BY name")]


@router.post("/tags", status_code=201)
def add_tag(tag: Tag) -> dict:
    with database() as db:
        try:
            key = db.execute(
                "INSERT INTO tags(name,color) VALUES (?,?)", (tag.name, tag.color)
            ).lastrowid
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "标签已存在") from exc
        return require(db, "tags", key)


@router.patch("/tags/{key}")
def edit_tag(key: int, body: TagEdit) -> dict:
    with database() as db:
        try:
            update(db, "tags", key, body.model_dump(exclude_none=True))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "标签已存在") from exc
        return require(db, "tags", key)


@router.delete("/tags/{key}", status_code=204)
def delete_tag(key: int) -> Response:
    with database() as db:
        require(db, "tags", key)
        retire(db, key)
    return Response(status_code=204)


@router.get("/folders")
def list_folders() -> list[dict]:
    with database() as db:
        return [dict(item) for item in db.execute("SELECT * FROM folders ORDER BY id")]


def check_parent(db: sqlite3.Connection, key: int | None, parent_id: int | None) -> None:
    while parent_id is not None:
        if parent_id == key:
            raise HTTPException(422, "不能将文件夹移动到自身或其子文件夹")
        parent_id = require(db, "folders", parent_id)["parent_id"]


@router.post("/folders", status_code=201)
def add_folder(body: Folder) -> dict:
    with database() as db:
        check_parent(db, None, body.parent_id)
        key = db.execute(
            "INSERT INTO folders(name,parent_id) VALUES (?,?)", (body.name, body.parent_id)
        ).lastrowid
        return require(db, "folders", key)


@router.patch("/folders/{key}")
def edit_folder(key: int, body: FolderEdit) -> dict:
    with database() as db:
        check_parent(db, key, body.parent_id)
        changes = body.model_dump(exclude_unset=True)
        if body.name is None:
            changes.pop("name", None)
        update(db, "folders", key, changes)
        return require(db, "folders", key)


@router.delete("/folders/{key}", status_code=204)
def remove_folder(key: int) -> Response:
    with database() as db:
        item = require(db, "folders", key)
        db.execute("UPDATE folders SET parent_id=? WHERE parent_id=?", (item["parent_id"], key))
        db.execute("DELETE FROM folders WHERE id=?", (key,))
    return Response(status_code=204)
