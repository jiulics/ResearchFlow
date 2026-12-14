"""Real SSH authentication, SSH channel, SFTP and recovery against an isolated local peer."""

import json
import shlex
from hashlib import sha256

import asyncssh
import pytest

from researchflow.remote.follow import CHUNK

from .remote_loopback import Peer

JOBS = "/api/servers/1/jobs"
TRAIN = {"name": "Fit", "template": "python", "entry": "fit.py", "git_commit": "a500a11"}
SCRIPT = b"# simulated on this peer"


class SyntheticCommands:
    """No local command execution. A separate Linux test runs the actual user service."""

    def __init__(self):
        self.startups = 0
        self.done = False
        self.directory = ""

    async def __call__(self, process):
        args = shlex.split(process.command)
        if args[0] == "systemd-run":
            self.startups += 1
            self.directory = next(a.split("=", 2)[2] for a in args if "WorkingDirectory=" in a)
        elif args == ["/usr/bin/uname", "-srm"]:
            process.stdout.write("Linux 6.8.0 x86_64\n")
        elif args[:3] == ["systemctl", "--user", "show"]:
            process.stdout.write(f"LoadState=loaded\nWorkingDirectory={self.directory}\n")
            process.stdout.write("ActiveState=active\n")
            process.stdout.write("ExecStart={ path=/usr/bin/python3 ; argv[]=test ; }\n")
            if self.done:
                process.stdout.write("SubState=exited\nExecMainStatus=0\n")
        else:
            process.exit(1)
            return
        process.exit(0)


@pytest.fixture
def peer(client, tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()
    host = Peer(root, "/work", SyntheticCommands())
    client.portal.call(host.listen)
    try:
        host.register(client, monkeypatch)
        yield host
    finally:
        client.portal.call(host.close)


def submit(client):
    return client.post(
        JOBS,
        data={"config": json.dumps(TRAIN), "confirmed": "submit"},
        files={"files": ("fit.py", SCRIPT)},
    )


def follow(client, url, last=None):
    body = {key: last[key] for key in ("cursor", "stamp")} if last else {}
    response = client.post(url, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_verify_host_and_snapshot(client, peer):
    peer.trust(asyncssh.generate_private_key("ssh-ed25519"))
    assert submit(client).status_code == 412
    assert peer.process.startups == 0 and not list(peer.root.iterdir())
    peer.trust(peer.host_key)
    result = submit(client)
    assert result.status_code == 201, result.text
    job = result.json()
    folder = peer.root / "ResearchFlow" / "jobs" / job["id"]
    assert (folder / "fit.py").read_bytes() == SCRIPT
    assert job["files"]["fit.py"] == sha256(SCRIPT).hexdigest()
    assert job["context"]["environment"] == {
        "system": "Linux",
        "kernel": "6.8.0",
        "machine": "x86_64",
    }
    assert job["context"]["launch"]["requested"] == "python3"
    assert job["context"]["git_commit"] == "a500a11"
    csv = b"epoch,loss\n0,0.2\n1,0.1\n"
    (folder / "metrics.csv").write_bytes(csv)
    result = client.post(f"{JOBS}/{job['id']}/results", json={"path": "metrics.csv", "seed": 0})
    assert result.status_code == 201, result.text
    run = result.json()
    details = client.get("/api/experiment-details").json()[str(run["id"])]
    assert details["parameters"]["job_id"] == job["id"]
    assert details["code_version"] == "sha256:" + job["context"]["code_sha256"]
    assert client.get(JOBS).json()[0]["results"] == [
        {"run_id": run["id"], "relative_path": "metrics.csv", "sha256": sha256(csv).hexdigest()}
    ]


def test_resume_rotation_and_finish(client, peer):
    job = submit(client).json()
    url = f"{JOBS}/{job['id']}/follow"
    log = peer.root / "ResearchFlow" / "jobs" / job["id"] / "training.log"
    assert follow(client, url)["log"] == ""
    assert client.post(url.replace("/1/", "/2/"), json={}).status_code == 404
    assert client.post(url, json={"cursor": -1}).status_code == 422
    log.write_bytes("开始".encode() + "第".encode()[:1])
    first = follow(client, url)
    assert first["log"] == "开始" and first["job"]["state"] == "running"
    client.portal.call(peer.close)
    assert client.post(url, json={}).status_code == 502
    assert client.get(JOBS).json()[0]["state"] == "unknown"
    client.portal.call(peer.listen)
    log.write_text("开始第一轮", encoding="utf-8")
    second = follow(client, url, first)
    assert second["log"] == "第一轮" and second["job"]["state"] == "running"
    assert not second["reset"] and peer.process.startups == 1
    log.write_bytes(b"new" * CHUNK)
    rotated = follow(client, url, second)
    assert rotated["reset"] and len(rotated["log"]) == CHUNK
    log.write_bytes(b"end")
    assert follow(client, url, rotated)["log"] == "end"
    peer.process.done = True
    final = follow(client, url)
    assert final["job"]["state"] == "succeeded"
    assert peer.process.startups == 1


def test_preview_changes_and_split_utf8(client, peer):
    job = submit(client).json()
    plan = {"files": {"src/new.py": sha256(b"").hexdigest()}, "base_id": job["id"]}
    changes = client.post("/api/servers/1/preview", json=plan).json()
    assert changes["added"] == ["src/new.py"] and changes["removed"] == ["fit.py"]
    plan["files"]["fit.py"] = sha256(b"new").hexdigest()
    assert client.post("/api/servers/1/preview", json=plan).json()["modified"] == ["fit.py"]
    url = f"{JOBS}/{job['id']}/follow"
    log = peer.root / "ResearchFlow" / "jobs" / job["id"] / "training.log"
    log.write_bytes(b"x")
    first = follow(client, url)
    log.write_bytes(b"x" * CHUNK + "完成".encode())
    middle = follow(client, url, first)
    assert middle["more"] and middle["log"] == "x" * (CHUNK - 1)
    end = follow(client, url, middle)
    assert not end["more"] and end["log"] == "完成"


def test_verify_only_reads_the_original_snapshot(client, peer):
    job = submit(client).json()
    url = f"{JOBS}/{job['id']}/verify"
    file = peer.root / "ResearchFlow" / "jobs" / job["id"] / "fit.py"
    assert client.post(url, json={}).json()["matches"] == ["fit.py"]
    file.write_bytes(b"# replaced after upload")
    assert client.post(url, json={}).json()["changed"] == ["fit.py"]
    assert file.read_bytes() == b"# replaced after upload"
    file.rename(file.with_name("moved.py"))
    assert client.post(url, json={}).json()["missing"] == ["fit.py"]
    assert peer.process.startups == 1
