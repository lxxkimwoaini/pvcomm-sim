"""V2 P0 and master-only object projection for the installed IEC 104 point profile."""

import importlib
import json
import math
import struct
from bisect import bisect_right
from collections import defaultdict, deque
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path
from typing import Any

from pvcomm.capture.artifacts import capture_members
from pvcomm.config.lab import V01StationConfig, load_v01_config
from pvcomm.protocol.reporting import measurement_objects
from pvcomm.qc.pcap import read_apdus
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

MASTER_FIELDS = {
    "record_id": "string",
    "session_id": "string",
    "packet_id": "int64",
    "packet_refs": "list<int64>",
    "apdu_id": "int64",
    "object_index": "int64",
    "available_at": "int64",
    "wire_at": "int64",
    "station_id": "string",
    "ca": "int64",
    "ioa": "int64",
    "type_id": "int64",
    "cot": "int64",
    "negative_confirm": "bool",
    "test": "bool",
    "direction": "string",
    "value": "float64",
    "value_status": "string",
    "quality_raw": "int64",
    "quality_valid": "bool",
    "has_source_time": "bool",
    "application_observed": "bool",
}
ONLINE = (
    "station_id",
    "ioa",
    "type_id",
    "cot",
    "direction",
    "value",
    "value_status",
    "quality_raw",
    "quality_valid",
    "has_source_time",
    "negative_confirm",
    "test",
    "available_at",
)
COTS = {"PERIODIC": 1, "SPONTANEOUS": 3, "INTERROGATED_BY_STATION": 20}
POINTS = frozenset((1001, 1002, 1003, 1006, 2001, 3001))
Row = dict[str, Any]


def online_batches(
    records: Iterable[Row], before: int, masked: frozenset[str] = frozenset()
) -> Iterator[tuple[int, list[Row]]]:
    """Yield whole simultaneous batches. Build features only from this projection."""
    visible = []
    for row in records:
        at = row["available_at"]
        if at is None or at >= before or row["ioa"] not in POINTS | {0}:
            continue
        public = {key: row[key] for key in ONLINE}
        if row["record_id"] in masked:
            public["value"] = None
            public["value_status"] = "masked"
        visible.append(public)
    visible.sort(key=lambda row: row["available_at"])
    for at, batch in groupby(visible, key=lambda row: row["available_at"]):
        yield at, list(batch)


