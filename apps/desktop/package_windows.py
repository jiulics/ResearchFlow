"""Package the prebuilt workbench and run its hidden-window acceptance test."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__


def build():
    root = Path(__file__).resolve().parents[2]
    desktop = root / "apps" / "desktop"
    web = root / "apps" / "web" / "dist"
    if sys.platform != "win32":
        raise RuntimeError("Build the desktop preview on Windows.")
    if not (web / "index.html").exists():
        raise RuntimeError("Run npm --prefix apps/web run build before packaging.")
    work = root / "build" / "desktop"
    output = root / "dist"
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)
        # Freeze the current Vite output. A subsequent rebuild replaces hashed filenames.
        snapshot = shutil.copytree(web, stage / "web")
        exe = freeze(desktop, snapshot, work, stage)
        subprocess.run([str(exe), "--smoke-test"], timeout=90, check=True)
        output.mkdir(exist_ok=True)
        exe = exe.replace(output / exe.name)
    with exe.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    exe.with_suffix(".exe.sha256").write_text(
        f"{digest}  {exe.name}\n", encoding="ascii"
    )
    print(f"Windows smoke test passed. SHA-256 {digest}")


def freeze(desktop, web, work, stage):
    PyInstaller.__main__.run(
        [
            "--onefile",
            "--windowed",
            "--name=ResearchFlow",
            f"--icon={desktop / 'mark.ico'}",
            f"--paths={desktop.parent / 'api'}",
            f"--workpath={work}",
            f"--specpath={work}",
            f"--distpath={stage}",
            f"--add-data={web}:web",
            "--hidden-import=uvicorn.loops.asyncio",
            "--hidden-import=uvicorn.protocols.http.h11_impl",
            "--hidden-import=uvicorn.lifespan.on",
            "--hidden-import=webview.platforms.edgechromium",
            "--hidden-import=webview.platforms.winforms",
            "--exclude-module=pytest",
            "--exclude-module=tkinter",
            str(desktop / "launch.py"),
        ]
    )
    return stage / "ResearchFlow.exe"


if __name__ == "__main__":
    build()
