"""Wire contracts for attaching a PID and resuming an external log."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import Text

Pid = Annotated[int, Field(strict=True, ge=1, le=4194304)]
Digest = Annotated[str, Field(pattern=r"^(?:[0-9a-f]{64})?$")]


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Text
    pid: Pid
    log_path: str = Field(default="", max_length=1024)
    confirmed: Literal["read-only"]

    @field_validator("log_path")
    @classmethod
    def absolute_file(cls, value: str) -> str:
        if not value:
            return value
        pieces = value.split("/")
        if (
            not value.startswith("/")
            or any(p in ("", ".", "..") for p in pieces[1:])
            or pieces[1] in ("proc", "sys", "dev")
            or not value.isprintable()
        ):
            raise ValueError("请填写常规日志文件的绝对路径")
        return value


class Position(BaseModel):
    cursor: int = Field(default=0, strict=True, ge=0, le=2**53 - 1)
    stamp: Digest = ""
    file_id: Digest = ""


class Resume(Position):
    model_config = ConfigDict(extra="forbid")
    pid: Pid


class Chunk(Position):
    log: str = Field(default="", max_length=16384)
    status: Literal["none", "missing", "unreadable", "ok"]
    reset_reason: Literal["initial", "rotated", "truncated", "rewritten"] | None = None
    more: bool = False


class Binding(BaseModel):
    uid: int = Field(ge=0)
    boot: str = Field(pattern=r"^[0-9a-f-]{36}$")
    start: str = Field(pattern=r"^[0-9]{1,20}$")


class GPU(BaseModel):
    uuid: str = Field(pattern=r"^(?:GPU|MIG)-[A-Za-z0-9_/-]{1,100}$")
    used_mib: int | None = Field(ge=0)


class Observation(BaseModel):
    state: Literal["observed"]
    process_state: str = Field(pattern=r"^[A-Za-z]$")
    cpu: float | None = Field(ge=0, allow_inf_nan=False)
    rss: int = Field(ge=0)
    threads: int = Field(ge=1)
    gpus: list[GPU] | None
    binding: Binding
    chunk: Chunk


class Unavailable(BaseModel):
    state: Literal["changed", "ended", "absent", "denied"]
