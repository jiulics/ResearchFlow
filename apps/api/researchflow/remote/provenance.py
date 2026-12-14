"""Capture only public runtime versions, the approved file set and its digest."""

import json
import shlex
from hashlib import sha256

from ..services.experiments import Metadata

PROBE = """
import json, platform
from importlib import metadata
versions = {
    'system': platform.system(), 'kernel': platform.release(),
    'machine': platform.machine(), 'python': platform.python_version(),
}
for library in ('torch', 'ultralytics'):
    try:
        versions[library] = metadata.version(library)
    except metadata.PackageNotFoundError:
        pass
print(json.dumps(versions))
"""


async def snapshot(conn, files: dict[str, str], commit: str) -> dict:
    manifest = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    context = {
        "code_sha256": sha256(manifest).hexdigest() if files else None,
        "git_commit": commit.lower(),
        "environment": {},
    }
    result = await conn.run(shlex.join(["python3", "-c", PROBE]), timeout=8)
    if result.exit_status:
        return context
    try:
        info = json.loads(result.stdout)
    except ValueError:
        return context
    if isinstance(info, dict):
        context["environment"] = {
            key: info[key][:128]
            for key in ("system", "kernel", "machine", "python", "torch", "ultralytics")
            if isinstance(info.get(key), str)
        }
    return context


def metadata(job: dict, path: str) -> Metadata:
    context = job["context"]
    env = context.get("environment", {})
    fields = [f"{key}={value}" for key, value in env.items()]
    digest = context.get("code_sha256")
    return Metadata(
        group="远程训练",
        labels=[job["template"]],
        notes=f"任务 {job['id']}\n结果路径 {path}",
        code_version=f"sha256:{digest}" if digest else "",
        environment="SSH 采样 · " + " · ".join(fields) if fields else "",
        parameters={
            "job_id": job["id"],
            "git_commit": context.get("git_commit") or None,
            "artifact": path,
            "argv": json.dumps(job["argv"], ensure_ascii=False),
        },
    )
