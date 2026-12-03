"""A01-only, actual-window protocol accounting, never received frames or labels."""

import json
import sqlite3
import tempfile
from collections.abc import Generator, Iterator, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.qc.fault_fragments import resolve_control_gap
from pvcomm.qc.socket_audit import (
    TESTFR_ACT,
    account_socket_quality,
    iter_socket_calls,
    resolve_test_attempts,
)
from pvcomm.qc.v01 import _iter_raw_messages
from pvcomm.storage.parquet import iter_jsonl


def unmatched_callbacks(
    root: Path, manifest: dict[str, Any], primary: Sequence[dict[str, Any]]
) -> Generator[dict[str, Any], None, None]:
    """Disk FIFO over the complete run, so equal bytes in other events are consumed once."""
    addresses = manifest["network"]["addresses"]
    stations = json.loads((root / "power_config.json").read_bytes())["protocol"]["stations"]
    if [s["address"] for s in stations] != addresses:
        raise ValueError("A01 callback station addresses disagree")
    by_address = {address: s["station_id"] for address, s in zip(addresses, stations, strict=True)}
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
        for row in _iter_raw_messages(
            iter_jsonl(sorted((root / "observed").glob("master_apdu_events*.jsonl")))
        ):
            if row.get("run_id") != manifest["run_id"]:
                raise ValueError("cross-run A01 callback")
            key = json.dumps((row["station_id"], row["direction"], row["data_hex"]))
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
                    "master_receive" if row["src_ip"] in by_address else "master_send",
                    row["data_hex"],
                )
            )
            db.execute(
                "DELETE FROM callbacks WHERE ordinal=(SELECT ordinal FROM callbacks "
                "WHERE key=? ORDER BY mono_ns,ordinal LIMIT 1)",
                (key,),
            )
        cursor = db.execute("SELECT key,utc_ns,event_id FROM callbacks ORDER BY mono_ns,ordinal")
        try:
            for key, timestamp, identity in cursor:
                station, direction, data = json.loads(key)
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
) -> dict[str, Any]:
    """Every incomplete byte remains retained; only the existing S-only proof can account for it."""
    strict = quality["data_quality"]["checks"]["independent_endpoint_capture_quality"]
    results = {}
    valid = True
    if set(strict["evidence"]) != set(station_order):
        raise ValueError("A01 endpoint coverage disagrees with station contract")
    for number, station in enumerate(station_order, 1):
        endpoint = strict["evidence"][station]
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
            fragments = windowed_fragments(quality, captures, windows, tuple(stations))
            checks["a01_control_gap_evidence"] = fragments
            strict = checks["independent_endpoint_capture_quality"]
            if fragments["passed"] and fragments["stations"]:
                checks["independent_endpoint_capture_quality"] = dict(
                    passed=True,
                    strict_normal_comparison=strict,
                    transport_fragment_resolution=fragments,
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
            and (row["operation"] != "sendto" or row["data_hex"] == TESTFR_ACT)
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
        scope="A01_TESTFR_only_not_application_or_received_frames",
    )
    return proof
