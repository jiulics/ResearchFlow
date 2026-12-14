"""Infer across like-for-like runs contributing to each point, preserving all source records."""

import json
from io import BytesIO
from math import sqrt

import pytest
from openpyxl import load_workbook

from researchflow import store

from .helpers import upload

META = {"fold": 0, "link_seed": 6, "resampling_seed": 7}


def add(client, seed, rows, group="A", dataset="D", evaluation="val", **meta):
    data = "epoch,score\n" + "".join(f"{step},{value}\n" for step, value in rows)
    response = upload(
        client,
        data.encode(),
        dataset=dataset,
        evaluation=evaluation,
        seed=str(seed) if seed is not None else "",
    )
    response.raise_for_status()
    key = response.json()["id"]
    if meta:
        client.put(f"/api/experiment-details/{key}", json=meta).raise_for_status()
    return {"id": key, "group": group}


def plot(*series, **options):
    return {"series": series, "grouped": True, "metric": "score", "interval": "ci95", **options}


def preview(client, cfg):
    result = client.post("/api/plots/preview", json=cfg)
    assert result.is_success, result.text[:300]
    return result.json()


def sheets(client, cfg):
    result = client.post("/api/plots/export", json=cfg | {"format": "xlsx"})
    assert result.is_success
    raw = load_workbook(BytesIO(result.content))

    def records(name):
        header, *rows = raw[name].values
        return [dict(zip(header, row, strict=True)) for row in rows]

    return records("Statistics"), records("Observations")


@pytest.mark.parametrize(
    "field,label",
    [
        ("dataset", "数据集"),
        ("evaluation", "评估设置"),
        ("fold", "折次"),
        ("link_seed", "链路种子"),
        ("resampling_seed", "重采样种子"),
    ],
)
@pytest.mark.parametrize("missing", [False, True])
def test_conflict_or_incomplete_condition_blocks_only_inference(client, field, label, missing):
    a = add(client, 0, [(1, 0)], **META)
    value = "" if field in {"dataset", "evaluation"} else None
    if not missing:
        value = "test" if field in {"dataset", "evaluation"} else 9
    b = add(client, 1, [(1, 4)], **(META | {field: value}))
    result = preview(client, plot(a, b))
    (row,) = result["statistics"]
    assert row["n"] == 2 and row["mean"] == 2 and row["sd"] == pytest.approx(sqrt(8))
    assert row["inference"] == "mixed_conditions"
    assert row["sem"] is row["ci95"] is row["half_width"] is None
    assert any(label in text for text in row["reasons"])
    assert any(label in text for text in result["warnings"])
    assert [m["included"] for m in row["members"]] == [True, True]
    assert row["members"][1][field] == (None if missing else value)


def test_only_same_group_observations_at_this_epoch_affect_the_interval(client):
    a = add(client, 1, [(1, 0), (2, 1)], fold=0)
    b = add(client, 2, [(1, 2), (2, 3)], fold=0)
    c = add(client, 3, [(1, 4), (2, "")], fold=1)
    d = add(client, 4, [(1, 5), (2, 7)], group="B", fold=2)
    e = add(client, 5, [(1, 6), (2, 8)], group="B", fold=2)
    cfg = plot(a, b, c, d, e)
    result = preview(client, cfg)
    first, second = result["statistics"]
    assert first["n"] == 2 and first["step"] == 2 and first["sem"] == 1
    assert first["reasons"] == [] and first["inference"] == "assumed_independent"
    assert [m["included"] for m in first["members"]] == [True, True, False]
    assert second["sem"] == 0.5 and second["reasons"] == []
    stats, raw = sheets(client, cfg)
    assert stats[0]["inference"] == "mixed_conditions" and "折次" in stats[0]["reasons"]
    assert json.loads(stats[0]["fold"]) == [0, 0, 1]
    assert json.loads(stats[1]["run_ids"]) == [a["id"], b["id"]]
    assert json.loads(stats[1]["link_seed"]) == [None, None]
    assert stats[0]["ci95_lower"] is stats[0]["display_half_width"] is None
    assert stats[1]["standard_error"] == 1 and stats[1]["display_half_width"] > 0
    assert [r["fold"] for r in raw] == [0, 0, 0, 0, 1, 1, 2, 2, 2, 2]
    assert "折次" in raw[0]["reasons"] and raw[5]["included"] is False


