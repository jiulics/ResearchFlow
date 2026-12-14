"""SQLite snapshots. Queries for lists and curves never fetch the source BLOB."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import cast

from .parser import ParsedCSV, original_fields
from .schemas import Row, Run, RunInput, Source

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    dataset TEXT,
    seed INTEGER,
    evaluation TEXT,
    created_at TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    metrics TEXT NOT NULL,
    raw_header TEXT NOT NULL,
    content BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    epoch INTEGER NOT NULL,
    line INTEGER NOT NULL,
    raw_row TEXT NOT NULL,
    readings TEXT NOT NULL,
    PRIMARY KEY (run_id, epoch)
) WITHOUT ROWID;
"""
SUMMARY = "id,name,filename,sha256,dataset,seed,evaluation,created_at,row_count,metrics"


class NotFound(Exception):
    pass


def database_path() -> Path:
    if path := os.environ.get("RESEARCHFLOW_DB"):
        target = Path(path).expanduser()
        if not target.is_absolute():
            raise ValueError("RESEARCHFLOW_DB 须为绝对路径")
        return target
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "ResearchFlow" / "researchflow.sqlite3"


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    path = database_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        with db:
            # Keep metadata and readings consistent if another window deletes this run.
            db.execute("BEGIN")
            yield db


def _summary(record: sqlite3.Row) -> Run:
    run = dict(record)
    run["metrics"] = json.loads(run["metrics"])
    return cast(Run, run)


def summaries(db: sqlite3.Connection) -> list[Run]:
    return [
        _summary(record) for record in db.execute(f"SELECT {SUMMARY} FROM runs ORDER BY id DESC")
    ]


def summary(db: sqlite3.Connection, run_id: int) -> Run:
    record = db.execute(f"SELECT {SUMMARY} FROM runs WHERE id=?", (run_id,)).fetchone()
    if record is None:
        raise NotFound("没有找到该实验")
    return _summary(record)


def add_run(db: sqlite3.Connection, metadata: RunInput, content: bytes, parsed: ParsedCSV) -> Run:
    run_id = db.execute(
        """INSERT INTO runs (
           name,filename,sha256,dataset,seed,evaluation,created_at,row_count,metrics,raw_header,content
           ) VALUES (
           :name,:filename,:sha256,:dataset,:seed,:evaluation,:created_at,:row_count,:metrics,:raw_header,:content
           )""",
        {
            **metadata,
            "sha256": sha256(content).hexdigest(),
            "created_at": datetime.now(UTC).isoformat(),
            "row_count": len(parsed.rows),
            "metrics": json.dumps(parsed.metrics),
            "raw_header": parsed.raw_header,
            "content": content,
        },
    ).lastrowid
    db.executemany(
        "INSERT INTO observations (run_id,epoch,line,raw_row,readings) VALUES (?,?,?,?,?)",
        ((run_id, row.epoch, row.line, row.raw_row, json.dumps(row.values)) for row in parsed.rows),
    )
    return summary(db, cast(int, run_id))


def observations(db: sqlite3.Connection, run: Run) -> Iterator[Row]:
    rows = db.execute(
        "SELECT epoch,line,readings FROM observations WHERE run_id=? ORDER BY epoch", (run["id"],)
    )
    for epoch, line, readings in rows:
        yield {
            "epoch": epoch,
            "line": line,
            "values": dict(zip(run["metrics"], json.loads(readings), strict=True)),
        }


def metric_position(db: sqlite3.Connection, run: Run, metric: str) -> tuple[int, str]:
    if metric not in run["metrics"]:
        raise NotFound(f"实验 {run['name']} 没有该指标")
    header = db.execute("SELECT raw_header FROM runs WHERE id=?", (run["id"],)).fetchone()[0]
    column = [name.strip() for name in original_fields(header)].index(metric) + 1
    return column, header


def source(db: sqlite3.Connection, run_id: int, epoch: int, metric: str) -> Source:
    run = summary(db, run_id)
    column, header = metric_position(db, run, metric)
    record = db.execute(
        "SELECT line,raw_row,readings FROM observations WHERE run_id=? AND epoch=?",
        (run_id, epoch),
    ).fetchone()
    if record is None:
        raise NotFound("该实验没有记录此 epoch")
    return {
        "filename": run["filename"],
        "sha256": run["sha256"],
        "epoch": epoch,
        "line": record["line"],
        "column": column,
        "metric": metric,
        "value": json.loads(record["readings"])[run["metrics"].index(metric)],
        "raw_header": header,
        "raw_row": record["raw_row"],
        "raw_value": original_fields(record["raw_row"])[column - 1],
    }


def delete(db: sqlite3.Connection, run_id: int) -> None:
    if db.execute("DELETE FROM runs WHERE id=?", (run_id,)).rowcount == 0:
        raise NotFound("没有找到该实验")
