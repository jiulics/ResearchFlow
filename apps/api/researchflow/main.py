"""Assemble the local API and optional static workbench without touching the database."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import plots, remote, services
from .library import annotations, attachments, bibliography
from .library import routes as papers
from .middleware import install_guards
from .routes import router
from .store import NotFound
from .workspace import backups, categories, projects


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        services.stop()


def create_app() -> FastAPI:
    app = FastAPI(
        title="ResearchFlow", version="0.2.0", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    install_guards(app)
    app.include_router(router)
    for module in (
        projects,
        categories,
        backups,
        papers,
        annotations,
        attachments,
        bibliography,
        services,
        remote,
        plots,
    ):
        app.include_router(module.router)

    @app.exception_handler(NotFound)
    async def missing_record(_request: Request, exc: NotFound) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    if directory := os.environ.get("RESEARCHFLOW_WEB_DIR"):
        app.mount("/", StaticFiles(directory=directory, html=True), name="workbench")
    return app


app = create_app()
