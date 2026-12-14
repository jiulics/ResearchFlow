"""Equal-cost comparison is an explicit choice with independent time and metric sources."""

import csv
from io import StringIO

import pytest

from .helpers import upload

BASE = "/api/export.csv?metric=loss&run_id=1"
FLAT = b"epoch,time,loss\n0,0,3\n1,500,2\n2,500,\n3,1500,0\n"
JSON = b'{"step":3,"time":0.1,"loss":9}\n{"step":4,"loss":1,"time":1.1}\n'


def test_exact_decimal_budget_never_moves_to_a_neighboring_epoch(client):
    upload(client, b"epoch,time,loss\n0,0,5\n1,0.13,3\n2,0.13000000000000003,2\n3,0.25,0\n")
    upload(client, b"epoch,time,loss\n5,7800,1\n")
    response = client.get(BASE + "&run_id=2&time_unit=min&time_unit=ms&budget_seconds=7.8")
    assert response.status_code == 200
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert rows[1]["time_seconds"] == rows[4]["time_seconds"] == "7.8"
    assert [r["epoch"] for r in rows if r["selected_at_budget"] == "1"] == ["1", "5"]
    assert float(rows[2]["time_seconds"]) > 7.8


def test_budget_retains_every_record_and_marks_only_the_latest_at_or_before(client):
    assert upload(client, FLAT).status_code == 201
    assert upload(client, JSON, filename="fit.jsonl").status_code == 201
    url = BASE + "&run_id=2&time_unit=ms&time_unit=s&budget_seconds=0.8"
    response = client.get(url)
    assert response.status_code == 200, response.text
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert len(rows) == 6
    chosen = [row for row in rows if row["selected_at_budget"] == "1"]
    assert [(row["epoch"], row["value"]) for row in chosen] == [("2", ""), ("3", "9.0")]
    assert [float(row["time_seconds"]) for row in chosen] == [0.5, 0.1]
    assert [row["time_unit"] for row in chosen] == ["ms", "s"]
    for row in rows:
        assert float(row["budget_seconds"]) == 0.8
        for metric, prefix in [("loss", ""), ("time", "time_")]:
            source = client.get(
                f"/api/runs/{row['run_id']}/source?epoch={row['epoch']}&metric={metric}"
            ).json()
            assert str(source["line"]) == row[prefix + "line"]
            assert str(source["column"]) == row[prefix + "column"]
            assert source["sha256"] == row["sha256"]


@pytest.mark.parametrize("unit,budget", [("s", 500), ("ms", 0.5), ("min", 30000), ("h", 1800000)])
def test_unit_conversions_and_ties(client, unit, budget):
    assert upload(client, FLAT).status_code == 201
    response = client.get(f"{BASE}&time_unit={unit}&budget_seconds={budget}")
    assert response.status_code == 200
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert [r["selected_at_budget"] for r in rows] == ["0", "0", "1", "0"]


@pytest.mark.parametrize(
    "source",
    [
        b"epoch,loss\n0,1\n",
        b"epoch,time,loss\n0,0,2\n1,,1\n",
        b"epoch,time,loss\n0,-1,2\n1,0,1\n",
        b"epoch,time,loss\n0,1,2\n1,0,1\n",
    ],
)
def test_disallow_incomplete_or_backwards_time_only_for_budget_mode(client, source):
    assert upload(client, source).status_code == 201
    assert client.get(BASE).status_code == 200
    assert client.get(BASE + "&time_unit=s&budget_seconds=0").status_code == 422


def test_budget_must_be_inside_each_timeline_and_have_explicit_units(client):
    upload(client, FLAT)
    upload(client, b"epoch,time,loss\n0,2,3\n1,3,2\n")
    for params in [
        "&time_unit=s",
        "&budget_seconds=0",
        "&time_unit=ticks&budget_seconds=0",
        "&time_unit=s&budget_seconds=inf",
        "&time_unit=ms&budget_seconds=2",
        "&run_id=2&time_unit=s&budget_seconds=2",
        "&run_id=2&time_unit=ms&time_unit=s&budget_seconds=1",
        "&run_id=2&time_unit=ms&time_unit=s&budget_seconds=2",
    ]:
        assert client.get(BASE + params).status_code == 422
