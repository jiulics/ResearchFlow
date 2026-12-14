"""Check one submitted user service. Only an explicit not-found result permits detachment."""

import shlex
from contextlib import asynccontextmanager

from fastapi import HTTPException

from ..workspace.links import now
from . import provenance, store, transport

LAUNCHING: set[str] = set()
UNAVAILABLE = {
    403: "服务器未接受当前身份，请核对连接权限",
    412: "尚未核实服务器或登录身份，请检查连接配置",
    502: "连接中断，等待重新核对服务状态",
}
MISSING = "服务记录缺失，远端结果未知。可再次刷新或结束本地跟踪。"


def unit(job: dict) -> str:
    return "researchflow-" + job["id"] + ".service"


def _state(fields: dict, status: int) -> tuple[str, str]:
    load = fields.get("LoadState")
    active = fields.get("ActiveState")
    if (
        load == "not-found"
        and status in (0, 4)
        and active in (None, "inactive")
        and fields.get("SubState") in (None, "dead")
    ):
        return "missing", MISSING
    if status != 0 or load != "loaded":
        return "unknown", "未能核实服务记录，请检查远端用户服务"
    if active == "failed" or fields.get("Result", "success") != "success":
        return "failed", "退出码 " + fields.get("ExecMainStatus", "未知")
    if (
        active == "active"
        and fields.get("SubState") == "exited"
        and fields.get("ExecMainStatus") == "0"
    ):
        return "succeeded", ""
    if active == "inactive":
        return "stopped", ""
    if active in {"active", "activating", "reloading"}:
        return "running", ""
    return "unknown", "远端状态尚待确认"


def _properties(output: str) -> dict:
    fields = {}
    for line in output.splitlines():
        key, sep, value = line.partition("=")
        if key in fields:
            return {}
        if sep:
            fields[key] = value
    return fields


async def inspect(conn, job: dict, started: str, strict: bool) -> dict:
    requested = provenance.pending_executable(job)
    names = "LoadState,ActiveState,SubState,WorkingDirectory,ExecMainStatus,Result"
    if requested:
        names += ",ExecStart"
    command = shlex.join(["systemctl", "--user", "show", unit(job), "--property=" + names])
    info = await conn.run(command, timeout=8)
    fields = _properties(info.stdout)
    state, message = _state(fields, info.exit_status)
    directory = fields.get("WorkingDirectory")
    if (directory or fields.get("LoadState") == "loaded") and directory != job["directory"]:
        conflict = "远程工作目录与任务记录不一致，已取消操作"
        store.transition(job["id"], "unknown", conflict, previous=job, started=started)
        raise HTTPException(409, conflict)
    executable = None
    if requested and fields.get("LoadState") == "loaded" and info.exit_status == 0:
        executable = provenance.unit_path(requested, fields.get("ExecStart", ""))
    return store.transition(
        job["id"],
        state,
        message,
        previous=job,
        started=started,
        strict=strict,
        executable=executable,
    )


@asynccontextmanager
async def checked(job: dict, *, strict: bool = False):
    if job["id"] in LAUNCHING:
        raise HTTPException(409, "正在提交训练，请等待提交完成后再核对")
    started = now()
    try:
        async with transport.session(store.server(job["server_id"])) as conn:
            if job["state"] not in store.TERMINAL:
                job = await inspect(conn, job, started, strict)
            yield conn, job
    except HTTPException as exc:
        if exc.status_code in UNAVAILABLE and job["state"] not in store.TERMINAL:
            store.transition(
                job["id"], "unknown", UNAVAILABLE[exc.status_code], previous=job, started=started
            )
        raise


async def refresh(job: dict) -> dict:
    if job["state"] in store.TERMINAL:
        return job
    async with checked(job) as (_, latest):
        if latest["state"] in store.TERMINAL:
            return latest
    # Closing the SSH channel may yield to a second check in another window.
    return store.job(job["id"])


def stream_receipt(job: dict) -> dict:
    # A final read has different CSV and UTF-8 boundaries. Retry from the old
    # cursor if a concurrent refresh changed the state during the transfer.
    current = store.job(job["id"])
    if any(current[k] != job[k] for k in ("server_id", "created_at", "directory", "state")):
        raise HTTPException(409, "读取期间任务状态已变化，请重新读取")
    return current


async def detach(job: dict) -> dict:
    if job["state"] != "missing":
        raise HTTPException(409, "请先刷新任务，核实服务记录确实缺失")
    async with checked(job, strict=True) as (_, latest):
        if latest["state"] != "missing":
            raise HTTPException(409, "未确认服务记录仍然缺失，已更新本地状态")
    return store.transition(
        job["id"],
        "detached",
        "已结束本地跟踪，远端结果未知。本次操作未发送停止命令。",
        previous=latest,
        strict=True,
    )
