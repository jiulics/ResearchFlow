"""Keep every workbench endpoint discoverable in the public integration guide."""

import re
from pathlib import Path

from researchflow.main import app

ENGINEERING = Path(__file__).resolve().parents[3] / "docs" / "engineering"


def test_documented_api_matches_registered_routes():
    guides = [ENGINEERING / "api.md", *ENGINEERING.glob("*-api.md")]
    tables = "\n".join(path.read_text("utf-8-sig") for path in guides)
    routes = re.findall(r"\|\s*([A-Z, ]+)\s*\|\s*`(/api/[^`]+)`\s*\|", tables)
    described = {(path, name.strip()) for methods, path in routes for name in methods.split(",")}
    registered = {
        (path, method.upper())
        for path, spec in app.openapi()["paths"].items()
        for method in spec
        if method in {"get", "put", "post", "delete", "patch", "options", "head", "trace"}
    }
    assert registered == described
