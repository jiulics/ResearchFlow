"""Per-project terminology with revision checks for concurrent editors."""

import json
from hashlib import sha256
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..workspace.links import require
from ..workspace.projects import Key
from .database import workspace

router = APIRouter(prefix="/api/glossaries")


class Glossary(BaseModel):
    body: str = Field(max_length=16000)
    expected_revision: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")
    paper_id: Key | None = None


def project_for(db: Connection, key: int, paper_id: int | None) -> dict:
    project = require(db, "projects", key)
    if paper_id is not None:
        linked = db.execute(
            """SELECT 1 FROM paper_projects pp JOIN papers p ON p.id=pp.paper_id
               WHERE pp.paper_id=? AND pp.project_id=? AND p.deleted_at IS NULL""",
            (paper_id, key),
        ).fetchone()
        if not linked or project["deleted_at"]:
            raise HTTPException(422, "当前文献未关联该项目，请重新打开文献后选择项目。")
    return project


def read_body(db: Connection, key: int) -> str:
    row = db.execute("SELECT body FROM glossaries WHERE project_id=?", (key,)).fetchone()
    return row[0] if row else ""


def snapshot(project: dict, body: str, editing: bool) -> dict:
    if not editing:
        return {"body": body}
    payload = [project["id"], project["created_at"], body]
    digest = sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()
    return {"body": body, "revision": digest}


@router.get("/{key}")
def retrieve(key: int, editing: bool = False, paper_id: Key | None = None):
    with workspace() as db:
        project = project_for(db, key, paper_id)
        return snapshot(project, read_body(db, key), editing)


@router.put("/{key}")
def revise(key: int, data: Glossary):
    # workspace holds one transaction across membership, revision and the write.
    with workspace() as db:
        project = project_for(db, key, data.paper_id)
        editing = data.expected_revision is not None
        if editing:
            current = snapshot(project, read_body(db, key), True)
            if current["revision"] != data.expected_revision:
                raise HTTPException(409, "项目术语已更新，请核对最新内容。")
        # Existing clients expect a trimmed response. Editors preserve the original file text.
        body = data.body if editing else data.body.strip()
        db.execute("INSERT OR REPLACE INTO glossaries VALUES(?,?)", (key, body))
        return snapshot(project, body, editing)


def apply(cfg, paper_id, project_id):
    if not project_id:
        return cfg
    body = retrieve(project_id, paper_id=paper_id)["body"]
    glossary = body.strip().removeprefix("\ufeff").strip()
    if glossary:
        return {**cfg, "glossary": cfg["glossary"] + "\n优先使用项目术语\n" + glossary}
    return cfg
