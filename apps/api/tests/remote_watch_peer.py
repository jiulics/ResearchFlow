"""Run only the shipped read-only probes against synthetic /proc, file and GPU adapters."""

import builtins
import io
import stat
import subprocess
from types import SimpleNamespace

from researchflow.remote import metric_probe, monitor
from researchflow.remote.watch_probe import PROBE
from researchflow.remote.watch_reader import COMMAND


class SyntheticLinux:
    O_PATH, O_DIRECTORY, O_NOFOLLOW, O_RDONLY, O_NONBLOCK = 1, 2, 4, 8, 16
    SubprocessError = subprocess.SubprocessError

    def __init__(self):
        self.calls = []
        self.boot = "eace3a6d-fe74-4737-9b34-e769a91cb21f"
        self.started = 1024
        self.uid = 1000
        self.phase = "S"
        self.owner = 1000
        self.file = b"synthetic log\n"
        self.inode = 721
        self.opens = []
        self.kind = stat.S_IFREG
        self.namespaced = False
        self.swapped = False
        self.timer = 1.0
        self.gpu = "44, GPU-another, 300\n305, GPU-synthetic, 24"
        self.path = SimpleNamespace(expanduser=lambda path: "/work")

    async def __call__(self, process):
        command = process.command
        self.calls.append(command)
        if command == COMMAND:
            response = self.execute(PROBE, await process.stdin.read())
        elif command == monitor.COMMAND:
            response = self.execute(monitor.SAMPLE, "")
        else:
            process.exit(1)
            return
        process.stdout.write(response)
        process.exit(0)

    def execute(self, script, request):
        output = []
        modules = {
            "os": self,
            "time": self,
            "sys": SimpleNamespace(stdin=io.StringIO(request)),
            "subprocess": self,
            "shutil": SimpleNamespace(
                disk_usage=lambda path: SimpleNamespace(used=5, total=12, free=4)
            ),
        }

        def provide(name, *args):
            return modules[name] if name in modules else builtins.__import__(name, *args)

        assert script in (PROBE, monitor.SAMPLE, metric_probe.PROBE)
        scope = {"__builtins__": {**vars(builtins), "__import__": provide}}
        exec(script, {**scope, "open": self.proc, "print": output.append})
        return output[0]

    def proc(self, path, **kwargs):
        if path == "/proc/305/status":
            return io.StringIO("Uid:\t" + "\t".join([str(self.uid)] * 4))
        if path == "/proc/305/stat" and self.phase:
            # Name includes a closing parenthesis. Use Linux field indices after comm.
            fields = ["0"] * 22
            fields[0], fields[11], fields[17] = self.phase, str(int(200 * self.timer)), "3"
            fields[19], fields[21] = str(self.started), "10"
            return io.StringIO("305 (fixture ) process) " + " ".join(fields))
        if path == "/proc/sys/kernel/random/boot_id":
            return io.StringIO(self.boot)
        if path == "/proc/net/dev":
            rx = 1024 if self.timer == 1 else 1280
            tx = 80 if self.timer == 1 else 7
            return io.StringIO(
                f"header\nheader\n lo: 0 0 0 0 0 0 0 0 0\n eth0: {rx} 0 0 0 0 0 0 0 {tx} 0 0 0 0\n"
            )
        if path == "/proc/stat":
            return io.StringIO("cpu 1 2 3 4 5 6 7 8")
        if path == "/proc/meminfo":
            return io.StringIO("MemTotal: 12 kB\nMemAvailable: 4 kB\n")
        raise FileNotFoundError(path)

    def open(self, path, flags, *, dir_fd=None):
        self.opens.append(path)
        if self.file is None:
            raise FileNotFoundError()
        if flags & self.O_DIRECTORY:
            assert path in ("/", "work")
        elif flags & self.O_PATH:
            assert flags & self.O_NOFOLLOW and path == "train 日志.log"
        else:
            assert path == "/proc/self/fd/42" and flags == (self.O_RDONLY | self.O_NONBLOCK)
        return 42

    def fstat(self, fd):
        return SimpleNamespace(
            st_mode=self.kind,
            st_uid=self.owner,
            st_dev=1,
            st_ino=self.inode,
            st_size=len(self.file),
        )

    def pread(self, fd, size, start):
        assert 0 <= size <= 16384
        return self.file[start : start + size]

    def close(self, fd):
        assert fd == 42

    def sysconf(self, field):
        return {"SC_PAGE_SIZE": 4096, "SC_CLK_TCK": 100}[field]

    def readlink(self, path):
        assert path == "/proc/305/ns/pid"
        return "pid:[101]" if self.namespaced else "pid:[4026531836]"

    def geteuid(self):
        return 1000

    def monotonic(self):
        return self.timer

    def sleep(self, seconds):
        self.timer += seconds
        if self.swapped:
            self.started += 1

    DEVNULL = None

    def check_output(self, args, **kwargs):
        assert args[0] == "nvidia-smi"
        if not self.gpu:
            raise OSError()
        return self.gpu if args[1].startswith("--query-compute-apps") else ""
