"""HTTP request validation and dispatch for the local workbench."""

from pathlib import PureWindowsPath
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Path, Query, Response, UploadFile

from . import elapsed, store
from .export import comparison_csv
from .importers import parse_log
from .middleware import MAX_CSV_BYTES
from .parser import MAX_SAFE_INT, integer
from .schemas import Detail, Run, RunInput, Source

router = APIRouter(prefix="/api")
RunID = Annotated[int, Path(ge=1, le=MAX_SAFE_INT)]
Metric = Annotated[str, Query(min_length=1)]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/runs")
def list_runs() -> list[Run]:
    with store.database() as db:
        return store.summaries(db)


@router.post("/runs", status_code=201)
def import_run(
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(max_length=256)],
    dataset: Annotated[str | None, Form(max_length=512)] = None,
    seed: Annotated[str | None, Form()] = None,
    evaluation: Annotated[str | None, Form(max_length=4096)] = None,
) -> Run:
    filename = PureWindowsPath(file.filename or "").name
    if not name.strip() or not filename:
        raise HTTPException(422, "请输入实验名并选择训练日志")
    content = file.file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(413, "训练日志不能超过 10 MiB")
    try:
        training_seed = integer(seed, "训练种子") if seed and seed.strip() else None
        parsed = parse_log(filename, content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    metadata: RunInput = {
        "filename": filename,
        "name": name.strip(),
        "dataset": (dataset or "").strip() or None,
        "seed": training_seed,
        "evaluation": (evaluation or "").strip() or None,
    }
    with store.database() as db:
        return store.add_run(db, metadata, content, parsed)


@router.get("/runs/{run_id}")
def detail(run_id: RunID) -> Detail:
    with store.database() as db:
        run = store.summary(db, run_id)
        return {**run, "rows": list(store.observations(db, run))}


@router.get("/runs/{run_id}/source")
def source(
    run_id: RunID, epoch: Annotated[int, Query(ge=0, le=MAX_SAFE_INT)], metric: Metric
) -> Source:
    with store.database() as db:
        return store.source(db, run_id, epoch, metric)


@router.delete("/runs/{run_id}", status_code=204)
def delete_run(run_id: RunID) -> Response:
    with store.database() as db:
        store.delete(db, run_id)
    return Response(status_code=204)


@router.get("/runs/{run_id}/original", response_class=Response)
def original(run_id: RunID) -> Response:
    with store.database() as db:
        run = store.summary(db, run_id)
        content = db.execute("SELECT content FROM runs WHERE id=?", (run_id,)).fetchone()[0]
    name = quote(run["filename"], safe="")
    return Response(
        content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"},
    )


@router.get("/export.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_csv(
    run_id: Annotated[list[int], Query(min_length=1, max_length=2)],
    metric: Metric,
    time_unit: Annotated[list[elapsed.TimeUnit] | None, Query(max_length=2)] = None,
    budget_seconds: Annotated[float | None, Query(ge=0, allow_inf_nan=False)] = None,
) -> Response:
    if len(set(run_id)) != len(run_id) or any(not 1 <= i <= MAX_SAFE_INT for i in run_id):
        raise HTTPException(422, "请选择一个或两个不同的有效实验")
    with store.database() as db:
        try:
            content = comparison_csv(db, run_id, metric, time_unit, budget_seconds)
        except elapsed.InvalidTimeline as exc:
            raise HTTPException(422, str(exc)) from exc
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="researchflow.csv"'},
    )
