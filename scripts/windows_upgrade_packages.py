"""Resolve the current installer and verify pinned public upgrade baselines."""

import hashlib
import json
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD = "https://github.com/jiulics/ResearchFlow/releases/download"


def version_key(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected a stable desktop release version")
    return tuple(map(int, version.split(".")))


def filename(version: str) -> str:
    version_key(version)
    return f"ResearchFlow_{version}_x64-setup.exe"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Installer:
    version: str
    path: Path


@dataclass(frozen=True)
class Baseline:
    version: str
    sha256: str

    @property
    def url(self) -> str:
        return f"{DOWNLOAD}/v{self.version}/{filename(self.version)}"

    def fetch(self, folder: Path) -> Installer:
        target = folder / filename(self.version)
        for attempt in range(3):
            try:
                with urlopen(self.url, timeout=120) as response, target.open("wb") as stream:
                    shutil.copyfileobj(response, stream)
                break
            except (URLError, TimeoutError, ConnectionError):
                if attempt == 2:
                    raise
                time.sleep(5)
        if digest(target) != self.sha256:
            raise RuntimeError(f"Downloaded v{self.version} failed the pinned SHA-256 check")
        return Installer(self.version, target)


BASELINES = (
    Baseline("0.2.0", "cdb31ba8f3da5e97c0392bc9a99d9c638f3c61cd6fa37dbd699625cf29f8d2cc"),
    Baseline("0.3.0", "ef01732896ae4b224766ffb645c0a2cfc5f928b0e5e787c2554cfa6cbf76125a"),
    Baseline("0.4.0", "d6bfb0833758b584db0b7c5dfc62d65284835f6c3882e24fa154b00ac345124a"),
)


def current_installer(root: Path = ROOT) -> Installer:
    config = root / "apps" / "desktop" / "src-tauri" / "tauri.conf.json"
    version = json.loads(config.read_text("utf-8"))["version"]
    path = root / "dist" / filename(version)
    checksum = path.with_suffix(".exe.sha256").read_text("ascii").split()
    if checksum != [digest(path), path.name]:
        raise RuntimeError(f"The v{version} release installer failed its checksum")
    return Installer(version, path)
