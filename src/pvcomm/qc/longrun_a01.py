"""A01-only, actual-window protocol accounting, never received frames or labels."""

import copy
import json
import sqlite3
import tempfile
from bisect import bisect_right
from collections.abc import Generator, Iterator, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.qc.fault_fragments import resolve_control_gap
from pvcomm.qc.socket_audit import (
    account_socket_quality,
    configured_telemetry,
    iter_socket_calls,
    resolve_test_attempts,
    transport_control,
)
from pvcomm.qc.v01 import _iter_raw_messages
from pvcomm.storage.parquet import iter_jsonl


def _session_starts(root: Path) -> dict[str, list[int]]:
    """Successful TCP opens belong to their preceding connection attempt.

    OPEN_MUTED can follow the first wire bytes, so use the recorded attempt
    start, not the later OPEN notification, to separate callback sessions.
    Failed attempts never create a session that could consume another's bytes.
    """
    pending: dict[str, int] = {}
    starts: dict[str, list[int]] = {}
    for row in iter_jsonl(sorted((root / "observed").glob("master_events*.jsonl"))):
        if row.get("event_type") != "master_connection_state":
            continue
        station = row["station_id"]
        if row["state"] == "CLOSED_AWAIT_OPEN":
            pending[station] = row["ts_event_utc_ns"]
        elif row["state"] == "OPEN_MUTED" and (station in pending or station not in starts):
            start = pending.pop(station, row["ts_event_utc_ns"])
            starts.setdefault(station, []).append(start)
    return {station: sorted(values)[1:] for station, values in starts.items()}


def unmatched_callbacks(
    root: Path,
    manifest: dict[str, Any],
    primary: Sequence[dict[str, Any]],
    *,
    terminal_number: int | None = None,
) -> Generator[dict[str, Any], None, None]:
    """Disk FIFO over the complete run, so equal bytes in other events are consumed once."""
    addresses = manifest["network"]["addresses"]
    stations = json.loads((root / "power_config.json").read_bytes())["protocol"]["stations"]
    if [s["address"] for s in stations] != addresses:
        raise ValueError("A01 callback station addresses disagree")
    by_address = {address: s["station_id"] for address, s in zip(addresses, stations, strict=True)}
    sessions = _session_starts(root)
    with (
        tempfile.TemporaryDirectory(prefix=".a01-callbacks-", dir=root) as temporary,
        closing(sqlite3.connect(Path(temporary) / "callbacks.sqlite")) as db,
    ):
        db.execute("PRAGMA cache_size=-8192")
        db.execute("PRAGMA temp_store=FILE")
        db.execute(
            "CREATE TABLE callbacks(ordinal INTEGER PRIMARY KEY,key TEXT,mono_ns INTEGER,"
            "utc_ns INTEGER,event_id TEXT)"
        )
        paths = (
            sorted((root / "observed").glob("master_apdu_events*.jsonl"))
            if terminal_number is None
            else sorted((root / "truth").glob(f"terminal_apdu_events_rtu{terminal_number}.jsonl"))
        )
        for row in _iter_raw_messages(iter_jsonl(paths)):
            if row.get("run_id") != manifest["run_id"]:
                raise ValueError("cross-run A01 callback")
            epoch = bisect_right(sessions.get(row["station_id"], []), row["ts_event_utc_ns"])
            key = json.dumps((row["station_id"], row["direction"], epoch, row["data_hex"]))
            db.execute(
                "INSERT INTO callbacks(key,mono_ns,utc_ns,event_id) VALUES(?,?,?,?)",
                (key, row["ts_mono_ns"], row["ts_event_utc_ns"], row["event_id"]),
            )
        db.execute("CREATE INDEX fifo ON callbacks(key,mono_ns,ordinal)")
        for row in primary:
            station = by_address.get(row["src_ip"], by_address.get(row["dst_ip"]))
            if station is None:
                raise ValueError("A01 wire evidence has no configured station")
            key = json.dumps(
                (
                    station,
                    ("master_receive" if row["src_ip"] in by_address else "master_send")
                    if terminal_number is None
                    else ("rtu_send" if row["src_ip"] in by_address else "rtu_receive"),
                    bisect_right(sessions.get(station, []), row.get("available_at", 0)),
                    row["data_hex"],
                )
            )
            raw = bytes.fromhex(row["data_hex"])
            repeated_u = (
                raw[2] & 3 == 3
                and db.execute("SELECT count(*) FROM callbacks WHERE key=?", (key,)).fetchone()[0]
                > 1
            )
            if not repeated_u:
                db.execute(
                    "DELETE FROM callbacks WHERE ordinal=(SELECT ordinal FROM callbacks "
                    "WHERE key=? ORDER BY mono_ns,ordinal LIMIT 1)",
                    (key,),
                )
            else:
                # Only repeated U frames need time disambiguation. Ordinary
                # frames can wait behind TCP queues for much longer than 100ms.
                timestamp = row["available_at"]
                db.execute(
                    "DELETE FROM callbacks WHERE ordinal=(SELECT ordinal FROM callbacks "
                    "WHERE key=? AND utc_ns BETWEEN ? AND ? "
                    "ORDER BY abs(utc_ns-?),ordinal LIMIT 1)",
                    (key, timestamp - 100_000_000, timestamp + 100_000_000, timestamp),
                )
        cursor = db.execute("SELECT key,utc_ns,event_id FROM callbacks ORDER BY mono_ns,ordinal")
        try:
            for key, timestamp, identity in cursor:
                station, direction, _epoch, data = json.loads(key)
                yield dict(
                    station_id=station,
                    direction=direction,
                    data_hex=data,
                    ts_event_utc_ns=timestamp,
                    event_id=identity,
                )
        finally:
            cursor.close()


