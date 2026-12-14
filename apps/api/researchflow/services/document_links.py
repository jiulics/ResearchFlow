"""Select an immutable note excerpt or a local training receipt for a citation."""

import re
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..library.keywords import folded
from ..store import NotFound, database
from ..workspace.project_pages import Page, Text, require_project, window
from ..workspace.projects import Key
from . import document_history as history

router = APIRouter(prefix="/sources")

NOTES = """FROM documents d WHERE d.kind='note'
    AND (:exclude IS NULL OR d.id!=:exclude)
    AND (:project IS NULL OR d.project_id=:project)
    AND instr(rf_fold(d.title),:q)"""
JOBS = """FROM training_jobs j WHERE j.server_id IS NOT NULL
    AND (:project IS NULL OR EXISTS(
      SELECT 1 FROM project_jobs l WHERE l.project_id=:project AND l.job_id=j.id))
    AND instr(rf_fold(j.name||' '||j.id),:q)"""
STATES = {
    "preparing": "准备中",
    "submitted": "已提交",
    "running": "运行中",
    "unknown": "待核对",
    "missing": "服务记录缺失",
    "detached": "已结束本地跟踪，远端结果未知",
    "stopped": "已停止",
    "succeeded": "已完成",
    "failed": "失败",
}


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    start: int = Field(ge=0, le=2000000)
    end: int = Field(ge=1, le=2000000)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.get("")
def options(
    kind: Literal["note", "job"],
    q: Text = "",
    page: Page = 1,
    project_id: Key | None = None,
    exclude_id: Key | None = None,
):
    args = {"exclude": exclude_id, "project": project_id, "q": folded(q.strip())}
    with database() as db:
        db.create_function("rf_fold", 1, folded, deterministic=True)
        if project_id is not None:
            require_project(db, project_id)
        if kind == "note":
            fields = """d.id,d.title AS name,d.updated_at,
                coalesce((SELECT max(version) FROM document_versions WHERE document_id=d.id),1) AS version"""
            return window(db, fields, NOTES, args, "d.updated_at DESC,d.id DESC", page)
        return window(
            db, "j.id,j.name,j.updated_at,j.state", JOBS, args, "j.updated_at DESC,j.id DESC", page
        )


@router.get("/notes/{key}/{version}")
def note(key: Key, version: Key) -> dict:
    with database() as db:
        snapshot = history.version(db, key, version)
    document = snapshot["document"]
    if document["kind"] != "note":
        raise NotFound("该版本不是笔记")
    # Textarea selection uses LF, regardless of a Markdown file's original line endings.
    body = document["body"].replace("\r\n", "\n").replace("\r", "\n")
    return {
        "id": key,
        "version": version,
        "title": document["title"],
        "sha256": snapshot["sha256"],
        "body": body,
    }


@router.post("/notes/{key}/{version}")
def excerpt(key: Key, version: Key, selection: Selection) -> dict:
    source = note(key, version)
    if source["sha256"] != selection.sha256:
        raise HTTPException(409, "版本校验值已变化，请重新选择笔记")
    start, end = selection.start, selection.end
    text = source["body"][start:end]
    if end > len(source["body"]) or not text.strip() or len(text) > 4000:
        raise HTTPException(422, "请在原文中选择 1 至 4000 个字符")
    ref = {"source": key, "version": version, **selection.model_dump()}
    return {
        "kind": "note",
        "id": key,
        "version": version,
        **selection.model_dump(),
        "text": text,
        "label": f"笔记《{source['title']}》 · v{version}",
        "path": "/knowledge?" + urlencode(ref),
    }


def _recorded_at(value: str) -> str:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        return value
    return stamp.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


@router.get("/jobs/{job_id}")
def job(job_id: str) -> dict:
    # Read only the two code identifiers. Commands, files and environment stay with the job.
    with database() as db:
        row = db.execute(
            """SELECT j.name,j.state,j.updated_at,j.server_id,
           CASE WHEN json_valid(c.data) THEN json_extract(c.data,'$.git_commit') END AS git_commit,
           CASE WHEN json_valid(c.data) THEN json_extract(c.data,'$.code_sha256') END AS code_sha256
           FROM training_jobs j LEFT JOIN training_context c ON c.job_id=j.id
           WHERE j.id=? AND j.server_id IS NOT NULL""",
            (job_id,),
        ).fetchone()
    if not row:
        raise NotFound("没有找到此服务器上的训练任务")
    state = row["state"] if row["state"] in STATES else "unknown"
    parts = [f"任务 {job_id}", f"记录状态 {STATES[state]}", _recorded_at(row["updated_at"])]
    code = {}
    for field, label, pattern in (
        ("git_commit", "Git 提交", r"[0-9a-fA-F]{7,64}"),
        ("code_sha256", "代码清单 SHA-256", r"[0-9a-fA-F]{64}"),
    ):
        value = row[field]
        if isinstance(value, str) and re.fullmatch(pattern, value):
            code[field] = value
            parts.append(label + " " + value)
    return {
        "kind": "job",
        "id": job_id,
        "label": "训练任务 · " + row["name"],
        "state": state,
        "updated_at": row["updated_at"],
        "text": " · ".join(parts),
        **code,
        "path": "/servers?" + urlencode({"server": row["server_id"], "job": job_id}),
    }
