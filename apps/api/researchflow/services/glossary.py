"""Per-project terminology is applied only when the paper belongs to that project."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..workspace.links import require
from .database import workspace

router = APIRouter(prefix="/api/glossaries")


class Glossary(BaseModel):
    body: str = Field(max_length=16000)


@router.get("/{key}")
def retrieve(key: int):
    with workspace() as db:
        require(db, "projects", key)
        row = db.execute("SELECT body FROM glossaries WHERE project_id=?", (key,)).fetchone()
    return {"body": row[0] if row else ""}


@router.put("/{key}")
def revise(key: int, data: Glossary):
    with workspace() as db:
        require(db, "projects", key)
        db.execute("INSERT OR REPLACE INTO glossaries VALUES(?,?)", (key, data.body.strip()))
    return retrieve(key)


def apply(cfg, paper_id, project_id):
    if not project_id:
        return cfg
    with workspace() as db:
        linked = db.execute(
            "SELECT 1 FROM paper_projects WHERE paper_id=? AND project_id=?", (paper_id, project_id)
        ).fetchone()
    if not linked:
        raise HTTPException(422, "当前文献未关联该项目")
    glossary = retrieve(project_id)["body"]
    if glossary:
        return {**cfg, "glossary": cfg["glossary"] + "\n优先使用项目术语\n" + glossary}
    return cfg
