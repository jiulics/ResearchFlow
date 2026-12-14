"""Prepare the desktop redistribution notices from the current package inputs."""

from itertools import chain
from pathlib import Path

from .bundle import FOLDER, archive, verify_copy, write_bundle
from .catalog import cargo, npm, rust_library
from .python_packages import python_components
from .supplements import ocr_assets


def prepare(root: Path, service: Path, version: str, updater: bool) -> Path:
    tauri = root / "apps" / "desktop" / "src-tauri"
    report = root / "build" / "sidecar" / "researchflow-service" / "Analysis-00.toc"
    components = chain(
        python_components(report),
        npm(root / "apps" / "web"),
        cargo(tauri, updater),
        [rust_library()],
        ocr_assets(service.parent / "_internal" / "web" / "vendor" / "ocr"),
    )
    directory = service.parent / "_internal" / FOLDER
    write_bundle(root, directory, version, components)
    return directory


__all__ = ["archive", "prepare", "verify_copy"]
