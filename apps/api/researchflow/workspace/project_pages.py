"""Small page windows for project lists, task boards and resource pickers."""

from sqlite3 import Connection
from typing import Annotated

from fastapi import Query

from ..store import NotFound

Page = Annotated[int, Query(ge=1, le=2**31 - 1)]
Text = Annotated[str, Query(max_length=500)]


def require_project(db: Connection, key: int) -> None:
    if not db.execute(
        "SELECT 1 FROM projects WHERE id=? AND deleted_at IS NULL", (key,)
    ).fetchone():
        raise NotFound("项目不存在或已移入回收站")


def window(
    db: Connection, columns: str, source: str, params: dict, order: str, page: int, size: int = 8
) -> dict:
    """SQL fragments come from fixed resource definitions. Parameters contain user input."""
    total = db.execute("SELECT count(*) " + source, params).fetchone()[0]
    page = min(page, max(1, (total + size - 1) // size))
    sql = f"SELECT {columns} {source} ORDER BY {order} LIMIT :size OFFSET :offset"
    rows = db.execute(sql, params | {"size": size, "offset": (page - 1) * size})
    return {"page": page, "page_size": size, "total": total, "items": [dict(row) for row in rows]}
