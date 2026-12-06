"""Fail-closed A01 send-attempt evidence; never wire delivery or business labels."""

import json
import re
from collections import defaultdict, deque
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

from pvcomm.capture.socket_audit import BOUNDED_VERSION, PREFIX_BYTES, VERSION
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.qc.v01 import _raw_messages
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

TESTFR_ACT = "680443000000"
PREFIX = re.compile(r"^(\d+\.\d+) (sendto|shutdown|close)\((\d+)<TCP:\[([^\]]+)\]>(.*)$")
SEND = re.compile(r'^, "((?:\\x[0-9a-f]{2})+)", (\d+), [^,]+, NULL, 0\) = (-?\d+)(?: (\w+).*)?$')
PREFIX_SEND = re.compile(
    r'^, "((?:\\x[0-9a-f]{2})*)"(\.\.\.)?, (\d+), [^,]+, NULL, 0\) = (-?\d+)(?: (\w+).*)?$'
)
RETURN = re.compile(r"^\)?(?:, SHUT_RDWR\))? = (-?\d+)(?: (\w+).*)?$")


def transport_control(data: bytes) -> bool:
    """Accept only complete, structurally valid IEC 104 S/U control frames."""
    return (
        len(data) == 6
        and data[:2] == b"\x68\x04"
        and (
            data[2:4] == b"\x01\x00"
            and data[4] & 1 == 0
            or data[2] in (0x07, 0x0B, 0x13, 0x23, 0x43, 0x83)
            and data[3:] == b"\x00\x00\x00"
        )
    )


def configured_telemetry(data: bytes, common_address: int, points: dict[int, int]) -> bool:
    """Validate every ASDU object against this station's configured telemetry table."""
    if not (
        16 <= len(data) <= 255
        and data[0] == 0x68
        and data[1] == len(data) - 2
        and not data[2] & 1
        and not data[4] & 1
        and data[8] in (1, 2, 3, 5, 11, 12, *range(20, 37))
        and data[9] == 0
        and int.from_bytes(data[10:12], "little") == common_address
    ):
        return False
    type_id, count, sequential = data[6], data[7] & 0x7F, bool(data[7] & 0x80)
    size = {1: 1, 13: 5}.get(type_id)
    if not count or size is None:
        return False
    cursor, address = 12, 0
    for index in range(count):
        if not sequential or index == 0:
            if cursor + 3 > len(data):
                return False
            address = int.from_bytes(data[cursor : cursor + 3], "little")
            cursor += 3
        else:
            address += 1
        if points.get(address) != type_id or cursor + size > len(data):
            return False
        cursor += size
    return cursor == len(data)


