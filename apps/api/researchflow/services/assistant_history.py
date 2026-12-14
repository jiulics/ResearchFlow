"""Search previous questions and answers without loading their evidence into the list."""

import json

from fastapi import APIRouter, HTTPException, Response

from ..library.keywords import folded
from ..workspace.project_pages import Page, Text, window
from ..workspace.projects import Key
from .database import workspace

router = APIRouter(prefix="/api/assistant")
TABLES = "FROM analyses a LEFT JOIN analysis_details d ON d.analysis_id = a.id"
DETAIL = "SELECT a.*, d.project_id, d.details " + TABLES
SUMMARY = "a.id,substr(a.question,1,140) AS question,a.model,a.created_at,d.project_id"


def decode(row):
    return dict(row) | {
        "evidence": json.loads(row["evidence"]),
        "details": json.loads(row["details"] or "{}"),
    }


@router.get("")
def history():
    with workspace() as db:
        return [decode(row) for row in db.execute(DETAIL + " ORDER BY a.id DESC LIMIT 100")]


@router.get("/catalog")
def catalog(q: Text = "", page: Page = 1, project_id: Key | None = None):
    params = {"q": folded(q.strip()), "project": project_id}
    query = TABLES + " WHERE 1=1"
    if project_id is not None:
        query += " AND d.project_id=:project"
    if params["q"]:
        query += " AND (instr(rf_fold(a.question),:q) OR instr(rf_fold(a.answer),:q))"
    with workspace() as db:
        db.create_function("rf_fold", 1, folded, deterministic=True)
        return window(db, SUMMARY, query, params, "a.id DESC", page, size=20)


@router.get("/{key}")
def analysis(key: Key):
    with workspace() as db:
        row = db.execute(DETAIL + " WHERE a.id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "未找到分析记录")
        return decode(row)


@router.delete("/{key}", status_code=204)
def remove(key: Key) -> Response:
    with workspace() as db:
        if not db.execute("DELETE FROM analyses WHERE id=?", (key,)).rowcount:
            raise HTTPException(404, "未找到分析记录")
    return Response(status_code=204)
