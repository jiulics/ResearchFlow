"""Bind SSH identity before probing. Only connected, twice-checked processes return logs."""

import json
import shlex

from fastapi import HTTPException
from pydantic import TypeAdapter

from ..workspace.links import now
from .watch_models import Observation, Position, Unavailable
from .watch_probe import PROBE

COMMAND = shlex.join(["python3", "-I", "-B", "-S", "-c", PROBE])
RESPONSE = TypeAdapter(Observation | Unavailable)


async def observe(conn, target: dict, position: Position) -> tuple[dict, dict, dict | None]:
    key = conn.get_server_host_key()
    if not key:
        raise HTTPException(412, "未获得服务器身份，请先核对主机指纹")
    host = key.get_fingerprint("sha256")
    previous = target.get("binding")
    if previous and previous["host"] != host:
        return {"state": "changed", "sampled_at": now()}, {}, None
    request = {
        "pid": target["pid"],
        "path": target["log_path"],
        "expected": previous["process"] if previous else None,
        "position": position.model_dump(exclude={"pid"}),
    }
    result = await conn.run(COMMAND, input=json.dumps(request), timeout=12)
    if result.exit_status != 0:
        raise HTTPException(502, "读取进程失败，请检查 Linux /proc 和 Python 3 环境")
    try:
        observed = RESPONSE.validate_json(result.stdout)
    except ValueError as exc:
        raise HTTPException(502, "无法识别进程采样结果") from exc
    sample = {**observed.model_dump(exclude={"binding", "chunk"}), "sampled_at": now()}
    if not isinstance(observed, Observation):
        return sample, {}, None
    binding = {"host": host, "process": observed.binding.model_dump()}
    if previous and previous != binding:
        return {"state": "changed", "sampled_at": now()}, {}, None
    chunk = observed.chunk
    sample["log_status"] = chunk.status
    if chunk.status != "ok" or not target["log_path"]:
        return sample, binding, None
    return sample, binding, chunk.model_dump()
