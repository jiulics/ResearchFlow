"""Handle one Chrome/Edge sendNativeMessage request, with no network or database writes."""

import json
import os
import struct
import sys
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlsplit
from uuid import uuid4

from browser_registration import atomic_json, authorized, configure, profile

MAX_BYTES = 256 * 1024
TEXT_FIELDS = {
    "title",
    "url",
    "doi",
    "arxiv_id",
    "abstract",
    "journal",
    "venue",
    "publisher",
    "language",
    "volume",
    "issue",
    "pages",
    "published",
    "pdf_url",
}


def inbox() -> Path:
    override = os.environ.get("RESEARCHFLOW_DB")
    if not override:
        return profile() / "inbox"
    database = Path(override)
    if not database.is_absolute():
        raise ValueError("RESEARCHFLOW_DB must be absolute")
    return database.parent / "inbox"


def text_fields(fields: dict) -> dict:
    result = {}
    for field in TEXT_FIELDS:
        value = fields.get(field)
        if value is None:
            continue
        if not isinstance(value, str):
            raise ValueError(f"Expected text for {field}")
        result[field] = value.strip()
    if not any(result.get(key) for key in ("title", "url", "doi", "arxiv_id")):
        raise ValueError("Missing paper title or identifier")
    for field in ("url", "pdf_url"):
        if url := result.get(field):
            parsed = urlsplit(url)
            if (
                parsed.scheme not in {"https", "http"}
                or not parsed.hostname
                or "@" in parsed.netloc
            ):
                raise ValueError("Expected HTTP(S) source URL")
    return result


def normalize(payload: dict) -> dict:
    if not isinstance(payload, dict) or not isinstance(payload.get("metadata", {}), dict):
        raise ValueError("Expected paper metadata")
    metadata = payload.get("metadata", {})
    fields = {**metadata, **payload}
    result = {"metadata": dict(metadata), **text_fields(fields)}
    if "pdf_url" in result:
        if not getattr(sys, "frozen", False):
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
        from researchflow.library.pdf_links import public_pdf_url

        result["metadata"].pop("pdf_url", None)
        if url := public_pdf_url(result.pop("pdf_url")):
            result["pdf_url"] = url
    authors = fields.get("authors", [])
    if isinstance(authors, str):
        authors = [authors]
    if not isinstance(authors, list) or not all(isinstance(a, str) for a in authors):
        raise ValueError("Expected author names")
    result["authors"] = authors
    if fields.get("year") is not None:
        year = str(fields["year"]).strip()
        if not year.isdecimal() or len(year) != 4:
            raise ValueError("Expected a four-digit publication year")
        result["year"] = int(year)
    return result


def receive(source: BinaryIO) -> dict:
    prefix = source.read(4)
    if len(prefix) != 4:
        raise ValueError("Missing native message")
    size = struct.unpack("<I", prefix)[0]
    if not 0 < size <= MAX_BYTES:
        raise ValueError("Invalid native message length")
    data = source.read(size)
    if len(data) != size:
        raise ValueError("Incomplete native message")
    message = json.loads(data.decode("utf-8"))
    if message == {"action": "status"}:
        return message
    return normalize(message)


def exchange(origin: str, source: BinaryIO, output: BinaryIO) -> None:
    try:
        if not authorized(origin):
            raise PermissionError
        record = receive(source)
        if record == {"action": "status"}:
            reply = {"ok": True, "status": "ready", "pdf_links": True}
        else:
            identity = uuid4().hex
            atomic_json(inbox() / f"{identity}.json", record)
            reply = {"ok": True, "id": identity}
    except (OSError, ValueError, RecursionError, KeyError, AttributeError):
        reply = {"ok": False, "error": "请检查扩展授权、文献信息和收件目录。"}
    data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
    output.write(struct.pack("<I", len(data)) + data)
    output.flush()


def dispatch_capture(args: list[str]) -> int:
    if args and args[0].startswith("chrome-extension://"):
        exchange(args[0], sys.stdin.buffer, sys.stdout.buffer)
        return 0
    try:
        if args and args[0] == "--register-browser":
            configure(args[1:])
        elif args == ["--unregister-browser"]:
            configure(None)
        else:
            raise ValueError("Use --register-browser EXTENSION_ID or --unregister-browser")
    except (OSError, ValueError, KeyError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0
