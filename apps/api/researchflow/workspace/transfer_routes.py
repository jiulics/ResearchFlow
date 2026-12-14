"""Large backups use fixed-size slices and one verified local copy for the restore."""

import sqlite3
from contextlib import contextmanager
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .backup_restore import install
from .transfer_pool import CHUNK, MAX_TRANSFER, checksum

router = APIRouter(prefix="/transfers")


class NewTransfer(BaseModel):
    size: int = Field(ge=1, le=MAX_TRANSFER)


class Confirmation(BaseModel):
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmed: Literal["restore"]


@contextmanager
def local_files():
    try:
        yield
    except (sqlite3.DatabaseError, ValueError, TypeError) as exc:
        raise HTTPException(422, "工作库结构或文件内容校验失败，请选择完整的研流备份。") from exc
    except OSError as exc:
        raise HTTPException(503, "无法写入临时备份，请检查本机可用空间和文件权限。") from exc


@router.post("", status_code=201)
def begin(body: NewTransfer, request: Request) -> dict:
    with local_files():
        key = request.app.state.transfers.add(body.size)
        return {"id": key, "chunk_size": CHUNK}


@router.put("/{key}/chunks")
async def append(request: Request, key: str, offset: int = Query(ge=0)) -> dict:
    chunk = bytearray()
    async for piece in request.stream():
        if len(chunk) + len(piece) > CHUNK:
            raise HTTPException(413, "单个文件块最大为 4 MiB。")
        chunk.extend(piece)
    if not chunk:
        raise HTTPException(422, "文件块为空。")
    with local_files(), request.app.state.transfers.acquire(key) as item:
        return {"received": await run_in_threadpool(item.append, offset, chunk)}


@router.post("/{key}/preview")
def preview(request: Request, key: str) -> dict:
    with local_files(), request.app.state.transfers.acquire(key) as item:
        return item.preview()


@router.post("/{key}/restore")
def restore(request: Request, key: str, body: Confirmation) -> dict:
    with local_files(), request.app.state.transfers.acquire(key, finish=True) as item:
        if not item.sealed or item.metadata["sha256"] != body.sha256:
            raise HTTPException(409, "请先核对预检结果与备份摘要。")
        if item.sealed != checksum(item.prepared):
            raise HTTPException(409, "临时副本已变化，请重新选择备份。")
        return item.metadata | {"previous": install(item.prepared)}


@router.delete("/{key}", status_code=204)
def cancel(request: Request, key: str) -> Response:
    with local_files(), request.app.state.transfers.acquire(key, finish=True):
        return Response(status_code=204)
