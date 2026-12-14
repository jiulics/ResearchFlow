"""The link table and column names are fixed by application code, never by user input."""

from datetime import UTC, datetime
from sqlite3 import Connection
from typing import Literal

from fastapi import HTTPException

from ..store import NotFound

Owner = Literal["project", "paper"]
Target = Literal["project", "paper", "tag", "folder", "run"]


def now() -> str:
    return datetime.now(UTC).isoformat()


def require(db: Connection, table: str, key: int) -> dict:
    row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()
    if row is None:
        raise NotFound("没有找到对应记录")
    return dict(row)


def update(db: Connection, table: str, key: int, values: dict) -> None:
    if values:
        fields = ",".join(f"{field}=?" for field in values)
        db.execute(f"UPDATE {table} SET {fields} WHERE id=?", (*values.values(), key))


def ids(db: Connection, owner: Owner, key: int, target: Target) -> list[int]:
    table = "paper_projects" if target == "paper" else f"{owner}_{target}s"
    sql = f"SELECT {target}_id FROM {table} WHERE {owner}_id=? ORDER BY {target}_id"
    return [row[0] for row in db.execute(sql, (key,))]


def associate(
    db: Connection, owner: Owner, key: int, target: Target, related: list[int], *, merge=False
) -> None:
    table = "paper_projects" if target == "paper" else f"{owner}_{target}s"
    if not merge:
        db.execute(f"DELETE FROM {table} WHERE {owner}_id=?", (key,))
    for value in dict.fromkeys(related):
        if not db.execute(f"SELECT id FROM {target}s WHERE id=?", (value,)).fetchone():
            raise HTTPException(422, f"目标 {target} #{value} 不存在")
        db.execute(
            f"INSERT OR IGNORE INTO {table}({owner}_id,{target}_id) VALUES (?,?)", (key, value)
        )
