"""Read an authenticated job log by byte offset, preserving UTF-8 boundaries."""

import codecs
from hashlib import sha256

import asyncssh
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import store, training, transport

CHUNK = 16384
CHECKPOINT = 128


class Position(BaseModel):
    cursor: int = Field(default=0, ge=0, le=2**53 - 1)
    stamp: str = Field(default="", pattern=r"^(?:[0-9a-f]{64})?$")


async def checkpoint(stream, offset: int) -> str:
    count = min(CHECKPOINT, offset)
    if not count:
        return ""
    data = await stream.read(count, offset=offset - count)
    return sha256(data).hexdigest()


def decode(data: bytes, *, seek: bool, final: bool) -> tuple[str, int]:
    # Seeking to the tail can start in the middle of a character.
    start = 0
    while seek and start < min(3, len(data)) and data[start] & 0xC0 == 0x80:
        start += 1
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    text = decoder.decode(data[start:], final=final)
    pending, _ = decoder.getstate()
    return text, len(data) - len(pending)


async def chunk(stream, position: Position, finished: bool) -> dict:
    size = (await stream.stat()).size
    if size is None:
        raise HTTPException(502, "无法获取远程训练日志大小")
    reset = position.cursor > size or not position.cursor
    if not reset:
        reset = await checkpoint(stream, position.cursor) != position.stamp
    start = max(0, size - CHUNK) if reset else position.cursor
    length = min(CHUNK, size - start)
    data = await stream.read(length, offset=start) if length else b""
    text, count = decode(
        data, seek=reset and start > 0, final=finished and start + len(data) == size
    )
    cursor = start + count
    return {
        "log": text,
        "cursor": cursor,
        "stamp": await checkpoint(stream, cursor),
        "reset": reset,
        "more": start + len(data) < size,
    }


async def read(conn, job: dict, position: Position) -> dict:
    path = job["directory"] + "/training.log"
    try:
        async with conn.start_sftp_client() as sftp:
            if await sftp.realpath(path) != path:
                raise HTTPException(409, "日志路径与任务目录不一致")
            async with sftp.open(path, "rb") as stream:
                return await chunk(stream, position, job["state"] in training.TERMINAL)
    except (asyncssh.SFTPNoSuchFile, asyncssh.SFTPNoSuchPath):
        return {**position.model_dump(), "log": "", "reset": False, "more": False}


async def follow(job: dict, position: Position) -> dict:
    try:
        async with transport.session(store.server(job["server_id"])) as conn:
            if job["state"] not in training.TERMINAL:
                job = await training.inspect(conn, job)
            return {"job": job, **await read(conn, job, position)}
    except HTTPException as exc:
        if exc.status_code == 502 and job["state"] not in training.TERMINAL:
            store.transition(job["id"], "unknown", "连接中断，等待重新核对服务状态")
        raise
