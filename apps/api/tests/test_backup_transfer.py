"""Large workspace recovery uses bounded chunks and a verified one-use local copy."""

from hashlib import sha256

import pytest

from .test_backup_import import export

URL = "/api/backups/transfers"


def transfer(client, data):
    response = client.post(URL, json={"size": len(data)})
    assert response.status_code == 201, response.text
    return f"{URL}/{response.json()['id']}"


def send_file(client, path, data, size=65536):
    for start in range(0, len(data), size):
        response = client.put(f"{path}/chunks?offset={start}", content=data[start : start + size])
        assert response.is_success, response.text
        assert response.json()["received"] == min(start + size, len(data))


def restore(client, path, digest):
    return client.post(path + "/restore", json={"sha256": digest, "confirmed": "restore"})


def test_sealed_transfer_round_trip_and_original_restore_point(client, sample_runs):
    content = export(client)
    original = client.get("/api/runs").json()
    path = transfer(client, content)
    assert client.post(path + "/preview").status_code == 409
    assert client.put(path + "/chunks?offset=1", content=b"x").status_code == 409
    send_file(client, path, content)
    assert client.put(path + "/chunks?offset=0", content=content[:3]).status_code == 409
    info = client.post(path + "/preview").json()
    assert info["sha256"] == sha256(content).hexdigest()
    assert info["counts"]["runs"] == 2
    assert client.delete("/api/runs/1").is_success
    assert client.post(path + "/restore", json={"sha256": info["sha256"]}).status_code == 422
    assert len(client.get("/api/runs").json()) == 1
    result = restore(client, path, info["sha256"])
    assert result.is_success, result.text
    assert result.json()["previous"]["name"].startswith("restore-")
    assert client.get("/api/runs").json() == original
    assert restore(client, path, info["sha256"]).status_code == 410


@pytest.mark.parametrize("fault", ["digest", "prepared", "scope"])
def test_unconfirmed_or_changed_copy_cannot_replace_a_workspace(
    client, monkeypatch, tmp_path, fault
):
    data = export(client)
    path = transfer(client, data)
    send_file(client, path, data)
    digest = client.post(path + "/preview").json()["sha256"]
    client.post("/api/projects", json={"name": "Keep me"})
    if fault == "scope":
        with monkeypatch.context() as patch:
            patch.setenv("RESEARCHFLOW_DB", str(tmp_path / "other.sqlite3"))
            assert restore(client, path, digest).status_code == 410
    else:
        if fault == "digest":
            digest = "0" * 64
        else:
            item = client.app.state.transfers.pending[path.split("/")[-1]]
            with item.prepared.open("ab") as file:
                file.write(b"tampered")
        assert restore(client, path, digest).status_code == 409
    assert client.get("/api/projects/1").json()["name"] == "Keep me"


def test_invalid_cancelled_or_abandoned_upload(client, database, monkeypatch):
    path = transfer(client, b"broken")
    send_file(client, path, b"broken")
    assert client.post(path + "/preview").status_code == 422
    assert not client.app.state.transfers.pending
    path = transfer(client, b"data")
    assert client.delete(path).status_code == 204
    assert client.post(path + "/preview").status_code == 410
    path = transfer(client, b"data")
    pool = client.app.state.transfers
    item = pool.pending[path.split("/")[-1]]
    item.expires = 0
    assert client.post(path + "/preview").status_code == 410
    assert not item.source.parent.exists()
    assert not database.exists()


def test_transfer_limits_and_overshoot(client):
    assert client.post(URL, json={"size": 0}).status_code == 422
    assert client.post(URL, json={"size": 9 * 1024**3}).status_code == 422
    path = transfer(client, b"hi")
    assert client.put(path + "/chunks?offset=0", content=b"hello").status_code == 413
    assert client.put(path + "/chunks?offset=0", content=b"").status_code == 422
    assert client.delete(path).status_code == 204
