"""Store immutable figure versions, including settings and source fingerprints."""

import json
import sqlite3
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import store
from .models import Plot
from .render import render
from .schema import ensure
from .source_conditions import EXTRA_FIELDS, source_fields
from .statistics import Sample, Trace, aggregate, read

router = APIRouter(prefix="/saved")
COLUMNS = "id,name,version,created_at,metric,config,sources"


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    config: Plot


def source_record(sample: Sample, trace: Trace) -> dict:
    valid = [k for k, value in sample.raw.items() if value is not None]
    return {
        "id": sample.run["id"],
        "name": sample.run["name"],
        **source_fields(sample.run),
        "epoch_range": trace.epoch_range,
        "reasons": trace.reasons,
        "filename": sample.run["filename"],
        "sha256": sample.run["sha256"],
        "first": valid[0] if valid else None,
        "last": valid[-1] if valid else None,
        "n": len(valid),
    }


def unpack(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["config"] = json.loads(item["config"])
    item["config"].setdefault("interval", "sd")
    item["config"].setdefault("font_family", "auto")
    item["sources"] = json.loads(item["sources"])
    for source in item["sources"]:
        for key in (*EXTRA_FIELDS, "epoch_range"):
            source.setdefault(key, None)
        source.setdefault("reasons", [])
    return item


def fetch(db: sqlite3.Connection, plot_id: int, *, image: bool = False) -> sqlite3.Row:
    fields = "image" if image else COLUMNS
    row = db.execute(f"SELECT {fields} FROM saved_plots WHERE id=?", (plot_id,)).fetchone()
    if row is None:
        raise store.NotFound("未找到该图表版本")
    return row


@router.post("", status_code=201)
def save(body: SaveRequest) -> dict:
    plot = body.config
    data = aggregate(plot, read(plot))
    image = render(plot, data, "png")
    traces = {m.run["id"]: t for t in data.traces for m in t.members}
    sources = [source_record(s, traces[s.run["id"]]) for s in data.samples]
    with store.database() as db:
        ensure(db)
        cursor = db.execute(
            """INSERT INTO saved_plots(name,version,created_at,metric,config,sources,image)
               SELECT ?,coalesce(max(version),0)+1,?,?,?,?,? FROM saved_plots WHERE name=?""",
            (
                body.name,
                datetime.now(UTC).isoformat(),
                plot.metric,
                plot.model_dump_json(),
                json.dumps(sources, ensure_ascii=False),
                image,
                body.name,
            ),
        )
        return unpack(fetch(db, cursor.lastrowid))


@router.get("")
def versions() -> list[dict]:
    with store.database() as db:
        ensure(db)
        return [
            unpack(r) for r in db.execute(f"SELECT {COLUMNS} FROM saved_plots ORDER BY id DESC")
        ]


@router.get("/{plot_id}")
def version(plot_id: int) -> dict:
    with store.database() as db:
        ensure(db)
        return unpack(fetch(db, plot_id))


@router.get("/{plot_id}/image", response_class=Response)
def snapshot(plot_id: int) -> Response:
    with store.database() as db:
        ensure(db)
        image = fetch(db, plot_id, image=True)["image"]
    return Response(content=image, media_type="image/png")
