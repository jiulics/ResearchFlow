"""Freeze the local API, build the Tauri desktop and verify its Windows installer."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import notices
import signed_windows
from package_windows import freeze
from verify_windows import verify_installation, verify_notices, verify_service, verify_shell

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


def build_installer(public: str, credentials: dict[str, str], disclosure: Path) -> Path:
    host = subprocess.check_output(["rustc", "--print", "host-tuple"], text=True).strip()
    if host != TRIPLE:
        raise RuntimeError(f"Expected Rust {TRIPLE}, got {host}")
    npm = shutil.which("npm.cmd")
    if not npm or not (DESKTOP / "node_modules" / ".bin" / "tauri.cmd").is_file():
        raise RuntimeError("Run npm --prefix apps/desktop ci first")
    target = TAURI / "target"
    if public:
        target /= "signed"
    env = {**os.environ, "CARGO_TARGET_DIR": str(target)}
    features = ["--features", signed_windows.FEATURE] if public else []
    tests = ["cargo", "test", "--release", "--locked", *features]
    subprocess.run(tests, cwd=TAURI, env=env, check=True)
    command = [npm, "run", "tauri", "--", "build", "--bundles", "nsis", *features]
    with tempfile.TemporaryDirectory() as tmp:
        if public:
            override = signed_windows.config(Path(tmp), public)
            command.extend(["--config", str(override)])
        subprocess.run(
            [*command, "--", "--locked"],
            cwd=DESKTOP,
            env={**env, **credentials},
            check=True,
        )
    release = target / "release"
    notices.verify_copy(disclosure, release)
    verify_notices(release)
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
    parser.add_argument(
        "--signed-updates", action="store_true", help="Sign Tauri updater artifacts"
    )
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Build on Windows x64")
    if args.sidecar_only and args.signed_updates:
        parser.error("Signing requires a full desktop build")
    public, credentials = signed_windows.signing_inputs(args.signed_updates)
    service = build_sidecar()
    if args.sidecar_only:
        return
    version = json.loads((TAURI / "tauri.conf.json").read_text(encoding="utf-8"))["version"]
    directory_notices = notices.prepare(ROOT, service, version, bool(public))
    installer = build_installer(public, credentials, directory_notices)
    if args.test_install:
        verify_installation(installer)
    directory = ROOT / "dist"
    output = (directory / "signed" if public else directory) / installer.name
    output.parent.mkdir(exist_ok=True, parents=True)
    notices.archive(directory_notices, output.parent / f"ResearchFlow_{version}_notices.zip")
    shutil.copyfile(installer, output)
    with output.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    output.with_suffix(".exe.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    if public:
        signed_windows.manifest(installer, output, version)
    print(f"Verified {output.name}  SHA-256 {digest}")


if __name__ == "__main__":
    main()
