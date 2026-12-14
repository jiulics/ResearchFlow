"""Offer explicit resource links without loading PDFs, charts, training commands or logs."""

from sqlite3 import Connection
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, StrictStr

from ..store import NotFound, database
from .links import now
from .project_pages import Page, Text, require_project, window

router = APIRouter()
Linkable = Literal["papers", "runs", "jobs", "plots"]
Kind = Literal["papers", "runs", "jobs", "plots", "notes", "reports"]
Scope = Literal["all", "linked", "available"]

# Every key, table and column is a fixed SQL identifier.
RELATIONS = {
    "papers": ("paper_projects", "paper_id", "papers"),
    "runs": ("project_runs", "run_id", "runs"),
    "jobs": ("project_jobs", "job_id", "training_jobs"),
    "plots": ("project_plots", "plot_id", "saved_plots"),
}
JOB_FIELDS = """x.id,x.name,x.state,x.server_id,x.updated_at,
    (SELECT name FROM servers WHERE id=x.server_id) AS server,
    (SELECT count(*) FROM remote_results WHERE job_id=x.id) AS result_count"""
FIELDS = {
    "papers": "x.id,x.title AS name,x.year,x.doi,x.arxiv_id,x.version_id,x.status",
    "runs": "x.id,x.name,x.dataset,x.filename,x.row_count,x.created_at",
    "jobs": JOB_FIELDS,
    "plots": "x.id,x.name,x.metric,x.version,x.created_at",
}
SEARCH = {
    "papers": "x.title||' '||x.authors||' '||coalesce(x.doi,'')||' '||coalesce(x.arxiv_id,'')",
    "runs": "x.name||' '||x.filename||' '||coalesce(x.dataset,'')",
    "jobs": "x.name||' '||x.id||' '||coalesce((SELECT name FROM servers WHERE id=x.server_id),'')",
    "plots": "x.name||' '||x.metric",
}


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: StrictInt | StrictStr
    linked: StrictBool


def _selection(kind: Kind, scope: Scope) -> tuple[str, str, str]:
    if kind in ("notes", "reports"):
        if scope != "linked":
            raise HTTPException(422, "笔记和报告在编辑时选择所属项目")
        columns = """x.id,x.title AS name,x.updated_at,
            coalesce((SELECT max(version) FROM document_versions WHERE document_id=x.id),1) AS version"""
        source = """FROM documents x WHERE x.project_id=:project AND x.kind=:kind
            AND instr(lower(x.title),lower(:q))"""
        return columns, source, "x.updated_at DESC,x.id DESC"
    relation, key, table = RELATIONS[kind]
    source = f"FROM {table} x WHERE instr(lower({SEARCH[kind]}),lower(:q))"
    if kind == "papers":
        source += " AND x.deleted_at IS NULL"
    if scope != "all":
        predicate = "EXISTS" if scope == "linked" else "NOT EXISTS"
        source += f" AND {predicate}(SELECT 1 FROM {relation} l WHERE l.{key}=x.id AND l.project_id=:project)"
    order = "x.updated_at DESC,x.id DESC" if kind in ("jobs", "papers") else "x.id DESC"
    return FIELDS[kind], source, order


@router.get("/resources/{kind}")
def resources(
    kind: Kind, project_id: int | None = None, scope: Scope = "linked", q: Text = "", page: Page = 1
) -> dict:
    if scope != "all" and project_id is None:
        raise HTTPException(422, "请选择一个项目")
    columns, source, order = _selection(kind, scope)
    params = {
        "q": q.strip(),
        "project": project_id,
        "kind": "note" if kind == "notes" else "report",
    }
    with database() as db:
        if project_id is not None:
            require_project(db, project_id)
        return window(db, columns, source, params, order, page)


def _validate(db: Connection, kind: Linkable, key: int | str) -> None:
    if kind == "jobs":
        if not isinstance(key, str) or not 1 <= len(key) <= 150:
            raise HTTPException(422, "请选择有效的训练任务")
    elif not isinstance(key, int) or not 1 <= key <= 2**53 - 1:
        raise HTTPException(422, "请选择有效的资源编号")
    sql = f"SELECT 1 FROM {RELATIONS[kind][2]} WHERE id=?"
    if kind == "papers":
        sql += " AND deleted_at IS NULL"
    if not db.execute(sql, (key,)).fetchone():
        raise NotFound("资源不存在或已移入回收站")


@router.put("/{key}/resources/{kind}")
def link_resource(key: int, kind: Linkable, body: Link) -> dict:
    table, column, _ = RELATIONS[kind]
    with database() as db:
        require_project(db, key)
        _validate(db, kind, body.id)
        stamp = now()
        if body.linked:
            columns = f"project_id,{column}"
            values = [key, body.id]
            if kind in ("jobs", "plots"):
                columns += ",linked_at"
                values.append(stamp)
            placeholders = ",".join("?" for _ in values)
            sql = f"INSERT OR IGNORE INTO {table} ({columns}) VALUES ({placeholders})"
            changed = db.execute(sql, values).rowcount
        else:
            sql = f"DELETE FROM {table} WHERE project_id=? AND {column}=?"
            changed = db.execute(sql, (key, body.id)).rowcount
        if changed:
            db.execute("UPDATE projects SET updated_at=? WHERE id=?", (stamp, key))
        return {"linked": body.linked, "changed": bool(changed)}
