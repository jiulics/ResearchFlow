"""Stream managed training CSV deltas and attest complete rows for offline archiving."""

import hmac
import json
import secrets
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..middleware import MAX_CSV_BYTES
from . import metric_probe, results, store, training, transport

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Size = Annotated[int, Field(ge=0, le=MAX_CSV_BYTES)]
_KEY = secrets.token_bytes(32)


class Position(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)
    cursor: Size = 0
    file_id: Digest | Literal[""] = ""
    stamp: Digest | Literal[""] = ""


class Chunk(BaseModel):
    status: Literal["ok"]
    size: Size
    cursor: Size
    file_id: Digest
    stamp: Digest
    block: str = Field(max_length=4 * ((metric_probe.CHUNK + 2) // 3))
    reset_reason: Literal["initial", "rotated", "truncated", "rewritten"] | None
    length: Size
    sha256: Digest


class Receipt(BaseModel):
    length: Size
    sha256: Digest
    file_id: Digest
    observed_at: str = Field(max_length=48)
    signature: Digest


class Archive(results.Artifact):
    receipt: Receipt


def signature(job: dict, path: str, fields: dict) -> str:
    source = [job["server_id"], job["id"], job["created_at"], job["directory"], path, fields]
    return hmac.digest(_KEY, json.dumps(source, sort_keys=True).encode(), "sha256").hex()


def verify_path(path: str) -> None:
    if not results.artifact_name(path).lower().endswith(".csv"):
        raise HTTPException(422, "实时曲线需要任务目录中的 CSV 文件")


def response(job: dict, body: Position, output: str) -> dict:
    data = json.loads(output)
    if not isinstance(data, dict):
        raise ValueError("invalid metric probe output")
    if data.get("status") in ("missing", "changing"):
        return {"job": job, "status": data["status"]}
    if data.get("status") == "oversize":
        raise HTTPException(413, "实验日志不能超过 10 MiB")
    if data.get("status") == "unreadable":
        raise HTTPException(409, "无法读取指标文件，请检查路径、文件类型、所有者和权限")
    chunk = Chunk.model_validate(data)
    if not chunk.length <= chunk.cursor <= chunk.size:
        raise ValueError("inconsistent byte offsets")
    fields = chunk.model_dump(include={"length", "sha256", "file_id"})
    fields["observed_at"] = datetime.now(UTC).isoformat()
    return {
        "job": job,
        **chunk.model_dump(exclude={"length", "sha256"}),
        "receipt": {**fields, "signature": signature(job, body.path, fields)},
    }


async def read(job: dict, body: Position) -> dict:
    verify_path(body.path)
    try:
        async with transport.session(store.server(job["server_id"])) as conn:
            if job["state"] not in training.TERMINAL:
                job = await training.inspect(conn, job)
            request = {
                **body.model_dump(),
                "path": job["directory"] + "/" + body.path,
                "limit": MAX_CSV_BYTES,
                "chunk": metric_probe.CHUNK,
                "success": job["state"] == "succeeded",
            }
            result = await conn.run(metric_probe.COMMAND, input=json.dumps(request), timeout=12)
            if result.exit_status:
                raise HTTPException(409, "读取指标失败，请检查远端的 Python 3 与 Linux 文件权限")
            return response(job, body, result.stdout)
    except HTTPException as exc:
        if exc.status_code == 502 and job["state"] not in training.TERMINAL:
            store.transition(job["id"], "unknown", "连接中断，等待重新核对服务状态")
        raise


def archive(job: dict, config: str, file: UploadFile) -> dict:
    try:
        body = Archive.model_validate_json(config)
    except ValidationError as exc:
        raise HTTPException(422, "请检查快照凭据与训练参数") from exc
    verify_path(body.path)
    receipt = body.receipt
    expected = signature(job, body.path, receipt.model_dump(exclude={"signature"}))
    if not hmac.compare_digest(receipt.signature, expected):
        raise HTTPException(409, "版本凭据已失效或与任务不符，请重新读取曲线")
    data = file.file.read(receipt.length + 1)
    if len(data) != receipt.length or sha256(data).hexdigest() != receipt.sha256:
        raise HTTPException(409, "文件内容与已确认版本不一致，未导入")
    return results.save(
        job,
        body,
        data,
        {
            "snapshot_sha256": receipt.sha256,
            "snapshot_bytes": receipt.length,
            "observed_at": receipt.observed_at,
            "remote_file_id": receipt.file_id,
        },
    )
