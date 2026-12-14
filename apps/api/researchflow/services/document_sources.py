"""Small, reproducible provenance snapshots. File bytes stay in the content store."""

import json
import sqlite3
from collections.abc import Iterable
from urllib.parse import parse_qs, urlsplit

from .reporting.structure import images as local_images

PAPERS = """SELECT p.id,p.title,p.authors,p.doi,p.arxiv_id,p.year,p.journal,p.url,
                   v.id AS version_id,v.sha256,v.filename
            FROM papers p LEFT JOIN paper_versions v ON v.id=p.version_id
            WHERE p.id IN (SELECT value FROM json_each(?))"""
RUNS = """SELECT r.id,r.name,r.sha256,r.filename,r.dataset,r.seed,r.evaluation,
                 r.row_count,r.metrics,m.metadata
          FROM runs r LEFT JOIN run_meta m ON m.run_id=r.id
          WHERE r.id IN (SELECT value FROM json_each(?))"""
PLOTS = """SELECT id,name,version,metric,config,sources FROM saved_plots
           WHERE id IN (SELECT value FROM json_each(?))"""
IMAGES = """SELECT id,mime,sha AS sha256 FROM figures
            WHERE id IN (SELECT value FROM json_each(?))"""


def collect(db: sqlite3.Connection, sql: str, ids: Iterable[int], *json_fields: str) -> list[dict]:
    keys = list(dict.fromkeys(ids))
    if not keys:
        return []
    rows = {row["id"]: dict(row) for row in db.execute(sql, (json.dumps(keys),))}
    for row in rows.values():
        for field in json_fields:
            if row.get(field):
                row[field] = json.loads(row[field])
    return [rows.get(key, {"id": key, "missing": True}) for key in keys]


def evidence_ids(data: dict, kind: str) -> list[int]:
    return [
        item["id"]
        for item in data["evidence"]
        if item.get("kind") == kind and type(item.get("id")) is int
    ]


def cited_versions(db: sqlite3.Connection, data: dict) -> list[dict]:
    """Keep the exact PDF revision cited even after a newer file becomes current."""
    ids = []
    for ref in data["evidence"]:
        path = ref.get("path")
        if (
            ref.get("kind") != "paper"
            or not isinstance(path, str)
            or not path.startswith("/reader/")
        ):
            continue
        version = parse_qs(urlsplit(path).query).get("version", [""])[0]
        if version.isdecimal() and len(version) <= 18:
            ids.append(int(version))
    return collect(
        db,
        """SELECT id,paper_id,filename,sha256 FROM paper_versions
           WHERE id IN (SELECT value FROM json_each(?))""",
        ids,
    )


def capture(db: sqlite3.Connection, data: dict) -> dict:
    papers = data["papers"] + evidence_ids(data, "paper")
    plots = collect(db, PLOTS, evidence_ids(data, "plot"), "config", "sources")
    runs = data["runs"] + evidence_ids(data, "run")
    runs += [src["id"] for plot in plots for src in plot.get("sources", [])]
    images = [key for _, key in local_images(data["body"])]
    project = db.execute(
        "SELECT id,name FROM projects WHERE id=?", (data["project_id"],)
    ).fetchone()
    return {
        "project": dict(project) if project else None,
        "papers": collect(db, PAPERS, papers, "authors"),
        "cited_versions": cited_versions(db, data),
        "runs": collect(db, RUNS, runs, "metrics", "metadata"),
        "plots": plots,
        "images": collect(db, IMAGES, images),
        "tags": collect(
            db,
            "SELECT id,name FROM tags WHERE id IN (SELECT value FROM json_each(?))",
            data["tags"],
        ),
    }
