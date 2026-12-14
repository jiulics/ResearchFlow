"""Project milestones and to-dos with links to local research objects."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from ..store import NotFound
from ..workspace.links import require, update
from .database import workspace

router = APIRouter(prefix="/api/planning")


class Task(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    project_id: int | None = None
    stage: Literal["选题", "调研", "实验", "分析", "撰写", "投稿", "其他"] = "其他"
    due: date | None = None
    done: bool = False


class Preference(BaseModel):
    theme: Literal["light", "dark", "system"] = "system"
    collapsed: bool = False


@router.get("/preferences")
def preferences():
    with workspace() as db:
        item = db.execute("SELECT * FROM preferences WHERE id=1").fetchone()
    return Preference(**dict(item)) if item else Preference()


@router.put("/preferences")
def configure(data: Preference):
    with workspace() as db:
        db.execute("INSERT OR REPLACE INTO preferences VALUES(1,?,?)", (data.theme, data.collapsed))
    return data


@router.get("/tasks")
def tasks():
    with workspace() as db:
        rows = db.execute("""SELECT t.*,p.name project FROM plans t LEFT JOIN projects p
            ON p.id=t.project_id WHERE p.deleted_at IS NULL
            ORDER BY t.done,t.due IS NULL,t.due,t.id DESC""")
        return [dict(r) | {"done": bool(r["done"])} for r in rows]


def write(body, key=None):
    data = body.model_dump(mode="json")
    with workspace() as db:
        if not body.title.strip():
            raise HTTPException(422, "请填写待办内容")
        if body.project_id is not None:
            require(db, "projects", body.project_id)
        if key is None:
            key = db.execute(
                """INSERT INTO plans(title,project_id,stage,due,done)
                VALUES(:title,:project_id,:stage,:due,:done)""",
                data,
            ).lastrowid
        else:
            require(db, "plans", key)
            update(db, "plans", key, data)
    return {"id": key, **data}


@router.post("/tasks", status_code=201)
def add(body: Task):
    return write(body)


@router.put("/tasks/{key}")
def edit(key: int, body: Task):
    return write(body, key)


@router.delete("/tasks/{key}")
def discard(key: int):
    with workspace() as db:
        if not db.execute("DELETE FROM plans WHERE id=?", (key,)).rowcount:
            raise NotFound("未找到待办")
    return Response(status_code=204)
