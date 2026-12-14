"""Collect the production node modules and the Rust graph for the Windows target."""

import json
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

LEGAL = re.compile(r"^(licen[sc]e|copying|notice|copyright|third[-_]?party)", re.I)
TRIPLE = "x86_64-pc-windows-msvc"


@dataclass(frozen=True)
class Component:
    ecosystem: str
    name: str
    version: str
    license: str
    files: list[Path]
    asset: dict | None = None


def declarations(folder: Path) -> list[Path]:
    result = []
    for item in folder.iterdir():
        if not LEGAL.match(item.name):
            continue
        if item.is_file():
            result.append(item)
        elif item.is_dir() and item.name.lower() in ("licenses", "licences"):
            result.extend(p for p in item.rglob("*") if p.is_file())
    return result


def extras(folder: Path, name: str) -> list[Path]:
    if name == "pdfjs-dist":
        return [
            file
            for group in ("cmaps", "standard_fonts", "wasm", "iccs")
            for file in declarations(folder / group)
        ]
    if name == "tesseract.js":
        return [folder / "dist" / "worker.min.js.LICENSE.txt"]
    return []


def npm(web: Path) -> Iterator[Component]:
    lock = json.loads((web / "package-lock.json").read_text("utf-8"))
    for path, entry in lock["packages"].items():
        if not path or entry.get("dev"):
            continue
        folder = web / path
        if not folder.resolve().is_relative_to((web / "node_modules").resolve()):
            raise ValueError("Unexpected local dependency outside node_modules")
        manifest = folder / "package.json"
        if entry.get("optional") and not manifest.is_file():
            continue
        package = json.loads(manifest.read_text("utf-8"))
        name = package["name"]
        if entry["version"] != package["version"]:
            raise ValueError(f"Install the locked npm dependency first: {name}")
        files = declarations(folder) + extras(folder, name)
        if name == "@napi-rs/canvas-win32-x64-msvc" and not files:
            parent = folder.with_name("canvas")
            family = json.loads((parent / "package.json").read_text("utf-8"))
            if family["version"] == package["version"] and family["license"] == package["license"]:
                files = declarations(parent)
        yield Component("npm", name, entry["version"], package.get("license") or "", files)


def normal_packages(metadata: dict) -> Iterator[dict]:
    packages = {p["id"]: p for p in metadata["packages"]}
    graph = metadata["resolve"]
    nodes = {node["id"]: node["deps"] for node in graph["nodes"]}
    visited = set()
    stack = [graph["root"]]
    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        if current != graph["root"]:
            yield packages[current]
        for dep in nodes[current]:
            if any(item["kind"] is None for item in dep["dep_kinds"]):
                stack.append(dep["pkg"])


def cargo(tauri: Path, updater: bool) -> Iterator[Component]:
    features = "custom-protocol,signed-updates" if updater else "custom-protocol"
    command = [
        "cargo",
        "metadata",
        "--locked",
        "--format-version=1",
        "--filter-platform",
        TRIPLE,
        "--features",
        features,
    ]
    data = json.loads(subprocess.check_output(command, cwd=tauri))
    for package in normal_packages(data):
        folder = Path(package["manifest_path"]).parent
        paths = declarations(folder)
        if specific := package.get("license_file"):
            path = (folder / specific).resolve()
            if path.is_relative_to(folder.resolve()):
                paths.append(path)
        yield Component(
            "cargo", package["name"], package["version"], package["license"] or "", paths
        )


def rust_library() -> Component:
    def rustc(*args: str) -> str:
        return subprocess.check_output(["rustc", *args], encoding="utf-8").strip()

    root = Path(rustc("--print", "sysroot")) / "share/doc/rust"
    files = sorted((root / "licenses").glob("*.txt"))
    if (root / "COPYRIGHT-library.html").exists():
        files.append(root / "COPYRIGHT-library.html")
    return Component("rust", "std", rustc("--version").split()[1], "MIT OR Apache-2.0", files)
