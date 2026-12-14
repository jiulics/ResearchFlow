"""Import one selected training artifact as an immutable local experiment snapshot."""

from pathlib import PurePosixPath

import asyncssh
from fastapi import HTTPException
from pydantic import BaseModel, Field

from ..importers import format_name, parse_log
from ..middleware import MAX_CSV_BYTES
from ..parser import MAX_SAFE_INT
from ..store import add_run
from . import provenance, transport
from .models import ALLOWED_NAME
from .store import records


class Artifact(BaseModel):
    path: str = Field(min_length=1, max_length=512)
    dataset: str | None = None
    evaluation: str | None = None
    seed: int | None = Field(default=None, ge=0, le=MAX_SAFE_INT)


def artifact_name(path: str) -> str:
    if any(not ALLOWED_NAME.fullmatch(piece) for piece in path.split("/")):
        raise HTTPException(422, "请输入任务目录中的相对文件名")
    filename = PurePosixPath(path).name
    try:
        format_name(filename)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return filename


async def transfer(sftp, path: str, limit: int) -> bytes:
    if await sftp.realpath(path) != path:
        raise HTTPException(409, "不能读取工作目录外的文件或符号链接")
    async with sftp.open(path, "rb") as source:
        return await source.read(limit)


async def stable_artifact(sftp, path: str) -> bytes:
    missing = (asyncssh.SFTPNoSuchFile, asyncssh.SFTPNoSuchPath)
    try:
        data = await transfer(sftp, path, MAX_CSV_BYTES + 1)
    except missing as exc:
        raise HTTPException(404, "未找到训练结果，请核对相对路径") from exc
    if len(data) > MAX_CSV_BYTES:
        raise HTTPException(413, "实验日志不能超过 10 MiB")
    # A single pipelined read can combine blocks from different revisions. Reopen the
    # selected path to also detect replacement, and read one extra byte to detect growth.
    try:
        if await transfer(sftp, path, len(data) + 1) == data:
            return data
    except missing:
        pass
    raise HTTPException(409, "读取期间训练结果发生变化，请稍后重试或从指标曲线锁定版本")


async def collect(profile: dict, job: dict, body: Artifact) -> dict:
    artifact_name(body.path)
    path = job["directory"] + "/" + body.path
    async with transport.session(profile) as conn, conn.start_sftp_client() as sftp:
        data = await stable_artifact(sftp, path)
    return save(job, body, data)


def save(job: dict, body: Artifact, data: bytes, snapshot: dict | None = None) -> dict:
    filename = artifact_name(body.path)
    try:
        parsed = parse_log(filename, data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    metadata = {
        "name": job["name"] + " · " + job["id"][:8],
        "filename": filename,
        "dataset": body.dataset,
        "seed": body.seed,
        "evaluation": body.evaluation,
    }
    if snapshot:
        metadata["name"] += " · " + snapshot["snapshot_sha256"][:8]
    with records() as db:
        item = add_run(db, metadata, data, parsed)
        db.execute("INSERT INTO remote_results VALUES(?,?,?)", (item["id"], job["id"], body.path))
        details = provenance.metadata(job, body.path)
        if snapshot:
            details.parameters.update(snapshot)
        db.execute("INSERT INTO run_meta VALUES(?,?)", (item["id"], details.model_dump_json()))
        return item
