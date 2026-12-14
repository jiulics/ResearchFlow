"""Real CSV reads and offline imports inside the disposable Linux training workflow."""

import json
import os
import time
from base64 import b64decode
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


@dataclass(frozen=True)
class Version:
    data: bytes
    receipt: dict
    position: dict


def result_file(job: dict) -> Path:
    assert os.environ["RF_RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_ACTIONS"] == "true" and os.environ["RUNNER_OS"] == "Linux"
    folder = Path(job["directory"]).resolve()
    assert folder.is_relative_to(Path(os.environ["RF_TEST_SSH_HOME"]).resolve())
    assert folder.parts[-3:] == ("ResearchFlow", "jobs", job["id"])
    return folder / "results.csv"


def wait_for_flush(file: Path, epoch: int):
    deadline = time.monotonic() + 20
    while not (file.parent / f"ready-{epoch}").exists():
        if time.monotonic() > deadline:
            raise AssertionError(f"Synthetic fit did not write epoch {epoch}")
        time.sleep(0.1)


def read(client, url: str, file: Path, rows: int, previous: Version | None = None) -> Version:
    position = previous.position if previous else {}
    response = client.post(url + "/metrics", json={"path": file.name, **position})
    assert response.status_code == 200, response.text
    frame = response.json()
    assert frame["job"]["state"] == ("succeeded" if rows == 6 else "running")
    assert frame["status"] == "ok"
    assert frame["reset_reason"] == (None if previous else "initial")
    raw = file.read_bytes()
    assert len(raw.splitlines()) == rows + 1
    prior = previous.data if previous else b""
    block = b64decode(frame["block"], validate=True)
    assert block and raw == prior + block
    assert frame["cursor"] == frame["size"] == frame["receipt"]["length"] == len(raw)
    assert frame["stamp"] == frame["receipt"]["sha256"] == sha256(raw).hexdigest()
    return Version(raw, frame["receipt"], {k: frame[k] for k in ("cursor", "file_id", "stamp")})


def archive(client, url: str, job: dict, file: Path, version: Version, rows: int):
    config = {"path": file.name, "receipt": version.receipt, "dataset": "Synthetic", "seed": 0}

    def submit(data: bytes):
        return client.post(
            url + "/snapshot",
            data={"config": json.dumps(config)},
            files={"file": (file.name, data, "text/csv")},
        )

    # The training file has already grown. Only the originally displayed prefix may be saved.
    assert submit(file.read_bytes()).status_code == 409
    saved = submit(version.data)
    assert saved.status_code == 201, saved.text
    run = saved.json()
    assert run["row_count"] == rows and run["sha256"] == version.receipt["sha256"]
    assert run["seed"] == 0 and run["dataset"] == "Synthetic"
    details = client.get("/api/experiment-details").json()[str(run["id"])]
    assert details["code_version"] == "sha256:" + job["context"]["code_sha256"]
    fields = details["parameters"]
    assert fields["requested_executable"] == fields["unit_executable"] == job["argv"][0]
    assert fields["cuda_visible_devices"] == "[2,0]"
    assert fields["artifact"] == file.name and fields["job_id"] == job["id"]
    assert fields["snapshot_bytes"] == len(version.data)
    assert fields["observed_at"] == version.receipt["observed_at"]
    assert fields["remote_file_id"] == version.position["file_id"]
    source = f"/api/runs/{run['id']}/source?metric=loss&epoch="
    last = client.get(source + str(rows - 1)).json()
    assert last["sha256"] == run["sha256"] and last["filename"] == file.name
    assert last["line"] == rows + 1 and last["column"] == 2
    assert last["value"] == float(version.data.splitlines()[-1].split(b",")[1])
    assert client.get(source + str(rows)).status_code == 404


def verify_running_curve(client, host, job: dict, url: str) -> Version:
    file = result_file(job)
    assert file == host.process.result_file
    wait_for_flush(file, 1)
    first = read(client, url, file, 2)
    client.portal.call(host.close)
    disconnected = client.post(url + "/metrics", json={"path": file.name, **first.position})
    assert disconnected.status_code == 502, disconnected.text
    assert client.get("/api/servers/1/jobs").json()[0]["state"] == "unknown"
    (file.parent / "continue-1").touch()
    wait_for_flush(file, 3)
    archive(client, url, job, file, first, 2)
    client.portal.call(host.listen)
    second = read(client, url, file, 4, first)
    assert second.position["file_id"] == first.position["file_id"]
    (file.parent / "continue-3").touch()
    print("Curve: locked 2 epochs, archived offline, reconnected and resumed at 4 epochs.")
    return second


def finish_curve(client, job: dict, url: str, previous: Version):
    file = result_file(job)
    final = read(client, url, file, 6, previous)
    archive(client, url, job, file, previous, 4)
    links = client.get("/api/servers/1/jobs").json()[0]["results"]
    assert len(links) == 2 and links[0]["sha256"] == previous.receipt["sha256"]
    assert links[0]["sha256"] != links[1]["sha256"]
    request = {"path": file.name, **final.position}
    unchanged = client.post(url + "/metrics", json=request)
    assert unchanged.status_code == 200 and unchanged.json()["block"] == ""
    print("Curve: received 6 epochs, verified both pinned versions and original CSV row sources.")
