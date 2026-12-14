"""Validate grouped values, gaps, image dimensions, native export signatures and raw cells."""

from base64 import b64decode
from io import BytesIO

import pytest
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from .helpers import upload


@pytest.fixture()
def chart(client):
    ids = []
    for i in range(8):
        data = f"epoch,score\n0,0\n1,{i}\n3,{i + 1 if i % 2 == 0 else ''}\n".encode()
        run = upload(
            client, data, name=f"run {i}", seed=str(i), dataset="test", evaluation="v1"
        ).json()
        ids.append({"id": run["id"], "group": "A" if i < 4 else "B"})
    return {
        "series": ids,
        "metric": "score",
        "width": 6,
        "height": 4,
        "dpi": 150,
        "title": "Scores",
    }


def test_eight_run_preview_and_sd(client, chart):
    response = client.post("/api/plots/preview", json=chart)
    assert response.status_code == 200, response.text
    result = response.json()
    assert b"<svg" in b64decode(result["image"])
    assert len(result["statistics"]) == 8
    assert result["statistics"][1]["step"] == 1
    assert result["statistics"][1]["sd"] is None
    grouped = client.post("/api/plots/preview", json={**chart, "grouped": True}).json()[
        "statistics"
    ]
    assert [item["n"] for item in grouped] == [2, 2]
    assert [item["mean"] for item in grouped] == [2, 6]
    assert grouped[0]["sd"] == pytest.approx(2**0.5)


def test_bar_reduces_per_run_before_grouping(client, chart):
    body = {**chart, "kind": "bar", "grouped": True, "summary": "mean"}
    result = client.post("/api/plots/preview", json=body)
    assert result.status_code == 200, result.text
    a = result.json()["statistics"][0]
    assert a["n"] == 4 and a["step"] is None
    assert a["mean"] == pytest.approx((1 / 3 + 1 / 2 + 5 / 3 + 3 / 2) / 4)
    summary = client.post("/api/plots/preview", json={**body, "summary": "epoch", "epoch": 0})
    assert summary.json()["statistics"][0]["mean"] == 0


@pytest.mark.parametrize("fmt", ["svg", "png", "tiff", "pdf", "xlsx"])
def test_plot_exports(client, chart, fmt):
    config = {**chart, "format": fmt, "grouped": True}
    response = client.post("/api/plots/export", json=config)
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith("." + fmt + '"')
    stream = BytesIO(response.content)
    if fmt in ("png", "tiff"):
        with Image.open(stream) as image:
            image.load()
            assert image.size == (900, 600)
            assert image.format == fmt.upper()
            assert image.info["dpi"][0] == pytest.approx(150, abs=0.1)
            assert image.convert("L").getextrema()[0] < 100
    elif fmt == "svg":
        assert b"<svg" in response.content and b"<path" in response.content
    elif fmt == "pdf":
        reader = PdfReader(stream)
        assert len(reader.pages) == 1 and float(reader.pages[0].mediabox.width) == 432
    else:
        book = load_workbook(stream)
        assert book["Statistics"]["D4"].value == 2
        assert book["Statistics"]["E4"].value == 2
        assert book["Observations"].max_row == 25
        assert book["Observations"]["K2"].value == 0
        assert len(book["Observations"]["H2"].value) == 64


def test_invalid_requests(client, chart):
    for override in [
        {"series": []},
        {"series": chart["series"] + [{"id": 9}]},
        {"series": [chart["series"][0]] * 2},
        {"metric": "undefined"},
        {"kind": "bar", "summary": "epoch"},
        {"kind": "bar", "summary": "epoch", "epoch": 30},
        {"palette": ["not-a-color"]},
        {"dpi": 99999},
    ]:
        assert client.post("/api/plots/preview", json={**chart, **override}).status_code == 422


