"""Summarize tracked source sizes and point reviewers to longer files."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_TYPES = {".rs", ".py", ".js", ".ts", ".vue", ".css", ".html", ".cmd", ".yml"}
REVIEW_LINES = 200


def source_sizes() -> list[tuple[int, str]]:
    listing = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    sizes = []
    for name in listing.decode().split("\0"):
        path = ROOT / name
        if path.suffix in SOURCE_TYPES and path.is_file():
            sizes.append((len(path.read_text(encoding="utf-8").splitlines()), name))
    return sorted(sizes, reverse=True)


def main() -> None:
    files = source_sizes()
    longer = [(count, name) for count, name in files if count > REVIEW_LINES]
    print(f"Source files: {len(files)}. Above {REVIEW_LINES} lines: {len(longer)}.")
    for count, name in longer:
        message = f"{count} lines. Review module responsibilities and function boundaries."
        prefix = f"::notice file={name}::" if os.getenv("GITHUB_ACTIONS") else f"{name} — "
        print(prefix + message)


if __name__ == "__main__":
    main()
