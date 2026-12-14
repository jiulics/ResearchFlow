"""Associate reviewed upstream texts only with the versions and assets they describe."""

import hashlib
from collections.abc import Iterator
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
TRAINED_DATA = {
    "chi_sim": "b8a23f10c7de500891eb458a8adc9cc58ab7f242f08b7d149f5e9aea4ad5db7c",
    "eng": "45b4cb346724ac1774f1c36f42f182b887bcdb28ebe63e6fff90ac41f3fcff91",
}


def supplement(package: Component) -> Component:
    key = package.ecosystem, package.name, package.version, package.license
    if not package.files and key in SUPPLEMENTS:
        return replace(package, files=[SOURCES / f"{SUPPLEMENTS[key]}.txt"])
    return package


def ocr_assets(folder: Path) -> Iterator[Component]:
    # The language binaries and the npm wrappers have separate upstream declarations.
    for lang, digest in TRAINED_DATA.items():
        asset = folder / f"{lang}.traineddata.gz"
        with asset.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != digest:
                raise ValueError(f"Review the new OCR language file and its license: {asset.name}")
        yield Component("asset", asset.name, "4.0.0_best_int", "Apache-2.0", [SOURCES / "tess.txt"])
