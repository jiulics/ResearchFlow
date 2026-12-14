"""Backup management. Restoration first creates a verified snapshot of the live library."""

import sqlite3

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..migrations import LOCK, restore, snapshots
from ..store import database, database_path
from .backup_import import router as import_router
from .transfer_routes import router as transfer_router

router = APIRouter(prefix="/api/backups", tags=["Backups"])
router.include_router(import_router)
router.include_router(transfer_router)


@router.get("")
def backups() -> list[dict]:
    folder = snapshots.directory(database_path())
    return [
        snapshots.describe(p)
        for p in sorted(folder.glob("*.sqlite3"), reverse=True)
        if snapshots.NAME.fullmatch(p.name) and not p.is_symlink()
    ]


@router.post("", status_code=201)
def create_backup() -> dict:
    with LOCK, database() as db:
        return snapshots.describe(snapshots.backup(db, database_path(), "manual"))


@router.get("/{name}")
def download_backup(name: str) -> FileResponse:
    try:
        path = snapshots.find(database_path(), name)
    except FileNotFoundError as exc:
        raise HTTPException(404, "备份不存在") from exc
    return FileResponse(path, filename=name, media_type="application/octet-stream")


@router.post("/{name}/restore")
def restore_backup(name: str) -> dict:
    try:
        with LOCK:
            with database():
                pass
            previous = restore(database_path(), name)
    except FileNotFoundError as exc:
        raise HTTPException(404, "备份不存在") from exc
    except (ValueError, sqlite3.DatabaseError) as exc:
        raise HTTPException(422, "无法恢复，备份完整性或版本校验失败") from exc
    return {"restored": name, "previous": snapshots.describe(previous)}
