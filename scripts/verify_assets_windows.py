"""Check Vite assets served by the current frozen or installed desktop service."""

import re
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "apps" / "web" / "dist"
MEDIA = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".wasm": "application/wasm",
}
OCR = ("vendor/ocr/worker.min.js", "vendor/ocr/tesseract-core-lstm.wasm.js")


def bundled_paths(web: Path, index: bytes) -> list[str]:
    """Derive hashed filenames from this build, not a potentially stale installation."""
    if not (web / "index.html").is_file() or index != (web / "index.html").read_bytes():
        raise RuntimeError("The served workbench does not match this build")
    scripts = re.findall(rb'<script\b[^>]*\bsrc=["\']/(assets/[\w.-]+\.js)["\']', index)
    links = re.findall(rb'<link\b[^>]*\bhref=["\']/(assets/[\w.-]+\.(?:css|js))["\']', index)
    if not scripts or not any(path.endswith(b".css") for path in links):
        raise RuntimeError("Missing workbench module or stylesheet reference")
    paths = {entry.decode("ascii") for entry in scripts + links}
    paths.update(OCR)
    for pattern in ("assets/ReaderPage-*.js", "assets/pdf.worker*.mjs", "vendor/pdf/wasm/*.wasm"):
        matches = [item.relative_to(web).as_posix() for item in web.glob(pattern)]
        if not matches:
            raise RuntimeError(f"Missing build asset matching {pattern}")
        paths.update(matches)
    return sorted(paths)


def check_asset(connection: HTTPConnection, web: Path, path: str) -> None:
    asset = web / path
    if not asset.is_file():
        raise RuntimeError(f"Missing build asset {path}")
    connection.request("GET", "/" + path)
    with connection.getresponse() as response:
        if response.status != 200:
            raise RuntimeError(f"{path} returned HTTP {response.status}")
        expected = MEDIA[asset.suffix]
        if response.headers.get_content_type() != expected:
            raise RuntimeError(
                f"{path} needs {expected}, got {response.headers.get_content_type()}"
            )
        if expected.startswith("text/") and response.headers.get_content_charset() != "utf-8":
            raise RuntimeError(f"{path} must specify UTF-8")
        data = response.read()
        if not data or data != asset.read_bytes():
            raise RuntimeError(f"{path} is empty or differs from this build")


def verify_assets(port: int, index: bytes, web: Path = WEB) -> None:
    paths = bundled_paths(web, index)
    # Do not follow redirects, consult system proxy settings or send the API session.
    with closing(HTTPConnection("127.0.0.1", port, timeout=20)) as connection:
        for path in paths:
            check_asset(connection, web, path)
    print(f"Verified {len(paths)} workbench, PDF and OCR assets over loopback (bytes and MIME).")
