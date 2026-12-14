"""Associate reviewed upstream texts only with the versions and assets they describe."""

from dataclasses import replace
from pathlib import Path

from .catalog import Component

SOURCES = Path(__file__).parent / "upstream"
SUPPLEMENTS = {
    ("cargo", "alloc-stdlib", "0.3.0", "BSD-3-Clause"): "alloc",
    ("cargo", "selectors", "0.41.0", "MPL-2.0"): "mozilla",
    ("cargo", "webview2-com", "0.39.1", "MIT"): "webview",
    ("cargo", "webview2-com-macros", "0.8.1", "MIT"): "webview",
    ("cargo", "webview2-com-sys", "0.39.1", "MIT"): "webview",
    ("npm", "@vue/devtools-api", "6.6.4", "MIT"): "vue",
    ("npm", "tr46", "0.0.3", "MIT"): "tr46",
}


def supplement(package: Component) -> Component:
    key = package.ecosystem, package.name, package.version, package.license
    if not package.files and key in SUPPLEMENTS:
        return replace(package, files=[SOURCES / f"{SUPPLEMENTS[key]}.txt"])
    return package
