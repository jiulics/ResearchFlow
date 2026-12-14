"""Keep local process identities separate from submitted jobs. No log bytes are stored."""

import json
from sqlite3 import Connection

from ..store import NotFound, database
from ..workspace.links import now, require

WATCH_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS external_watches(
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       server_id INTEGER NOT NULL REFERENCES servers(id) ON DELETE CASCADE,
       name TEXT NOT NULL, pid INTEGER NOT NULL, log_path TEXT NOT NULL,
       binding TEXT NOT NULL, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS external_samples(
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       watch_id INTEGER NOT NULL REFERENCES external_watches(id) ON DELETE CASCADE,
       payload TEXT NOT NULL)""",
    """CREATE INDEX IF NOT EXISTS external_sample_history ON external_samples(watch_id, id)""",
]

SELECT = """SELECT w.*, (SELECT payload FROM external_samples s WHERE s.watch_id=w.id
            ORDER BY s.id DESC LIMIT 1) AS latest FROM external_watches w WHERE server_id=?"""


def _one(db: Connection, server_id: int, watch_id: int) -> dict:
    row = db.execute(SELECT + " AND w.id=?", (server_id, watch_id)).fetchone()
    if row is None:
        raise NotFound("找不到此服务器上的外部观察记录")
    return {**row, "binding": json.loads(row["binding"]), "latest": json.loads(row["latest"])}


def get(server_id: int, watch_id: int) -> dict:
    with database() as db:
        return _one(db, server_id, watch_id)


def public(watch: dict) -> dict:
    return {k: v for k, v in watch.items() if k != "binding"}


def watches(server_id: int) -> list[dict]:
    with database() as db:
        require(db, "servers", server_id)
        rows = db.execute(SELECT + " ORDER BY w.id DESC", (server_id,))
        return [public({**row, "latest": json.loads(row["latest"])}) for row in rows]


def samples(server_id: int, watch_id: int) -> list[dict]:
    with database() as db:
        _one(db, server_id, watch_id)
        rows = db.execute(
            "SELECT payload FROM external_samples WHERE watch_id=? ORDER BY id", (watch_id,)
        )
        return [json.loads(row[0]) for row in rows]


def _append(db: Connection, watch_id: int, sample: dict) -> None:
    db.execute(
        "INSERT INTO external_samples(watch_id,payload) VALUES(?,?)",
        (watch_id, json.dumps(sample)),
    )
    db.execute(
        """DELETE FROM external_samples WHERE watch_id=? AND id NOT IN (
            SELECT id FROM external_samples WHERE watch_id=? ORDER BY id DESC LIMIT 240)""",
        (watch_id, watch_id),
    )


def create(server_id: int, target: dict, binding: dict, sample: dict) -> dict:
    with database() as db:
        require(db, "servers", server_id)
        key = db.execute(
            """INSERT INTO external_watches(server_id,name,pid,log_path,binding,created_at)
               VALUES(?,?,?,?,?,?)""",
            (
                server_id,
                target["name"],
                target["pid"],
                target["log_path"],
                json.dumps(binding),
                now(),
            ),
        ).lastrowid
        assert key is not None
        _append(db, key, sample)
        return public(_one(db, server_id, key))


def record(server_id: int, watch_id: int, sample: dict) -> dict:
    with database() as db:
        watch = _one(db, server_id, watch_id)
        if watch["latest"]["state"] in ("changed", "ended"):
            return public(watch)
        _append(db, watch_id, sample)
        return public({**watch, "latest": sample})


def remove(server_id: int, watch_id: int) -> None:
    with database() as db:
        _one(db, server_id, watch_id)
        db.execute("DELETE FROM external_watches WHERE id=? AND server_id=?", (watch_id, server_id))
