"""One isolated user-level systemd unit per confirmed training submission."""

import asyncio
import re
import shlex
from hashlib import sha256
from pathlib import PurePosixPath
from uuid import uuid4

import asyncssh
from fastapi import HTTPException

from . import provenance, store, transport
from .models import Training
from .service_status import LAUNCHING, checked, unit
from .store import TERMINAL
from .sync import Bundle, allowed, stage


async def _working_directory(sftp, key: str) -> str:
    home = await sftp.realpath(".")
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", home):
        raise HTTPException(422, "远程用户目录不支持特殊字符")
    root = PurePosixPath(home) / "ResearchFlow" / "jobs"
    await sftp.makedirs(str(root), exist_ok=True)
    if await sftp.realpath(str(root)) != str(root):
        raise HTTPException(409, "工作目录含有符号链接，未执行上传")
    target = str(root / key)
    await sftp.mkdir(target, asyncssh.SFTPAttrs(permissions=0o700))
    return target


def launch_command(job: dict) -> str:
    directory = job["directory"]
    devices = job.get("context", {}).get("launch", {}).get("cuda_visible_devices")
    environment = []
    if devices is not None:
        environment.append("--setenv=CUDA_VISIBLE_DEVICES=" + ",".join(map(str, devices)))
    return shlex.join(
        [
            "systemd-run",
            "--user",
            "--unit=" + unit(job),
            "--remain-after-exit",
            "--property=Type=exec",
            "--property=WorkingDirectory=" + directory,
            "--property=StandardOutput=append:" + directory + "/training.log",
            "--property=StandardError=inherit",
            *environment,
            "--",
            *job["argv"],
        ]
    )


async def launch(
    conn,
    server_id: int,
    request: Training,
    argv: list[str],
    files: Bundle,
    retry_of: str | None = None,
) -> dict:
    check = await conn.run(
        "systemctl --user show --property=Version >/dev/null && command -v systemd-run", timeout=8
    )
    if check.exit_status:
        raise HTTPException(412, "训练需要可用的 systemd 用户服务。当前仅可查看服务器指标")
    key = uuid4().hex
    async with conn.start_sftp_client() as sftp:
        directory = await _working_directory(sftp, key)
        await stage(conn, sftp, directory, files)
    item = {
        "id": key,
        "name": request.name,
        "server_id": server_id,
        "directory": directory,
        "template": request.template,
        "argv": argv,
        "files": files.hashes(),
        "retry_of": retry_of,
    }
    item["context"] = await provenance.snapshot(conn, item, request, files)
    store.insert(item)
    LAUNCHING.add(key)
    try:
        result = await conn.run(launch_command(item), timeout=15)
    except (OSError, asyncssh.Error, asyncio.CancelledError):
        store.transition(key, "unknown", "连接中断，请刷新状态核对是否已启动")
        raise
    finally:
        LAUNCHING.discard(key)
    if result.exit_status is None or result.exit_status < 0:
        return store.transition(key, "unknown", "未收到启动结果，请刷新状态核对是否已启动")
    if result.exit_status:
        return store.transition(key, "failed", "启动未成功，请检查可执行文件路径及用户服务")
    return store.transition(key, "submitted")


async def submit(server_id: int, body: Training, files: Bundle) -> dict:
    names = list(files.hashes())
    if not all(allowed(name) for name in names):
        raise HTTPException(422, "请选择代码或配置文件，请勿上传私密内容")
    argv = body.argv(names)
    profile = store.server(server_id)
    async with transport.session(profile) as conn:
        return await launch(conn, server_id, body, argv, files)


async def retry(conn, job: dict) -> dict:
    if job["state"] not in TERMINAL:
        raise HTTPException(409, "只有已结束的训练可以重试")
    request = Training.replay(job)
    data = {}
    async with conn.start_sftp_client() as sftp:
        for name, digest in job["files"].items():
            source = job["directory"] + "/" + name
            if not allowed(name) or await sftp.realpath(source) != source:
                raise HTTPException(409, "不能使用已改变的文件路径")
            async with sftp.open(source, "rb") as f:
                content = await f.read(10 * 1024 * 1024 + 1)
            if sha256(content).hexdigest() != digest:
                raise HTTPException(409, "原训练文件内容已变化，请重新选择文件并提交")
            data[name] = content
    return await launch(
        conn,
        job["server_id"],
        request,
        job["argv"],
        Bundle(data, {}, ""),
        job["id"],
    )


async def stop(job: dict) -> dict:
    if job["state"] in TERMINAL:
        raise HTTPException(409, "此任务已结束跟踪，未发送停止操作")
    async with checked(job, strict=True) as (conn, latest):
        if latest["state"] != "running":
            raise HTTPException(409, "尚未确认此任务在运行，未发送停止操作")
        result = await conn.run(shlex.join(["systemctl", "--user", "stop", unit(job)]), timeout=20)
        if result.exit_status:
            raise HTTPException(502, "服务器未能停止训练，请刷新任务状态")
    return store.transition(job["id"], "stopped", "用户确认停止")
