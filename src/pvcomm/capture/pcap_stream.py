"""Feed ordered storage shards into one dissector without resetting TCP state."""

import struct
from collections.abc import Sequence
from pathlib import Path
from typing import IO


def stream_pcap_shards(paths: Sequence[Path], sink: IO[bytes]) -> list[dict[str, int | str]]:
    """Copy original records verbatim; discard only repeated PCAP file headers.

    This accepts storage shards from one owned capture, never independent runs.
    No packet is generated, sorted, retimed, filtered or filled in.
    """
    if not paths:
        raise ValueError("no retained capture shards")
    first_header = None
    packet_index = 0
    boundaries: list[dict[str, int | str]] = []
    for path in paths:
        with path.open("rb") as source:
            header = source.read(24)
            formats = {
                b"\xd4\xc3\xb2\xa1": "<",
                b"\xa1\xb2\xc3\xd4": ">",
                b"\x4d\x3c\xb2\xa1": "<",
                b"\xa1\xb2\x3c\x4d": ">",
            }
            if len(header) != 24 or header[:4] not in formats:
                raise ValueError("invalid classic PCAP shard header")
            if first_header is None:
                first_header = header
                sink.write(header)
            elif header != first_header:
                raise ValueError("capture shard format changed within the same run")
            endian = formats[header[:4]]
            snaplen = struct.unpack(endian + "I", header[16:20])[0]
            if snaplen > 16 * 1024 * 1024:
                raise ValueError("capture snapshot size exceeds bounded lab format")
            first = packet_index + 1
            while record := source.read(16):
                if len(record) != 16:
                    raise ValueError("truncated capture shard record header")
                _, _, size, _ = struct.unpack(endian + "IIII", record)
                if size > snaplen:
                    raise ValueError("capture record exceeds declared snapshot size")
                data = source.read(size)
                if len(data) != size:
                    raise ValueError("truncated capture shard packet")
                sink.write(record)
                sink.write(data)
                packet_index += 1
            boundaries.append(
                dict(
                    path=str(path),
                    first_packet_index=first,
                    last_packet_index=packet_index,
                    packet_count=packet_index - first + 1,
                )
            )
    return boundaries
