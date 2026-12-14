"""Map the modules and DLLs in the current PyInstaller analysis back to wheel metadata."""

import ast
import platform
import sys
from collections.abc import Iterator
from importlib.metadata import Distribution, distributions
from pathlib import Path

from .catalog import LEGAL, Component


def frozen_files(analysis: Path) -> set[Path]:
    groups = ast.literal_eval(analysis.read_text("utf-8"))
    paths = {
        Path(record[1])
        for group in groups
        if isinstance(group, list)
        for record in group
        if isinstance(record, tuple) and len(record) == 3 and isinstance(record[1], str)
    }
    if not any(path.name == "sidecar.py" for path in paths):
        raise ValueError("Expected the PyInstaller analysis for the desktop sidecar")
    return paths


def license_name(distribution: Distribution) -> str:
    meta = distribution.metadata
    if expression := meta.get("License-Expression"):
        return expression
    label = meta.get("License", "")
    if label and len(label) <= 120 and "\n" not in label and label != "UNKNOWN":
        return label
    classifiers = [c for c in meta.get_all("Classifier", []) if c.startswith("License ::")]
    return " OR ".join(c.split(" :: ")[-1] for c in classifiers)


def python_components(analysis: Path) -> Iterator[Component]:
    sources = frozen_files(analysis)
    files = list(Path(sys.base_prefix).glob("LICENSE*"))
    yield Component("python", "CPython", platform.python_version(), "PSF-2.0", files)
    found = set()
    for dist in distributions():
        entries = dist.files or []
        if not any(item.locate() in sources for item in entries):
            continue
        found.add(dist.name.lower())
        texts = [
            item.locate()
            for item in entries
            if LEGAL.match(item.name) or "licenses" in item.parts or "licences" in item.parts
        ]
        yield Component("python", dist.name, dist.version, license_name(dist), texts)
    if not {"fastapi", "pyinstaller", "numpy"} <= found:
        raise ValueError("Recreate the sidecar in the current packaging environment")
