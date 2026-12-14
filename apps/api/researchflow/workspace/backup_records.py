"""Validate application data that SQLite's relational constraints cannot check."""

import json
import sqlite3
from hashlib import sha256

from fastapi import HTTPException

from ..remote.models import Training
from .tag_redirects import check_sequence

ARRAYS = {
    "runs": ["metrics"],
    "observations": ["readings"],
    "papers": ["authors"],
    "annotations": ["rects"],
    "annotation_origins": ["rects"],
    "documents": ["papers", "runs", "tags", "evidence"],
    "analyses": ["evidence"],
    "training_jobs": ["argv"],
    "saved_plots": ["sources"],
}
OBJECTS = {
    "run_meta": ["metadata"],
    "external_watches": ["binding"],
    "external_samples": ["payload"],
    "training_jobs": ["files"],
    "training_context": ["data"],
    "document_versions": ["snapshot"],
    "analysis_details": ["details"],
    "saved_plots": ["config"],
    "plot_styles": ["appearance"],
}


def check_json(db: sqlite3.Connection, fields: dict[str, list[str]], expected: str) -> None:
    for table, columns in fields.items():
        for field in columns:
            query = f"""SELECT 1 FROM {table} WHERE {field} IS NOT NULL
                        AND (NOT json_valid({field}) OR json_type({field}) != ?) LIMIT 1"""
            if db.execute(query, (expected,)).fetchone():
                raise ValueError(f"Invalid {table}.{field}")


def check_jobs(db: sqlite3.Connection) -> None:
    for name, template, argv, files in db.execute(
        "SELECT name,template,argv,files FROM training_jobs"
    ):
        values = json.loads(argv)
        if len(values) < 3:
            raise ValueError("Incomplete training receipt")
        job = Training(
            name=name,
            template=template,
            entry=values[2] if template == "python" else "",
            executable=values[0],
            arguments=values[3:],
        )
        try:
            if values != job.argv(list(json.loads(files))):
                raise ValueError("Unrecognized training parameters")
        except HTTPException as exc:
            raise ValueError("Invalid training receipt") from exc


def validate_records(db: sqlite3.Connection) -> None:
    check_json(db, ARRAYS, "array")
    check_json(db, OBJECTS, "object")
    if db.execute("""SELECT 1 FROM observations JOIN runs ON runs.id=observations.run_id
        WHERE json_array_length(readings) != json_array_length(metrics) LIMIT 1""").fetchone():
        raise ValueError("Mismatched experiment columns")
    for digest, content in db.execute("SELECT sha,content FROM figures"):
        if not isinstance(content, bytes) or sha256(content).hexdigest() != digest:
            raise ValueError("Invalid figure checksum")
    check_jobs(db)
    check_sequence(db)
