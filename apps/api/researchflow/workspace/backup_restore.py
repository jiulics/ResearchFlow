"""Install only the locally reconstructed database with a verified recovery point."""

import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

from fastapi import HTTPException

from ..migrations import LOCK, snapshots
from ..services import jobs
from ..store import database, database_path


def copy(source: sqlite3.Connection, target: sqlite3.Connection) -> None:
    deadline = monotonic() + 30

    def progress(status: int, _remaining: int, _total: int):
        if status in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED} and monotonic() > deadline:
            raise sqlite3.OperationalError("Database busy")

    source.backup(target, progress=progress)
    snapshots.inspect(target)


def replace(source: sqlite3.Connection, target: sqlite3.Connection, previous: Path) -> None:
    try:
        copy(source, target)
    except Exception as exc:
        # A failed backup transaction rolls back. Also cover a failed post-commit check.
        try:
            with closing(sqlite3.connect(previous)) as recovery:
                copy(recovery, target)
        except (OSError, ValueError, sqlite3.DatabaseError) as recovery_error:
            raise HTTPException(
                503, "工作库恢复中断，请保留并使用原库恢复点 " + previous.name
            ) from recovery_error
        raise HTTPException(503, "恢复未完成，原工作库已还原。") from exc


def install(prepared: Path) -> dict:
    with LOCK, jobs.lock:
        if any(job.state not in jobs.TERMINAL for job in jobs.jobs.values()):
            raise HTTPException(409, "请等待本地后台任务完成或取消任务，再重新选择备份。")
        path = database_path()
        with database():
            pass
        with (
            closing(sqlite3.connect(prepared)) as source,
            closing(sqlite3.connect(path)) as target,
        ):
            try:
                previous = snapshots.backup(target, path, "restore")
                detail = snapshots.describe(previous)
            except (sqlite3.DatabaseError, OSError, ValueError, TypeError) as exc:
                raise HTTPException(
                    503, "无法创建原库恢复点，当前工作库未被替换。请检查工作库和磁盘空间。"
                ) from exc
            replace(source, target, previous)
            return detail
