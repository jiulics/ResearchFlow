"""Opt-in Tauri updater signing. Keep signing input out of configuration and logs."""

import base64
import json
import os
import re
from pathlib import Path

DOWNLOADS = "https://github.com/jiulics/ResearchFlow/releases"
FEATURE = "signed-updates"


def signing_inputs(enabled: bool) -> tuple[str, dict[str, str]]:
    public = os.environ.pop("RESEARCHFLOW_UPDATER_PUBLIC_KEY", "").strip()
    names = ("TAURI_SIGNING_PRIVATE_KEY", "TAURI_SIGNING_PRIVATE_KEY_PASSWORD")
    credentials = {key: os.environ.pop(key) for key in names if key in os.environ}
    if not enabled:
        return "", {}
    if not public or not credentials.get(names[0], "").strip():
        raise ValueError("--signed-updates requires a Tauri public key and private signing key")
    try:
        lines = base64.b64decode(public, validate=True).splitlines()
        payload = base64.b64decode(lines[1], validate=True)
        if len(lines) != 2 or len(payload) != 42 or not payload.startswith(b"Ed"):
            raise ValueError
    except (IndexError, ValueError):
        raise ValueError("Invalid RESEARCHFLOW_UPDATER_PUBLIC_KEY") from None
    return public, credentials


def config(directory: Path, public: str) -> Path:
    override = {
        "bundle": {"createUpdaterArtifacts": True},
        "plugins": {
            "updater": {
                "pubkey": public,
                "requireSignedVersion": True,
                "allowDowngrades": False,
                "endpoints": [f"{DOWNLOADS}/latest/download/latest.json"],
            }
        },
    }
    path = directory / "updater.json"
    path.write_text(json.dumps(override), encoding="utf-8")
    return path


def manifest(installer: Path, output: Path, version: str) -> None:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Use a stable release version for the signed channel")
    if installer.name != f"ResearchFlow_{version}_x64-setup.exe":
        raise ValueError("Unexpected installer asset name")
    signature = installer.with_suffix(".exe.sig").read_text(encoding="ascii").strip()
    lines = base64.b64decode(signature, validate=True).decode("utf-8").splitlines()
    trusted = "trusted comment: "
    if len(lines) != 4 or not lines[2].startswith(trusted):
        raise ValueError("Unexpected installer signature format")
    if f"version:{version}" not in lines[2].removeprefix(trusted).split("\t"):
        raise ValueError("Missing signed version")
    data = {
        "version": version,
        "platforms": {
            "windows-x86_64": {
                "url": f"{DOWNLOADS}/download/v{version}/{installer.name}",
                "signature": signature,
            }
        },
    }
    output.with_suffix(".exe.sig").write_text(signature, encoding="ascii")
    (output.parent / "latest.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
