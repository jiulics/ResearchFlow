"""Reusable typography should never change a figure's data processing or sources."""

from base64 import b64decode
from io import BytesIO

import pytest
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from researchflow.plots.fonts import choose

from .helpers import upload

ROOT = "/api/plots"
STYLES = ROOT + "/styles"
SINGLE = {
    "font_family": "serif",
    "width": 3.5,
    "height": 2.6,
    "font_size": 8,
    "line_width": 1.2,
    "palette": ["#35468c", "#287a6f"],
    "markers": True,
    "dpi": 150,
}


def test_named_style_lifecycle_keeps_published_versions_independent(client):
    assert client.get(STYLES).json() == []
    body = {"name": " 期刊单栏 ", "appearance": SINGLE}
    created = client.post(STYLES, json=body)
    assert created.status_code == 201
    style = created.json()
    assert style["name"] == "期刊单栏"
    assert style["appearance"]["font_family"] == "serif"
    assert client.post(STYLES, json=body).status_code == 409
    alternate = client.post(STYLES, json={**body, "name": "投影"}).json()
    path = f"{STYLES}/{style['id']}"
    assert client.put(path, json={**body, "name": "投影"}).status_code == 409
    updated = {"name": "期刊双栏", "appearance": {**SINGLE, "width": 7}}
    revised = client.put(path, json=updated).json()
    assert revised["id"] == style["id"] and revised["appearance"]["width"] == 7
    assert client.get(STYLES).json() == [revised, alternate]
    assert client.delete(path).status_code == 204
    assert client.get(STYLES).json() == [alternate]
    assert client.put(path, json=body).status_code == 404
    assert client.delete(path).status_code == 404


@pytest.mark.parametrize(
    "extra",
    [
        {"metric": "AP"},
        {"series": [{"id": 1}]},
        {"title": "copied title"},
        {"grouped": True},
        {"normalize": True},
        {"smoothing": 3},
        {"interval": "sem"},
        {"font_family": "unavailable"},
        {"height": 1},
        {"palette": ["invalid"]},
    ],
)
def test_style_rejects_non_visual_or_invalid_settings(client, extra):
    result = client.post(STYLES, json={"name": "Style", "appearance": {**SINGLE, **extra}})
    assert result.status_code == 422
    assert client.get(STYLES).json() == []


def test_windows_and_linux_font_fallback():
    windows = {"Times New Roman", "Microsoft YaHei", "SimSun", "STSong", "Arial", "DejaVu Sans"}
    linux = {"Liberation Serif", "Noto Sans CJK SC", "DejaVu Sans", "DejaVu Serif"}
    assert choose("auto", windows) == ["Microsoft YaHei", "DejaVu Sans"]
    assert choose("serif", windows) == ["Times New Roman", "STSong"]
    assert choose("serif", windows - {"STSong"}) == ["Times New Roman", "Microsoft YaHei"]
    assert choose("sans", windows) == ["Arial", "Microsoft YaHei"]
    assert choose("serif", linux) == ["Liberation Serif", "Noto Sans CJK SC"]
    assert choose("sans", linux) == ["DejaVu Sans", "Noto Sans CJK SC"]
    assert choose("serif", {"DejaVu Serif", "DejaVu Sans"}) == ["DejaVu Serif"]


@pytest.mark.parametrize("family", ["auto", "sans", "serif"])
def test_small_chinese_labels_are_visible_or_warned(family):
    from matplotlib.figure import Figure

    from researchflow.plots import fonts
    from researchflow.plots.models import Plot
    from researchflow.plots.statistics import Data

    plot = Plot(series=[{"id": 1}], metric="AP", title="基线", font_family=family)
    stack = fonts.families(plot)
    if len(stack) == 1:
        assert fonts.warnings(plot, Data([], [], []), stack)
        return
    for dpi in [96, 150, 300]:
        figure = Figure(figsize=(2, 1))
        figure.text(0.5, 0.7, "基线", ha="center", va="center", family=stack, fontsize=7)
        figure.text(0.5, 0.3, "增强", ha="center", va="center", family=stack, fontsize=8)
        output = BytesIO()
        figure.savefig(output, format="png", dpi=dpi)
        with Image.open(output) as image:
            gray = image.convert("L")
            for fraction in [0.3, 0.7]:
                region = (
                    dpi // 2,
                    int(dpi * (fraction - 0.15)),
                    3 * dpi // 2,
                    int(dpi * (fraction + 0.15)),
                )
                assert gray.crop(region).getextrema()[0] < 180, (stack, dpi, fraction)


def test_style_preview_and_exports_agree(client):
    run = upload(client, b"epoch,AP\n0,0.5\n1,0.8\n", name="Synthetic").json()
    style = client.post(STYLES, json={"name": "Journal", "appearance": SINGLE}).json()
    chart = {"series": [{"id": run["id"]}], "metric": "AP", "title": "Test", **style["appearance"]}
    preview = client.post(ROOT + "/preview", json=chart).json()
    if len(preview["fonts"]) > 1:
        chart["title"] = "实验 Test"
        preview = client.post(ROOT + "/preview", json=chart).json()

    def encoded(fmt):
        result = client.post(ROOT + "/export", json={**chart, "format": fmt})
        assert result.status_code == 200
        return result.content

    assert preview["fonts"]
    assert b64decode(preview["image"]) == encoded("svg")
    page = PdfReader(BytesIO(encoded("pdf"))).pages[0]
    assert float(page.mediabox.width) == 252
    assert float(page.mediabox.height) == pytest.approx(187.2)
    for fmt in ["png", "tiff"]:
        with Image.open(BytesIO(encoded(fmt))) as raster:
            assert raster.size == (525, 390)
    book = load_workbook(BytesIO(encoded("xlsx")), read_only=True)
    settings = dict(book["Settings"].values)
    assert settings["font_family"] == "serif"
    assert settings["resolved_fonts"] == " / ".join(preview["fonts"])
    saved = client.post(ROOT + "/saved", json={"name": "Freeze", "config": chart}).json()
    assert client.delete(f"{STYLES}/{style['id']}").status_code == 204
    recovered = client.get(f"{ROOT}/saved/{saved['id']}").json()
    assert recovered["config"]["font_family"] == "serif"
    assert recovered["sources"][0]["sha256"] == run["sha256"]
