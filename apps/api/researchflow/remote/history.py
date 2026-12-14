"""Bounded local history of explicit samples per server."""

import json

from .store import records

TABLE = """CREATE TABLE IF NOT EXISTS server_samples(
  id INTEGER PRIMARY KEY AUTOINCREMENT, server_id INTEGER REFERENCES servers(id) ON DELETE CASCADE,
  payload TEXT NOT NULL)"""


def record(server_id: int, sample: dict) -> None:
    with records() as db:
        db.execute(TABLE)
        db.execute(
            "INSERT INTO server_samples(server_id,payload) VALUES(?,?)",
            (server_id, json.dumps(sample)),
        )
        db.execute(
            """DELETE FROM server_samples WHERE server_id=? AND id NOT IN (
             SELECT id FROM server_samples WHERE server_id=? ORDER BY id DESC LIMIT 240)""",
            (server_id, server_id),
        )


def samples(server_id: int) -> list[dict]:
    with records() as db:
        db.execute(TABLE)
        return [
            json.loads(row[0])
            for row in db.execute(
                "SELECT payload FROM server_samples WHERE server_id=? ORDER BY id", (server_id,)
            )
        ]
