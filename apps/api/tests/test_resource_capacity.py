"""Check capacity fields through an isolated SSH server with synthetic Linux counters."""

import io

import pytest

from researchflow.remote import monitor

from .remote_loopback import Peer
from .remote_watch_peer import SyntheticLinux


class CapacityPeer(SyntheticLinux):
    def __init__(self):
        super().__init__()
        self.rows = (
            '0, "Synthetic, One", 1, 7000, 8192, 820\n'
            "1, Synthetic Two, 99, 1024, 8192, 7168\n"
            "2, No reading, 0, [N/A], 8192, [N/A]\n"
            "3, No utilization, [N/A], 4096, 4096, 0"
        )

    def check_output(self, args, **kwargs):
        assert args == [
            "nvidia-smi",
            "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,memory.free,"
            "temperature.gpu,power.draw,power.limit",
            "--format=csv,noheader,nounits",
        ]
        if self.rows is None:
            raise FileNotFoundError
        return self.rows

    def proc(self, path, **kwargs):
        if path == "/proc/meminfo":
            return io.StringIO("MemTotal: 48 kB\n")
        return super().proc(path, **kwargs)


@pytest.fixture
def capacity(client, tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()
    peer = Peer(root, "/work", CapacityPeer())
    client.portal.call(peer.listen)
    try:
        peer.register(client, monkeypatch)
        yield peer.process
    finally:
        client.portal.call(peer.close)


def test_host_reports_real_free_space_and_preserves_missing_values(client, capacity):
    assert client.get("/api/servers/1/samples").json() == []
    assert capacity.calls == []
    reply = client.post("/api/servers/1/sample")
    assert reply.status_code == 200, reply.text
    result = reply.json()
    assert capacity.calls == [monitor.COMMAND]
    assert result["disk"] == {"used": 5, "total": 12, "free": 4}
    assert result["memory"] == {"total": 48, "used": None}
    assert result["gpus"][0]["name"] == "Synthetic, One"
    assert [(g["util"], g["free"]) for g in result["gpus"]] == [
        (1, 820),
        (99, 7168),
        (0, None),
        (None, 0),
    ]
    assert result["sampled_at"]
    assert client.get("/api/servers/1/samples").json() == [result]
    assert capacity.calls == [monitor.COMMAND]


def test_absent_driver_leaves_host_readings_available(client, capacity):
    capacity.rows = None
    response = client.post("/api/servers/1/sample")
    assert response.status_code == 200, response.text
    assert response.json()["gpus"] == []
    assert response.json()["disk"]["free"] == 4
