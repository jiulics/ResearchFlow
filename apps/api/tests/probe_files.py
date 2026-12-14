"""Exercise the shipped Linux readers on pytest-owned files, without making SSH connections."""

import os
from pathlib import Path
from types import SimpleNamespace

from researchflow.remote import metric_probe, watch_probe, watch_reader

from .fake_ssh import FakeHost
from .remote_watch_peer import SyntheticLinux


class Files(SyntheticLinux):
    """Only the selected path is mapped. Duplicate descriptors stay pinned across remapping."""

    def __init__(self, path: Path):
        super().__init__()
        self.current = path
        self.reads = []
        self.handles = set()
        self.after = {}

    def open(self, path, flags, *, dir_fd=None):
        if flags & self.O_DIRECTORY:
            assert (path, dir_fd) in (("/", None), ("work", -1))
            return -1
        if flags & self.O_PATH:
            assert path in ("train.log", "results.csv") and dir_fd == -1
            assert flags & self.O_NOFOLLOW
            fd = os.open(self.current, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        else:
            assert flags == self.O_RDONLY | self.O_NONBLOCK
            assert path.startswith("/proc/self/fd/")
            fd = os.dup(int(path.rsplit("/", 1)[-1]))
        self.handles.add(fd)
        return fd

    def close(self, fd):
        if fd != -1:
            self.handles.remove(fd)
            os.close(fd)

    def fstat(self, fd):
        info = os.fstat(fd)
        return SimpleNamespace(
            st_uid=self.uid,
            st_mode=info.st_mode,
            st_dev=info.st_dev,
            st_ino=info.st_ino,
            st_size=info.st_size,
            st_mtime_ns=info.st_mtime_ns,
            st_ctime_ns=info.st_ctime_ns,
        )

    def pread(self, fd, size, start):
        os.lseek(fd, start, os.SEEK_SET)
        data = os.read(fd, size)
        self.reads.append((start, size))
        if update := self.after.pop(len(self.reads), None):
            update()
        return data

    def append(self, data):
        with self.current.open("ab") as stream:
            stream.write(data)


class ProbeHost(FakeHost):
    def __init__(self, path):
        super().__init__()
        self.linux = Files(path)

    def get_server_host_key(self):
        return SimpleNamespace(get_fingerprint=lambda _: "SHA256:synthetic")

    async def run(self, command, *, input, timeout):
        scripts = {
            metric_probe.COMMAND: metric_probe.PROBE,
            watch_reader.COMMAND: watch_probe.PROBE,
        }
        self.calls.append(command)
        output = self.linux.execute(scripts[command], input)
        assert not self.linux.handles
        return SimpleNamespace(exit_status=0, stdout=output)
