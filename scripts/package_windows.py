"""Package the prebuilt workbench and run its hidden-window acceptance test."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__


def build():
    root = Path(__file__).resolve().parents[1]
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
    exe.with_suffix(".exe.sha256").write_text(f"{digest}  {exe.name}\n", encoding="ascii")
    print(f"Windows smoke test passed. SHA-256 {digest}")


def freeze(desktop, web, work, stage, *, sidecar=False):
    name = "researchflow-service" if sidecar else "ResearchFlow"
    entry = "sidecar.py" if sidecar else "launch.py"
    selected = (
        ["--onedir", "--console", "--noconfirm"]
        if sidecar
        else [
            "--onefile",
            "--windowed",
            "--hidden-import=webview.platforms.edgechromium",
            "--hidden-import=webview.platforms.winforms",
        ]
    )
    PyInstaller.__main__.run(
        [
            *selected,
            f"--name={name}",
            f"--icon={desktop / 'assets' / 'mark.ico'}",
            f"--paths={desktop.parent / 'api'}",
            f"--workpath={work}",
            f"--specpath={work}",
            f"--distpath={stage}",
            f"--add-data={web}:web",
            "--hidden-import=uvicorn.loops.asyncio",
            "--hidden-import=uvicorn.protocols.http.h11_impl",
            "--hidden-import=uvicorn.lifespan.on",
            "--hidden-import=sqlalchemy.dialects.sqlite.pysqlite",
            "--hidden-import=keyring.backends.Windows",
            "--hidden-import=matplotlib.backends.backend_agg",
            "--hidden-import=matplotlib.backends.backend_svg",
            "--hidden-import=matplotlib.backends.backend_pdf",
            "--hidden-import=tensorboard.compat.tensorflow_stub",
            "--collect-data=docx",
            "--collect-data=reportlab",
            "--copy-metadata=keyring",
            "--exclude-module=pytest",
            "--exclude-module=tkinter",
            str(desktop / entry),
        ]
    )
    return (stage / name if sidecar else stage) / f"{name}.exe"


if __name__ == "__main__":
    build()