def iter_socket_calls(root: Path, manifest: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Validate every owned file; keep at most one bounded syscall line in memory.

    The iterator must be exhausted before accepting any result, including when
    only a short event interval is retained. A bad tail/hash outside that event
    still invalidates the audit.
    """
    contract = manifest["socket_audit"]
    bounded = contract["version"] == BOUNDED_VERSION
    expected = {"master", *(f"rtu{i}" for i in range(1, len(manifest["network"]["rtus"]) + 1))}
    if not (
        contract["version"] in (VERSION, BOUNDED_VERSION)
        and contract["scope"] == "Oracle"
        and contract["completed"] is True
        and set(contract["workers"]) == expected
        and manifest["dependencies"]["c104"] == "2.2.1"
    ):
        raise ValueError("socket audit contract or worker identities disagree")
    if bounded and not (
        contract.get("profile") == "testfr_prefix_v1"
        and type(contract.get("payload_limit_bytes")) is int
        and contract["payload_limit_bytes"] == PREFIX_BYTES
        and contract.get("payload_semantics") == "prefix_only_full_payload_in_P0_P1"
    ):
        raise ValueError("socket audit bounded payload contract disagrees")
    paths = []
    sends: set[str] = set()
    for item in contract["files"]:
        path = root / item["path"]
        role = item["role"]
        if (
            role not in expected
            or path.parent.resolve() != (root / "truth/socket_audit").resolve()
            or not re.fullmatch(re.escape(role) + r"\.[1-9][0-9]*", path.name)
            or path.is_symlink()
        ):
            raise ValueError("socket audit path is outside its owned worker evidence")
        if file_sha256(path) != item["sha256"] or item["trace_exit_code"] != 0:
            raise ValueError("socket audit hash or completion disagrees")
        paths.append(path.resolve())
        last = ""
        for index, line in enumerate(_socket_lines(path, bounded=bounded), 1):
            last = line
            match = PREFIX.fullmatch(line)
            if match is None:
                if "sendto(" in line or "<... sendto resumed>" in line:
                    raise ValueError("unsupported or incomplete socket send evidence")
                continue
            timestamp, operation, fd, socket, remainder = match.groups()
            row: dict[str, Any] = {
                "role": role,
                "ts_utc_ns": int(Decimal(timestamp) * 1_000_000_000),
                "operation": operation,
                "fd": int(fd),
                "socket": socket,
                "evidence_ref": f"{item['path']}:{index}",
            }
            result = (
                (PREFIX_SEND if bounded else SEND).fullmatch(remainder)
                if operation == "sendto"
                else RETURN.fullmatch(remainder)
            )
            if result is None:
                raise ValueError("unsupported TCP syscall evidence")
            if operation == "sendto":
                if bounded:
                    escaped, truncated, size, returned, error = result.groups()
                    prefix = escaped.replace("\\x", "")
                    complete = int(size) <= PREFIX_BYTES
                    if (
                        len(prefix) != min(int(size), PREFIX_BYTES) * 2
                        or bool(truncated) == complete
                    ):
                        raise ValueError("bounded TCP syscall prefix or truncation disagrees")
                    row.update(
                        data_hex=prefix if complete else None,
                        size=int(size),
                        payload_complete=complete,
                        payload_prefix_hex=prefix,
                    )
                else:
                    escaped, size, returned, error = result.groups()
                    row.update(data_hex=escaped.replace("\\x", ""), size=int(size))
                    if len(row["data_hex"]) != int(size) * 2:
                        raise ValueError("truncated TCP syscall payload")
            else:
                returned, error = result.groups()
            row.update(returned=int(returned), error=error)
            if operation == "sendto":
                sends.add(role)
            yield row
        if "+++ exited with 0 +++" not in last:
            raise ValueError("socket audit hash or completion disagrees")
    actual = {p.resolve() for p in (root / "truth/socket_audit").glob("*") if p.is_file()}
    if len(paths) != len(set(paths)) or set(paths) != actual:
        raise ValueError("socket audit file inventory disagrees")
    for role, worker in contract["workers"].items():
        if (root / f"truth/socket_audit/{role}.{worker['worker_pid']}").resolve() not in actual:
            raise ValueError("socket audit omits an owned main worker")
        if role not in sends:
            raise ValueError("socket audit omits owned worker TCP sends")


def _socket_lines(path: Path, *, bounded: bool = False) -> Iterator[str]:
    # -s 65535 with -xx is < 1 MiB including syscall metadata. Do not permit
    # corrupt evidence to allocate an unbounded line before rejecting it.
    maximum = 4096 if bounded else 1024 * 1024
    with path.open("rb") as stream:
        while line := stream.readline(maximum + 1):
            if len(line) > maximum:
                raise ValueError("socket audit line exceeds the evidence bound")
            yield line.decode("utf-8").rstrip("\r\n")


def read_socket_calls(root: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Retained short-evidence interface; event QC uses socket_call_window."""
    return sorted(
        iter_socket_calls(root, manifest), key=lambda r: (r["ts_utc_ns"], r["evidence_ref"])
    )


def socket_call_window(
    root: Path, manifest: dict[str, Any], start: int, end: int
) -> tuple[list[dict[str, Any]], int]:
    if start >= end:
        raise ValueError("invalid socket evidence interval")
    calls = []
    count = 0
    for row in iter_socket_calls(root, manifest):
        count += 1
        if start <= row["ts_utc_ns"] < end:
            calls.append(row)
    calls.sort(key=lambda r: (r["ts_utc_ns"], r["evidence_ref"]))
    return calls, count


def account_socket_quality(experiment: dict[str, Any], socket_evidence: dict[str, Any]) -> None:
    """A01-only accounting; retain the strict result and all numerical checks."""
    quality = experiment["data_quality"]["checks"]
    strict_callbacks = quality["business_callback_correspondence"]
    original = strict_callbacks["evidence"]
    if (
        socket_evidence["passed"]
        and original["missing_callbacks"] == 0
        and original["extra_callbacks"] == socket_evidence["count"]
    ):
        quality["business_callback_correspondence"] = {
            "passed": True,
            "strict_normal_comparison": strict_callbacks,
            "socket_attempt_resolution": socket_evidence,
        }
    quality["a01_kernel_socket_evidence"] = socket_evidence
    experiment["qc_version"] += "+A01-kernel-socket-evidence.2"
    experiment["data_quality"]["passed"] = all(c["passed"] for c in quality.values())
    experiment["passed"] = (
        experiment["run_integrity"]["passed"] and experiment["data_quality"]["passed"]
    )


def resolve_test_attempts(
    extras: list[dict[str, Any]],
    calls: list[dict[str, Any]],
    addresses: dict[str, str],
    start: int,
    end: int,
) -> dict[str, Any]:
    resolved: list[dict[str, Any]] = []
    used = set()
    for row in extras:
        raw = bytes.fromhex(row["data_hex"])
        candidates = [
            c
            for c in calls
            if c["role"] == "master"
            and c["operation"] == "sendto"
            and c["data_hex"] == row["data_hex"]
            and c["size"] == c["returned"] == 6
            and c.get("error") is None
            and c["evidence_ref"] not in used
            and c["socket"].endswith(f"->{addresses.get(row['station_id'])}:2404")
            and start <= c["ts_utc_ns"] < end
            and abs(c["ts_utc_ns"] - row["ts_event_utc_ns"]) <= 100_000_000
        ]
        if (
            row["direction"] != "master_send"
            or not transport_control(raw)
            or not start <= row["ts_event_utc_ns"] < end
            or len(candidates) != 1
        ):
            return {"passed": False, "resolved": resolved, "unresolved_event": row["event_id"]}
        send = candidates[0]
        following = sorted(
            (
                c
                for c in calls
                if c["role"] == "master"
                and c["fd"] == send["fd"]
                and c.get("socket") == send["socket"]
                and send["ts_utc_ns"] < c["ts_utc_ns"] < end
            ),
            key=lambda c: c["ts_utc_ns"],
        )
        closed = next((c for c in following if c["operation"] == "close"), None)
        disconnected = next(
            (c for c in following if c["operation"] == "shutdown" and c["error"] == "ENOTCONN"),
            None,
        )
        if not (
            closed
            and closed["returned"] == 0
            and closed.get("error") is None
            and disconnected
            and disconnected["returned"] == -1
            and disconnected["ts_utc_ns"] < closed["ts_utc_ns"]
        ):
            return {"passed": False, "resolved": resolved, "unresolved_event": row["event_id"]}
        used.add(send["evidence_ref"])
        resolved.append(
            {
                "raw_event_id": row["event_id"],
                "send": send,
                "disconnected": disconnected,
                "closed": closed,
                "classification": (
                    "kernel_accepted_TESTFR_attempt_not_observed_on_interface"
                    if row["data_hex"] == TESTFR_ACT
                    else "kernel_accepted_control_attempt_not_observed_on_interface"
                ),
            }
        )
    return {"passed": True, "resolved": resolved, "count": len(resolved)}


def audit_unobserved_tests(
    root: Path, events: list[dict[str, Any]], targets: tuple[str, ...]
) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    start = next(r["ts_event_utc_ns"] for r in events if r["event_type"] == "fault_active")
    end = min(r["ts_event_utc_ns"] for r in events if r["event_type"] == "restore_requested")
    try:
        calls, call_count = socket_call_window(root, manifest, start, end)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        return {"passed": False, "error": str(exc)}
    queues: dict[tuple[str, str, str], deque[dict[str, Any]]] = defaultdict(deque)
    for row in _raw_messages(
        read_jsonl(list((root / "observed").glob("master_apdu_events*.jsonl")))
    ):
        queues[(row["station_id"], row["direction"], row["data_hex"])].append(row)
    config = json.loads((root / "effective_config.json").read_bytes())
    stations = config["stations"]
    addresses = {s["address"]: s["station_id"] for s in stations}
    primary = next(c for c in manifest["captures"] if c["path"] == "raw/pcap/primary.pcap")
    for row in read_capture_apdus(root, primary)["apdus"]:
        station = addresses.get(row["src_ip"], addresses.get(row["dst_ip"]))
        if station is None:
            raise ValueError("captured socket has no configured station")
        direction = "master_receive" if row["src_ip"] in addresses else "master_send"
        queue = queues[(station, direction, row["data_hex"])]
        if queue:
            queue.popleft()
    extras = [r for queue in queues.values() for r in queue]
    result = resolve_test_attempts(
        extras,
        calls,
        {s["station_id"]: s["address"] for s in stations if s["station_id"] in targets},
        start,
        end,
    )
    return {
        **result,
        "syscall_count": call_count,
        "scope": "A01_sent_S_U_only_not_application_or_received_frames",
    }
