"""A training request is a structured argument vector, not a shell command."""

import re
from typing import Annotated, Literal

from fastapi import HTTPException, UploadFile
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Device = Annotated[int, Field(strict=True, ge=0, le=2147483647)]
ALLOWED_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,150}")
CODE_EXTENSIONS = (".py", ".yaml", ".yml", ".json", ".toml", ".cfg", ".txt")
SENSITIVE_FLAGS = {"--password", "--token", "--api-key", "--api_key", "--secret", "--access-key"}


class Server(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Text
    host: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")
    port: int = Field(default=22, ge=1, le=65535)
    username: str = Field(pattern=r"^[a-zA-Z_][a-zA-Z0-9_.-]{0,62}$")


class Training(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Text
    template: Literal["python", "yolo"]
    entry: str = ""
    executable: str = ""
    git_commit: str = Field(default="", pattern=r"^(?:[0-9a-fA-F]{7,64})?$")
    arguments: list[str] = Field(default_factory=list, max_length=100)
    cuda_visible_devices: list[Device] | None = Field(default=None, max_length=128)

    @field_validator("cuda_visible_devices")
    @classmethod
    def unique_devices(cls, devices: list[int] | None) -> list[int] | None:
        if devices is not None and len(set(devices)) != len(devices):
            raise ValueError("CUDA 设备编号不能重复")
        return devices

    @classmethod
    def replay(cls, job: dict) -> "Training":
        """Validate the saved selection before retrying, including legacy jobs."""
        argv, context = job["argv"], job["context"]
        try:
            request = cls(
                name=job["name"],
                template=job["template"],
                executable=argv[0],
                entry=argv[2] if job["template"] == "python" else "",
                arguments=argv[3:],
                git_commit=context.get("git_commit") or "",
                cuda_visible_devices=context.get("launch", {}).get("cuda_visible_devices"),
            )
            if request.argv(list(job["files"])) == argv:
                return request
        except (ValidationError, IndexError, AttributeError, TypeError) as exc:
            raise HTTPException(409, "原任务的启动配置无效，请重新提交") from exc
        raise HTTPException(409, "原任务启动参数不一致，请重新提交")

    def argv(self, files: list[str]) -> list[str]:
        executable = self.executable.strip() or ("python3" if self.template == "python" else "yolo")
        kind = r"python(?:3(?:\.\d+)?)?" if self.template == "python" else "yolo"
        if not re.fullmatch(r"(?:(?:/[A-Za-z0-9_.-]+)*/)?" + kind, executable):
            raise HTTPException(422, "请使用 Python 或 yolo 可执行文件名称或其绝对路径")
        command = [executable]
        if self.template == "python":
            if self.entry not in files or not self.entry.endswith(".py"):
                raise HTTPException(422, "请选择上传文件中的 Python 入口")
            command.extend(["-u", self.entry])
        else:
            command.extend(["detect", "train"])
        for arg in self.arguments:
            if not arg or len(arg) > 2048 or any(c in arg for c in "\r\n\0$%"):
                raise HTTPException(422, "训练参数不能为空，且不接受换行或环境变量展开符")
            if arg.lower().split("=", 1)[0] in SENSITIVE_FLAGS:
                raise HTTPException(422, "请勿在训练参数中提供凭据")
        return command + self.arguments


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: Literal[True]


class Detach(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: Literal["detach"]


def uploads(files: list[UploadFile]) -> dict[str, bytes]:
    output = {}
    remaining = 10 * 1024 * 1024
    for file in files:
        name = file.filename or ""
        if not ALLOWED_NAME.fullmatch(name) or not name.endswith(CODE_EXTENSIONS) or name in output:
            raise HTTPException(422, "请选择文件名唯一的代码或配置文件，不能包含路径")
        data = file.file.read(remaining + 1)
        remaining -= len(data)
        if remaining < 0:
            raise HTTPException(413, "本次代码文件总量不能超过 10 MiB")
        output[name] = data
    return output
