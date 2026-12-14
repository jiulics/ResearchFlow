"""In-memory SSH and SFTP stand-ins. No shell, network or filesystem is involved."""

import json
import shlex
from contextlib import asynccontextmanager
from hashlib import sha256
from types import SimpleNamespace


class FakeHost:
    def __init__(self):
        self.files = {}
        self.calls = []
        self.directory = ""
        self.available = True
        self.state = "active"
        self.connections = 0

    @asynccontextmanager
    async def session(self, profile):
        assert profile["host"] == "example.invalid"
        self.connections += 1
        yield self

    @asynccontextmanager
    async def start_sftp_client(self):
        yield self

    async def realpath(self, path):
        return "/srv/synthetic" if path == "." else path

    async def makedirs(self, path, exist_ok):
        assert path.startswith("/srv/synthetic/ResearchFlow/jobs") and exist_ok

    async def mkdir(self, path, attrs):
        assert attrs.permissions == 0o700
        self.directory = path

    @asynccontextmanager
    async def open(self, path, mode):
        async def write(data):
            assert mode == "xb" and path not in self.files
            self.files[path] = data

        async def read(limit):
            assert mode == "rb"
            return self.files[path][:limit]

        yield SimpleNamespace(write=write, read=read)

    async def run(self, command, **kwargs):
        self.calls.append(command)
        output = ""
        status = 0
        if command == "/usr/bin/uname -srm":
            output = "Linux 6.10.0 x86_64\n"
        elif command.startswith("python3 -I -B -S -c"):
            output = json.dumps(
                {
                    "cpu": 17.2,
                    "memory": {"used": 123, "total": 456},
                    "disk": {"used": 234, "total": 567},
                    "gpus": [],
                }
            )
        elif "--property=Version" in command:
            status = 0 if self.available else 1
        elif command.startswith("systemctl --user show "):
            output = (
                f"LoadState=loaded\nActiveState={self.state}\nWorkingDirectory={self.directory}\n"
            )
            if self.state == "failed":
                output += "Result=exit-code\nExecMainStatus=1\n"
        elif command.startswith("cp --"):
            _, _, source, destination = shlex.split(command.split(" && ")[0])
            self.files[destination] = self.files[source]
            output = sha256(self.files[destination]).hexdigest() + "  " + destination
        elif command.startswith("systemd-run --user"):
            self.files[self.directory + "/results.csv"] = b"epoch,AP\n0,0.345\n"
        elif command.startswith("tail -c"):
            output = "epoch 4\n".encode()
        else:
            assert command.startswith(("systemd-run --user", "systemctl --user stop "))
        return SimpleNamespace(exit_status=status, stdout=output)
