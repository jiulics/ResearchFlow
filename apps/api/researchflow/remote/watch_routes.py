"""Local, read-only attachments. These IDs are never passed to training control methods."""

from fastapi import APIRouter, HTTPException, Response

from ..workspace.links import now
from . import store, transport, watch_store
from .watch_models import Position, Resume, Target
from .watch_reader import observe

router = APIRouter(prefix="/{key}/watches")


@router.get("")
def watches(key: int) -> list[dict]:
    return watch_store.watches(key)


@router.post("", status_code=201)
async def attach(key: int, body: Target) -> dict:
    target = body.model_dump(exclude={"confirmed"})
    async with transport.session(store.server(key)) as conn:
        sample, binding, chunk = await observe(conn, target, Position())
    if sample["state"] == "denied":
        raise HTTPException(403, "请填写当前 SSH 账号自己的进程号")
    if sample["state"] == "absent":
        raise HTTPException(404, "未找到可见进程，请检查服务器与 PID")
    if sample["state"] != "observed":
        raise HTTPException(409, "进程已结束或身份发生变化，请重新核对 PID")
    watch = watch_store.create(key, target, binding, sample)
    return {"watch": watch, "chunk": chunk}


@router.get("/{watch_id}/samples")
def samples(key: int, watch_id: int) -> list[dict]:
    return watch_store.samples(key, watch_id)


@router.post("/{watch_id}/follow")
async def follow(key: int, watch_id: int, body: Resume) -> dict:
    target = watch_store.get(key, watch_id)
    if body.pid != target["pid"]:
        raise HTTPException(409, "所选 PID 与观察记录不一致")
    if target["latest"]["state"] in ("changed", "ended"):
        raise HTTPException(409, "原进程已结束或身份已变，请核对后重新接入")
    try:
        async with transport.session(store.server(key)) as conn:
            sample, _, chunk = await observe(conn, target, body)
    except HTTPException as exc:
        if exc.status_code == 502:
            watch_store.record(key, watch_id, {"state": "disconnected", "sampled_at": now()})
        raise
    watch = watch_store.record(key, watch_id, sample)
    return {"watch": watch, "chunk": chunk if watch["latest"] == sample else None}


@router.delete("/{watch_id}", status_code=204)
def remove(key: int, watch_id: int) -> Response:
    watch_store.remove(key, watch_id)
    return Response(status_code=204)
