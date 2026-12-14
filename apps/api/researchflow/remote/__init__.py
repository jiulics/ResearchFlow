"""Local SSH profiles, read-only samples and individually confirmed training actions."""

import shlex
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import ValidationError

from . import monitor, store, training, transport
from .models import Confirmation, Server, Training, uploads

router = APIRouter(prefix="/api/servers", tags=["Linux servers"])


@router.get("")
def servers() -> list[dict]:
    return store.servers()


@router.post("", status_code=201)
def save(body: Server) -> dict:
    return store.add_server(body)


@router.delete("/{key}", status_code=204)
def forget(key: int) -> Response:
    store.remove_server(key)
    return Response(status_code=204)


@router.post("/{key}/sample")
async def sample(key: int) -> dict:
    async with transport.session(store.server(key)) as conn:
        return await monitor.sample(conn)


@router.get("/{key}/jobs")
def jobs(key: int) -> list[dict]:
    store.server(key)
    return store.jobs(key)


@router.post("/{key}/jobs", status_code=201)
async def submit(
    key: int,
    config: Annotated[str, Form()],
    confirmed: Annotated[Literal["submit"], Form()],
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> dict:
    try:
        body = Training.model_validate_json(config)
    except ValidationError as exc:
        raise HTTPException(422, "请检查训练模板、名称与参数格式") from exc
    return await training.submit(key, body, uploads(files or []))


def _own_job(server_id: int, job_id: str) -> dict:
    job = store.job(job_id)
    if job["server_id"] != server_id:
        raise HTTPException(404, "该服务器不存在此任务")
    return job


@router.post("/{key}/jobs/{job_id}/refresh")
async def refresh(key: int, job_id: str) -> dict:
    job = _own_job(key, job_id)
    if job["state"] in training.TERMINAL:
        return job
    async with transport.session(store.server(key)) as conn:
        return await training.inspect(conn, job)


@router.post("/{key}/jobs/{job_id}/log")
async def log(key: int, job_id: str) -> dict:
    job = _own_job(key, job_id)
    async with transport.session(store.server(key)) as conn:
        command = shlex.join(["tail", "-c", "16384", "--", job["directory"] + "/training.log"])
        response = await conn.run(command, encoding=None, timeout=8)
        if response.exit_status:
            raise HTTPException(404, "暂时无法读取此任务的日志")
        return {"log": response.stdout.decode("utf-8", errors="replace")}


@router.post("/{key}/jobs/{job_id}/{action}")
async def manage(
    key: int, job_id: str, action: Literal["stop", "retry"], body: Confirmation
) -> dict:
    job = _own_job(key, job_id)
    async with transport.session(store.server(key)) as conn:
        if action == "stop":
            return await training.stop(conn, job)
        return await training.retry(conn, job)
