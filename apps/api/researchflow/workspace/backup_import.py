"""External backups require a fresh preview of the same bytes and explicit confirmation."""

import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..store import database_path
from .backup_restore import install
from .backup_transfer import prepare, receive

router = APIRouter(prefix="/import")
TICKET_LIFETIME = 600
tickets: dict[str, tuple[Path, str, float]] = {}
guard = Lock()


def issue(digest: str) -> str:
    with guard:
        now = monotonic()
        for token in list(tickets):
            if tickets[token][2] <= now:
                del tickets[token]
        if len(tickets) >= 64:
            del tickets[next(iter(tickets))]
        token = secrets.token_urlsafe(32)
        tickets[token] = (database_path(), digest, now + TICKET_LIFETIME)
        return token


def claim(token: str, expected: str, actual: str) -> None:
    with guard:
        receipt = tickets.pop(token, None)
    if not receipt or receipt[2] <= monotonic() or receipt[0] != database_path():
        raise HTTPException(409, "预检已过期或工作库已切换，请重新选择备份。")
    if receipt[1] != expected or expected != actual:
        raise HTTPException(409, "文件与预检时的 SHA-256 不一致，请重新选择备份。")


@contextmanager
def checked_file(file: UploadFile):
    try:
        with receive(file) as upload:
            yield upload
    except (ValueError, TypeError, sqlite3.DatabaseError) as exc:
        raise HTTPException(
            422, "请选择完整的研流备份。文件内容、工作库结构或版本校验未通过。"
        ) from exc
    except OSError as exc:
        raise HTTPException(503, "无法读写临时备份，请检查本机可用空间和文件权限。") from exc


@router.post("/preview")
def preview(file: Annotated[UploadFile, File()]) -> dict:
    with checked_file(file) as upload:
        metadata = prepare(upload)
        return metadata | {"ticket": issue(upload.digest)}


@router.post("/restore")
def restore(
    file: Annotated[UploadFile, File()],
    sha256: Annotated[str, Form(pattern=r"^[a-f0-9]{64}$")],
    ticket: Annotated[str, Form(max_length=100)],
    confirmed: Annotated[Literal["restore"], Form()],
) -> dict:
    with checked_file(file) as upload:
        claim(ticket, sha256, upload.digest)
        metadata = prepare(upload)
        previous = install(upload.prepared)
        return metadata | {"previous": previous}
