"""Verify the OCR language bytes, their upstream license and build-only npm provenance."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

from .catalog import Component, declarations
from .supplements import SOURCES

VARIANT = "4.0.0_best_int"
LICENSE_SHA256 = "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"
TRAINED_DATA = {
    "chi_sim": "b8a23f10c7de500891eb458a8adc9cc58ab7f242f08b7d149f5e9aea4ad5db7c",
    "eng": "45b4cb346724ac1774f1c36f42f182b887bcdb28ebe63e6fff90ac41f3fcff91",
}


def _verify(path: Path, expected: str) -> None:
    if path.is_file():
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() == expected:
                return
    raise ValueError(f"Review the missing or changed OCR file and its license: {path.name}")


def _languages(web: Path) -> dict[str, str]:
    files = {f"{lang}.traineddata.gz": digest for lang, digest in TRAINED_DATA.items()}
    expected = {web / "vendor" / "ocr" / name for name in files}
    if {p for p in web.rglob("*") if ".traineddata" in p.name.lower()} != expected:
        raise ValueError("Review the set of OCR language files in the packaged application")
    folder = web / "vendor" / "ocr"
    engine = {
        "worker.min.js",
        "worker.min.js.LICENSE.txt",
        "LICENSE",
        "tesseract-core-lstm.wasm.js",
    }
    if any(path.name not in files and path.name not in engine for path in folder.iterdir()):
        raise ValueError("Review the additional files in the OCR runtime directory")
    for path in expected:
        _verify(path, files[path.name])
    return files


def _source(web: Path, packages: dict, filename: str, digest: str) -> dict:
    lang = filename.split(".", 1)[0]
    name = f"@tesseract.js-data/{lang}"
    package = f"node_modules/{name}"
    folder = web / package
    locked = packages[package]
    meta = json.loads((folder / "package.json").read_text("utf-8"))
    if (
        not locked.get("dev")
        or packages[""].get("devDependencies", {}).get(name) != "1.0.0"
        or meta["name"] != name
        or meta["version"] != locked["version"]
        or meta["version"] != "1.0.0"
        or meta.get("license") != "MIT"
        or locked.get("license") != "MIT"
        or declarations(folder)
    ):
        raise ValueError(f"Review the OCR source package declaration: {name}")
    _verify(folder / VARIANT / filename, digest)
    return {
        "ecosystem": "npm",
        "name": name,
        "version": meta["version"],
        "declared_license": meta["license"],
        "license_text_in_package": False,
        "integrity": locked["integrity"],
        "file": f"{VARIANT}/{filename}",
    }


def ocr_assets(web: Path, runtime: Path) -> Iterator[Component]:
    license_text = SOURCES / "tess.txt"
    _verify(license_text, LICENSE_SHA256)
    packages = json.loads((web / "package-lock.json").read_text("utf-8"))["packages"]
    for name, digest in _languages(runtime).items():
        source = _source(web, packages, name, digest)
        yield Component(
            "asset",
            name,
            VARIANT,
            "Apache-2.0",
            [license_text],
            asset={"sha256": digest, "build_source": source},
        )


def verify_ocr_assets(runtime: Path, entries: list[dict]) -> None:
    """Check the final Tauri and NSIS payloads against the reviewed asset records."""
    records = {entry["name"]: entry for entry in entries if entry["ecosystem"] == "asset"}
    for name, digest in _languages(runtime).items():
        entry = records.get(name, {})
        asset = entry.get("asset", {})
        source = asset.get("build_source", {})
        if (
            entry.get("license") != "Apache-2.0"
            or entry.get("version") != VARIANT
            or asset.get("sha256") != digest
            or source.get("name") != "@tesseract.js-data/" + name.split(".", 1)[0]
            or source.get("version") != "1.0.0"
            or source.get("declared_license") != "MIT"
            or source.get("license_text_in_package") is not False
            or not any(text["sha256"] == LICENSE_SHA256 for text in entry.get("texts", []))
        ):
            raise ValueError(f"Missing or outdated OCR asset notice: {name}")
