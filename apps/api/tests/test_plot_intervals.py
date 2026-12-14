"""Check uncertainty against analytical t quantiles and the observations in real CSV files."""

import math
from io import BytesIO

import pytest
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from researchflow import store
from researchflow.plots.intervals import t975
from researchflow.plots.models import Plot
from researchflow.plots.statistics import aggregate, read

from .helpers import METRIC, upload


@pytest.fixture
def grouped(client):
    series = []
    for seed, a, b, c in [(1, 0, 2, 1), (2, "", 4, 3), (3, "", "", 5)]:
        raw = f"epoch,score\n1,{a}\n2,{b}\n3,\n4,{c}\n".encode()
        run = upload(client, raw, seed=str(seed), dataset="demo", evaluation="same")
        assert run.status_code == 201
        series.append({"id": run.json()["id"], "group": "Repeated"})
    return {"metric": "score", "series": series, "grouped": True}


def test_t_critical_values():
    # NIST table 1.3.6.7.2, 0.975 column. df=1 and df=2 also have exact inverses.
    expected = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365]
    assert [round(t975(df), 3) for df in range(1, 8)] == expected
    assert t975(1) == pytest.approx(math.tan(0.475 * math.pi), abs=1e-12)
    assert t975(2) == pytest.approx(0.95 * math.sqrt(2 / (1 - 0.95**2)), abs=1e-12)


@pytest.mark.parametrize("kind", ["line", "bar", "scatter"])
@pytest.mark.parametrize("mode", ["sd", "sem", "ci95", "none"])
def test_intervals_match_preview_and_export(client, grouped, kind, mode):
    cfg = {**grouped, "kind": kind, "interval": mode}
    data = client.post("/api/plots/preview", json=cfg).json()["statistics"][0]
    se = 2 / math.sqrt(3)
    margin = 4.30265272974946 * se
    assert (data["n"], data["mean"], data["sd"]) == (3, 3, 2)
    assert data["sem"] == pytest.approx(se)
    assert data["ci95"] == pytest.approx([3 - margin, 3 + margin])
    expected = {"sd": 2, "sem": se, "ci95": margin, "none": None}[mode]
    assert data["half_width"] == pytest.approx(expected)
    result = client.post("/api/plots/export", json={**cfg, "format": "xlsx"})
    book = load_workbook(BytesIO(result.content))
    row = list(book["Statistics"].values)[-1]
    assert row[5:9] == pytest.approx([2, se, 3 - margin, 3 + margin])
    assert row[9] == pytest.approx(expected)
    assert dict(book["Settings"].values)["displayed_interval"] == mode


def test_missing_and_zero_are_distinct(grouped):
    plot = Plot(**grouped, interval="ci95")
    trace = aggregate(plot, read(plot)).traces[0]
    assert trace.counts == [1, 2, 0, 3]
    assert trace.means == [0, 3, None, 3]
    for i in (0, 2):
        band = trace.intervals[i]
        assert band.sd is band.sem is band.ci95 is band.half_width is None
    assert trace.intervals[1].half_width == pytest.approx(12.7062047361747)
    assert Plot(**grouped).interval == "sd"


def test_shared_seed_preserves_observations_without_fake_replication(client, sample_runs):
    settings = {
        "series": [{"id": s["id"], "group": "Shared"} for s in sample_runs],
        "metric": METRIC,
        "kind": "bar",
        "grouped": True,
        "summary": "epoch",
        "epoch": 74,
        "interval": "ci95",
    }
    result = client.post("/api/plots/preview", json=settings).json()
    row = result["statistics"][0]
    assert row["n"] == 2 and row["mean"] == pytest.approx((0.7030 + 0.5916) / 2)
    assert row["inference"] == "duplicate_seed"
    assert row["sd"] == pytest.approx((0.7030 - 0.5916) / math.sqrt(2))
    assert row["ci95"] is row["sem"] is row["half_width"] is None
    assert any("种子" in msg for msg in result["warnings"])


@pytest.mark.parametrize("mode", ["sd", "ci95"])
def test_exported_preset_sizes(client, grouped, mode):
    cfg = {**grouped, "kind": "bar", "interval": mode, "width": 3.5, "height": 2.6, "dpi": 300}
    for fmt in ("png", "tiff", "svg", "pdf"):
        response = client.post("/api/plots/export", json={**cfg, "format": fmt})
        assert response.status_code == 200
        stream = BytesIO(response.content)
        if fmt in ("png", "tiff"):
            with Image.open(stream) as image:
                assert image.size == (1050, 780)
                assert image.info["dpi"][0] == pytest.approx(300, abs=0.1)
        elif fmt == "svg":
            assert b'width="252pt" height="187.2pt"' in response.content
            assert (b"95% CI" if mode == "ci95" else b"SD") in response.content
        else:
            box = PdfReader(stream).pages[0].mediabox
            assert (float(box.width), float(box.height)) == pytest.approx((252, 187.2))


def test_group_settings_persist(client, grouped):
    url = "/api/plots/saved"
    for config, expected in [(grouped, "sd"), ({**grouped, "interval": "sem"}, "sem")]:
        saved = client.post(url, json={"name": "Paper", "config": config}).json()
        assert client.get(f"{url}/{saved['id']}").json()["config"]["interval"] == expected
    bad = client.post("/api/plots/preview", json={**grouped, "interval": "normal"})
    assert bad.status_code == 422


def test_legacy_saved_config_preserves_original_image(client, grouped):
    saved = client.post("/api/plots/saved", json={"name": "Old", "config": grouped}).json()
    address = f"/api/plots/saved/{saved['id']}"
    original = client.get(address + "/image").content
    with store.database() as db:
        db.execute("UPDATE saved_plots SET config=json_remove(config,'$.interval')")
    recovered = client.get(address).json()
    assert recovered["config"]["interval"] == "sd"
    assert client.get(address + "/image").content == original


def test_duplicate_file_is_not_independent_but_equal_scores_can_be(client):
    series = []
    for seed, first in [(1, 1), (2, 1), (3, 9)]:
        raw = f"epoch,score\n1,{first}\n2,0\n".encode()
        run = upload(client, raw, seed=str(seed)).json()
        series.append({"id": run["id"], "group": "A"})
    params = {"metric": "score", "grouped": True, "interval": "ci95"}

    def latest(pair):
        cfg = {**params, "series": pair}
        return client.post("/api/plots/preview", json=cfg).json()["statistics"][0]

    duplicate = latest(series[:2])
    assert duplicate["inference"] == "duplicate_file"
    assert duplicate["ci95"] is duplicate["sem"] is None
    equal = latest(series[1:])
    assert equal["ci95"] == [0, 0]
    assert equal["half_width"] == equal["sd"] == equal["sem"] == 0