def resolve_windowed_tests(
    extras: Iterator[dict[str, Any]],
    calls: list[dict[str, Any]],
    addresses: dict[str, str],
    windows: list[dict[str, Any]],
) -> dict[str, Any]:
    resolved: list[dict[str, Any]] = []
    used: set[str] = set()
    for row in extras:
        candidates = [
            w
            for w in windows
            if row["station_id"] == w["station_id"]
            and w["start_utc_ns"] <= row["ts_event_utc_ns"] < w["end_utc_ns"]
        ]
        if len(candidates) != 1:
            return dict(passed=False, resolved=resolved, unresolved_event=row["event_id"])
        window = candidates[0]
        proof = resolve_test_attempts(
            [row],
            [c for c in calls if c["evidence_ref"] not in used],
            {row["station_id"]: addresses[row["station_id"]]},
            window["start_utc_ns"],
            window["end_utc_ns"],
        )
        if not proof["passed"]:
            return dict(passed=False, resolved=resolved, unresolved_event=row["event_id"])
        entry = dict(proof["resolved"][0], fault_event_id=window["fault_event_id"])
        if not all(
            entry[name].get("socket") == entry["send"]["socket"]
            for name in ("disconnected", "closed")
        ):
            return dict(passed=False, resolved=resolved, unresolved_event=row["event_id"])
        used.add(entry["send"]["evidence_ref"])
        resolved.append(entry)
    return dict(passed=True, resolved=resolved, count=len(resolved))


