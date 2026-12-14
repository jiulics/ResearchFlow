"""Produce the exact unpacked extension used by the Windows browser checks."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "apps/extension"
RUNTIME = (
    "manifest.json",
    "popup.html",
    "popup.css",
    "connection.css",
    "popup.js",
    "connection.js",
    "extract.js",
)
NOTICES = ("LICENSE", "NOTICE")


def version() -> str:
    web = json.loads((EXTENSION / "manifest.json").read_text("utf-8-sig"))
    desktop = ROOT / "apps/desktop/src-tauri/tauri.conf.json"
    if web["version"] != json.loads(desktop.read_text("utf-8-sig"))["version"]:
        raise ValueError("Browser and desktop versions do not match")
    return web["version"]


def filename() -> str:
    return f"ResearchFlow-extension-{version()}.zip"


def package(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename()
    with ZipFile(path, "w") as archive:
        for name in (*RUNTIME, *NOTICES):
            source = (ROOT if name in NOTICES else EXTENSION) / name
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            data = source.read_text(encoding="utf-8-sig").encode("utf-8")
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return path


if __name__ == "__main__":
    built = package(ROOT / "dist")
    print(f"{built.name}  SHA-256 {sha256(built.read_bytes()).hexdigest()}")