def _published(row: Row) -> int | None:
    if row.get("available_at") is not None:
        return int(row["available_at"])
    if "ts_event" not in row:
        return None
    stamp = datetime.fromisoformat(row["ts_event"])
    if stamp.utcoffset() is None:
        return None
    delta = stamp - datetime(1970, 1, 1, tzinfo=UTC)
    return ((delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds) * 1000


def _key(value: float | None) -> bytes | None:
    return struct.pack("<f", value) if value is not None and math.isfinite(value) else None


def _applications(root: Path, run_id: str) -> dict[tuple[Any, ...], deque[int]]:
    queues: dict[tuple[Any, ...], deque[int]] = defaultdict(deque)
    epochs: dict[str, int] = defaultdict(int)
    starts: dict[str, list[int]] = defaultdict(list)
    opened: set[str] = set()
    events = list((root / "observed").glob("master_events*.jsonl"))
    if not events:
        raise ValueError("missing master application ledger")
    for event in iter_jsonl(events):
        if event["run_id"] != run_id:
            raise ValueError("foreign application ledger")
        station = event.get("station_id")
        if not station:
            continue
        kind = event["event_type"]
        if kind == "master_connection_state":
            state = event["state"]
            if state.startswith("CLOSED"):
                opened.discard(station)
            elif state in ("OPEN", "OPEN_MUTED") and station not in opened:
                epochs[station] += 1
                starts[station].append(event["ts_mono_ns"])
                opened.add(station)
            continue
        key: tuple[Any, ...]
        if kind == "master_observed_point":
            key = (
                station,
                epochs[station],
                event["ioa"],
                COTS.get(event["cot"]),
                _key(event["value"]),
            )
        elif kind == "master_command_confirmation":
            key = (station, epochs[station], event["data_hex"])
        elif kind in ("master_command_sent", "master_command_attempt"):
            key = (station, epochs[station], 3001, 6, _key(event["target_kw"]))
        else:
            continue
        at = _published(event)
        if at is not None:
            queues[key].append(at)
    # For control ASDUs handled by c104 internally, use the master's complete
    # APDU callback. Never substitute a terminal or P1 timestamp.
    raw_logs = list((root / "observed").glob("master_apdu_events*.jsonl"))
    for event in iter_jsonl(raw_logs):
        if event["run_id"] != run_id:
            raise ValueError("foreign master raw ledger")
        station = event["station_id"]
        at = _published(event)
        if at is not None and "ts_mono_ns" in event:
            epoch = bisect_right(starts[station], event["ts_mono_ns"])
            queues[(station, epoch, event["direction"], event["data_hex"])].append(at)
    return queues


def project(
    root: Path, run_id: str, stations: tuple[V01StationConfig, ...], frames: Iterable[Row]
) -> list[Row]:
    queues = _applications(root, run_id)
    sessions: dict[str, dict[tuple[Any, ...], int]] = defaultdict(dict)
    rows = []
    for apdu, frame in enumerate(frames):
        if frame["frame_type"] != "I":
            continue
        data = bytes.fromhex(frame["data_hex"])
        ca, kind, cot = frame["ca"], frame["type_id"], frame["cot"]
        candidates = [
            s
            for s in stations
            if s.port in (frame["src_port"], frame["dst_port"]) and ca in (s.common_address, 65535)
        ]
        if len(candidates) != 1:
            raise ValueError("ambiguous P0 station")
        site = candidates[0]
        station = site.station_id
        incoming = frame["src_port"] == site.port
        endpoints = ((frame["src_ip"], frame["src_port"]), (frame["dst_ip"], frame["dst_port"]))
        flow = (*sorted(endpoints), frame["connection_generation"])
        epoch = sessions[station].setdefault(flow, len(sessions[station]) + 1)
        objects: list[tuple[int, float | None, int | None]]
        if kind in (1, 13) and not incoming:
            raise ValueError("unexpected outbound measurement")
        if kind in (1, 13):
            objects = list(measurement_objects(data))
        elif kind in (50, 100, 103) and data[7] == 1:
            if len(data) != {50: 20, 100: 16, 103: 22}[kind]:
                raise ValueError("unexpected control object size")
            ioa = int.from_bytes(data[12:15], "little")
            if ioa != (3001 if kind == 50 else 0):
                raise ValueError("unexpected control IOA")
            value = struct.unpack_from("<f", data, 15)[0] if kind == 50 else None
            objects = [(ioa, value, None)]
        else:
            raise ValueError(f"unsupported P0 ASDU profile {kind}")
        for index, (ioa, value, quality) in enumerate(objects):
            if kind in (1, 13) and ioa not in POINTS:
                continue
            key: tuple[Any, ...] = (station, epoch, ioa, cot, _key(value))
            if kind == 50 and cot == 7:
                key = (station, epoch, frame["data_hex"])
            wire = frame["available_at"]
            callbacks = queues.get(key)
            published = callbacks.popleft() if callbacks else None
            if kind in (100, 103) or (kind == 50 and cot == 7 and published is None):
                direction = "master_receive" if incoming else "master_send"
                raw = queues.get((station, epoch, direction, frame["data_hex"]))
                if raw:
                    published = raw.popleft()
            status = "absent" if value is None else "present"
            if value is not None and not math.isfinite(value):
                value, status = None, "non_finite"
            rows.append(
                dict(
                    record_id=f"{apdu}.{index}",
                    session_id=f"{station}.{epoch}",
                    packet_id=frame["packet_index"],
                    packet_refs=frame["source_frame_refs"],
                    apdu_id=apdu,
                    object_index=index,
                    wire_at=wire,
                    available_at=max(wire, published) if published is not None else None,
                    station_id=station,
                    ca=ca,
                    ioa=ioa,
                    type_id=kind,
                    cot=cot,
                    negative_confirm=bool(data[8] & 64),
                    test=bool(data[8] & 128),
                    direction="receive" if incoming else "send",
                    value=value,
                    value_status=status,
                    quality_raw=quality,
                    quality_valid=quality == 0 if quality is not None else None,
                    has_source_time=kind == 103,
                    application_observed=published is not None,
                )
            )
    return rows


def known_context(events: Iterable[Row], before: int) -> list[Row]:
    """U(t) only consumes published master context; commands come from verified send rows."""
    context = []
    for event in events:
        at = _published(event)
        if at is None or at >= before:
            continue
        kind = event.get("event_type")
        if kind == "master_connection_state":
            context.append(
                dict(
                    station_id=event["station_id"],
                    available_at=at,
                    event_type=kind,
                    state=event["state"],
                )
            )
        elif kind == "master_maintenance_plan":
            context.append(
                dict(
                    station_id=event["station_id"],
                    available_at=at,
                    event_type=kind,
                    start=event["window_start_utc_ns"],
                    end=event["window_end_utc_ns"],
                )
            )
        elif (event.get("type_id"), event.get("cot"), event.get("direction")) == (50, 6, "send"):
            context.append(
                dict(
                    station_id=event["station_id"],
                    available_at=at,
                    event_type="command",
                    target_kw=event["value"],
                )
            )
    return sorted(context, key=lambda row: row["available_at"])


def export_master_records(root: Path, dest: Path, *, evidence_track: str | None = None) -> Row:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    if dest.exists() or dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("select a fresh output directory outside the source run")
    stations: tuple[V01StationConfig, ...]
    capture: Row | None
    if (root / "probe.json").exists():
        manifest = json.loads((root / "probe.json").read_text(encoding="utf-8"))
        stations = (V01StationConfig.model_validate(manifest["config"]["station"]),)
        run_id = "phase1_probe"
        capture = dict(path="primary.pcap", sha256=manifest["sha256"])
    else:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        cfg = load_v01_config(root / "scenario.yaml")
        stations = cfg.stations
        run_id = cfg.run_id
        if manifest["status"] != "completed" or run_id != manifest["run_id"]:
            raise ValueError("inconsistent or unfinished source")
        capture = manifest.get("pcap", {}).get("primary")
        if capture is None:
            capture = next(
                (c for c in manifest["captures"] if c["path"] == "raw/pcap/primary.pcap"), None
            )
        if not capture:
            raise ValueError("missing P0")
    members = capture_members(root, capture)
    if any(file_sha256(path) != digest for path, digest in members):
        raise ValueError("P0 digest mismatch")
    parsed = read_apdus([path for path, _ in members])
    if parsed["incomplete_byte_count"]:
        raise ValueError("incomplete P0 in short-run export")
    rows = project(root, run_id, stations, parsed["apdus"])
    if not rows:
        raise ValueError("no P0 objects")
    schema = pa.schema(
        [
            (k, pa.list_(pa.int64()) if k == "packet_refs" else pa.type_for_alias(v))
            for k, v in MASTER_FIELDS.items()
        ]
    )
    dest.mkdir(parents=True, exist_ok=False)
    output = dest / "master_records.parquet"
    table = pa.Table.from_pylist(rows, schema=schema)
    if evidence_track:
        table = table.append_column("evidence_track", pa.array([evidence_track] * len(rows)))
    pq.write_table(table, output, compression="zstd")
    result = dict(
        version="2.0-records.1",
        rows=len(rows),
        sha256=file_sha256(output),
        source_sha256=[digest for _, digest in members],
        unlinked=sum(r["available_at"] is None for r in rows),
    )
    (dest / "manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
