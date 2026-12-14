"""Assemble the local API and optional static workbench without touching the database."""

import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .middleware import install_guards
from .routes import router
from .store import NotFound


def create_app() -> FastAPI:
    app = FastAPI(title="ResearchFlow", version="0.1.0", docs_url=None, redoc_url=None)
    install_guards(app)
    app.include_router(router)

    @app.exception_handler(NotFound)
    async def missing_record(_request: Request, exc: NotFound) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    if directory := os.environ.get("RESEARCHFLOW_WEB_DIR"):
        app.mount("/", StaticFiles(directory=directory, html=True), name="workbench")
    return app


app = create_app()
