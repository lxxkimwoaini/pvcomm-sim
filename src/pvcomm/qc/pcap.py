"""Independent classic-PCAP/TCP reassembly for the bounded IPv4 lab.

This reads real captured bytes. It does not create or transmit protocol frames.
Unsupported/truncated captures fail explicitly instead of inflating parse rates.
"""

from __future__ import annotations

import socket
import struct
import tempfile
from collections import defaultdict
from collections.abc import Callable, Iterator, MutableMapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pvcomm.capture.artifacts import capture_members
from pvcomm.storage.tcp_evidence import TCPByteEvidence


def read_capture_apdus(
    root: Path,
    capture: dict[str, Any],
    *,
    record_sink: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """One TCP state across manifest-ordered shards, with disk byte evidence."""
    paths = [path for path, _digest in capture_members(root, capture)]
    with tempfile.TemporaryDirectory(prefix=".capture-reassembly-", dir=root) as temporary:
        return read_apdus(paths, work_directory=Path(temporary), record_sink=record_sink)


@dataclass
class Stream:
    base_seq: int
    cursor: int = 0
    pending: MutableMapping[int, tuple[int, int, int]] = field(default_factory=dict)
    history: dict[int, int] | TCPByteEvidence = field(default_factory=dict)
    assembled: list[tuple[int, int, int]] = field(default_factory=list)

    def feed(self, seq: int, data: bytes, index: int, timestamp: int) -> list[dict[str, Any]]:
        return list(self.feed_iter(seq, data, index, timestamp))

    def feed_iter(
        self, seq: int, data: bytes, index: int, timestamp: int
    ) -> Iterator[dict[str, Any]]:
        offset = (seq - self.base_seq) % (2**32)
        if offset > 2**31:
            raise ValueError("TCP sequence predates the captured handshake")
        for i, value in enumerate(data, start=offset):
            previous = self.history.get(i)
            if previous is not None and previous != value:
                raise ValueError("conflicting TCP retransmission")
            if i >= self.cursor:
                self.pending.setdefault(i, (value, index, timestamp))
            self.history[i] = value
        while self.cursor in self.pending:
            self.assembled.append(self.pending.pop(self.cursor))
            self.cursor += 1
            yield from self._frames(index, timestamp)

    def _frames(self, index: int, timestamp: int) -> Iterator[dict[str, Any]]:
        while len(self.assembled) >= 2:
            if self.assembled[0][0] != 0x68:
                raise ValueError("TCP application stream does not start with IEC 104")
            size = self.assembled[1][0] + 2
            if not 6 <= size <= 255:
                raise ValueError("invalid IEC 104 APDU length")
            if len(self.assembled) < size:
                break
            pieces, self.assembled = self.assembled[:size], self.assembled[size:]
            raw = bytes(item[0] for item in pieces)
            frame_type = "I" if raw[2] & 1 == 0 else "S" if raw[2] & 3 == 1 else "U"
            yield {
                "tcp_start_seq": (self.base_seq + self.cursor - len(self.assembled) - size) % 2**32,
                "data_hex": raw.hex(),
                "frame_type": frame_type,
                "send_seq": int.from_bytes(raw[2:4], "little") >> 1 if frame_type == "I" else None,
                "recv_seq": int.from_bytes(raw[4:6], "little") >> 1
                if frame_type in ("I", "S")
                else None,
                "type_id": raw[6] if frame_type == "I" and len(raw) >= 12 else None,
                "cot": raw[8] & 0x3F if frame_type == "I" and len(raw) >= 12 else None,
                "ca": int.from_bytes(raw[10:12], "little")
                if frame_type == "I" and len(raw) >= 12
                else None,
                # Complete later PDUs can wait behind a sequence gap even
                # when all their own bytes arrived earlier. The gap-closing
                # packet is a causal TCP delivery dependency, too.
                "source_frame_refs": sorted({index, *(item[1] for item in pieces)}),
                "available_at": max(timestamp, *(item[2] for item in pieces)),
            }

    def fragment(self) -> dict[str, Any]:
        result: dict[str, Any] = dict(
            assembled_bytes=len(self.assembled),
            pending_bytes=len(self.pending),
            next_expected_tcp_seq=(self.base_seq + self.cursor) % 2**32,
        )
        if self.pending and len(self.pending) <= 255:
            offsets = sorted(self.pending)
            pieces = [self.pending[i] for i in offsets]
            result.update(
                gap_bytes=offsets[0] - self.cursor,
                pending_tcp_seq=(self.base_seq + offsets[0]) % 2**32,
                contiguous=offsets == list(range(offsets[0], offsets[-1] + 1)),
                data_hex=bytes(p[0] for p in pieces).hex(),
                source_frame_refs=sorted({p[1] for p in pieces}),
                first_capture_utc_ns=min(p[2] for p in pieces),
                last_capture_utc_ns=max(p[2] for p in pieces),
            )
        return result


def read_apdus(
    path: Path | Sequence[Path],
    *,
    work_directory: Path | None = None,
    record_sink: Callable[[dict[str, Any]], None] | None = None,
    payload_sink: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Carry TCP state across ordered shards; optional exact disk backing and sink."""
    streams: dict[tuple[str, str, int, int], Stream] = {}
    generations: dict[tuple[str, str, int, int], int] = defaultdict(int)
    records: list[dict[str, Any]] = []
    fragments: list[dict[str, Any]] = []
    packet_count = 0
    complete_count = 0
    paths = [path] if isinstance(path, Path) else list(path)
    if not paths:
        raise ValueError("no ordered PCAP shards")
    if work_directory is not None:
        work_directory.mkdir(parents=True, exist_ok=True)

    def retain_fragment(key: tuple[str, str, int, int], stream: Stream) -> None:
        if stream.assembled or stream.pending:
            fragments.append(
                dict(
                    src_ip=key[0],
                    dst_ip=key[1],
                    src_port=key[2],
                    dst_port=key[3],
                    connection_generation=generations[key],
                    **stream.fragment(),
                )
            )

    with ExitStack() as resources:
        for shard in paths:
            with shard.open("rb") as source:
                header = source.read(24)
                formats = {
                    b"\xd4\xc3\xb2\xa1": ("<", 1000),
                    b"\xa1\xb2\xc3\xd4": (">", 1000),
                    b"\x4d\x3c\xb2\xa1": ("<", 1),
                    b"\xa1\xb2\x3c\x4d": (">", 1),
                }
                if header[:4] not in formats or len(header) != 24:
                    raise ValueError("only complete classic PCAP is supported")
                endian, multiplier = formats[header[:4]]
                linktype = struct.unpack(endian + "I", header[20:24])[0]
                if linktype not in (0, 1, 113, 276):
                    raise ValueError(f"unsupported PCAP link type: {linktype}")
                while record_header := source.read(16):
                    if len(record_header) != 16:
                        raise ValueError("truncated PCAP record header")
                    sec, subsec, size, original = struct.unpack(endian + "IIII", record_header)
                    packet = source.read(size)
                    if len(packet) != size or size != original:
                        raise ValueError("truncated captured packet")
                    packet_count += 1
                    timestamp = sec * 1_000_000_000 + subsec * multiplier
                    network_offset = {0: 4, 1: 14, 113: 16, 276: 20}[linktype]
                    if linktype == 0:  # Npcap loopback DLT_NULL, native-endian AF_INET
                        if struct.unpack_from(endian + "I", packet)[0] != socket.AF_INET:
                            continue
                    else:
                        ethertype_offset = {1: 12, 113: 14, 276: 0}[linktype]
                        if packet[ethertype_offset : ethertype_offset + 2] != b"\x08\x00":
                            continue
                    ip = packet[network_offset:]
                    if len(ip) < 20 or ip[0] >> 4 != 4:
                        raise ValueError("invalid IPv4 packet")
                    ihl = (ip[0] & 15) * 4
                    total = int.from_bytes(ip[2:4], "big")
                    if len(ip) < total or int.from_bytes(ip[6:8], "big") & 0x3FFF:
                        raise ValueError("fragmented or truncated IPv4 is unsupported")
                    if ip[9] != 6:
                        continue
                    tcp = ip[ihl:total]
                    if len(tcp) < 20:
                        raise ValueError("truncated TCP header")
                    sport, dport, seq = struct.unpack("!HHI", tcp[:8])
                    key = (socket.inet_ntoa(ip[12:16]), socket.inet_ntoa(ip[16:20]), sport, dport)
                    syn = bool(tcp[13] & 2)
                    if syn and (key not in streams or streams[key].base_seq != (seq + 1) % 2**32):
                        if key in streams:
                            retain_fragment(key, streams[key])
                            history = streams[key].history
                            if isinstance(history, TCPByteEvidence):
                                history.close()
                        if work_directory is not None:
                            store = TCPByteEvidence(
                                work_directory / f"tcp-{packet_count:012d}.sqlite"
                            )
                            resources.callback(store.close)
                            streams[key] = Stream(
                                (seq + 1) % 2**32, pending=store.pending, history=store
                            )
                        else:
                            streams[key] = Stream((seq + 1) % 2**32)
                        generations[key] += 1
                    payload = tcp[(tcp[12] >> 4) * 4 :]
                    if not payload:
                        continue
                    if payload_sink is not None:
                        payload_sink(
                            dict(
                                src_port=sport,
                                dst_port=dport,
                                seq=seq,
                                size=len(payload),
                                packet=packet_count,
                                at=timestamp,
                            )
                        )
                    if key not in streams:
                        raise ValueError("application data without a captured TCP handshake")
                    for row in streams[key].feed_iter(
                        (seq + int(syn)) % 2**32, payload, packet_count, timestamp
                    ):
                        complete_count += 1
                        record = {
                            **row,
                            "packet_index": row["source_frame_refs"][-1],
                            "src_ip": key[0],
                            "dst_ip": key[1],
                            "src_port": sport,
                            "dst_port": dport,
                            "connection_generation": generations[key],
                        }
                        if record_sink is None:
                            records.append(record)
                        else:
                            record_sink(record)
        for key, stream in streams.items():
            retain_fragment(key, stream)
    incomplete = sum(row["assembled_bytes"] + row["pending_bytes"] for row in fragments)
    return {
        "packet_count": packet_count,
        "complete_apdu_count": complete_count,
        "incomplete_byte_count": incomplete,
        "incomplete_streams": fragments,
        "apdus": records,
    }
