"""One isolated SSH peer, a synthetic CPU fit and its own transient service."""

import asyncio
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from researchflow.remote import metric_probe, monitor, provenance, training
from researchflow.remote.watch_reader import COMMAND

from .linux_external_runner import FILENAME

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
        self.retired = False
        self.inspections = 0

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
            self.inspections += 1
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
        if self.unit and not self.retired:
            subprocess.run(["systemctl", "--user", "stop", self.unit], check=True)
            self.retired = True

    def retire_completed_fit(self):
        """Discard only this runner's own transient unit after the synthetic training exits."""
        assert self.unit and not self.retired
        deadline = time.monotonic() + 20
        cmd = ["systemctl", "--user", "show", self.unit, "--property=SubState", "--value"]
        while time.monotonic() < deadline:
            if subprocess.check_output(cmd, text=True).strip() == "exited":
                self.clean_up()
                return
            time.sleep(0.1)
        raise AssertionError("Synthetic fit did not exit")


def submit(client, commands):
    config = {
        "name": "Synthetic CPU",
        "template": "python",
        "entry": "fit.py",
        "executable": commands.executable,
        "cuda_visible_devices": [2, 0],
    }
    response = client.post(
        JOBS,
        data={"config": json.dumps(config), "confirmed": "submit"},
        files={"files": ("fit.py", FIT)},
    )
    assert response.status_code == 201, response.text
    job = response.json()
    assert job["state"] == "submitted" and job["context"]["environment"]["system"] == "Linux"
    url = JOBS + "/" + job["id"]
    return job, url
