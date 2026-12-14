"""Verify read-only observation over authenticated ephemeral SSH on loopback."""

import stat

import asyncssh
import pytest

from researchflow.remote import watch_store
from researchflow.remote.watch_reader import COMMAND

from .remote_loopback import Peer
from .remote_watch_peer import SyntheticLinux
from .test_example import start

WATCHES = "/api/servers/1/watches"
FOLLOW = WATCHES + "/1/follow"
TARGET = {
    "name": "Fixture",
    "pid": 305,
    "log_path": "/work/train 日志.log",
    "confirmed": "read-only",
}


@pytest.fixture
def host(client, tmp_path, monkeypatch):
    root = tmp_path / "remote"
    root.mkdir()
    peer = Peer(root, "/work", SyntheticLinux())
    client.portal.call(peer.listen)
    try:
        peer.register(client, monkeypatch)
        yield peer
    finally:
        client.portal.call(peer.close)


def attach(client, **fields):
    response = client.post(WATCHES, json=TARGET | fields)
    assert response.status_code == 201, response.text
    return response.json()


def follow(client, chunk=None):
    pos = {k: chunk[k] for k in ("cursor", "file_id", "stamp")} if chunk else {}
    response = client.post(FOLLOW, json={"pid": 305, **pos})
    assert response.status_code == 200, response.text
    return response.json()


def test_explicit_target_and_local_only_removal(client, host):
    assert client.get(WATCHES).json() == []
    assert client.post(WATCHES, json=TARGET, headers=start(client)).status_code == 409
    for field in ({"confirmed": "yes"}, {"pid": 0}, {"pid": True}, {"command": "sh"}):
        assert client.post(WATCHES, json=TARGET | field).status_code == 422
    for path in ("test.log", "/work/../x", "/proc/1/status", "/work/./x", "/file\nname", "//x"):
        assert client.post(WATCHES, json=TARGET | {"log_path": path}).status_code == 422
    assert not host.process.calls
    initial = attach(client)
    item = initial["watch"]
    assert initial["chunk"]["log"] == "synthetic log\n"
    assert item["latest"]["cpu"] == 200.0 and item["latest"]["rss"] == 40960
    assert item["latest"]["gpus"] == [{"uuid": "GPU-synthetic", "used_mib": 24}]
    assert item["latest"]["threads"] == 3 and item["latest"]["process_state"] == "S"
    assert "binding" not in item and client.get(WATCHES).json() == [item]
    assert client.get("/api/servers/1/jobs").json() == []
    assert client.post(FOLLOW, json={"pid": 1}).status_code == 409
    assert client.post(FOLLOW, json={"pid": 305, "log_path": "/x"}).status_code == 422
    assert client.post(FOLLOW.replace("/1/", "/2/", 1), json={"pid": 305}).status_code == 404
    assert client.post(WATCHES + "/1/stop", json={"confirmed": True}).status_code == 404
    assert client.delete(WATCHES + "/1").status_code == 204
    assert client.get(WATCHES).json() == [] and host.process.calls == [COMMAND]
    assert not list(host.root.iterdir())


def test_reconnect_and_log_file_identity(client, host):
    remote = host.process
    remote.file = b"A" + "轮".encode()[:1]
    first = attach(client)["chunk"]
    assert first["cursor"] == 1 and first["log"] == "A"
    client.portal.call(host.close)
    assert client.post(FOLLOW, json={"pid": 305}).status_code == 502
    client.portal.call(host.listen)
    remote.file = "A轮".encode()
    second = follow(client, first)["chunk"]
    assert second["log"] == "轮" and second["reset_reason"] is None
    remote.inode += 1
    remote.file += b" B"
    third = follow(client, second)["chunk"]
    assert third["reset_reason"] == "rotated" and third["log"] == "A轮 B"
    remote.file = b"new"
    fourth = follow(client, third)["chunk"]
    assert fourth["reset_reason"] == "truncated"
    remote.file = b"alt" + b"z" * 17000
    fifth = follow(client, fourth)["chunk"]
    assert fifth["reset_reason"] == "rewritten" and len(fifth["log"]) == 16384
    remote.file += b"Y" * 16385
    sixth = follow(client, fifth)["chunk"]
    assert sixth["more"] and len(sixth["log"]) == 16384
    assert follow(client, sixth)["chunk"]["log"] == "Y"
    history = client.get(WATCHES + "/1/samples").json()
    assert history[1]["state"] == "disconnected" and "log" not in history[2]
    assert all(cmd == COMMAND for cmd in remote.calls)


@pytest.mark.parametrize("change", ["start", "during", "boot", "host"])
def test_never_follow_another_process(client, host, change):
    first = attach(client)
    remote = host.process
    remote.opens.clear()
    if change == "start":
        remote.started += 1
    elif change == "boot":
        remote.boot = "8f46950b-fdf3-4ef4-9caa-32d339fb3147"
    elif change == "during":
        remote.swapped = True
    else:
        client.portal.call(host.close)
        host.host_key = asyncssh.generate_private_key("ssh-ed25519")
        client.portal.call(host.listen)
    result = follow(client, first["chunk"])
    assert result["chunk"] is None and result["watch"]["latest"]["state"] == "changed"
    assert client.post(FOLLOW, json={"pid": 305}).status_code == 409
    assert not remote.opens
    if change == "host":
        assert len(remote.calls) == 1


def test_ownership_absence_and_no_gpu_assumptions(client, host):
    remote = host.process
    remote.uid = 300
    assert client.post(WATCHES, json=TARGET).status_code == 403
    remote.uid, remote.phase = 1000, ""
    assert client.post(WATCHES, json=TARGET).status_code == 404
    remote.phase, remote.namespaced = "R", True
    observed = attach(client, log_path="")
    assert observed["chunk"] is None and observed["watch"]["latest"]["gpus"] is None
    remote.namespaced, remote.gpu = False, "307, GPU-unrelated, 28"
    assert follow(client)["watch"]["latest"]["gpus"] == []
    remote.gpu = ""
    assert follow(client)["watch"]["latest"]["gpus"] is None
    remote.phase = "Z"
    assert follow(client)["watch"]["latest"]["state"] == "ended"
    assert not remote.opens


def test_no_symlink_device_or_foreign_log(client, host):
    remote = host.process
    remote.file = None
    assert attach(client)["watch"]["latest"]["log_status"] == "missing"
    remote.file = b"new"
    for mode, owner in ((stat.S_IFLNK, 1000), (stat.S_IFIFO, 1000), (stat.S_IFREG, 42)):
        remote.kind, remote.owner = mode, owner
        result = follow(client)
        assert result["chunk"] is None and result["watch"]["latest"]["log_status"] == "unreadable"
    assert "/proc/self/fd/42" not in remote.opens


def test_network_counters_do_not_turn_resets_into_zero(client, host):
    sample = client.post("/api/servers/1/sample").json()
    assert sample["network"] == [
        {"name": "eth0", "rx_bytes_per_second": 1024.0, "tx_bytes_per_second": None}
    ]
    assert sample["network_seconds"] == 0.25
    assert client.get("/api/servers/1/samples").json() == [sample]


def test_history_bounded_and_removed_with_profile(client, host):
    attach(client)
    for i in range(244):
        watch_store.record(1, 1, {"state": "absent", "sampled_at": str(i)})
    samples = client.get(WATCHES + "/1/samples").json()
    assert len(samples) == 240 and samples[0]["sampled_at"] == "4"
    assert client.delete("/api/servers/1").status_code == 204
    assert client.get(WATCHES + "/1/samples").status_code == 404
    assert len(host.process.calls) == 1
