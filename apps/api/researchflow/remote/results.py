"""Import one selected training artifact as an immutable local experiment snapshot."""

from pathlib import PurePosixPath

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ..importers import format_name, parse_log
from ..middleware import MAX_CSV_BYTES
from ..parser import MAX_SAFE_INT
from ..store import add_run
from . import transport
from .models import ALLOWED_NAME
from .store import records


class Artifact(BaseModel):
    path: str = Field(min_length=1, max_length=512)
    dataset: str | None = None
    evaluation: str | None = None
    seed: int | None = Field(default=None, ge=0, le=MAX_SAFE_INT)


async def collect(profile: dict, job: dict, body: Artifact) -> dict:
    if any(not ALLOWED_NAME.fullmatch(piece) for piece in body.path.split("/")):
        raise HTTPException(422, "请输入任务目录中的相对文件名")
    filename = PurePosixPath(body.path).name
    try:
        format_name(filename)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    path = job["directory"] + "/" + body.path
    async with transport.session(profile) as conn, conn.start_sftp_client() as sftp:
        if await sftp.realpath(path) != path:
            raise HTTPException(409, "不能读取工作目录外的文件或符号链接")
        async with sftp.open(path, "rb") as source:
            data = await source.read(MAX_CSV_BYTES + 1)
    if len(data) > MAX_CSV_BYTES:
        raise HTTPException(413, "实验日志不能超过 10 MiB")
    try:
        parsed = parse_log(filename, data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    metadata = {
        "name": job["name"] + " · " + job["id"][:8],
        "filename": filename,
        "dataset": body.dataset,
        "seed": body.seed,
        "evaluation": body.evaluation,
    }
    with records() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS remote_results(
            run_id INTEGER PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
            job_id TEXT REFERENCES training_jobs(id),relative_path TEXT NOT NULL)""")
        item = add_run(db, metadata, data, parsed)
        db.execute("INSERT INTO remote_results VALUES(?,?,?)", (item["id"], job["id"], body.path))
        return item
