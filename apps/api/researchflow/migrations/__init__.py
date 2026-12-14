"""SQLite upgrades run under one explicit DDL transaction before the first query."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from threading import RLock

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from . import experiments, library, snapshots, v4, v5, v6, v7

CURRENT = 7
LOCK = RLock()


def _upgrade(path: Path, version: int) -> None:
    engine = create_engine(URL.create("sqlite+pysqlite", database=str(path)))
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            op = Operations(MigrationContext.configure(conn, opts={"transactional_ddl": True}))
            if version < 1:
                for statement in experiments.SCHEMA.split(";"):
                    if statement.strip():
                        op.execute(statement)
            if version < 2:
                library.upgrade(op)
            if version < 3:
                op.execute("ALTER TABLE papers ADD COLUMN favorite INTEGER NOT NULL DEFAULT 0")
            if version < 4:
                v4.upgrade(op)
            if version < 5:
                v5.upgrade(conn.connection.driver_connection)
            if version < 6:
                v6.upgrade(conn.connection.driver_connection)
            if version < 7:
                v7.upgrade(conn.connection.driver_connection)
            snapshots.inspect(conn.connection.driver_connection)
            conn.exec_driver_sql(f"PRAGMA user_version={CURRENT}")
            conn.commit()
    finally:
        engine.dispose()


def _prepare(db: sqlite3.Connection, path: Path) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > CURRENT:
        raise ValueError("数据库来自更高版本，请升级应用")
    if version == CURRENT:
        return
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
        snapshots.backup(db, path, "upgrade")
    _upgrade(path, version)


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    # Never swap a database while another thread holds a transaction or a file handle.
    with LOCK:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            _prepare(db, path)
            with db:
                db.execute("BEGIN")
                yield db


def restore(path: Path, name: str) -> Path:
    with LOCK:
        snapshot = snapshots.find(path, name)
        staged = path.with_suffix(".restore.tmp")
        try:
            with (
                closing(sqlite3.connect(snapshot)) as reader,
                closing(sqlite3.connect(staged)) as copy,
            ):
                reader.backup(copy)
                snapshots.inspect(copy)
                if copy.execute("PRAGMA user_version").fetchone()[0] < CURRENT:
                    _upgrade(staged, copy.execute("PRAGMA user_version").fetchone()[0])
                if copy.execute("PRAGMA user_version").fetchone()[0] != CURRENT:
                    raise ValueError("备份来自更高版本，请升级应用")
                with closing(sqlite3.connect(path)) as target:
                    previous = snapshots.backup(target, path, "restore")
                    copy.backup(target)
                    return previous
        finally:
            staged.unlink(missing_ok=True)
