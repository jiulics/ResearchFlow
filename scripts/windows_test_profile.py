"""Disposable user data and a minimal process environment for installed Windows tests."""

import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_KEYS = {
    "OS",
    "SYSTEMROOT",
    "WINDIR",
    "SYSTEMDRIVE",
    "COMSPEC",
    "PROGRAMDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMW6432",
    "COMMONPROGRAMFILES",
    "COMMONPROGRAMFILES(X86)",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
}
TOOLS = {
    "python",
    "python3",
    "pythonw",
    "py",
    "pip",
    "uv",
    "uvx",
    "git",
    "git-cmd",
    "node",
    "npm",
    "npx",
    "pnpm",
    "rustc",
    "cargo",
}
EXTENSIONS = (".COM", ".EXE", ".BAT", ".CMD")


def check_search_path(system: Path) -> None:
    if not system.is_absolute() or not system.is_dir():
        raise RuntimeError("The isolated Windows system directory is missing")
    for name in TOOLS:
        for suffix in EXTENSIONS:
            if (system / (name + suffix.lower())).is_file():
                raise RuntimeError(f"Development tool {name} present on isolated PATH")


def _directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    if path.resolve(strict=True) != path:
        raise RuntimeError("Unexpected redirected test profile")
    return path


@dataclass(frozen=True)
class InstalledUser:
    """The default data directory persists. Each launch gets a new, empty working directory."""

    home: Path

    @property
    def database(self) -> Path:
        return self.home / "AppData" / "Local" / "ResearchFlow" / "researchflow.sqlite3"

    def launch(
        self, *, accessibility: bool = False, source: Mapping[str, str] | None = None
    ) -> dict:
        source = os.environ if source is None else source
        if not self.home.is_absolute() or self.home.resolve().is_relative_to(ROOT):
            raise RuntimeError("The application test profile must be outside the checkout")
        env = {k.upper(): source[k] for k in source if k.upper() in SYSTEM_KEYS}
        system = Path(env["SYSTEMROOT"]) / "System32"
        check_search_path(system)
        home = _directory(self.home)
        session = Path(tempfile.mkdtemp(prefix="会话 ", dir=home))
        work = _directory(session / "工作 目录")
        temp = _directory(session / "Temp")
        env.update(
            PATH=str(system),
            PATHEXT=";".join(EXTENSIONS),
            USERPROFILE=str(home),
            HOME=str(home),
            HOMEDRIVE=home.drive,
            HOMEPATH=str(home)[len(home.drive) :],
            APPDATA=str(_directory(home / "AppData" / "Roaming")),
            LOCALAPPDATA=str(_directory(home / "AppData" / "Local")),
            TEMP=str(temp),
            TMP=str(temp),
            WEBVIEW2_USER_DATA_FOLDER=str(_directory(session / "WebView2")),
        )
        if accessibility:
            env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--force-renderer-accessibility"
        return {"cwd": work, "env": env}


def install_directory(parent: Path) -> Path:
    """NSIS /D must exercise an unquoted path containing both Unicode and spaces."""
    if parent.is_relative_to(ROOT) or parent.resolve(strict=True) != parent:
        raise RuntimeError("Expected a temporary installation outside the checkout")
    if parent.name.isascii() or " " not in parent.name:
        raise RuntimeError("The test installation must include Unicode and a space")
    return parent / "ResearchFlow"
