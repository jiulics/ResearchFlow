"""Additional assertions for the disposable Linux training workflow only."""

import os
from pathlib import Path

WATCHES = "/api/servers/1/watches"
FILENAME = "synthetic log.log"


def verify_external_process(client, root: Path) -> None:
    assert os.environ["RF_RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_ACTIONS"] == "true" and os.environ["RUNNER_OS"] == "Linux"
    assert root.is_relative_to(Path(os.environ["RF_TEST_SSH_HOME"]))
    log = root / FILENAME
    log.write_text("step 0\n", encoding="utf-8")
    target = {
        "pid": os.getpid(),
        "name": "Synthetic observer",
        "log_path": str(log),
        "confirmed": "read-only",
    }
    result = client.post(WATCHES, json=target)
    assert result.status_code == 201, result.text
    watch, current = result.json()["watch"], result.json()["chunk"]
    assert watch["latest"]["rss"] > 0 and watch["latest"]["threads"] > 0
    assert current["log"] == "step 0\n" and current["reset_reason"] == "initial"
    url = f"{WATCHES}/{watch['id']}"

    def refresh(previous):
        request = {k: previous[k] for k in ("file_id", "cursor", "stamp")}
        response = client.post(url + "/follow", json={"pid": os.getpid(), **request})
        assert response.status_code == 200, response.text
        return response.json()

    with log.open("a", encoding="utf-8") as stream:
        stream.write("step 1\n")
    current = refresh(current)["chunk"]
    assert current["log"] == "step 1\n" and current["reset_reason"] is None
    previous = log.rename(root / "prior.log")
    log.write_bytes(previous.read_bytes() + b"step 2\n")
    current = refresh(current)["chunk"]
    assert current["log"].endswith("step 2\n") and current["reset_reason"] == "rotated"
    original = log.rename(root / "redirected.log")
    log.symlink_to(original)
    blocked = refresh(current)
    assert blocked["chunk"] is None and blocked["watch"]["latest"]["log_status"] == "unreadable"
    assert client.delete(url).status_code == 204
    assert log.is_symlink() and original.read_text().endswith("step 2\n")
    assert client.get(WATCHES).json() == []
    print("Read-only external PID and incremental log, rotation and link checks passed.")
