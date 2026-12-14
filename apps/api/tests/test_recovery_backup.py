"""Training state and existing receipts survive both startup upgrades and portable restores."""

import sqlite3
from contextlib import closing

import pytest

from researchflow.migrations import CURRENT
from researchflow.remote import store

from .recovery_peer import check, detach, missing
from .recovery_peer import host as host
from .test_backup_import import PREVIEW, RESTORE, confirmation, export, upload
from .test_remote import JOBS
from .test_upgrade_v6 import LEGACY


def test_reconnect_after_v5_migration_and_restore_without_launch(client, database, host):
    original = check(client, host)
    with closing(sqlite3.connect(database)) as db:
        db.executescript(LEGACY)
    connections = host.connections
    assert client.get(JOBS).json() == [original]
    with store.records() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
    snapshot = client.get("/api/backups").json()[0]
    assert host.connections == connections
    missing(client, host)
    assert detach(client, host).json()["state"] == "detached"
    before = host.connections
    assert client.post("/api/backups/" + snapshot["name"] + "/restore").is_success
    assert client.get(JOBS).json() == [original]
    assert host.connections == before
    assert missing(client, host)["events"][:-1] == original["events"]
    assert not any(command.startswith("systemd-run") for command in host.calls)


@pytest.mark.parametrize("state", ["missing", "detached"])
def test_portable_restore_preserves_unresolved_state_and_result_links(client, host, state):
    assert client.post(host.url + "/results", json={"path": "results.csv"}).is_success
    job = missing(client, host)
    if state == "detached":
        job = detach(client, host).json()
    files = upload(export(client))
    if state == "missing":
        host.reply = None
        assert check(client, host)["state"] == "running"
    else:
        assert client.delete("/api/servers/1").is_success
    before = host.connections
    preview = client.post(PREVIEW, files=files)
    assert preview.is_success, preview.text
    restored = client.post(RESTORE, files=files, data=confirmation(preview.json()))
    assert restored.is_success, restored.text
    assert client.get(JOBS).json() == [job]
    assert (
        client.get("/api/runs/1/source?epoch=0&metric=AP").json()["sha256"]
        == job["results"][0]["sha256"]
    )
    assert host.connections == before
