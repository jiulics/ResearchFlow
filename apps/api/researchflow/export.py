"""Render one or two ordered experiment series as a spreadsheet-readable long table."""

import csv
import sqlite3
from collections.abc import Sequence
from io import StringIO

from . import store
from .importers import format_name
from .importers.locations import locate

EXPORT_COLUMNS = (
    "run_id",
    "name",
    "dataset",
    "seed",
    "evaluation",
    "epoch",
    "metric",
    "value",
    "filename",
    "line",
    "column",
    "sha256",
)

Cell = str | int | float | None


def _safe_cell(value: Cell) -> Cell:
    # Prefix only untrusted text, so negative measurements still open as numbers.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def comparison_csv(db: sqlite3.Connection, run_ids: Sequence[int], metric: str) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(EXPORT_COLUMNS)
    for run_id in run_ids:
        run = store.summary(db, run_id)
        column, header = store.metric_position(db, run, metric)
        kind = format_name(run["filename"])
        raw = (
            db.execute("SELECT raw_row FROM observations WHERE run_id=? ORDER BY epoch", (run_id,))
            if kind != "csv"
            else None
        )
        for row in store.observations(db, run):
            line, field = row["line"], column
            if raw is not None:
                location = locate(kind, metric, header, column, line, next(raw)[0])
                line, field = location.line, location.column
            values = (
                run_id,
                run["name"],
                run["dataset"],
                run["seed"],
                run["evaluation"],
                row["epoch"],
                metric,
                row["values"][metric],
                run["filename"],
                line,
                field,
                run["sha256"],
            )
            writer.writerow(map(_safe_cell, values))
    return output.getvalue().encode("utf-8-sig")
