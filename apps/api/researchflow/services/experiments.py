"""Run metadata and source-linked rankings. Missing values never enter the sample."""

import json
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import store
from .database import workspace

router = APIRouter(prefix="/api/experiment-details")


class Metadata(BaseModel):
    group: str = ""
    labels: list[str] = []
    notes: str = ""
    code_version: str = ""
    environment: str = ""
    parameters: dict[str, str | int | float | bool | None] = {}
    link_seed: int | None = None
    fold: int | None = None
    resampling_seed: int | None = None
    archived: bool = False


class Comparison(BaseModel):
    runs: list[int] = Field(min_length=1, max_length=8)
    metric: str
    direction: Literal["min", "max"] = "max"
    mode: Literal["best", "last", "epoch"] = "best"
    epoch: int | None = None


@router.get("")
def metadata():
    with workspace() as db:
        return {row[0]: json.loads(row[1]) for row in db.execute("SELECT * FROM run_meta")}


@router.put("/{key}")
def change(key: int, body: Metadata):
    with workspace() as db:
        store.summary(db, key)
        db.execute("INSERT OR REPLACE INTO run_meta VALUES(?,?)", (key, body.model_dump_json()))
    return body


def choose(db, run, query):
    items = list(store.observations(db, run))
    if query.mode == "epoch":
        return next((row for row in items if row["epoch"] == query.epoch), None)
    if query.mode == "last":
        return items[-1] if items else None
    valid = [item for item in items if item["values"].get(query.metric) is not None]
    best = min if query.direction == "min" else max
    return best(valid, key=lambda item: item["values"][query.metric], default=None)


@router.post("/ranking")
def ranking(body: Comparison):
    entries = []
    with workspace() as db:
        for key in dict.fromkeys(body.runs):
            run = store.summary(db, key)
            row = choose(db, run, body)
            source = None
            if row and body.metric in run["metrics"]:
                source = store.source(db, key, row["epoch"], body.metric)
            entries.append(
                {
                    "id": key,
                    "name": run["name"],
                    "source": source,
                    "value": source["value"] if source else None,
                }
            )
    valid = [r for r in entries if r["value"] is not None]
    valid.sort(key=lambda r: r["value"], reverse=body.direction == "max")
    return valid + [r for r in entries if r["value"] is None]
