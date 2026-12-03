"""Synthetic storage/process fixtures, not a real tcpdump acceptance result."""

import io
import struct
from pathlib import Path
from typing import Any

import pytest

from pvcomm.capture.pcap_stream import stream_pcap_shards
from pvcomm.capture.tcpdump import TcpdumpCapture

HEADER = b"\xd4\xc3\xb2\xa1" + struct.pack("<HHIIII", 2, 4, 0, 0, 65535, 1)


def record(data: bytes) -> bytes:
    return struct.pack("<IIII", 100, 50, len(data), len(data)) + data


def test_shard_stream_preserves_every_record_and_file_boundary(tmp_path: Path) -> None:
    paths = [tmp_path / f"part{i}" for i in range(3)]
    pieces = [record(b"first"), record(b"second") + record(b"third"), b""]
    for path, piece in zip(paths, pieces, strict=True):
        path.write_bytes(HEADER + piece)
    output = io.BytesIO()
    index = stream_pcap_shards(paths, output)
    assert output.getvalue() == HEADER + b"".join(pieces)
    assert [r["packet_count"] for r in index] == [1, 2, 0]
    assert index[1]["first_packet_index"] == 2
    assert index[1]["last_packet_index"] == 3


@pytest.mark.parametrize("problem", ["header", "tail", "packet", "format"])
def test_bad_shards_are_rejected_without_repair(tmp_path: Path, problem: str) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    first.write_bytes(HEADER + record(b"first"))
    contents = {
        "header": HEADER[:12],
        "tail": HEADER + b"tail",
        "packet": HEADER + record(b"data")[:-1],
        "format": HEADER[:-4] + struct.pack("<I", 113),
    }
    second.write_bytes(contents[problem])
    with pytest.raises(ValueError):
        stream_pcap_shards([first, second], io.BytesIO())
    assert second.read_bytes() == contents[problem]


def test_rotating_spool_uses_owned_disk_and_never_ring_overwrites(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("pvcomm.capture.tcpdump.sys.platform", "linux")
    commands = []

    class Process:
        def __init__(self, command: list[str], **kwargs: Any) -> None:
            commands.append(command)
            self.stderr = io.StringIO("tcpdump: listening on p1\n")
            self.returncode: int | None = None
            self.pid = 123
            path = Path(command[command.index("-w") + 1])
            path.with_name(path.name + "0").write_bytes(HEADER + record(b"first"))
            path.with_name(path.name + "1").write_bytes(HEADER + record(b"second"))

        def poll(self) -> int | None:
            return self.returncode

        def send_signal(self, signal: object) -> None:
            self.returncode = 0

        def wait(self, timeout: float) -> int:
            self.returncode = 0
            return 0

    monkeypatch.setattr("pvcomm.capture.tcpdump.subprocess.Popen", Process)
    capture = TcpdumpCapture(
        "p1",
        tmp_path / "primary.pcap",
        "tcp",
        native_spool=True,
        spool_directory=tmp_path / ".spools",
        rotation_size_mb=1,
    )
    capture.start()
    assert str(tmp_path / ".spools") in str(capture.active_path)
    assert "-W" not in commands[0] and commands[0][commands[0].index("-C") + 1] == "1"
    assert capture.stop() == 0
    assert len(capture.shards) == 2
    assert all(p.parent == tmp_path / "primary" for p in capture.shards)
    assert capture.shards[0].read_bytes() == HEADER + record(b"first")
    assert not list((tmp_path / ".spools").iterdir())
    with pytest.raises(FileExistsError):
        TcpdumpCapture(
            "p1",
            tmp_path / "primary.pcap",
            "tcp",
            native_spool=True,
            spool_directory=tmp_path / ".spools",
            rotation_size_mb=1,
        ).start()
