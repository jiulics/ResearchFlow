"""Run lifecycle, matching physical rows and columns, and source snapshots."""

import sqlite3
from contextlib import closing
from hashlib import sha256

from .helpers import EXAMPLES, METRIC, upload


def test_persistent_runs_and_sources_after_restart(sample_runs, client):

    for run in sample_runs:
        original = (EXAMPLES / run["name"] / "results.csv").read_bytes()
        assert run["sha256"] == sha256(original).hexdigest()
        assert run["row_count"] == 100
        assert run["seed"] == 42
        assert run["metrics"][0] == METRIC
        assert "rows" not in run
    ids = [run["id"] for run in sample_runs]
    assert [r["id"] for r in client.get("/api/runs").json()] == ids[::-1]
    for run_id, value in zip(ids, [0.7030, 0.5916], strict=True):
        run = client.get(f"/api/runs/{run_id}").json()
        row = run["rows"][73]
        assert (row["epoch"], row["line"], row["values"][METRIC]) == (74, 75, value)
        source = client.get(
            f"/api/runs/{run_id}/source", params={"epoch": 74, "metric": METRIC}
        ).json()
        assert source["column"] == 2 and source["line"] == 75
        assert source["sha256"] == run["sha256"]
        assert source["raw_value"] == f"{value:.4f}"
        assert source["raw_row"].startswith(f"74,{value:.4f},")


def test_legacy_whitespace_and_missing_values(client, database):
    data = (
        "\ufeff\r\n  train/box_loss, epoch , metrics/mAP_0.5 , val/obj_loss \r\n"
        "0.1, 9, 1.2e-2 , N/A\r\n\r\n"
        "NaN,0, ,null\r\n"
        '"0.2\n",3,0,1'
    ).encode()
    result = upload(client, data, filename="runs/exp1/results.csv", seed="0")
    assert result.status_code == 201, result.text
    run = result.json()
    assert run["filename"] == "results.csv"
    assert run["seed"] == 0 and run["dataset"] is None and run["evaluation"] is None
    assert run["metrics"] == ["train/box_loss", "metrics/mAP_0.5", "val/obj_loss"]
    api = f"/api/runs/{run['id']}"
    rows = client.get(api).json()["rows"]
    assert [r["line"] for r in rows] == [5, 6, 3]
    assert set(rows[0]["values"].values()) == {None}
    assert rows[1]["values"]["metrics/mAP_0.5"] == 0
    source = client.get(api + "/source", params={"epoch": 9, "metric": "metrics/mAP_0.5"}).json()
    assert source == {
        "line": 3,
        "column": 3,
        "metric": "metrics/mAP_0.5",
        "epoch": 9,
        "value": 0.012,
        "raw_row": "0.1, 9, 1.2e-2 , N/A",
        "raw_value": " 1.2e-2 ",
        "raw_header": "  train/box_loss, epoch , metrics/mAP_0.5 , val/obj_loss ",
        "filename": "results.csv",
        "sha256": sha256(data).hexdigest(),
    }
    source = client.get(api + "/source", params={"epoch": 0, "metric": "metrics/mAP_0.5"}).json()
    assert source["value"] is None and source["line"] == 5
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT content FROM runs").fetchone()[0] == data


def test_windows_filename_and_quoted_columns(client):
    value = b'epoch,"metrics/mAP @ 0.5,0.95",time\r\n3,".9",3.\r\n4,".85\r\n",4\r\n8,0e-90,6'
    run = upload(client, value, filename=r"C:\experiment\run1\results.csv").json()
    assert run["filename"] == "results.csv"
    assert run["seed"] is None
    api = f"/api/runs/{run['id']}"
    rows = client.get(api).json()["rows"]
    assert [r["line"] for r in rows] == [2, 3, 5]
    src = client.get(
        api + "/source", params={"metric": "metrics/mAP @ 0.5,0.95", "epoch": 4}
    ).json()
    assert src["raw_row"] == '4,".85\r\n",4'
    assert src["value"] == 0.85 and src["line"] == 3 and src["column"] == 2


def test_deletion_and_missing_sources(client):
    id1 = upload(client, b"epoch,a\n1,0").json()["id"]
    id2 = upload(client, b"epoch,b\n1,0").json()["id"]
    api = f"/api/runs/{id1}"
    assert client.get(api + "/source?epoch=0&metric=a").status_code == 404
    assert client.get(api + "/source?epoch=1&metric=b").status_code == 404
    assert client.delete(api).status_code == 204
    assert client.delete(api).status_code == 404
    assert client.get(api).status_code == 404
    assert client.get(api + "/source?epoch=1&metric=a").status_code == 404
    assert [r["id"] for r in client.get("/api/runs").json()] == [id2]


def test_no_reused_id_or_orphaned_rows(client, database):
    first = upload(client, b"epoch,a\n0,1").json()["id"]
    assert client.delete(f"/api/runs/{first}").status_code == 204
    second = upload(client, b"epoch,a\n1,1").json()["id"]
    assert second > first
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT run_id FROM observations").fetchall() == [(second,)]


def test_invalid_run_and_epoch(client):
    assert client.get("/api/runs/99999999999999999999").status_code == 422
    assert client.get("/api/runs/1/source?metric=a&epoch=-1").status_code == 422