def test_versioned_figures_keep_images_after_run_deletion(client, chart):
    address = "/api/plots/saved"
    assert client.get(address).json() == []
    chart["grouped"] = True
    one = client.post(address, json={"name": "Scores", "config": chart})
    assert one.status_code == 201, one.text
    first = one.json()
    assert first["sources"][0]["n"] == 3
    assert first["sources"][1]["n"] == 2
    assert len(first["sources"][1]["sha256"]) == 64
    assert first["version"] == 1 and first["config"]["grouped"]
    original = client.get(f"{address}/{first['id']}/image")
    assert original.headers["content-type"] == "image/png"
    with Image.open(BytesIO(original.content)) as image:
        image.load()
        assert image.size == (900, 600)
    chart.update(smoothing=3, kind="scatter")
    second = client.post(address, json={"name": "Scores", "config": chart}).json()
    assert second["version"] == 2 and second["config"]["smoothing"] == 3
    run_id = chart["series"][0]["id"]
    assert client.delete(f"/api/runs/{run_id}").is_success
    assert client.get(address).json() == [second, first]
    assert client.get(f"{address}/{first['id']}").json() == first
    assert client.get(f"{address}/{first['id']}/image").content == original.content
    assert client.get(f"{address}/999/image").status_code == 404


def test_scatter_and_provenance(client, chart):
    config = {**chart, "kind": "scatter", "normalize": True, "smoothing": 2}
    result = client.post("/api/plots/preview", json=config).json()
    assert 0 < result["scale"]["left"] < result["scale"]["right"] < 1
    assert result["statistics"][2]["members"][0]["step"] == 3
    run_id = chart["series"][2]["id"]
    rows = client.post(f"/api/plots/trace?run_id={run_id}", json=config).json()
    assert rows[1]["raw"] == 2
    assert rows[1]["processed"] == pytest.approx(1 / 3)
    assert rows[2] == {"epoch": 3, "raw": 3, "processed": 1}
    assert client.post("/api/plots/trace?run_id=99", json=config).status_code == 422
    file = client.post("/api/plots/export", json={**config, "format": "xlsx"})
    book = load_workbook(BytesIO(file.content))
    assert book["Observations"]["K9"].value == 2
    assert book["Observations"]["L9"].value == pytest.approx(1 / 3)
    assert dict(book["Settings"].values)["smoothing"] == "2"


def test_smoothing_preserves_missing_values(client):
    run = upload(client, b"epoch,score\n0,3\n1,\n2,9\n3,15\n", name="A").json()
    cfg = {"series": [{"id": run["id"]}], "metric": "score", "smoothing": 3}
    rows = client.post(f"/api/plots/trace?run_id={run['id']}", json=cfg).json()
    assert [r["processed"] for r in rows] == [3, None, 9, 12]
    same = upload(client, b"epoch,score\n0,3\n1,3\n", name="B").json()
    cfg.update(normalize=True, series=[{"id": same["id"]}])
    assert client.post("/api/plots/preview", json=cfg).status_code == 422


def test_grouped_box_quartiles(client, chart):
    cfg = {**chart, "kind": "box", "summary": "epoch", "epoch": 1, "grouped": True}
    result = client.post("/api/plots/preview", json=cfg)
    assert result.status_code == 200, result.text
    first = result.json()["statistics"][0]
    assert first["quartiles"] == [0.75, 1.5, 2.25]
    assert first["n"] == 4 and first["step"] == 1
    book = client.post("/api/plots/export", json={**cfg, "format": "xlsx"})
    assert load_workbook(BytesIO(book.content))["Quartiles"]["C2"].value == 1.5


def test_heatmap_sparse_coordinates(client, chart):
    cfg = {**chart, "kind": "heatmap", "grouped": True}
    result = client.post("/api/plots/preview", json=cfg)
    assert result.status_code == 200, result.text
    preview = result.json()
    assert preview["scale"]["steps"] == [0, 1, 3]
    assert preview["scale"]["top"] < preview["scale"]["bottom"]
    assert preview["statistics"][0]["n"] == 2
    sparse = client.post("/api/plots/export", json={**cfg, "grouped": False, "format": "png"})
    with Image.open(BytesIO(sparse.content)) as img:
        img.load()
        assert img.size == (900, 600)
