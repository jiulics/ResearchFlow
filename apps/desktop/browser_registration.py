"""Explicit, current-user registration for Chrome and Edge native messaging."""

import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

HOST = "org.researchflow.capture"
ORIGIN = re.compile(r"chrome-extension://[a-p]{32}/")
BROWSERS = (r"Google\Chrome", r"Microsoft\Edge")


def profile() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "ResearchFlow"


def manifest_path() -> Path:
    return profile() / f"{HOST}.json"


def atomic_json(target: Path, data: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile("w", dir=target.parent, encoding="utf-8", delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def manifest(extension_ids: list[str]) -> dict:
    origins = [f"chrome-extension://{item}/" for item in dict.fromkeys(extension_ids)]
    if not origins or not all(ORIGIN.fullmatch(origin) for origin in origins):
        raise ValueError("Expected one or more 32-letter Chrome or Edge extension IDs")
    return {
        "name": HOST,
        "description": "ResearchFlow paper capture",
        "type": "stdio",
        "path": str(Path(sys.executable).resolve()),
        "allowed_origins": origins,
    }


def authorized(origin: str) -> bool:
    if not ORIGIN.fullmatch(origin):
        return False
    saved = json.loads(manifest_path().read_text(encoding="utf-8"))
    return (
        saved.get("name") == HOST
        and saved.get("path") == str(Path(sys.executable).resolve())
        and isinstance(saved.get("allowed_origins"), list)
        and origin in saved["allowed_origins"]
    )


def configure(extension_ids: list[str] | None) -> None:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        raise ValueError("Use the installed Windows researchflow-service.exe")
    import winreg

    path = manifest_path()
    if extension_ids is not None:
        atomic_json(path, manifest(extension_ids))
    for browser in BROWSERS:
        key = rf"Software\{browser}\NativeMessagingHosts\{HOST}"
        if extension_ids is not None:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
                winreg.SetValueEx(handle, "", 0, winreg.REG_SZ, str(path))
        else:
            try:
                if winreg.QueryValue(winreg.HKEY_CURRENT_USER, key) == str(path):
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
            except FileNotFoundError:
                pass
    if extension_ids is None:
        path.unlink(missing_ok=True)
