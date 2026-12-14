"""Write a deterministic, self-contained notice directory without recording source paths."""

import csv
import hashlib
import json
import shutil
from collections.abc import Iterable
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .catalog import Component
from .supplements import SOURCES, supplement

PROJECT_FILES = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")
FOLDER = "ResearchFlow-notices"


def digest_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_texts(component: Component, dest: Path) -> list[dict]:
    entries = set()
    for path in component.files:
        if not path.is_file() or not path.stat().st_size:
            continue
        digest = digest_file(path)
        # Store the exact upstream bytes once, even for dual-licensed dependencies.
        target = dest / f"{digest}.txt"
        if not target.exists():
            shutil.copyfile(path, target)
        entries.add((path.name, digest))
    return [{"name": name, "sha256": sha} for name, sha in sorted(entries)]


def write_table(path: Path, entries: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["Ecosystem", "Package", "Version", "Declared license", "Local texts"])
        for entry in entries:
            refs = [f"texts/{item['sha256']}.txt" for item in entry["texts"]]
            writer.writerow(
                [entry[k] for k in ("ecosystem", "name", "version", "license")]
                + [" | ".join(dict.fromkeys(refs))]
            )


def index_entries(components: Iterable[Component], texts: Path) -> list[dict]:
    result = []
    for item in components:
        labels = (item.ecosystem, item.name, item.version, item.license)
        if any("\n" in x or "\t" in x for x in labels):
            raise ValueError("Package metadata contains a multiline label")
        result.append(
            {
                "ecosystem": item.ecosystem,
                "name": item.name,
                "version": item.version,
                "license": item.license,
                "texts": collect_texts(supplement(item), texts),
                **({"asset": item.asset} if item.asset else {}),
            }
        )
    return sorted(result, key=lambda entry: (entry["ecosystem"], entry["name"], entry["version"]))


def write_bundle(
    root: Path, destination: Path, version: str, components: Iterable[Component]
) -> None:
    texts = destination / "texts"
    texts.mkdir(parents=True, exist_ok=False)
    for name in PROJECT_FILES:
        shutil.copyfile(root / name, destination / name)
    shutil.copyfile(SOURCES / "SOURCES.md", destination / "SOURCES.md")
    entries = index_entries(components, texts)
    missing = [e for e in entries if not e["texts"] or not e["license"]]
    write_table(destination / "COMPONENTS.tsv", entries)
    write_table(destination / "MISSING.tsv", missing)
    report = {"release": version, "components": entries}
    (destination / "manifest.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n"
    )
    check_private_paths(root, destination)
    print(f"Notices: {len(entries)} components, {len(missing)} without a license label or text.")
    for item in missing:
        print(f"  Review {item['ecosystem']} {item['name']} {item['version']}")


def check_private_paths(root: Path, folder: Path) -> None:
    private = [root.resolve(), Path.home()]
    markers = {
        str(value).replace("\\", "/").lower().encode("utf-8")
        for value in private
        if value != value.parent
    }
    for path in folder.rglob("*"):
        if path.is_file():
            data = path.read_bytes().lower().replace(b"\\", b"/").replace(b"//", b"/")
            if any(marker in data for marker in markers):
                raise ValueError(f"Local build path found in distributed notice: {path.name}")


def verify_copy(folder: Path, release: Path) -> None:
    destination = release / "_internal" / FOLDER
    for source in folder.rglob("*"):
        if source.is_file():
            copy = destination / source.relative_to(folder)
            if not copy.is_file() or digest_file(source) != digest_file(copy):
                raise RuntimeError(f"Missing or outdated Tauri resource: {source.name}")


def archive(folder: Path, output: Path) -> None:
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as bundle:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                name = f"{FOLDER}/{path.relative_to(folder).as_posix()}"
                bundle.writestr(ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED)
