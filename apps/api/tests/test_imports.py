"""Input validation and failure atomicity."""

import pytest

from .helpers import upload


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


def test_repeated_bad_import_does_not_change_other_runs(client):
    good = upload(client, b"epoch,a\n0,1").json()
    for data in [b"epoch,a\n0,2\n0,3", b"epoch,a\n0,5\n1,foo"]:
        assert upload(client, data).status_code == 422
    assert client.get("/api/runs").json() == [good]


def test_reject_wrong_file_type(client):
    assert upload(client, b"epoch,a\n1,2", filename="results.txt").status_code == 422
    assert client.get("/api/runs").json() == []
