"""Require a local host and reject cross-origin requests to the workbench."""

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

MAX_CSV_BYTES = 10 * 1024 * 1024
MAX_FORM_BYTES = MAX_CSV_BYTES + 1024 * 1024


async def local_requests(request: Request, call_next: RequestResponseEndpoint) -> Response:
    api_request = request.url.path.startswith("/api/")
    if api_request or request.method not in {"GET", "HEAD"}:
        headers = request.headers
        expected = f"{request.url.scheme}://{headers.get('host')}"
        if headers.get("origin", expected) != expected or headers.get("sec-fetch-site") not in (
            None,
            "none",
            "same-origin",
        ):
            return JSONResponse({"detail": "仅允许本机同源请求"}, status_code=403)
        if request.method == "POST":
            # Reject oversized multipart requests before the server spools them to disk.
            length = headers.get("content-length", "")
            if not length.isdecimal():
                return JSONResponse({"detail": "需要请求长度"}, status_code=411)
            if len(length) > 10 or int(length) > MAX_FORM_BYTES:
                return JSONResponse({"detail": "CSV 文件不能超过 10 MiB"}, status_code=413)

    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if api_request:
        response.headers["Cache-Control"] = "no-store"
    return response


def install_guards(app: FastAPI) -> None:
    app.middleware("http")(local_requests)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver"],
        www_redirect=False,
    )
