"""Record confirmed launch choices separately from host and unit observations."""

import json
import re
from hashlib import sha256
from pathlib import PurePosixPath

from ..services.experiments import Metadata
from .models import Training
from .sync import Bundle

# Never invoke the selected executable to inspect it. Even a Python-named path may be a wrapper.
PROBE = "/usr/bin/uname -srm"


async def host_details(conn) -> dict:
    result = await conn.run(PROBE, timeout=8)
    fields = result.stdout.split()
    if result.exit_status or len(fields) != 3 or fields[0] != "Linux":
        return {}
    if not all(re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", field) for field in fields):
        return {}
    return dict(zip(("system", "kernel", "machine"), fields, strict=True))


async def snapshot(conn, job: dict, request: Training, bundle: Bundle) -> dict:
    files = job["files"]
    manifest = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return {
        "code_sha256": sha256(manifest).hexdigest() if files else None,
        "git_commit": request.git_commit.lower(),
        "environment": await host_details(conn),
        "launch": {
            "requested": job["argv"][0],
            "unit_executable": None,
            "cuda_visible_devices": request.cuda_visible_devices,
        },
        "code_source": {
            "base_job_id": job["retry_of"] or bundle.base_job_id,
            "reused_paths": sorted(files if job["retry_of"] else bundle.reused),
        },
    }


def pending_executable(job: dict) -> str | None:
    launch = job["context"].get("launch")
    if launch and not launch["unit_executable"] and launch["requested"] == job["argv"][0]:
        return launch["requested"]
    return None


def unit_path(requested: str, exec_start: str) -> str | None:
    """Extract only systemd's path field. Never retain the rest of its ExecStart output."""
    match = re.match(r"^\{\s*path=(/[A-Za-z0-9._/-]{1,4095})\s*;", exec_start)
    if not match:
        return None
    path = match[1]
    if any(piece in {"", ".", ".."} for piece in path[1:].split("/")):
        return None
    expected = path if requested.startswith("/") else PurePosixPath(path).name
    return path if expected == requested else None


def launch_parameters(job: dict) -> dict:
    context = job["context"]
    launch = context.get("launch")
    if not launch:
        return {}
    source = context["code_source"]
    devices = launch["cuda_visible_devices"]
    return {
        "requested_executable": launch["requested"],
        "unit_executable": launch["unit_executable"],
        "cuda_visible_devices": json.dumps(devices, separators=(",", ":"))
        if devices is not None
        else None,
        "base_job_id": source["base_job_id"],
        "retry_of": job["retry_of"],
        "file_count": len(job["files"]),
        "reused_file_count": len(source["reused_paths"]),
    }


def metadata(job: dict, path: str) -> Metadata:
    context = job["context"]
    env = context.get("environment", {})
    fields = [f"{key}={value}" for key, value in env.items()]
    label = "提交时主机" if "launch" in context else "SSH 采样"
    digest = context.get("code_sha256")
    return Metadata(
        group="远程训练",
        labels=[job["template"]],
        notes=f"任务 {job['id']}\n结果路径 {path}",
        code_version=f"sha256:{digest}" if digest else "",
        environment=" · ".join([label, *fields]) if fields else "",
        parameters={
            "job_id": job["id"],
            "git_commit": context.get("git_commit") or None,
            "artifact": path,
            "argv": json.dumps(job["argv"], ensure_ascii=False),
            **launch_parameters(job),
        },
    )
