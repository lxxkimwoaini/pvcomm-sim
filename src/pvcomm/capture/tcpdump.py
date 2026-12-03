"""Owned tcpdump process with readiness, draining and measured capture statistics."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO


@dataclass
class TcpdumpCapture:
    interface: str
    output_path: Path
    capture_filter: str
    command_prefix: tuple[str, ...] = ()
    buffer_kib: int = 16384
    native_spool: bool = False
    immediate_mode: bool = True
    drain_on_stop: bool = False
    spool_directory: Path | None = None
    rotation_size_mb: int | None = None
    statistics_interval_s: int | None = None
    shards: tuple[Path, ...] = field(default=(), init=False)
    _spool: Path | None = field(default=None, init=False)
    _process: subprocess.Popen[str] | None = field(default=None, init=False)
    _ready: threading.Event = field(default_factory=threading.Event, init=False)
    _reader: threading.Thread | None = field(default=None, init=False)
    _lines: list[str] = field(default_factory=list, init=False)
    _statistics_ready: threading.Condition = field(default_factory=threading.Condition, init=False)
    _snapshots: list[dict[str, int]] = field(default_factory=list, init=False)
    _snapshot_sequence: int = field(default=0, init=False)
    _monitor_stop: threading.Event = field(default_factory=threading.Event, init=False)
    _monitor: threading.Thread | None = field(default=None, init=False)
    _stderr_stream: TextIO | None = field(default=None, init=False)
    _statistics_stream: TextIO | None = field(default=None, init=False)
    stats: dict[str, int | None] = field(default_factory=dict, init=False)

    @property
    def process_id(self) -> int | None:
        return self._process.pid if self._process is not None else None

    @property
    def active_path(self) -> Path:
        return self._spool or self.output_path

    def start(self) -> None:
        if sys.platform != "linux":
            raise RuntimeError("tcpdump laboratory execution requires Linux")
        if self._process is not None:
            raise RuntimeError("capture already started")
        if self.output_path.exists():
            raise FileExistsError(f"capture already exists: {self.output_path}")
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        if self.rotation_size_mb is not None:
            if (
                not self.native_spool
                or self.spool_directory is None
                or type(self.rotation_size_mb) is not int
                or self.rotation_size_mb < 1
            ):
                raise ValueError("rotating captures require an explicit owned physical spool")
            if self.output_path.with_suffix("").exists():
                raise FileExistsError("rotating capture destination already exists")
            self._stderr_stream = self.output_path.with_suffix(".stderr.log").open(
                "x", encoding="utf-8"
            )
            self._statistics_stream = self.output_path.with_suffix(".statistics.jsonl").open(
                "x", encoding="utf-8"
            )
        if self.native_spool:
            if self.spool_directory is not None:
                self.spool_directory.mkdir(parents=True, exist_ok=True)
                if self.rotation_size_mb is not None and (
                    self.spool_directory.stat().st_dev != self.output_path.parent.stat().st_dev
                ):
                    raise ValueError(
                        "rotating spool and final evidence must share a physical filesystem"
                    )
            self._spool = (
                Path(tempfile.mkdtemp(prefix="pvcomm-pcap-", dir=self.spool_directory))
                / self.output_path.name
            )
        command = [
            *self.command_prefix,
            "tcpdump",
            "-n",
            "-B",
            str(self.buffer_kib),
            "-i",
            self.interface,
            "-s",
            "0",
            "-U",
            "-w",
            str(self._spool or self.output_path),
        ]
        if self.immediate_mode:
            command.insert(len(self.command_prefix) + 1, "--immediate-mode")
        if self.rotation_size_mb is not None:
            command.extend(("-C", str(self.rotation_size_mb)))
        command.extend(("--", self.capture_filter))
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
            env={**os.environ, "LC_ALL": "C"},
        )
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()
        if not self._ready.wait(timeout=5) or self._process.poll() is not None:
            self.stop()
            raise RuntimeError(f"tcpdump was not ready: {''.join(self._lines)[-2000:]}")
        if self.statistics_interval_s is not None:
            if self.statistics_interval_s <= 0:
                self.stop()
                raise ValueError("capture statistics interval must be positive")
            self._monitor = threading.Thread(target=self._sample_statistics, daemon=True)
            self._monitor.start()

    def _sample_statistics(self) -> None:
        assert self.statistics_interval_s is not None
        while not self._monitor_stop.wait(self.statistics_interval_s):
            process = self._process
            if process is None or process.poll() is not None:
                return
            try:
                process.send_signal(signal.Signals["SIGUSR1"])
            except ProcessLookupError:
                return

    def _drain(self) -> None:
        assert self._process is not None and self._process.stderr is not None
        for line in self._process.stderr:
            self._lines.append(line)
            if self._stderr_stream is not None:
                self._stderr_stream.write(line)
                self._stderr_stream.flush()
                del self._lines[:-128]
            if "listening on " in line:
                self._ready.set()
            if "packets dropped by kernel" in line:
                snapshot = self._statistics()
                if len(snapshot) == 3:
                    with self._statistics_ready:
                        self._snapshots.append(snapshot)
                        del self._snapshots[:-32]
                        self._snapshot_sequence += 1
                        if self._statistics_stream is not None:
                            self._statistics_stream.write(
                                json.dumps(
                                    dict(
                                        sequence=self._snapshot_sequence,
                                        ts_mono_ns=time.monotonic_ns(),
                                        ts_utc_ns=time.time_ns(),
                                        **snapshot,
                                    )
                                )
                                + "\n"
                            )
                            self._statistics_stream.flush()
                        self._statistics_ready.notify_all()

    def _statistics(self) -> dict[str, int]:
        stderr = "".join(self._lines)
        result = {}
        for key, phrase in (
            ("packets_captured", "packets captured"),
            ("packets_received_by_filter", "packets received by filter"),
            ("packets_dropped_by_kernel", "packets dropped by kernel"),
        ):
            matches = re.findall(rf"(\d+) {phrase}", stderr)
            if matches:
                result[key] = int(matches[-1])
        return result

    def _wait_for_capture_drain(self, process: subprocess.Popen[str]) -> bool:
        # Opt-in only for the isolated Ethernet/any captures: Linux loopback
        # ps_recv can count both directions of a packet once captured by pcap.
        # Callers must first stop every owned traffic producer. SIGINT exits
        # tcpdump without processing all packets already buffered by libpcap.
        deadline = time.monotonic() + 5
        with self._statistics_ready:
            while process.poll() is None:
                previous = self._snapshot_sequence
                process.send_signal(signal.Signals["SIGUSR1"])
                remaining = deadline - time.monotonic()

                def snapshot_ready(previous: int = previous) -> bool:
                    return self._snapshot_sequence > previous

                if remaining <= 0 or not self._statistics_ready.wait_for(
                    snapshot_ready, timeout=remaining
                ):
                    return False
                snapshot = self._snapshots[-1]
                if (
                    snapshot["packets_captured"] + snapshot["packets_dropped_by_kernel"]
                    >= snapshot["packets_received_by_filter"]
                ):
                    return True
                # Statistics are acknowledged by the reader; poll only while
                # a measured backlog remains, bounded by the same deadline.
                self._statistics_ready.wait(timeout=min(0.05, max(0, deadline - time.monotonic())))
        return False

    def stop(self) -> int:
        process = self._process
        if process is None:
            for stream in (self._stderr_stream, self._statistics_stream):
                if stream is not None and not stream.closed:
                    stream.close()
            return 0
        self._monitor_stop.set()
        if self._monitor is not None:
            self._monitor.join(timeout=5)
        drain_complete = True
        if self.drain_on_stop and process.poll() is None:
            drain_complete = self._wait_for_capture_drain(process)
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if self._reader is not None:
            self._reader.join(timeout=5)
        if process.stderr is not None:
            process.stderr.close()
        for stream in (self._stderr_stream, self._statistics_stream):
            if stream is not None:
                stream.close()
        if self.rotation_size_mb is not None and self._spool is not None:
            prefix = self._spool.name
            sources = list(self._spool.parent.glob(prefix + "*"))
            sources.sort(key=lambda p: int(p.name.removeprefix(prefix) or "0"))
            if not sources:
                raise RuntimeError("rotating capture produced no retained shards")
            destination = self.output_path.with_suffix("")
            if destination.exists():
                raise FileExistsError("rotating evidence destination already exists")
            # Both directories were checked on the same filesystem. One atomic
            # rename retains original shard bytes without copying a week of data.
            self._spool.parent.rename(destination)
            self.shards = tuple(destination / p.name for p in sources)
            self._spool = None
        elif self._spool is not None and self._spool.exists():
            # Finalize once, after capture exit. On a failed copy retain the
            # native spool; never remove the sole surviving PCAP evidence.
            self._copy_verified(self._spool, self.output_path)
            self._spool.unlink()
            self._spool.parent.rmdir()
            self._spool = None
        stderr = "".join(self._lines)
        self.stats["buffer_size_kib"] = self.buffer_kib
        self.stats.update(self._statistics())
        if self.drain_on_stop:
            self.stats["drain_complete"] = int(drain_complete)
        if self.rotation_size_mb is None:
            self.output_path.with_suffix(".stderr.log").write_text(stderr, encoding="utf-8")
            self.shards = (self.output_path,) if self.output_path.exists() else ()
        self._process = None
        if not drain_complete:
            raise RuntimeError(f"capture did not drain before its deadline: {self.output_path}")
        return int(process.returncode or 0)

    @staticmethod
    def _copy_verified(source_path: Path, target: Path) -> None:
        with source_path.open("rb") as source, target.open("xb") as destination:
            shutil.copyfileobj(source, destination)
        if target.stat().st_size != source_path.stat().st_size:
            raise RuntimeError(f"capture spool copy incomplete: {source_path}")
        with source_path.open("rb") as source, target.open("rb") as destination:
            if (
                hashlib.file_digest(source, "sha256").digest()
                != hashlib.file_digest(destination, "sha256").digest()
            ):
                raise RuntimeError(f"capture spool hash mismatch: {source_path}")

    @property
    def process_running(self) -> bool:
        return self._process is not None and self._process.poll() is None
