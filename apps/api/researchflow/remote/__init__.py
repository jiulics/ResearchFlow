"""Local SSH profiles, read-only samples and individually confirmed training actions."""

import shlex
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import ValidationError

from . import (
    follow,
    history,
    metrics,
    monitor,
    results,
    service_status,
    store,
    sync,
    training,
    transport,
    verify,
)
from .models import Confirmation, Detach, Server, Training, uploads
from .training_draft import router as draft_router
from .watch_routes import router as watch_router

router = APIRouter(prefix="/api/servers", tags=["Linux servers"])
router.include_router(draft_router)
router.include_router(watch_router)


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
        reading = await monitor.sample(conn)
    history.record(key, reading)
    return reading


@router.get("/{key}/samples")
def samples(key: int) -> list[dict]:
    store.server(key)
    return history.samples(key)


@router.post("/{key}/preview")
def preview(key: int, body: sync.Manifest) -> dict:
    store.server(key)
    return sync.preview(key, body)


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
    manifest: Annotated[str | None, Form()] = None,
) -> dict:
    try:
        body = Training.model_validate_json(config)
        plan = sync.Manifest.model_validate_json(manifest) if manifest else None
    except ValidationError as exc:
        raise HTTPException(422, "请检查训练模板、名称与参数格式") from exc
    bundle = (
        sync.verified_uploads(key, plan, files or [])
        if plan
        else sync.Bundle(uploads(files or []), {}, "")
    )
    return await training.submit(key, body, bundle)


def _own_job(server_id: int, job_id: str) -> dict:
    job = store.job(job_id)
    if job["server_id"] != server_id:
        raise HTTPException(404, "该服务器不存在此任务")
    return job


@router.post("/{key}/jobs/{job_id}/refresh")
async def refresh(key: int, job_id: str) -> dict:
    return await service_status.refresh(_own_job(key, job_id))


@router.post("/{key}/jobs/{job_id}/detach")
async def detach(key: int, job_id: str, body: Detach) -> dict:
    return await service_status.detach(_own_job(key, job_id))


@router.post("/{key}/jobs/{job_id}/log")
async def log(key: int, job_id: str) -> dict:
    job = _own_job(key, job_id)
    async with transport.session(store.server(key)) as conn:
        command = shlex.join(["tail", "-c", "16384", "--", job["directory"] + "/training.log"])
        response = await conn.run(command, encoding=None, timeout=8)
        if response.exit_status:
            raise HTTPException(404, "暂时无法读取此任务的日志")
        return {"log": response.stdout.decode("utf-8", errors="replace")}


@router.post("/{key}/jobs/{job_id}/results", status_code=201)
async def collect(key: int, job_id: str, body: results.Artifact) -> dict:
    return await results.collect(store.server(key), _own_job(key, job_id), body)


@router.post("/{key}/jobs/{job_id}/follow")
async def updates(key: int, job_id: str, body: follow.Position) -> dict:
    return await follow.follow(_own_job(key, job_id), body)


@router.post("/{key}/jobs/{job_id}/metrics")
async def curve(key: int, job_id: str, body: metrics.Position) -> dict:
    return await metrics.read(_own_job(key, job_id), body)


@router.post("/{key}/jobs/{job_id}/snapshot", status_code=201)
def snapshot(
    key: int, job_id: str, config: Annotated[str, Form()], file: Annotated[UploadFile, File()]
) -> dict:
    return metrics.archive(_own_job(key, job_id), config, file)


@router.post("/{key}/jobs/{job_id}/verify")
async def verify_files(key: int, job_id: str) -> dict:
    return await verify.verify(store.server(key), _own_job(key, job_id))


@router.post("/{key}/jobs/{job_id}/{action}")
async def manage(
    key: int, job_id: str, action: Literal["stop", "retry"], body: Confirmation
) -> dict:
    job = _own_job(key, job_id)
    if action == "stop":
        return await training.stop(job)
    if job["state"] not in training.TERMINAL:
        raise HTTPException(409, "请先确认训练已结束或已结束本地跟踪")
    async with transport.session(store.server(key)) as conn:
        return await training.retry(conn, job)
