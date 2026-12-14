"""Project home and workspace overview use only the local SQLite snapshot."""

import json
from sqlite3 import Connection
from typing import Literal

from fastapi import APIRouter

from ..store import database
from .project_pages import Page, Text, require_project, window
from .project_reading import recent_reading
from .project_resources import JOB_FIELDS

router = APIRouter()
View = Literal["active", "archive", "trash"]
CARD = """p.id,p.name,p.description,p.color,p.archived,p.deleted_at,p.updated_at,
    (SELECT count(*) FROM paper_projects l JOIN papers doc ON doc.id=l.paper_id
       WHERE l.project_id=p.id AND doc.deleted_at IS NULL) AS paper_count,
    (SELECT count(*) FROM project_runs WHERE project_id=p.id) AS run_count,
    (SELECT count(*) FROM plans WHERE project_id=p.id) AS tasks,
    (SELECT count(*) FROM plans WHERE project_id=p.id AND done=1) AS completed,
    (SELECT json_group_array(t.name) FROM project_tags l JOIN tags t ON l.tag_id=t.id
       WHERE l.project_id=p.id) AS tags"""


def _card(item: dict) -> dict:
    return item | {"archived": bool(item["archived"]), "tags": json.loads(item["tags"])}


def _jobs(db: Connection, key: int | None = None) -> list[dict]:
    rows = db.execute(
        f"""SELECT {JOB_FIELDS} FROM training_jobs x
        WHERE x.state NOT IN ('succeeded','failed','stopped','detached')
        AND (:project IS NULL OR EXISTS(
          SELECT 1 FROM project_jobs j WHERE j.project_id=:project AND j.job_id=x.id))
        ORDER BY x.updated_at DESC,x.id DESC LIMIT 4""",
        {"project": key},
    )
    return [dict(row) for row in rows]


@router.get("/catalog")
def catalog(view: View = "active", q: Text = "", page: Page = 1) -> dict:
    source = "FROM projects p WHERE instr(lower(p.name||' '||p.description),lower(:q))"
    if view == "trash":
        source += " AND p.deleted_at IS NOT NULL"
    else:
        source += " AND p.deleted_at IS NULL AND p.archived=:archived"
    params = {"q": q.strip(), "archived": view == "archive"}
    with database() as db:
        result = window(db, CARD, source, params, "p.updated_at DESC,p.id DESC", page, 12)
        result["items"] = [_card(item) for item in result["items"]]
        return result


@router.get("/overview")
def overview() -> dict:
    with database() as db:
        stats = db.execute("""SELECT
           (SELECT count(*) FROM projects WHERE deleted_at IS NULL AND archived=0) AS projects,
           (SELECT count(*) FROM papers WHERE deleted_at IS NULL) AS papers,
           (SELECT count(*) FROM papers WHERE deleted_at IS NULL AND status='reading') AS reading,
           (SELECT count(*) FROM runs) AS runs""").fetchone()
        options = db.execute("""SELECT id,name,archived FROM projects WHERE deleted_at IS NULL
            ORDER BY archived,updated_at DESC,id DESC""")
        projects = [dict(row) | {"archived": bool(row["archived"])} for row in options]
        runs = db.execute("""SELECT id,name,dataset,filename,row_count,created_at FROM runs
            ORDER BY id DESC LIMIT 4""")
        return {
            "stats": dict(stats),
            "projects": projects,
            "reading": recent_reading(db),
            "jobs": _jobs(db),
            "runs": [dict(row) for row in runs],
        }


@router.get("/{key}/home")
def project_home(key: int) -> dict:
    with database() as db:
        require_project(db, key)
        row = db.execute(f"SELECT {CARD} FROM projects p WHERE p.id=?", (key,)).fetchone()
        meta = _card(dict(row))
        counts = dict(
            db.execute(
                """SELECT
            (SELECT count(*) FROM project_plots WHERE project_id=:id) AS plots,
            (SELECT count(*) FROM project_jobs WHERE project_id=:id) AS jobs,
            (SELECT count(*) FROM documents WHERE project_id=:id AND kind='note') AS notes,
            (SELECT count(*) FROM documents WHERE project_id=:id AND kind='report') AS reports""",
                {"id": key},
            ).fetchone()
        )
        counts.update(papers=meta["paper_count"], runs=meta["run_count"])
        return {
            "project": meta,
            "counts": counts,
            "reading": recent_reading(db, key),
            "jobs": _jobs(db, key),
        }


@router.get("/tasks")
def task_page(project_id: int | None = None, page: Page = 1) -> dict:
    source = """FROM plans t LEFT JOIN projects p ON p.id=t.project_id
        WHERE p.deleted_at IS NULL AND (:project IS NULL OR t.project_id=:project)"""
    with database() as db:
        if project_id is not None:
            require_project(db, project_id)
        params = {"project": project_id}
        order = "t.done,t.due IS NULL,t.due,t.id DESC"
        result = window(db, "t.*,p.name AS project", source, params, order, page, size=6)
        result["completed"] = db.execute(
            "SELECT count(*) " + source + " AND t.done=1", params
        ).fetchone()[0]
        for task in result["items"]:
            task["done"] = bool(task["done"])
        return result
