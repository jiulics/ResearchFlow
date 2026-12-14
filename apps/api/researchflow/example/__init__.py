"""Start, resume or leave an isolated, editable project with synthetic records."""

from hashlib import sha256

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..workspace.scope import example_path
from .session import HEADER, Example
from .study import prepare

router = APIRouter(prefix="/api/example", tags=["Interactive example"])
DIGESTS = {
    "Augment": "343342fab0069f28e966612159da86a9383e77e46bd1ac82cbbc8dc756423caf",
    "Baseline": "6d14f28c113c91336c421ac046c544f3da4fa6f6964ace540d5fb076d16bf4cb",
}


class Logs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    augment: str = Field(max_length=16384)
    baseline: str = Field(max_length=16384)

    def checked(self) -> dict[str, bytes]:
        logs = {}
        for name, expected in DIGESTS.items():
            content = getattr(self, name.lower()).replace("\r\n", "\n").encode()
            if sha256(content).hexdigest() != expected:
                raise HTTPException(422, "合成示例日志与此版本不匹配，请刷新工作台。")
            logs[name] = content
        return logs


@router.post("", status_code=201)
def start(request: Request, data: Logs):
    if getattr(request.state, "example", None):
        raise HTTPException(409, "请先退出当前示例")
    logs = data.checked()
    item = Example()
    context = example_path.set(item.path)
    try:
        item.links = prepare(logs)
        return {"id": request.app.state.examples.register(item)}
    except Exception:
        item.folder.cleanup()
        raise
    finally:
        example_path.reset(context)


@router.get("")
def info(request: Request):
    item = getattr(request.state, "example", None)
    if not item:
        raise HTTPException(404, "请先打开示例")
    return item.links


@router.delete("", status_code=204)
def stop(request: Request) -> Response:
    request.app.state.examples.close(request.headers.get(HEADER))
    return Response(status_code=204)
