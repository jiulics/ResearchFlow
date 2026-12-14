"""Round-trip Excel source locations with leading empty rows and missing metrics."""

from hashlib import sha256
from io import BytesIO

import pytest
from openpyxl import Workbook

from .helpers import upload


def book(rows) -> bytes:
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Validation"
    for row in rows:
        sheet.append(row)
    wb.create_sheet("Ignored").append(["hello"])
    stream = BytesIO()
    wb.save(stream)
    return stream.getvalue()


def test_excel_source(client):
    data = book([[], ["acc", "step", "loss"], [1, 2, 0], [], [0, 3, None]])
    response = upload(client, data, filename="results.xlsx")
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["metrics"] == ["acc", "loss"]
    assert run["sha256"] == sha256(data).hexdigest()
    path = f"/api/runs/{run['id']}"
    assert client.get(f"{path}/original").content == data
    source = client.get(f"{path}/source?epoch=2&metric=loss").json()
    assert (source["line"], source["column"], source["value"]) == (3, 3, 0)
    assert "Validation" in source["raw_header"]
    assert "C3" in source["raw_header"]
    missing = client.get(f"{path}/source?epoch=3&metric=loss").json()
    assert missing["value"] is None and missing["line"] == 5
    exported = client.get("/api/export.csv", params={"run_id": run["id"], "metric": "loss"})
    assert b"results.xlsx,5,3" in exported.content


@pytest.mark.parametrize(
    "body",
    [
        b"invalid",
        book([["score", "value"], [1, 2]]),
        book([["epoch", "score"], [0, "=12+12"]]),
        book([["epoch", "score"], [0, "bad"]]),
        book([["epoch", "score"], [0, 2], [0, 1]]),
        book([["epoch", "score"], [0, 2, 3]]),
    ],
)
def test_excel_rejects_invalid_records(client, body):
    assert upload(client, body, filename="invalid.xlsx").status_code == 422
    assert client.get("/api/runs").json() == []
