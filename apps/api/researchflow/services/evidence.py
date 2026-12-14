"""Scope project documents and measurements before ranking and resolving PDF citations."""

from fastapi import HTTPException

from .. import store
from ..workspace.projects import project
from .database import workspace
from .measurements import measure
from .paper_evidence import literature, locate
from .retrieval import chunks, rank


def selection(data, group):
    papers = list(dict.fromkeys(data.papers))
    runs = list(dict.fromkeys(data.runs))
    if group:
        if group["deleted_at"]:
            raise HTTPException(422, "所选项目已移入回收站")
        if set(papers) - set(group["paper_ids"]) or set(runs) - set(group["run_ids"]):
            raise HTTPException(422, "所选资料超出该项目范围")
        if not {"papers", "runs"}.intersection(data.model_fields_set):
            return group["paper_ids"], group["run_ids"]
    return papers, runs


def collect(data):
    with workspace() as db:
        group = project(db, data.project_id) if data.project_id else None
        selected, run_ids = selection(data, group)
        all_data = not (group or data.papers or data.runs or data.training_log.strip())
        allowed = set(selected)
        papers = (
            [
                dict(row)
                for row in db.execute(
                    """SELECT id,title,version_id,abstract,notes,doi FROM papers
                   WHERE deleted_at IS NULL ORDER BY id"""
                )
                if all_data or row["id"] in allowed
            ]
            if all_data or selected
            else []
        )
        runs = [s["id"] for s in store.summaries(db)] if all_data else run_ids
        results = [
            item
            for key in runs
            for item in measure(db, key, data.metric)
            if not all_data or item["reading"]["epoch"] is not None
        ]
        docs = db.execute(
            "SELECT id,kind,title,body FROM documents WHERE ? OR project_id=?",
            (all_data, data.project_id),
        ).fetchall()
    candidates = [c for paper in papers for c in literature(paper)]
    for key, kind, title, body in docs:
        route = "/knowledge" if kind == "note" else "/reports"
        candidates.extend(chunks(kind, key, title, body, route + f"?id={key}"))
    if selected:
        # Reserve one result per selected paper before filling the remaining slots.
        ranked = rank(data.question, candidates, len(candidates))
        first = {}
        for item in ranked:
            if item["kind"] == "paper":
                first.setdefault(item["id"], item)
        chosen = list(first.values())[:8]
        chosen.extend(item for item in ranked if len(chosen) < 8 and item not in chosen)
    else:
        chosen = rank(data.question, candidates, 8)
    locate(data.question, chosen)
    return (rank(data.question, results, 8) if all_data else results[:8]) + chosen
