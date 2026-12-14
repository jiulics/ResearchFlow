"""Project lifecycle and many-to-many membership. Trashing does not destroy data."""

from sqlite3 import Connection
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..store import database
from . import project_reading, project_resources, project_search, project_views
from .links import associate, ids, now, require, update

router = APIRouter(prefix="/api/projects", tags=["Projects"])
router.include_router(project_reading.router)
router.include_router(project_resources.router)
router.include_router(project_views.router)
router.include_router(project_search.router)
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Key = Annotated[int, Field(ge=1, le=2**53 - 1)]


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    description: str | None = None
    color: str | None = None
    archived: bool | None = None
    run_ids: list[Key] | None = None
    tag_ids: list[Key] | None = None
    paper_ids: list[Key] | None = None


class ProjectCreate(ProjectUpdate):
    name: Name
    description: str = ""
    color: str = "#2855eb"
    archived: bool = False


def project(db: Connection, key: int) -> dict:
    item = require(db, "projects", key)
    item["archived"] = bool(item["archived"])
    for target in ("run", "tag", "paper"):
        item[f"{target}_ids"] = ids(db, "project", key, target)
    return item


def save(db: Connection, payload: ProjectUpdate, key: int | None = None) -> dict:
    values = payload.model_dump(exclude_none=True)
    links = {t: values.pop(f"{t}_ids", None) for t in ("run", "tag", "paper")}
    values["updated_at"] = now()
    if key is None:
        key = db.execute(
            """INSERT INTO projects(name,description,color,archived,created_at,updated_at)
            VALUES(:name,:description,:color,:archived,:updated_at,:updated_at)""",
            values,
        ).lastrowid
    else:
        require(db, "projects", key)
        update(db, "projects", key, values)
    for target, related in links.items():
        if related is not None:
            associate(db, "project", key, target, related)
    return project(db, key)


@router.get("")
def projects(trash: bool = False) -> list[dict]:
    with database() as db:
        rows = db.execute(
            "SELECT id FROM projects WHERE (deleted_at IS NOT NULL)=? ORDER BY updated_at DESC",
            (trash,),
        )
        return [project(db, row[0]) for row in rows]


@router.get("/{key}")
def get_project(key: int) -> dict:
    with database() as db:
        return project(db, key)


@router.post("", status_code=201)
def create_project(body: ProjectCreate) -> dict:
    with database() as db:
        return save(db, body)


@router.patch("/{key}")
def edit_project(key: int, body: ProjectUpdate) -> dict:
    with database() as db:
        return save(db, body, key)


@router.delete("/{key}", status_code=204)
def remove_project(key: int, permanent: bool = False) -> Response:
    with database() as db:
        item = require(db, "projects", key)
        if permanent:
            if not item["deleted_at"]:
                raise HTTPException(409, "项目需先移入回收站")
            db.execute("DELETE FROM projects WHERE id=?", (key,))
        else:
            update(db, "projects", key, {"deleted_at": now()})
    return Response(status_code=204)


@router.post("/{key}/restore")
def restore_project(key: int) -> dict:
    with database() as db:
        update(db, "projects", key, {"deleted_at": None, "updated_at": now()})
        return project(db, key)
