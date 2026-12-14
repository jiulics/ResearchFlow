"""Run via tests/integration/linux_training.sh on disposable GitHub Linux runners only."""

import asyncio
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from hashlib import sha256
from pathlib import Path

from researchflow.remote import metric_probe, monitor, provenance, training
from researchflow.remote.watch_reader import COMMAND

from .linux_external_runner import FILENAME, verify_external_process
from .linux_metrics_runner import finish_curve, verify_running_curve
from .remote_loopback import Peer

FIT = b"""import csv, json, os, sys, time
from pathlib import Path

Path('runtime.json').write_text(json.dumps([sys.executable, os.getenv('CUDA_VISIBLE_DEVICES')]))
points = [(1., 2.), (2., 4.), (3., 6.)]
weight = 0.
with open('results.csv', 'w', newline='') as output:
    rows = csv.writer(output)
    rows.writerow(['epoch', 'loss'])
    for epoch in range(6):
        errors = [weight * x - y for x, y in points]
        loss = sum(d*d for d in errors) / len(points)
        rows.writerow([epoch, loss])
        print('epoch', epoch, 'loss', loss, flush=True)
        weight -= 0.05 * sum(2*x*d for (x, _), d in zip(points, errors)) / len(points)
        if epoch in (1, 3):
            output.flush()
            Path(f'ready-{epoch}').touch()
            deadline = time.monotonic() + 60
            while not Path(f'continue-{epoch}').exists():
                if time.monotonic() > deadline:
                    raise TimeoutError('Synthetic curve checkpoint timed out')
                time.sleep(0.1)
"""
JOBS = "/api/servers/1/jobs"
CHECK = "systemctl --user show --property=Version >/dev/null && command -v systemd-run"


class UserServices:
    def __init__(self, root: Path):
        self.root = root
        self.executable = str(Path(os.environ["RF_TEST_SSH_HOME"]) / "fit-env/bin/python3")
        self.unit = ""
        self.result_file = None

    def validate_launch(self, args):
        unit = args[2].removeprefix("--unit=")
        key = re.fullmatch(r"researchflow-([a-f0-9]{32})\.service", unit)
        assert not self.unit and key
        directory = self.root / "ResearchFlow" / "jobs" / key[1]
        assert (directory / "fit.py").read_bytes() == FIT
        job = {
            "id": key[1],
            "directory": str(directory),
            "argv": [self.executable, "-u", "fit.py"],
            "context": {"launch": {"cuda_visible_devices": [2, 0]}},
        }
        assert args == shlex.split(training.launch_command(job))
        assert "--setenv=CUDA_VISIBLE_DEVICES=2,0" in args[: args.index("--")]
        self.unit = unit
        self.result_file = directory / "results.csv"

    def allowed(self, command):
        args = shlex.split(command)
        if command == CHECK:
            assert shutil.which("systemd-run")
            return ["systemctl", "--user", "show", "--property=Version"]
        if command in (COMMAND, monitor.COMMAND, metric_probe.COMMAND, provenance.PROBE):
            return args
        if args[:2] == ["systemd-run", "--user"]:
            self.validate_launch(args)
        else:
            assert args[:4] == ["systemctl", "--user", "show", self.unit]
            assert len(args) == 5 and args[4].startswith("--property=")
        return args

    async def __call__(self, process):
        command = self.allowed(process.command)
        data = None
        if process.command in (COMMAND, metric_probe.COMMAND):
            data = (await process.stdin.read()).encode()
            request = json.loads(data)
            if process.command == COMMAND:
                assert request["pid"] == os.getpid() and request["path"] == str(
                    self.root / FILENAME
                )
            else:
                assert self.result_file and request["path"] == str(self.result_file)
        child = await asyncio.create_subprocess_exec(
            *command,
            cwd=self.root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = await child.communicate(data)
        process.stdout.write(stdout.decode())
        if child.returncode:
            print(stderr.decode())
        process.exit(child.returncode)

    def clean_up(self):
        if self.unit:
            subprocess.run(["systemctl", "--user", "stop", self.unit], check=True)


def wait_for_results(client, url):
    deadline = time.monotonic() + 30
    output = ""
    position = {}
    while time.monotonic() < deadline:
        response = client.post(url + "/follow", json=position)
        assert response.status_code == 200, response.text
        update = response.json()
        output = ("" if update["reset"] else output) + update["log"]
        position = {name: update[name] for name in ("cursor", "stamp")}
        state = update["job"]["state"]
        if state == "succeeded":
            assert "epoch 0 loss" in output and "epoch 5 loss" in output
            return
        assert state in ("submitted", "running"), update
        time.sleep(0.2)
    raise AssertionError("Synthetic CPU fit did not finish within 30 seconds")


def verify_artifact(client, job, url):
    result = client.post(url + "/results", json={"path": "results.csv", "dataset": "Synthetic"})
    assert result.status_code == 201, result.text
    run = result.json()
    raw = (Path(job["directory"]) / "results.csv").read_bytes()
    assert run["sha256"] == sha256(raw).hexdigest()
    assert run["row_count"] == 6
    source = f"/api/runs/{run['id']}/source?metric=loss&epoch="
    start, end = [client.get(source + i).json() for i in ("0", "5")]
    assert 0 < end["value"] < start["value"] and end["line"] == 7
    assert end["sha256"] == run["sha256"]
    fields = client.get("/api/experiment-details").json()[str(run["id"])]["parameters"]
    runtime = json.loads((Path(job["directory"]) / "runtime.json").read_text())
    assert runtime == [job["argv"][0], "2,0"]
    assert fields["requested_executable"] == fields["unit_executable"] == runtime[0]
    assert fields["cuda_visible_devices"] == "[2,0]"
    print("Training context: isolated virtual environment and CUDA selection matched.")
    print("Synthetic fit with SSH, SFTP and systemd --user:", start["value"], "->", end["value"])


def test_user_training(client, tmp_path, monkeypatch):
    assert os.environ["RF_RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_ACTIONS"] == "true" and os.environ["RUNNER_OS"] == "Linux"
    scratch = Path(os.environ["RF_TEST_SSH_HOME"])
    assert tmp_path.is_relative_to(scratch) and scratch == Path.home()
    assert Path(os.environ["SSH_AUTH_SOCK"]) == scratch / "agent.sock"
    root = tmp_path / "work"
    root.mkdir()
    commands = UserServices(root)
    host = Peer(root, str(root), commands)
    subprocess.run(["ssh-add", "-"], input=host.client_key.export_private_key(), check=True)
    client.portal.call(host.listen)
    try:
        host.register(client, monkeypatch, real_agent=True)
        sample = client.post("/api/servers/1/sample")
        assert sample.status_code == 200 and sample.json()["memory"]["total"] > 0
        assert sample.json()["network_seconds"] > 0 and isinstance(sample.json()["network"], list)
        verify_external_process(client, root)
        config = {
            "name": "Synthetic CPU",
            "template": "python",
            "entry": "fit.py",
            "executable": commands.executable,
            "cuda_visible_devices": [2, 0],
        }
        submit = client.post(
            JOBS,
            data={"config": json.dumps(config), "confirmed": "submit"},
            files={"files": ("fit.py", FIT)},
        )
        assert submit.status_code == 201, submit.text
        job = submit.json()
        assert job["state"] == "submitted" and job["context"]["environment"]["system"] == "Linux"
        url = JOBS + "/" + job["id"]
        checkpoint = verify_running_curve(client, host, job, url)
        wait_for_results(client, url)
        finish_curve(client, job, url, checkpoint)
        verify_artifact(client, job, url)
    finally:
        client.portal.call(host.close)
        commands.clean_up()