def test_repeated_seed_missing_seed_and_mixed_conditions_keep_all_reasons(client):
    cfg = plot(
        add(client, 5, [(1, 1)], fold=1),
        add(client, 5, [(1, 3)], fold=2),
        add(client, None, [(1, 5)], fold=1),
        interval="sd",
        kind="bar",
    )
    row = preview(client, cfg)["statistics"][0]
    assert row["sd"] == row["half_width"] == 2 and row["mean"] == 3
    assert row["inference"] == "duplicate_seed" and row["sem"] is row["ci95"] is None
    reasons = " ".join(row["reasons"])
    assert all(item in reasons for item in ("训练种子重复", "未记录", "折次"))


def test_last_observed_epochs_are_explicit_and_preserve_the_reduction(client):
    a = add(client, 1, [(1, 0), (4, 1), (8, "")])
    b = add(client, 2, [(1, 0), (7, 3)])
    cfg = plot(a, b, kind="bar", summary="last")
    result = preview(client, cfg)
    row = result["statistics"][0]
    assert row["epoch_range"] == [4, 7] and row["sem"] == 1 and row["mean"] == 2
    assert [m["step"] for m in row["members"]] == [4, 7]
    assert any("最后有效" in s and "4" in s and "7" in s for s in result["warnings"])
    stats, raw = sheets(client, cfg)
    assert (stats[0]["epoch_min"], stats[0]["epoch_max"]) == (4, 7)
    assert [r["epoch"] for r in raw if r["included"]] == [4, 7]
    single = preview(client, cfg | {"summary": "epoch", "epoch": 4})["statistics"][0]
    assert single["n"] == 1 and single["epoch_range"] is None and single["ci95"] is None
    assert [m["included"] for m in single["members"]] == [True, False]


def test_plot_snapshot_keeps_conditions_and_old_snapshots_have_no_invented_values(client):
    a = add(client, 0, [(1, 0)], **META)
    b = add(client, 1, [(2, 1)], **(META | {"link_seed": 0}))
    cfg = plot(a, b, kind="bar")
    where = "/api/plots/saved"
    saved = client.post(where, json={"name": "Metadata", "config": cfg}).json()
    key = saved["id"]
    src = saved["sources"][0]
    assert all(src[k] == value for k, value in META.items())
    assert src["epoch_range"] == [1, 2] and any("链路种子" in s for s in src["reasons"])
    client.put(f"/api/experiment-details/{a['id']}", json={"fold": 19}).raise_for_status()
    client.delete(f"/api/runs/{b['id']}").raise_for_status()
    assert client.get(f"{where}/{key}").json() == saved
    original = client.get(f"{where}/{key}/image").content
    legacy = [
        {k: v for k, v in s.items() if k not in {*META, "epoch_range", "reasons"}}
        for s in saved["sources"]
    ]
    with store.database() as db:
        db.execute("UPDATE saved_plots SET sources=? WHERE id=?", (json.dumps(legacy), key))
    old = client.get(f"{where}/{key}").json()["sources"][0]
    assert old["reasons"] == [] and old["epoch_range"] is None
    assert all(old[k] is None for k in META)
    assert client.get(f"{where}/{key}/image").content == original


def test_unrecorded_fields_are_not_evidence_of_different_conditions(client):
    runs = [
        add(client, seed, [(0, i)], dataset="", evaluation="") for i, seed in enumerate([0, None])
    ]
    cfg = plot(*runs, kind="bar")
    row = preview(client, cfg)["statistics"][0]
    assert row["inference"] == "unverified_seed"
    assert row["epoch_range"] == [0, 0] and row["sem"] == 0.5
    assert "数据集未记录" in row["reasons"] and "评估设置未记录" in row["reasons"]
    assert row["members"][0]["seed"] == 0 and row["members"][1]["seed"] is None
    assert all(m[field] is None for m in row["members"] for field in META)


def test_long_evaluation_settings_never_end_as_truncated_json(client):
    text = "x" * 4096
    runs = [add(client, i, [(0, i)], evaluation=text) for i in range(8)]
    stats, raw = sheets(client, plot(*runs))
    references = json.loads(stats[0]["evaluation"])
    assert references == {"column": "Observations.evaluation", "run_ids": [s["id"] for s in runs]}
    assert [row["evaluation"] for row in raw] == [text] * 8
