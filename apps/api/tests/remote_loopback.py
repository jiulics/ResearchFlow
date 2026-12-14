"""Single-use SSH peer. Only the test key and its temporary SFTP root are accepted."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

import asyncssh

from researchflow.remote import transport


class WorkspaceFiles(asyncssh.SFTPServer):
    def __init__(self, channel, root: Path, home: str):
        super().__init__(channel, chroot=str(root))
        self.home = os.fsencode(home)

    def map_path(self, path: bytes) -> bytes:
        # AsyncSSH's makedirs inspects ancestors before creating children.
        if path in (b".", self.home) or self.home.startswith(path.rstrip(b"/") + b"/"):
            return super().map_path(b"/")
        if not path.startswith(self.home + b"/"):
            raise asyncssh.SFTPPermissionDenied("Outside synthetic workspace")
        return super().map_path(path[len(self.home) :])

    def reverse_map_path(self, path: bytes) -> bytes:
        return self.home + super().reverse_map_path(path).rstrip(b"/")


class Peer:
    def __init__(self, root: Path, home: str, process):
        self.root = root
        self.home = home
        self.process = process
        self.port = 0
        self.known_hosts = root.parent / "test_known_hosts"
        self.host_key = asyncssh.generate_private_key("ssh-ed25519")
        self.client_key = asyncssh.generate_private_key("ssh-ed25519")

    async def listen(self):
        pubkey = self.client_key.export_public_key().decode("ascii")
        self.server = await asyncssh.create_server(
            asyncssh.SSHServer,
            "127.0.0.1",
            self.port,
            config=None,
            server_host_keys=[self.host_key],
            authorized_client_keys=asyncssh.import_authorized_keys(pubkey),
            process_factory=self.process,
            sftp_factory=lambda channel: WorkspaceFiles(channel, self.root, self.home),
        )
        self.port = self.server.get_port()
        self.trust(self.host_key)

    def trust(self, key):
        authority = f"[127.0.0.1]:{self.port} ".encode("ascii")
        self.known_hosts.write_bytes(authority + key.export_public_key())

    def register(self, client, monkeypatch, *, real_agent=False):
        monkeypatch.setattr(transport, "trusted_hosts", lambda: self.known_hosts)
        if not real_agent:
            monkeypatch.setattr(transport.asyncssh, "connect_agent", self.agent)
        profile = dict(name="Synthetic", username="research", host="127.0.0.1", port=self.port)
        result = client.post("/api/servers", json=profile)
        assert result.status_code == 201, result.text

    @asynccontextmanager
    async def agent(self):
        yield self

    async def get_keys(self):
        return [self.client_key]

    async def close(self):
        self.server.close()
        await self.server.wait_closed()
