"""Read a bounded window of a job log and resume at confirmed UTF-8 boundaries."""

import codecs
from hashlib import sha256

import asyncssh
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import store, training, transport

CHUNK = 16384
VISIBLE = 65536  # Mirrors the renderer's UTF-16 code unit limit.
MAX_HISTORY = 3 * VISIBLE


class Position(BaseModel):
    cursor: int = Field(default=0, ge=0, le=2**53 - 1)
    stamp: str = Field(default="", pattern=r"^(?:[0-9a-f]{64})?$")


def checkpoint(raw: bytes) -> str:
    if not raw:
        return ""
    # Keep the 64-hex wire format. The first three bytes encode the actual history size.
    # Old 128-byte digest tokens will mismatch once, causing a normal tail reset.
    return f"{len(raw):06x}" + sha256(raw).hexdigest()[:58]


def visible(raw: bytes) -> bytes:
    if len(raw) <= VISIBLE:
        return raw
    raw = raw[-MAX_HISTORY:]
    if raw.isascii():
        return raw[-VISIBLE:]
    # Match JavaScript's slice(-65536), including dropping a split surrogate at the start.
    units = raw.decode("utf-8", errors="replace").encode("utf-16-le")
    text = units[-2 * VISIBLE :].decode("utf-16-le", errors="ignore")
    return raw[-len(text.encode("utf-8")) :]


async def read_exact(stream, start: int, length: int) -> bytes:
    raw = await stream.read(length, offset=start) if length else b""
    if len(raw) != length:
        raise HTTPException(409, "读取时日志被截短，请重新读取")
    return raw


async def window(stream, position: Position, size: int) -> tuple[int, bytes, bytes]:
    width = int(position.stamp[:6] or "0", 16)
    cursor = position.cursor
    if 0 < width <= min(cursor, MAX_HISTORY) and cursor <= size:
        end = min(cursor + CHUNK, size)
        start = cursor - width
        raw = await read_exact(stream, start, end - start)
        if checkpoint(raw[:width]) == position.stamp:
            return cursor, raw[:width], raw[width:]
    start = max(0, size - CHUNK)
    return start, b"", await read_exact(stream, start, size - start)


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
    start, history, data = await window(stream, position, size)
    reset = not history
    final = finished and start + len(data) == size
    # Bind every stamp to the bytes actually returned. Never stamp a later revision.
    # A terminal response ends automatic polling, so verify the entire retained window.
    check = history + data if final else data
    if check and await read_exact(stream, start + len(data) - len(check), len(check)) != check:
        raise HTTPException(409, "读取时日志被改写，请重新读取")
    if final and (await stream.stat()).size != size:
        raise HTTPException(409, "结束时日志仍在更新，请重新读取")
    text, count = decode(data, seek=reset and start > 0, final=final)
    cursor = start + count
    return {
        "log": text,
        "cursor": cursor,
        "stamp": position.stamp
        if history and not count
        else checkpoint(visible(history + data[:count])),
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
