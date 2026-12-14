"""Named appearance presets shared by all views of the same local workspace."""

import sqlite3
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import store
from ..parser import MAX_SAFE_INT
from .models import Appearance
from .schema import ensure_styles

router = APIRouter(prefix="/styles")
StyleID = Annotated[int, Path(ge=1, le=MAX_SAFE_INT)]


class Preset(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    appearance: Appearance


def unpack(row: sqlite3.Row) -> dict:
    appearance = Appearance.model_validate_json(row["appearance"])
    return {**dict(row), "appearance": appearance.model_dump()}


@router.get("")
def styles() -> list[dict]:
    with store.database() as db:
        ensure_styles(db)
        rows = db.execute("SELECT * FROM plot_styles ORDER BY updated_at DESC, id DESC")
        return [unpack(row) for row in rows]


def write(body: Preset, key: int | None = None) -> dict:
    values = (body.name, body.appearance.model_dump_json(), datetime.now(UTC).isoformat())
    with store.database() as db:
        ensure_styles(db)
        try:
            if key is None:
                key = db.execute(
                    "INSERT INTO plot_styles(name, appearance, updated_at) VALUES(?,?,?)", values
                ).lastrowid
            else:
                db.execute(
                    "UPDATE plot_styles SET name=?, appearance=?, updated_at=? WHERE id=?",
                    (*values, key),
                )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "样式名称已存在，请换一个名称或更新原样式") from exc
        row = db.execute("SELECT * FROM plot_styles WHERE id=?", (key,)).fetchone()
        if row is None:
            raise store.NotFound("找不到这套样式")
        return unpack(row)


@router.post("", status_code=201)
def create(body: Preset) -> dict:
    return write(body)


@router.put("/{key}")
def replace(key: StyleID, body: Preset) -> dict:
    return write(body, key)


@router.delete("/{key}", status_code=204)
def remove(key: StyleID) -> Response:
    with store.database() as db:
        ensure_styles(db)
        if db.execute("DELETE FROM plot_styles WHERE id=?", (key,)).rowcount == 0:
            raise store.NotFound("找不到这套样式")
    return Response(status_code=204)
