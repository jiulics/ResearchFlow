"""Verify CSV content, missing values and spreadsheet-safe user text."""

import csv
import io

from httpx2 import Response

from .helpers import METRIC, upload


def exported(response: Response) -> list[dict[str, str]]:
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.content.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_comparison_long_table(sample_runs, client):
    ids = [run["id"] for run in sample_runs]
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
    assert rows[173]["sha256"] == sample_runs[1]["sha256"]
    assert rows[173]["evaluation"] == "验证集"


def test_missing_cells_vs_measured_zero(client):
    data = b"epoch,a\n9,1.2e-2\n0,NaN\n3,0"
    run = upload(client, data, seed="0").json()
    rows = exported(client.get("/api/export.csv", params={"run_id": run["id"], "metric": "a"}))
    assert [(r["epoch"], r["value"]) for r in rows] == [("0", ""), ("3", "0.0"), ("9", "0.012")]
    assert rows[0]["seed"] == "0"


def test_invalid_export_selection(client):
    first = upload(client, b"epoch,a\n1,0").json()["id"]
    second = upload(client, b"epoch,b\n1,0").json()["id"]
    assert (
        client.get("/api/export.csv", params={"run_id": [first, second], "metric": "a"}).status_code
        == 404
    )
    for ids in [[], [first, first], [first, first, first], [99999999999999999999]]:
        assert (
            client.get("/api/export.csv", params={"run_id": ids, "metric": "a"}).status_code == 422
        )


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
