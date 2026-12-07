"""Owned worker syscall evidence for pre-write c104 callbacks; Oracle only."""

import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Literal

from pvcomm.storage.hashing import file_sha256

VERSION = "0.4-socket-audit.1"
BOUNDED_VERSION = "v11-socket-testfr-prefix-v1"
AuditProfile = Literal["full_syscall_v1", "testfr_prefix_v1"]
PREFIX_BYTES = 6


class SocketAudit:
    def __init__(self, root: Path, *, profile: AuditProfile = "full_syscall_v1") -> None:
        if profile not in ("full_syscall_v1", "testfr_prefix_v1"):
            raise ValueError("unsupported socket audit profile")
        self.profile = profile
        executable = shutil.which("strace")
        if executable is None:
            raise RuntimeError("A01 syscall evidence requires strace in the isolated Linux lab")
        self.executable = executable
        self.root = root
        self.directory = root / "truth/socket_audit"
        self.directory.mkdir(parents=True)
        self.version = subprocess.check_output([executable, "--version"], text=True).splitlines()[0]
        self.workers: dict[str, dict[str, int]] = {}

    def command(self, role: str, command: list[str]) -> list[str]:
        if re.fullmatch(r"master|rtu[1-9][0-9]*", role) is None:
            raise ValueError("socket audit role is not an owned worker")
        if role in self.workers or list(self.directory.glob(f"{role}.*")):
            raise FileExistsError("socket audit evidence already exists")
        # -D preserves the direct worker PID and its existing signal lifecycle.
        # The tracer lives in the SAME owned namespace, so -yy resolves sockets.
        return [
            self.executable,
            "-D",
            "-ff",
            "-ttt",
            "-xx",
            "-s",
            str(PREFIX_BYTES if self.profile == "testfr_prefix_v1" else 65535),
            "-yy",
            "-e",
            "trace=sendto,connect,shutdown,close",
            "-o",
            str(self.directory / role),
            *command,
        ]

    def bind(self, role: str, pid: int) -> None:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            status = Path(f"/proc/{pid}/status")
            if not status.exists():
                break
            tracer = int(
                next(
                    s.split()[1]
                    for s in status.read_text().splitlines()
                    if s.startswith("TracerPid:")
                )
            )
            if tracer:
                self.workers[role] = {"worker_pid": pid, "tracer_pid": tracer}
                return
            time.sleep(0.01)
        raise RuntimeError(f"socket tracer did not attach to owned {role}")

    def tracer_pids(self) -> list[int]:
        return [r["tracer_pid"] for r in self.workers.values()]

    def finish(self) -> dict[str, Any]:
        if not self.workers:
            raise RuntimeError("socket audit has no owned workers")
        deadline = time.monotonic() + 5
        for worker in self.workers.values():
            status = Path(f"/proc/{worker['tracer_pid']}/stat")
            while status.exists():
                try:
                    state = status.read_text().rsplit(")", 1)[1].split()[0]
                except FileNotFoundError:
                    break
                if state == "Z":
                    break  # Exited; the init process owns reaping the daemon.
                if time.monotonic() >= deadline:
                    raise RuntimeError("owned socket tracer did not finish")
                time.sleep(0.01)
        files = []
        for role in self.workers:
            paths = sorted(self.directory.glob(f"{role}.*"))
            if not paths:
                raise RuntimeError("socket audit produced no evidence")
            for path in paths:
                with path.open("rb") as stream:
                    stream.seek(max(0, path.stat().st_size - 4096))
                    tail = stream.read(4096).splitlines()
                last = tail[-1] if tail else b""
                completed = re.search(rb"\+\+\+ exited with ([0-9]+) \+\+\+$", last)
                if completed is None:
                    raise RuntimeError(f"socket audit is incomplete: {path.name}")
                files.append(
                    {
                        "role": role,
                        "path": str(path.relative_to(self.root)),
                        "sha256": file_sha256(path),
                        "trace_exit_code": int(completed[1]),
                    }
                )
        return {
            "version": BOUNDED_VERSION if self.profile == "testfr_prefix_v1" else VERSION,
            "scope": "Oracle",
            "tool": self.version,
            "workers": self.workers,
            "files": files,
            "completed": True,
            **(
                {
                    "profile": self.profile,
                    "payload_limit_bytes": PREFIX_BYTES,
                    "payload_semantics": "prefix_only_full_payload_in_P0_P1",
                }
                if self.profile == "testfr_prefix_v1"
                else {}
            ),
        }
