"""Record successful PDF opens and page changes separately from metadata edits."""

from sqlite3 import Connection

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..store import NotFound, database
from .links import now

router = APIRouter(prefix="/reading")


class Position(BaseModel):
    page: int = Field(ge=1, le=2**31 - 1)


def _check(db: Connection, paper_id: int, version_id: int) -> int:
    row = db.execute(
        """SELECT v.page_count FROM paper_versions v
            JOIN papers p ON p.id=?
            LEFT JOIN paper_merges m ON m.keep_id=p.id
            WHERE p.deleted_at IS NULL AND v.id=? AND v.paper_id IN (p.id,m.source_id)""",
        (paper_id, version_id),
    ).fetchone()
    if not row:
        raise NotFound("没有找到此文献的可读版本")
    return row[0]


@router.get("/{paper_id}/{version_id}")
def get_position(paper_id: int, version_id: int) -> dict:
    with database() as db:
        _check(db, paper_id, version_id)
        row = db.execute(
            "SELECT page,updated_at FROM reading_positions WHERE version_id=?", (version_id,)
        ).fetchone()
        return dict(row) if row else {"page": None, "updated_at": None}


@router.put("/{paper_id}/{version_id}")
def record_position(paper_id: int, version_id: int, body: Position) -> dict:
    with database() as db:
        if body.page > _check(db, paper_id, version_id):
            raise HTTPException(422, "阅读页超出文档页数")
        opened = now()
        db.execute(
            """INSERT INTO reading_positions(version_id,page,updated_at) VALUES (?,?,?)
            ON CONFLICT(version_id) DO UPDATE SET page=excluded.page,updated_at=excluded.updated_at""",
            (version_id, body.page, opened),
        )
        db.execute(
            """UPDATE papers SET page=?,updated_at=?,
            status=CASE WHEN status='unread' THEN 'reading' ELSE status END
            WHERE id=? AND version_id=? AND (status='unread' OR page!=?)""",
            (body.page, opened, paper_id, version_id, body.page),
        )
        return {"page": body.page, "updated_at": opened}


def recent_reading(db: Connection, project: int | None = None) -> list[dict]:
    """One entry per visible paper, including an original version accessed through a merge."""
    rows = db.execute(
        """
        WITH history AS (
            SELECT p.id,p.title,p.version_id AS current_id,r.version_id,r.page,r.updated_at,
              v.page_count,v.filename,
              row_number() OVER (
                PARTITION BY p.id ORDER BY r.updated_at DESC,r.version_id DESC
              ) AS latest
            FROM reading_positions r
            JOIN paper_versions v ON v.id=r.version_id
            LEFT JOIN paper_merges m ON m.source_id=v.paper_id
            JOIN papers p ON p.id=coalesce(m.keep_id,v.paper_id)
            WHERE p.deleted_at IS NULL AND (:project IS NULL OR
                EXISTS(SELECT 1 FROM paper_projects pp WHERE pp.paper_id=p.id AND pp.project_id=:project))
        )
        SELECT id,title,version_id,current_id,page,page_count,filename,updated_at
        FROM history WHERE latest=1 ORDER BY updated_at DESC,id DESC LIMIT 4
    """,
        {"project": project},
    )
    return [dict(row) for row in rows]
