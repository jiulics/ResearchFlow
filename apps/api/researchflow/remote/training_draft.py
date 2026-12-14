"""Preview the configured model, then request numeric training suggestions only."""

import json
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..services import model
from .draft_parameters import Template, instructions, parse

router = APIRouter(prefix="/training-draft")


class Goal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    template: Template
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


def destination(cfg: dict) -> str:
    identity = json.dumps([cfg["url"], cfg["model"]])
    return '"' + sha256(identity.encode()).hexdigest() + '"'


@router.get("")
def preview(response: Response) -> dict:
    cfg = model.config()
    response.headers["ETag"] = destination(cfg)
    return {"url": cfg["url"], "model": cfg["model"]}


@router.post("")
def suggest(body: Goal, if_match: Annotated[str, Header()]) -> dict:
    cfg = model.config()
    if not cfg["model"]:
        raise HTTPException(409, "请先在设置中配置模型服务。")
    if if_match != destination(cfg):
        raise HTTPException(412, "模型或服务地址已更新，请核对后重新拟定。")
    result = model.complete(instructions(body.template), body.model_dump_json(), cfg)
    return {"template": body.template, "parameters": parse(result, body.template)}
