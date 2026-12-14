"""Keep installer, service, extension and package metadata on one release number."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = r"(?:0|[1-9]\d{0,8})(?:\.(?:0|[1-9]\d{0,8})){2}"
PACKAGE = r'^name = "researchflow"\r?\nversion = "'
MANIFEST = r'^  "version": "'
TARGETS = {
    "apps/api/pyproject.toml": PACKAGE,
    "apps/api/uv.lock": PACKAGE,
    "apps/api/researchflow/main.py": r'title="ResearchFlow", version="',
    "apps/desktop/src-tauri/Cargo.toml": PACKAGE,
    "apps/desktop/src-tauri/Cargo.lock": PACKAGE,
    "apps/desktop/src-tauri/tauri.conf.json": MANIFEST,
    "apps/extension/manifest.json": MANIFEST,
}
for module in ("web", "desktop"):
    named = rf'^\s*"name": "@researchflow/{module}",\r?\n\s*"version": "'
    TARGETS[f"apps/{module}/package.json"] = MANIFEST
    TARGETS[f"apps/{module}/package-lock.json"] = named


def fields(path: str, source: str) -> list[tuple[int, int, str]]:
    prefix = TARGETS[path]
    pattern = re.compile(rf'{prefix}({NUMBER})"', re.MULTILINE | re.ASCII)
    matches = [(m.start(1), m.end(1), m[1]) for m in pattern.finditer(source)]
    expected = 2 if path.endswith("package-lock.json") else 1
    if len(matches) != expected:
        raise ValueError(f"Expected {expected} application version field(s) in {path}")
    return matches


def prepare(root: Path, target: str | None):
    if target is not None and not re.fullmatch(NUMBER, target, re.ASCII):
        raise ValueError("Use a three-part numeric release, for example 0.5.0")
    found = {}
    pending = {}
    for relative in TARGETS:
        path = root / relative
        source = path.read_bytes().decode("utf-8")
        for start, end, current in reversed(fields(relative, source)):
            found.setdefault(current, set()).add(relative)
            if target and current != target:
                source = source[:start] + target + source[end:]
                pending[path] = source.encode()
    if len(found) != 1:
        detail = "\n".join(f"{v} in {', '.join(sorted(paths))}" for v, paths in found.items())
        raise ValueError("Release number mismatch\n" + detail)
    return next(iter(found)), pending


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", dest="target", metavar="VERSION", help="Update local files")
    args = parser.parse_args()
    current, pending = prepare(ROOT, args.target)
    for path, data in pending.items():
        path.write_bytes(data)
    if pending:
        print(f"Updated {len(pending)} files from {current} to {args.target}")
    version, _ = prepare(ROOT, None)
    print(f"ResearchFlow {version} matches across {len(TARGETS)} package and source files.")


if __name__ == "__main__":
    main()
