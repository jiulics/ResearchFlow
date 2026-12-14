import csv
import io
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from researchflow.main import create_app

EXAMPLES = Path(__file__).resolve().parents[3] / "examples"
METRIC = "metrics/mAP50-95(B)"


@pytest.fixture
def database(tmp_path, monkeypatch):
    db = tmp_path / "private" / "runs.sqlite3"
    monkeypatch.setenv("RESEARCHFLOW_DB", str(db))
    monkeypatch.delenv("RESEARCHFLOW_WEB_DIR", raising=False)
    return db


@pytest.fixture
def client(database):
    with TestClient(create_app()) as client:
        yield client


def upload(client, data, filename="results.csv", name="实验 A", **fields):
    return client.post(
        "/api/runs",
        files={"file": (filename, data, "text/csv")},
        data={"name": name, **fields},
    )


def exported(response):
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.content.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_round_trip_with_restart(database):
    ids = []
    with TestClient(create_app()) as client:
        for name in ["augment", "baseline"]:
            data = (EXAMPLES / name / "results.csv").read_bytes()
            result = upload(
                client, data, name=name, dataset="Orchard-demo", seed="42", evaluation="验证集"
            )
            assert result.status_code == 201, result.text
            run = result.json()
            assert run["sha256"] == sha256(data).hexdigest()
            assert run["row_count"] == 100
            assert run["seed"] == 42
            assert run["metrics"][0] == METRIC
            assert "rows" not in run
            ids.append(run["id"])
    with TestClient(create_app()) as client:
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
        rows = exported(client.get("/api/export.csv", params={"run_id": ids, "metric": METRIC}))
        assert len(rows) == 200
        assert list(rows[0]) == [
            "run_id",
            "name",
            "dataset",
            "seed",
            "evaluation",
            "epoch",
            "metric",
            "value",
            "filename",
            "line",
            "column",
            "sha256",
        ]
        assert float(rows[73]["value"]) == 0.703
        assert rows[173]["line"] == "75"
        assert rows[173]["sha256"] == run["sha256"]
        assert rows[173]["evaluation"] == "验证集"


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
    rows = exported(
        client.get("/api/export.csv", params={"run_id": run["id"], "metric": "metrics/mAP_0.5"})
    )
    assert [(r["epoch"], r["value"]) for r in rows] == [("0", ""), ("3", "0.0"), ("9", "0.012")]
    assert rows[0]["seed"] == "0"
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT content FROM runs").fetchone()[0] == data


@pytest.mark.parametrize(
    "invalid",
    [
        b"",
        b"\xff\xfe",
        b"\x00",
        b"metric\na",
        b"epoch\n1",
        b"epoch,a",
        b"epoch,b\n-1,0",
        b"epoch,a\n1.1,2",
        b"epoch,a\n1,0\n1,0",
        b"epoch,a, a\n1,0,0",
        b"epoch,epoch\n1,1",
        b"epoch,a\n1,nonsense",
        b"epoch,a\n0,inf",
        b"epoch,a\n0,1e999",
        b"epoch,a\n0,1e-999",
        b"epoch,a,b\n1,0",
        b"epoch,a\n1,2,3",
        b"epoch,\n1,2",
        b'epoch,a\n1,"2',
        b"epoch,a\n1,NaN",
        b"epoch,a\n9007199254740992,2",
    ],
)
def test_invalid_import_is_atomic(client, invalid):
    r = upload(client, invalid)
    assert r.status_code == 422
    assert r.json()["detail"]
    assert client.get("/api/runs").json() == []


def test_size_limit(client):
    assert upload(client, b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    assert client.get("/api/runs").json() == []


def test_metadata_validation(client):
    for fields in [
        {"name": "   "},
        {"seed": "-1"},
        {"seed": "1.3"},
        {"seed": "9223372036854775808"},
    ]:
        assert upload(client, b"epoch,a\n0,1", **fields).status_code == 422
    assert client.get("/api/runs").json() == []


def test_deletion_and_missing_sources(client):
    id1 = upload(client, b"epoch,a\n1,0").json()["id"]
    id2 = upload(client, b"epoch,b\n1,0").json()["id"]
    api = f"/api/runs/{id1}"
    assert client.get(api + "/source?epoch=0&metric=a").status_code == 404
    assert client.get(api + "/source?epoch=1&metric=b").status_code == 404
    for ids in [[id1, id2], [id1, id1], [id1, id1, id1]]:
        assert client.get("/api/export.csv", params={"run_id": ids, "metric": "a"}).status_code in (
            404,
            422,
        )
    assert client.delete(api).status_code == 204
    assert client.delete(api).status_code == 404
    assert client.get(api).status_code == 404
    assert client.get(api + "/source?epoch=1&metric=a").status_code == 404
    assert [r["id"] for r in client.get("/api/runs").json()] == [id2]


def test_spreadsheet_escape(client):
    run = upload(
        client,
        b"epoch,@score\n1,-0.25",
        name=" =1+1",
        dataset="-x",
        evaluation="+cmd",
        filename="=file.csv",
    ).json()
    row = exported(client.get("/api/export.csv", params={"run_id": run["id"], "metric": "@score"}))[
        0
    ]
    for key in ("name", "dataset", "evaluation", "filename", "metric"):
        assert row[key].startswith("'"), key
    assert row["value"] == "-0.25"


def test_origin_and_host_guards(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/runs", headers={"Host": "example.org"}).status_code == 400
    for headers in [
        {"Origin": "https://example.org"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "http://127.0.0.1:9000", "Host": "127.0.0.1:8000"},
    ]:
        assert client.post("/api/runs", headers=headers).status_code == 403
        assert client.delete("/api/runs/1", headers=headers).status_code == 403
    for host in ("localhost:5173", "127.0.0.1:5173", "127.0.0.1:8000"):
        assert (
            client.delete(
                "/api/runs/1", headers={"Host": host, "Origin": "http://" + host}
            ).status_code
            == 404
        )


def test_static_mount_is_optional_and_api_takes_priority(database, monkeypatch, tmp_path):
    web = tmp_path / "dist"
    web.mkdir()
    (web / "index.html").write_text("hello")
    monkeypatch.setenv("RESEARCHFLOW_WEB_DIR", str(web))
    app = create_app()
    assert not database.exists()
    with TestClient(app) as client:
        assert client.get("/").text == "hello"
        assert client.get("/api/health").json()["status"] == "ok"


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


def test_no_reused_id_or_orphaned_rows(client, database):
    first = upload(client, b"epoch,a\n0,1").json()["id"]
    assert client.delete(f"/api/runs/{first}").status_code == 204
    second = upload(client, b"epoch,a\n1,1").json()["id"]
    assert second > first
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT run_id FROM observations").fetchall() == [(second,)]


def test_repeated_bad_import_does_not_change_other_runs(client):
    good = upload(client, b"epoch,a\n0,1").json()
    for data in [b"epoch,a\n0,2\n0,3", b"epoch,a\n0,5\n1,foo"]:
        assert upload(client, data).status_code == 422
    assert client.get("/api/runs").json() == [good]


def test_unsafe_paths_and_invalid_queries(client):
    assert upload(client, b"epoch,a\n1,2", filename="results.txt").status_code == 422
    assert client.get("/api/runs/99999999999999999999").status_code == 422
    assert client.get("/api/export.csv?run_id=99999999999999999999&metric=a").status_code == 422
    assert client.get("/api/export.csv?metric=a").status_code == 422
    assert client.get("/api/runs/1/source?metric=a&epoch=-1").status_code == 422
    assert client.get("/api/runs").json() == []
