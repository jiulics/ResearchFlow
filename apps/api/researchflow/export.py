"""Render one or two ordered experiment series as a spreadsheet-readable long table."""

import csv
import sqlite3
from collections.abc import Sequence
from io import StringIO

from . import elapsed, store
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


def _position(kind: str, metric: str, address: tuple[int, str], line: int, raw: str | None):
    column, header = address
    if raw is None:
        return line, column
    location = locate(kind, metric, header, column, line, raw)
    return location.line, location.column


def comparison_csv(
    db: sqlite3.Connection,
    run_ids: Sequence[int],
    metric: str,
    time_units: Sequence[elapsed.TimeUnit] | None = None,
    budget: float | None = None,
) -> bytes:
    if (time_units is None) != (budget is None) or (
        time_units is not None and len(time_units) != len(run_ids)
    ):
        raise elapsed.InvalidTimeline("请给出耗时预算并为每次实验指定 time 单位")
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(EXPORT_COLUMNS + (elapsed.TIME_COLUMNS if time_units else ()))
    for index, run_id in enumerate(run_ids):
        run = store.summary(db, run_id)
        address = store.metric_position(db, run, metric)
        unit = time_units[index] if time_units else None
        if unit and "time" not in run["metrics"]:
            raise elapsed.InvalidTimeline("所选实验缺少 time 列")
        timing = store.metric_position(db, run, "time") if unit else None
        kind = format_name(run["filename"])
        raw = (
            db.execute("SELECT raw_row FROM observations WHERE run_id=? ORDER BY epoch", (run_id,))
            if kind != "csv"
            else None
        )
        for row, duration in elapsed.observations(store.observations(db, run), unit, budget):
            text = next(raw)[0] if raw is not None else None
            line, field = _position(kind, metric, address, row["line"], text)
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
            if timing:
                values += duration + _position(kind, "time", timing, row["line"], text)
            writer.writerow(map(_safe_cell, values))
    return output.getvalue().encode("utf-8-sig")
