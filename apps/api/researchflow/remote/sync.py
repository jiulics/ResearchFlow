"""Preview and stage the exact code snapshot approved for one training job."""

import re
import shlex
from dataclasses import dataclass
from hashlib import sha256
from pathlib import PurePosixPath, PureWindowsPath
from typing import Annotated

from fastapi import HTTPException, UploadFile
from pathspec import GitIgnoreSpec
from pydantic import BaseModel, Field

from . import store
from .models import ALLOWED_NAME, CODE_EXTENSIONS

BLOCKED = {
    "runs",
    "data",
    "datasets",
    "dataset",
    "dist",
    "build",
    "output",
    "outputs",
    "weights",
    "checkpoints",
    "artifacts",
    "secrets",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "logs",
    "wandb",
}
PRIVATE = re.compile(
    r"(?:^|[-_.])(?:passwords?|tokens?|secret[s]?|credentials?|api[-_]?key|id_rsa|private)(?:[-_.]|$)",
    re.I,
)


class Manifest(BaseModel):
    files: dict[str, Annotated[str, Field(pattern="^[0-9a-f]{64}$")]] = Field(max_length=5000)
    rules: dict[str, str] = Field(default_factory=dict, max_length=500)
    base_id: str | None = None


def allowed(path: str) -> bool:
    parts = path.split("/")
    return (
        len(path) <= 512
        and all(
            ALLOWED_NAME.fullmatch(part)
            and part.lower() not in BLOCKED
            and not PRIVATE.search(part)
            for part in parts
        )
        and path.endswith(CODE_EXTENSIONS)
    )


def _ignored(path: str, specs: dict[str, GitIgnoreSpec]) -> bool:
    # A rule inside an excluded directory cannot make that directory visible again.
    parts = path.split("/")
    for end in range(1, len(parts) + 1):
        skip = False
        suffix = "/" if end < len(parts) else ""
        for start in range(end):
            rules = specs.get("/".join(parts[:start]))
            if rules:
                result = rules.check_file("/".join(parts[start:end]) + suffix)
                if result.include is not None:
                    skip = result.include
        if skip:
            return True
    return False


def preview(key: int, plan: Manifest) -> dict:
    previous = store.job(plan.base_id) if plan.base_id else None
    if previous and previous["server_id"] != key:
        raise HTTPException(409, "不能复用其他服务器的文件")
    try:
        specs = {d: GitIgnoreSpec.from_lines(text.splitlines()) for d, text in plan.rules.items()}
    except ValueError as exc:
        raise HTTPException(422, "无法解析 .gitignore 规则") from exc
    output = {"upload": [], "reuse": [], "excluded": [], "modified": [], "added": []}
    baseline = previous["files"] if previous else {}
    for path, digest in sorted(plan.files.items()):
        if not allowed(path) or _ignored(path, specs):
            output["excluded"].append(path)
        elif previous and previous["files"].get(path) == digest:
            output["reuse"].append(path)
        else:
            output["upload"].append(path)
            output["modified" if path in baseline else "added"].append(path)
    output["removed"] = sorted(set(baseline) - set(output["reuse"]) - set(output["upload"]))
    return output


@dataclass
class Bundle:
    contents: dict[str, bytes]
    reused: dict[str, str]
    source: str
    base_job_id: str | None = None

    def hashes(self) -> dict[str, str]:
        return {**self.reused, **{p: sha256(b).hexdigest() for p, b in self.contents.items()}}


def verified_uploads(key: int, plan: Manifest, files: list[UploadFile]) -> Bundle:
    selection = preview(key, plan)
    if len(files) != len(selection["upload"]):
        raise HTTPException(409, "文件清单发生变化，请重新预览")
    previous = store.job(plan.base_id) if plan.base_id else None
    reused = {path: plan.files[path] for path in selection["reuse"]}
    remaining = 10 * 1024 * 1024
    contents = {}
    for path, file in zip(selection["upload"], files, strict=True):
        content = file.file.read(remaining + 1)
        remaining -= len(content)
        if remaining < 0:
            raise HTTPException(413, "增量上传不能超过 10 MiB")
        if (
            PureWindowsPath(file.filename or "").name != PurePosixPath(path).name
            or sha256(content).hexdigest() != plan.files[path]
        ):
            raise HTTPException(409, "文件内容已改变，请重新预览后确认")
        contents[path] = content
    return Bundle(
        contents,
        reused,
        previous["directory"] if previous else "",
        plan.base_id if reused else None,
    )


async def stage(conn, sftp, directory: str, bundle: Bundle) -> None:
    for path, digest in bundle.hashes().items():
        if not allowed(path):
            raise HTTPException(422, "包含不允许上传的文件名")
        destination = directory + "/" + path
        if "/" in path:
            await sftp.makedirs(str(PurePosixPath(destination).parent), exist_ok=True)
        if path in bundle.contents:
            async with sftp.open(destination, "xb") as remote:
                await remote.write(bundle.contents[path])
        else:
            source = bundle.source + "/" + path
            if await sftp.realpath(source) != source:
                raise HTTPException(409, "上次任务的源文件已改变")
            copy = shlex.join(["cp", "--", source, destination])
            check = shlex.join(["sha256sum", "--", destination])
            result = await conn.run(copy + " && " + check, timeout=15)
            if result.exit_status or not result.stdout.startswith(digest + " "):
                raise HTTPException(409, "复用文件缺失或哈希不符，请从本地重新上传")
