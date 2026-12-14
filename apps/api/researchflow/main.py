"""Local-only FastAPI entry point. No data directory is made on import."""

import csv
import os
from io import StringIO
from pathlib import PureWindowsPath
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Path, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import store
from .parser import MAX_SAFE_INT, integer, parse_csv

MAX_BYTES = 10 * 1024 * 1024
RunID = Annotated[int, Path(ge=1, le=MAX_SAFE_INT)]
Metric = Annotated[str, Query(min_length=1)]
EXPORT_COLUMNS = (
    "run_id",
    "name",
    "dataset",
    "seed",
    "evaluation",
    "epoch",
    "metric",
    "value",
    "filename",
    "line",
    "column",
    "sha256",
)


def safe_cell(value):
    # Prefix only untrusted text, so negative measurements still open as numbers.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def create_app() -> FastAPI:
    app = FastAPI(title="ResearchFlow", version="0.1.0", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        if request.url.path.startswith("/api/") or request.method not in {"GET", "HEAD"}:
            headers = request.headers
            expected = f"{request.url.scheme}://{headers.get('host')}"
            if headers.get("origin", expected) != expected or headers.get("sec-fetch-site") not in (
                None,
                "none",
                "same-origin",
            ):
                return JSONResponse({"detail": "仅允许本机同源请求"}, status_code=403)
            if request.method == "POST":
                # Cap the multipart envelope before spooling data to disk.
                length = headers.get("content-length", "")
                if not length.isdecimal():
                    return JSONResponse({"detail": "需要请求长度"}, status_code=411)
                if len(length) > 10 or int(length) > MAX_BYTES + 1024 * 1024:
                    return JSONResponse({"detail": "CSV 文件不能超过 10 MiB"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver"],
        www_redirect=False,
    )

    @app.exception_handler(store.NotFound)
    async def missing_record(_request: Request, exc: store.NotFound):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/runs")
    def list_runs():
        with store.database() as db:
            return store.summaries(db)

    @app.post("/api/runs", status_code=201)
    def import_run(
        file: Annotated[UploadFile, File()],
        name: Annotated[str, Form(max_length=256)],
        dataset: Annotated[str | None, Form(max_length=512)] = None,
        seed: Annotated[str | None, Form()] = None,
        evaluation: Annotated[str | None, Form(max_length=4096)] = None,
    ):
        filename = PureWindowsPath(file.filename or "").name
        if not name.strip() or not filename or not filename.lower().endswith(".csv"):
            raise HTTPException(422, "请输入实验名并选择 .csv 文件")
        content = file.file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(413, "CSV 文件不能超过 10 MiB")
        try:
            training_seed = integer(seed, "训练种子") if seed and seed.strip() else None
            parsed = parse_csv(content)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        metadata = {
            "filename": filename,
            "name": name.strip(),
            "dataset": (dataset or "").strip() or None,
            "seed": training_seed,
            "evaluation": (evaluation or "").strip() or None,
        }
        with store.database() as db:
            return store.add_run(db, metadata, content, parsed)

    @app.get("/api/runs/{run_id}")
    def detail(run_id: RunID):
        with store.database() as db:
            run = store.summary(db, run_id)
            return {**run, "rows": list(store.observations(db, run))}

    @app.get("/api/runs/{run_id}/source")
    def source(run_id: RunID, epoch: Annotated[int, Query(ge=0, le=MAX_SAFE_INT)], metric: Metric):
        with store.database() as db:
            return store.source(db, run_id, epoch, metric)

    @app.delete("/api/runs/{run_id}", status_code=204)
    def delete_run(run_id: RunID):
        with store.database() as db:
            store.delete(db, run_id)
        return Response(status_code=204)

    @app.get("/api/export.csv")
    def export_csv(
        run_id: Annotated[list[int], Query(min_length=1, max_length=2)],
        metric: Metric,
    ):
        if len(set(run_id)) != len(run_id) or any(not 1 <= i <= MAX_SAFE_INT for i in run_id):
            raise HTTPException(422, "请选择一个或两个不同的有效实验")
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(EXPORT_COLUMNS)
        with store.database() as db:
            for selected in run_id:
                run = store.summary(db, selected)
                column, _ = store.metric_position(db, run, metric)
                for row in store.observations(db, run):
                    values = (
                        selected,
                        run["name"],
                        run["dataset"],
                        run["seed"],
                        run["evaluation"],
                        row["epoch"],
                        metric,
                        row["values"][metric],
                        run["filename"],
                        row["line"],
                        column,
                        run["sha256"],
                    )
                    writer.writerow(map(safe_cell, values))
        return Response(
            content=output.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="researchflow.csv"'},
        )

    if directory := os.environ.get("RESEARCHFLOW_WEB_DIR"):
        app.mount("/", StaticFiles(directory=directory, html=True), name="workbench")
    return app


app = create_app()
