"""Exercise the shipped metric probe on synthetic Linux files through real SSH channels."""

import json

from researchflow.middleware import MAX_CSV_BYTES
from researchflow.remote import metric_probe

from .remote_watch_peer import SyntheticLinux
from .test_remote_loopback import SyntheticCommands


class MetricLinux(SyntheticLinux):
    def __init__(self):
        super().__init__()
        self.file = None
        self.changing = False
        self.path_parts = []
        self.expected_parts = []

    def open(self, path, flags, *, dir_fd=None):
        if self.file is None:
            raise FileNotFoundError()
        if flags & self.O_DIRECTORY:
            if dir_fd is None:
                # The final consistency check must walk the same path from root again.
                if self.path_parts:
                    self.expected_parts = self.path_parts.copy()
                else:
                    self.path_parts = self.expected_parts.copy()
            assert path == self.path_parts.pop(0)
            assert dir_fd is None or flags & self.O_NOFOLLOW
        elif flags & self.O_PATH:
            assert path == self.path_parts.pop(0) == "results.csv"
            assert flags & self.O_NOFOLLOW
        else:
            assert not self.path_parts
            assert path == "/proc/self/fd/42" and flags == (self.O_RDONLY | self.O_NONBLOCK)
        return 42

    def pread(self, fd, size, start):
        assert 0 <= size <= MAX_CSV_BYTES and start == 0
        data = self.file[:size]
        if self.changing:
            self.file = data[::-1]
        return data


class MetricCommands(SyntheticCommands):
    def __init__(self):
        super().__init__()
        self.linux = MetricLinux()
        self.reads = 0

    async def __call__(self, process):
        if process.command != metric_probe.COMMAND:
            return await super().__call__(process)
        self.reads += 1
        request = await process.stdin.read()
        path = self.directory + "/runs/results.csv"
        assert json.loads(request)["path"] == path
        self.linux.path_parts = ["/", *path.split("/")[1:]]
        process.stdout.write(self.linux.execute(metric_probe.PROBE, request))
        process.exit(0)
