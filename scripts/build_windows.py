"""Freeze the local API, build the Tauri desktop and verify its Windows installer."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from package_windows import freeze
from verify_windows import verify_installation, verify_service, verify_shell

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps" / "desktop"
TAURI = DESKTOP / "src-tauri"
TRIPLE = "x86_64-pc-windows-msvc"


def build_sidecar() -> Path:
    web = ROOT / "apps" / "web" / "dist"
    if not (web / "index.html").is_file():
        raise RuntimeError("Run npm --prefix apps/web run build before packaging")
    work = ROOT / "build" / "sidecar"
    work.mkdir(parents=True, exist_ok=True)
    destination = TAURI / "binaries"
    if destination.resolve() != TAURI.resolve() / "binaries":
        raise RuntimeError("The generated binaries folder must not be redirected")
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        snapshot = shutil.copytree(web, Path(temporary) / "web")
        executable = freeze(DESKTOP, snapshot, work, destination, sidecar=True)
    tagged = executable.with_name(f"{executable.stem}-{TRIPLE}.exe")
    shutil.copyfile(executable, tagged)
    verify_service(executable)
    return tagged


def build_installer() -> Path:
    host = subprocess.check_output(["rustc", "--print", "host-tuple"], text=True).strip()
    if host != TRIPLE:
        raise RuntimeError(f"Expected Rust {TRIPLE}, got {host}")
    npm = shutil.which("npm.cmd")
    if not npm or not (DESKTOP / "node_modules" / ".bin" / "tauri.cmd").is_file():
        raise RuntimeError("Run npm --prefix apps/desktop ci first")
    target = TAURI / "target"
    env = {**os.environ, "CARGO_TARGET_DIR": str(target)}
    subprocess.run(["cargo", "test", "--release", "--locked"], cwd=TAURI, env=env, check=True)
    subprocess.run(
        [npm, "run", "tauri", "--", "build", "--bundles", "nsis", "--", "--locked"],
        cwd=DESKTOP,
        env=env,
        check=True,
    )
    release = target / "release"
    verify_shell(release)
    installers = list((release / "bundle" / "nsis").glob("*-setup.exe"))
    if not installers:
        raise RuntimeError("No NSIS installer was generated")
    return max(installers, key=lambda path: path.stat().st_mtime_ns)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sidecar-only", action="store_true", help="Skip Rust and NSIS")
    group.add_argument(
        "--test-install",
        action="store_true",
        help="Install and uninstall under the current user on a clean Windows runner",
    )
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Build on Windows x64")
    build_sidecar()
    if args.sidecar_only:
        return
    installer = build_installer()
    if args.test_install:
        verify_installation(installer)
    output = ROOT / "dist" / installer.name
    output.parent.mkdir(exist_ok=True)
    shutil.copyfile(installer, output)
    with output.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    output.with_suffix(".exe.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    print(f"Verified {output.name}  SHA-256 {digest}")


if __name__ == "__main__":
    main()
