"""Persist connection descriptors and job receipts, never SSH identities or code."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from sqlite3 import Connection

from fastapi import HTTPException

from ..store import NotFound, database
from ..workspace.links import now, require, update
from .models import Server

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS servers(
       id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, host TEXT NOT NULL,
       username TEXT NOT NULL,port INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS training_jobs(
       id TEXT PRIMARY KEY, server_id INTEGER REFERENCES servers(id) ON DELETE SET NULL,
       name TEXT NOT NULL, template TEXT NOT NULL, argv TEXT NOT NULL, files TEXT NOT NULL,
       directory TEXT NOT NULL, state TEXT NOT NULL, message TEXT NOT NULL DEFAULT '',
       created_at TEXT NOT NULL, updated_at TEXT NOT NULL, retry_of TEXT)""",
    """CREATE TABLE IF NOT EXISTS training_events(
       job_id TEXT REFERENCES training_jobs(id), state TEXT NOT NULL, message TEXT NOT NULL,
       created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS training_context(
       job_id TEXT PRIMARY KEY REFERENCES training_jobs(id) ON DELETE CASCADE,
       data TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS remote_results(
       run_id INTEGER PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
       job_id TEXT REFERENCES training_jobs(id), relative_path TEXT NOT NULL)""",
]


@contextmanager
def records() -> Iterator[Connection]:
    with database() as db:
        for statement in SCHEMA:
            db.execute(statement)
        yield db


def servers() -> list[dict]:
    with records() as db:
        return [dict(row) for row in db.execute("SELECT * FROM servers ORDER BY id")]


def add_server(body: Server) -> dict:
    with records() as db:
        key = db.execute(
            "INSERT INTO servers(name,host,username,port) VALUES (:name,:host,:username,:port)",
            body.model_dump(),
        ).lastrowid
        return require(db, "servers", key)


def server(key: int) -> dict:
    with records() as db:
        return require(db, "servers", key)


def remove_server(key: int) -> None:
    with records() as db:
        require(db, "servers", key)
        if db.execute(
            """SELECT 1 FROM training_jobs WHERE server_id=?
            AND state NOT IN ('stopped','succeeded','failed') LIMIT 1""",
            (key,),
        ).fetchone():
            raise HTTPException(409, "此服务器仍有未确认结束的任务")
        db.execute("DELETE FROM servers WHERE id=?", (key,))


def _job(db: Connection, key: str) -> dict:
    record = db.execute("SELECT * FROM training_jobs WHERE id=?", (key,)).fetchone()
    if record is None:
        raise NotFound("没有找到训练记录")
    row = dict(record)
    row["files"] = json.loads(row["files"])
    row["argv"] = json.loads(row["argv"])
    context = db.execute("SELECT data FROM training_context WHERE job_id=?", (key,)).fetchone()
    row["context"] = json.loads(context[0]) if context else {}
    row["results"] = [
        dict(r)
        for r in db.execute(
            """SELECT run_id,relative_path,sha256 FROM remote_results
               JOIN runs ON runs.id=run_id WHERE job_id=? ORDER BY run_id DESC""",
            (key,),
        )
    ]
    row["events"] = [
        dict(r)
        for r in db.execute(
            "SELECT state,message,created_at FROM training_events WHERE job_id=? ORDER BY rowid",
            (key,),
        )
    ]
    return row


def jobs(server_id: int) -> list[dict]:
    with records() as db:
        return [
            _job(db, row[0])
            for row in db.execute(
                "SELECT id FROM training_jobs WHERE server_id=? ORDER BY created_at DESC",
                (server_id,),
            )
        ]


def job(key: str) -> dict:
    with records() as db:
        return _job(db, key)


def insert(item: dict) -> None:
    with records() as db:
        db.execute(
            """INSERT INTO training_jobs
          (id,server_id,name,template,argv,files,directory,state,created_at,updated_at,retry_of)
          VALUES(:id,:server_id,:name,:template,:argv,:files,:directory,'preparing',:stamp,:stamp,:retry_of)""",
            {
                **item,
                "argv": json.dumps(item["argv"]),
                "files": json.dumps(item["files"]),
                "stamp": now(),
            },
        )
        db.execute("INSERT INTO training_events VALUES(?,'preparing','',?)", (item["id"], now()))
        db.execute(
            "INSERT INTO training_context VALUES(?,?)", (item["id"], json.dumps(item["context"]))
        )


def bind_executable(key: str, requested: str, path: str) -> None:
    """Only the first matching unit observation can fill an unbound launch receipt."""
    with records() as db:
        db.execute(
            """UPDATE training_context SET data=json_set(data,'$.launch.unit_executable',?)
               WHERE job_id=? AND json_extract(data,'$.launch.requested')=?
               AND json_type(data,'$.launch.unit_executable')='null'""",
            (path, key, requested),
        )


def transition(key: str, state: str, message: str = "") -> dict:
    with records() as db:
        current = _job(db, key)
        if current["state"] in {"succeeded", "failed", "stopped"}:
            return current
        if current["state"] != state or current["message"] != message:
            db.execute("INSERT INTO training_events VALUES(?,?,?,?)", (key, state, message, now()))
            update(
                db, "training_jobs", key, {"state": state, "message": message, "updated_at": now()}
            )
        return _job(db, key)