def windowed_fragments(
    quality: dict[str, Any],
    captures: dict[str, dict[str, Any]],
    windows: list[dict[str, Any]],
    station_order: tuple[str, ...],
    terminal_proof: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Every incomplete byte remains retained; only the existing S-only proof can account for it."""
    strict = quality["data_quality"]["checks"]["independent_endpoint_capture_quality"]
    results = {}
    valid = True
    if set(strict["evidence"]) != set(station_order):
        raise ValueError("A01 endpoint coverage disagrees with station contract")
    for number, station in enumerate(station_order, 1):
        endpoint = dict(strict["evidence"][station])
        proof = (terminal_proof or {}).get("stations", {}).get(station, {})
        if proof.get("passed"):
            endpoint["terminal_callback_match"] = True
        valid &= endpoint["terminal_callback_match"]
        capture = captures[f"diagnostic_rtu{number}"]
        fragments = capture["incomplete_streams"]
        if endpoint["incomplete_bytes"] == 0:
            valid &= not fragments
            continue
        resolutions = []
        for fragment in fragments:
            own = []
            for window in windows:
                if window["station_id"] != station or fragment["dst_ip"] != window["address"]:
                    continue
                proof = resolve_control_gap(
                    fragment,
                    captures["primary"]["apdus"],
                    window["start_utc_ns"],
                    window["end_utc_ns"],
                )
                if proof["passed"] and fragment["dst_port"] == 2404:
                    own.append(dict(proof, fault_event_id=window["fault_event_id"]))
            resolutions.append(dict(passed=len(own) == 1, candidates=own, fragment=fragment))
        passed = (
            bool(resolutions)
            and all(r["passed"] for r in resolutions)
            and endpoint["terminal_callback_match"]
            and sum(f["assembled_bytes"] + f["pending_bytes"] for f in fragments)
            == endpoint["incomplete_bytes"]
            == capture["incomplete_byte_count"]
        )
        results[station] = dict(passed=bool(passed), fragments=resolutions)
        valid &= passed
    return dict(
        passed=bool(valid),
        stations=results,
        scope="A01_unique_actual_window_selected_downlink_S_only",
        incomplete_bytes_still_retained=True,
    )


def account_a01_quality(root: Path, layers: dict[str, Any], quality: dict[str, Any]) -> None:
    reviews = [r for r in layers["mechanism_reviews"] if r["fault_type"] == "A01"]
    if not reviews:
        return
    checks = quality["data_quality"]["checks"]
    try:
        with LongRunEvidence(root) as evidence:
            stations = {
                s.station_id: s.address
                for s in evidence.plan.background.simulation.protocol.stations
            }
            windows = []
            for review in reviews:
                if not review.get("operations", {}).get("passed"):
                    continue
                interval = review.get("communication_effects", {}).get(
                    "verified_blocked_interval_utc_ns"
                )
                if not interval or not interval[0] < interval[1]:
                    raise ValueError("verified A01 operation lacks actual block interval")
                windows.append(
                    dict(
                        fault_event_id=review["fault_event_id"],
                        station_id=review["station_id"],
                        address=stations[review["station_id"]],
                        start_utc_ns=interval[0],
                        end_utc_ns=interval[1],
                    )
                )
            captures = {
                name: dict(evidence.captures[name], apdus=evidence.rows(group))
                for name, group in evidence.capture_groups.items()
            }
            proof = audit_windowed_socket(root, evidence.manifest, captures, windows, stations)
            account_socket_quality(quality, proof)
            terminals = audit_terminal_attempts(
                root,
                evidence.manifest,
                captures,
                windows,
                stations,
                checks["independent_endpoint_capture_quality"],
            )
            checks["a01_terminal_send_attempt_evidence"] = terminals
            fragments = windowed_fragments(quality, captures, windows, tuple(stations), terminals)
            checks["a01_control_gap_evidence"] = fragments
            strict = checks["independent_endpoint_capture_quality"]
            if fragments["passed"] and (fragments["stations"] or terminals["count"]):
                checks["independent_endpoint_capture_quality"] = dict(
                    passed=True,
                    strict_normal_comparison=strict,
                    transport_fragment_resolution=fragments,
                    terminal_send_attempt_resolution=terminals,
                )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        checks["a01_actual_window_evidence"] = dict(passed=False, error=str(exc))
    quality["data_quality"]["passed"] = all(c["passed"] for c in checks.values())
    quality["passed"] = quality["run_integrity"]["passed"] and quality["data_quality"]["passed"]


def audit_windowed_socket(
    root: Path,
    manifest: dict[str, Any],
    captures: dict[str, dict[str, Any]],
    windows: list[dict[str, Any]],
    stations: dict[str, str],
) -> dict[str, Any]:
    calls = []
    call_count = 0
    for row in iter_socket_calls(root, manifest):
        call_count += 1
        if (
            row["role"] == "master"
            and (
                row["operation"] != "sendto"
                or row["data_hex"] is not None
                and transport_control(bytes.fromhex(row["data_hex"]))
            )
            and any(w["start_utc_ns"] <= row["ts_utc_ns"] < w["end_utc_ns"] for w in windows)
        ):
            calls.append(row)
    extras = unmatched_callbacks(root, manifest, captures["primary"]["apdus"])
    try:
        proof = resolve_windowed_tests(extras, calls, stations, windows)
    finally:
        extras.close()
    proof.update(
        syscall_count=call_count,
        actual_windows=windows,
        scope="A01_sent_S_U_only_not_application_or_received_frames",
    )
    return proof


def resolve_terminal_attempts(
    extras: Iterator[dict[str, Any]],
    calls: list[dict[str, Any]],
    role: str,
    address: str,
    common_address: int,
    windows: list[dict[str, Any]],
    telemetry_points: dict[int, int],
) -> dict[str, Any]:
    """Prove individual kernel-accepted sends, never delivery or complete syscall payloads."""
    resolved: list[dict[str, Any]] = []
    used: set[str] = set()
    for row in extras:
        raw = bytes.fromhex(row["data_hex"])
        telemetry = configured_telemetry(raw, common_address, telemetry_points)
        own = [
            w
            for w in windows
            if w["station_id"] == row["station_id"]
            and w["start_utc_ns"] <= row["ts_event_utc_ns"] < w["end_utc_ns"]
        ]
        candidates = [
            c
            for c in calls
            if c["role"] == role
            and c["operation"] == "sendto"
            and c["evidence_ref"] not in used
            and c["socket"].startswith(f"{address}:2404->")
            and c["size"] == c["returned"] == len(raw)
            and c.get("error") is None
            and (
                c["data_hex"] == raw.hex()
                or c.get("payload_complete") is False
                and c.get("payload_prefix_hex") == raw[:6].hex()
            )
            and abs(c["ts_utc_ns"] - row["ts_event_utc_ns"]) <= 100_000_000
        ]
        if (
            row["direction"] != "rtu_send"
            or not (telemetry or transport_control(raw))
            or len(own) != 1
            or len(candidates) != 1
        ):
            return dict(
                passed=False,
                count=len(resolved),
                resolved=resolved,
                unresolved_event=row["event_id"],
            )
        send, window = candidates[0], own[0]
        following = sorted(
            (
                c
                for c in calls
                if c["role"] == role
                and c["fd"] == send["fd"]
                and c["socket"] == send["socket"]
                and send["ts_utc_ns"] < c["ts_utc_ns"] < window["end_utc_ns"]
            ),
            key=lambda c: c["ts_utc_ns"],
        )
        closed = next((c for c in following if c["operation"] == "close"), None)
        disconnected = next(
            (c for c in following if c["operation"] == "shutdown" and c["error"] == "ENOTCONN"),
            None,
        )
        if not (
            window["start_utc_ns"] <= send["ts_utc_ns"] < window["end_utc_ns"]
            and closed
            and closed["returned"] == 0
            and closed.get("error") is None
            and disconnected
            and disconnected["returned"] == -1
            and disconnected["ts_utc_ns"] < closed["ts_utc_ns"]
        ):
            return dict(
                passed=False,
                count=len(resolved),
                resolved=resolved,
                unresolved_event=row["event_id"],
            )
        used.add(send["evidence_ref"])
        resolved.append(
            dict(
                raw_event_id=row["event_id"],
                callback_utc_ns=row["ts_event_utc_ns"],
                callback_data_hex=raw.hex(),
                fault_event_id=window["fault_event_id"],
                send=send,
                disconnected=disconnected,
                closed=closed,
                identity_basis="unique_header_length_time_socket"
                if send.get("payload_complete") is False
                else "full_payload_time_socket",
                classification="kernel_accepted_send_attempt_not_wire_delivery",
            )
        )
    return dict(passed=True, count=len(resolved), resolved=resolved)


def station_telemetry_points(station: dict[str, Any]) -> dict[int, int]:
    """Mirror the named runtime point table; command/Oracle IOAs are never admitted."""
    table = station.get("point_table")
    if table not in (None, "pvcomm-v02", "pvcomm-v03"):
        raise ValueError("unknown configured telemetry point table")
    ioas = [1001, 1002, 1003, 1006]
    if table in ("pvcomm-v02", "pvcomm-v03"):
        ioas.extend((1004, 1005, 1008))
    if table == "pvcomm-v03":
        ioas.extend((1009, 1010, 1011))
    return {**dict.fromkeys(ioas, 13), 2001: 1}


def audit_terminal_attempts(
    root: Path,
    manifest: dict[str, Any],
    captures: dict[str, dict[str, Any]],
    windows: list[dict[str, Any]],
    stations: dict[str, str],
    strict: dict[str, Any],
) -> dict[str, Any]:
    mismatches = {s for s, e in strict["evidence"].items() if not e["terminal_callback_match"]}
    result: dict[str, Any] = dict(passed=True, count=0, stations={}, wire_or_labels_modified=False)
    if not mismatches:
        return result
    # Exhaustion verifies hashes, trace completion and complete owned inventory.
    calls = [
        c
        for c in iter_socket_calls(root, manifest)
        if c["role"] != "master"
        and any(w["start_utc_ns"] <= c["ts_utc_ns"] < w["end_utc_ns"] for w in windows)
    ]
    configs = json.loads((root / "power_config.json").read_bytes())["protocol"]["stations"]
    for number, (station, address) in enumerate(stations.items(), 1):
        if station not in mismatches:
            continue
        extras = unmatched_callbacks(
            root, manifest, captures[f"diagnostic_rtu{number}"]["apdus"], terminal_number=number
        )
        try:
            proof = resolve_terminal_attempts(
                extras,
                calls,
                f"rtu{number}",
                address,
                configs[number - 1]["common_address"],
                windows,
                station_telemetry_points(configs[number - 1]),
            )
        finally:
            extras.close()
        endpoint = strict["evidence"][station]
        counts = endpoint["terminal_callback_comparison"]
        proof["passed"] &= (
            counts["missing"] == len(endpoint["lifecycle_transport_controls"])
            and counts["extra"] == proof["count"]
        )
        result["stations"][station] = copy.deepcopy(proof)
        result["count"] += proof["count"]
        result["passed"] &= proof["passed"]
    return result
