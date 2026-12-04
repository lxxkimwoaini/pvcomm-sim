"""V0.1 acceptance using independent raw PCAP, endpoint callbacks and state.

Oracle evidence is used only here, never exported through the M2 run service.
Checks report failures; they do not relabel or delete difficult observations.
"""

from __future__ import annotations

import json
import math
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from itertools import chain
from pathlib import Path
from typing import Any

from pvcomm.capture.artifacts import capture_integrity, capture_members
from pvcomm.config.lab import load_v01_config, v01_config_sha256
from pvcomm.config.multisite import V03Config
from pvcomm.qc.commands import audit_commands
from pvcomm.qc.protocol_index import ProtocolIndex
from pvcomm.storage.evidence_index import EvidenceRows
from pvcomm.storage.parquet import verify_parquet

QC_VERSION = "v01-evidence-v5"
SIGNATURE = (
    "src_ip",
    "dst_ip",
    "src_port",
    "dst_port",
    "packet_index",
    "frame_type",
    "send_seq",
    "recv_seq",
    "type_id",
    "cot",
    "ca",
)


def _p99(values: list[float]) -> float | None:
    return sorted(values)[math.ceil(len(values) * 0.99) - 1] if values else None


def shutdown_capture_tail(row: dict[str, Any], master: Sequence[dict[str, Any]]) -> bool:
    if isinstance(master, EvidenceRows):
        master = master.for_types("master_business_finished", "master_stopped")
    finished = [
        r["ts_event_utc_ns"] for r in master if r["event_type"] == "master_business_finished"
    ]
    stopped = [r["ts_event_utc_ns"] for r in master if r["event_type"] == "master_stopped"]
    return bool(
        finished and stopped and finished[0] <= row["available_at"] <= stopped[0] + 100_000_000
    )


def endpoint_stop_control(
    row: dict[str, Any], address: str, windows: list[tuple[int, int]]
) -> bool:
    return bool(
        row["dst_ip"] == address
        and row["frame_type"] in ("S", "U")
        and any(start <= row["available_at"] < end for start, end in windows)
    )


def _iter_raw_messages(rows: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for row in rows:
        data = bytes.fromhex(row["data_hex"])
        while data:
            if len(data) < 6 or data[0] != 0x68 or len(data) < data[1] + 2:
                raise ValueError("raw callback contains an incomplete APDU")
            size = data[1] + 2
            yield {**row, "data_hex": data[:size].hex()}
            data = data[size:]


def _raw_messages(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return list(_iter_raw_messages(rows))


def evaluate_run(run_dir: Path) -> dict[str, Any]:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    with ProtocolIndex(run_dir, manifest) as evidence:
        return _evaluate_indexed_run(run_dir, manifest, evidence)


def _evaluate_indexed_run(
    run_dir: Path, manifest: dict[str, Any], evidence: ProtocolIndex
) -> dict[str, Any]:
    config = load_v01_config(run_dir / "scenario.yaml")
    master, terminal, states, objects, parsed, raw_master_records = (
        evidence.rows(i) for i in range(6)
    )
    checks: dict[str, dict[str, Any]] = {}

    def check(name: str, passed: bool, evidence: Any) -> None:
        checks[name] = {"passed": bool(passed), "evidence": evidence}

    captures = manifest.get("captures", [])
    hashes_valid = len(captures) == 1 + len(config.stations)
    for capture in captures:
        hashes_valid &= capture_integrity(run_dir, capture)
    independent = evidence.captures
    check(
        "raw_integrity",
        hashes_valid,
        {
            p.relative_to(run_dir).as_posix(): digest
            for c in captures
            for p, digest in capture_members(run_dir, c)
        },
    )
    check(
        "isolated_capture_topology",
        manifest.get("capture_topology") == "isolated_master_P0_and_RTU_P1",
        manifest.get("capture_topology"),
    )
    check(
        "completed_and_cleaned",
        manifest["status"] == "completed" and not manifest["cleanup_errors"],
        manifest["status"],
    )
    check(
        "zero_capture_drops",
        len(captures) == 1 + len(config.stations)
        and all(
            c["exit_code"] == 0 and c["statistics"].get("packets_dropped_by_kernel") == 0
            for c in captures
        ),
        {c["path"]: c["statistics"] for c in captures},
    )
    check(
        "configuration_integrity",
        v01_config_sha256(config) == manifest["config_sha256"],
        manifest["config_sha256"],
    )
    p0 = independent.get(
        "primary", {"apdus": [], "complete_apdu_count": 0, "incomplete_byte_count": -1}
    )
    for row in p0["apdus"]:
        evidence.count("independent", tuple(row.get(k) for k in SIGNATURE))
    for row in parsed:
        if row["parse_status"] == "complete":
            evidence.count("parsed", tuple(row.get(k) for k in SIGNATURE))
    signatures = evidence.comparison("independent", "parsed")
    matched = signatures["matched"]
    denominator = p0["complete_apdu_count"]
    rate = matched / denominator if denominator else 0.0
    check(
        "complete_apdu_parse_rate",
        rate >= 0.995 and signatures["right"] == denominator and p0["incomplete_byte_count"] == 0,
        {
            "confirmed_complete_apdus": denominator,
            "matched": matched,
            "rate": rate,
            "incomplete_bytes": p0["incomplete_byte_count"],
            "unmatched_independent": signatures["missing"],
            "unexpected_parser": signatures["extra"],
        },
    )

    addresses = dict(
        zip(manifest["network"]["addresses"], (s.station_id for s in config.stations), strict=True)
    )
    for row in _iter_raw_messages(raw_master_records):
        evidence.add_callback((row["station_id"], row["direction"], row["data_hex"]), row)
    evidence.prepare_callbacks()
    missing_callbacks = 0
    shutdown_controls = []
    for row in evidence.ordered(p0["apdus"], "utc_ns"):
        callback_station = addresses.get(row["src_ip"], addresses.get(row["dst_ip"]))
        direction = "master_receive" if row["src_ip"] in addresses else "master_send"
        if callback_station is None:
            raise ValueError("captured APDU has no configured station")
        callback_utc = evidence.take_callback((callback_station, direction, row["data_hex"]))
        if callback_utc is None:
            if shutdown_capture_tail(row, master):
                shutdown_controls.append(
                    {"packet_index": row["packet_index"], "data_hex": row["data_hex"]}
                )
            else:
                missing_callbacks += 1
            continue
        evidence.add_timing(abs(callback_utc - row["available_at"]) / 1e6)
    leftovers = evidence.callback_count()
    timing = evidence.timing_summary()
    p99 = timing["p99_ms"]
    check(
        "business_callback_correspondence",
        missing_callbacks == leftovers == 0,
        {
            "matched": timing["samples"],
            "missing_callbacks": missing_callbacks,
            "extra_callbacks": leftovers,
            "post_business_capture_tail": shutdown_controls,
            "scope": (
                "all application APDUs before master_business_finished; "
                "shutdown tail separately retained"
            ),
        },
    )
    check(
        "log_capture_alignment",
        p99 is not None and p99 <= 100,
        {
            "method": "exact_APDU_bytes_station_direction_FIFO",
            **timing,
        },
    )

    endpoint_evidence = {}
    for i, station in enumerate(config.stations, start=1):
        address = manifest["network"]["addresses"][i - 1]
        p1 = independent.get(f"diagnostic_rtu{i}", {"apdus": [], "incomplete_byte_count": -1})

        def fingerprint(r: dict[str, Any]) -> tuple[Any, ...]:
            return (r["src_ip"], r["dst_ip"], r["src_port"], r["dst_port"], r["data_hex"])

        left, right = f"p0:{i}", f"p1:{i}"
        callbacks, wire, allowed = f"terminal:{i}", f"wire:{i}", f"stop-controls:{i}"
        for row in p0["apdus"]:
            if address in (row["src_ip"], row["dst_ip"]):
                evidence.count(left, fingerprint(row))
        for row in p1["apdus"]:
            evidence.count(right, fingerprint(row))
            evidence.count(
                wire, ("rtu_send" if row["src_ip"] == address else "rtu_receive", row["data_hex"])
            )
        for row in _iter_raw_messages(evidence.rows(5 + i)):
            evidence.count(callbacks, (row["direction"], row["data_hex"]))
        correspondence = evidence.comparison(left, right)
        same = correspondence["missing"] == correspondence["extra"] == 0
        # lib60870 can close its application reader while TCP still receives a
        # final S/U control frame. Retain and report only missing controls whose
        # PCAP time is strictly inside an explicitly logged server.stop call.
        # I frames, sends, extra callbacks, and controls outside it still fail.
        lifecycle = sorted(
            (
                r
                for r in terminal.for_station(station.station_id, include_context=False).for_types(
                    "rtu_stopping", "rtu_stopped"
                )
            ),
            key=lambda r: r["ts_mono_ns"],
        )
        stop_windows = [
            (a["ts_event_utc_ns"], b["ts_event_utc_ns"])
            for a, b in zip(lifecycle, lifecycle[1:], strict=False)
            if a["event_type"] == "rtu_stopping" and b["event_type"] == "rtu_stopped"
        ]
        callback_comparison = evidence.comparison(wire, callbacks)
        lifecycle_controls = []
        for row in p1["apdus"]:
            key = ("rtu_send" if row["src_ip"] == address else "rtu_receive", row["data_hex"])
            missing = evidence.value(wire, key) - evidence.value(callbacks, key)
            if missing > evidence.value(allowed, key) and endpoint_stop_control(
                row, address, stop_windows
            ):
                evidence.count(allowed, key)
                lifecycle_controls.append(
                    {
                        "packet_index": row["packet_index"],
                        "available_at": row["available_at"],
                        "data_hex": row["data_hex"],
                    }
                )
        endpoint_evidence[station.station_id] = {
            "p0_apdus": correspondence["left"],
            "p1_apdus": len(p1["apdus"]),
            "same_bytes": same,
            "terminal_callback_match": callback_comparison["missing"] == len(lifecycle_controls)
            and callback_comparison["extra"] == 0,
            "terminal_callback_comparison": callback_comparison,
            "lifecycle_transport_controls": lifecycle_controls,
            "incomplete_bytes": p1["incomplete_byte_count"],
        }
    check(
        "dual_endpoint_correspondence",
        all(
            r["same_bytes"] and r["terminal_callback_match"] and r["incomplete_bytes"] == 0
            for r in endpoint_evidence.values()
        ),
        endpoint_evidence,
    )

    power_config = None
    expected_commands = 2
    if (run_dir / "power_config.json").exists():
        from pvcomm.config.power import power_document

        power_config = power_document(run_dir / "power_config.json")
        expected_commands += int(power_config.repeat_command_after_s is not None)
    business = {}
    for station in config.stations:
        station_expected = (
            sum(station.region_id in t.region_ids for t in power_config.dispatch_tasks)
            if isinstance(power_config, V03Config) and power_config.dispatch_tasks
            else expected_commands
        )
        observations = master.for_station(station.station_id, include_context=False)
        seen = {r["ioa"] for r in observations if r["event_type"] == "master_observed_point"}
        gi = {r["cot"] for r in parsed if r["type_id"] == 100 and r["ca"] == station.common_address}
        commands = [r for r in observations if r["event_type"] == "master_command_sent"]
        accepted = [
            r
            for r in terminal.for_station(station.station_id, include_context=False).for_types(
                "terminal_command_accepted"
            )
        ]

        def reachable_power(
            target: float,
            row: dict[str, Any],
            station_id: str = station.station_id,
        ) -> float | None:
            state = evidence.prior_physical(station_id, row["ts_mono_ns"])
            return min(target, state["p_avail_kw"]) if state is not None else None

        targets = audit_commands(
            master,
            terminal,
            objects,
            station.station_id,
            station.common_address,
            manifest["network"]["addresses"][config.stations.index(station)],
            reachable_power if (run_dir / "power_config.json").exists() else None,
        )
        business[station.station_id] = {
            "telemetry_ioas": sorted(seen),
            "gi_cots": sorted(gi),
            "accepted_count": len(accepted),
            "commands": targets,
            "passed": {1001, 1002, 1003, 1006, 2001}.issubset(seen)
            and {6, 7, 10}.issubset(gi)
            and len(commands) == len(accepted) == station_expected
            and all(t["passed"] for t in targets),
        }
    check("three_station_business_loop", all(r["passed"] for r in business.values()), business)
    bounds = all(
        0
        <= r["p_actual_kw"]
        <= next(s.capacity_kw for s in config.stations if s.station_id == r["station_id"])
        and r["p_actual_kw"] <= r["p_avail_kw"] + 0.0001
        for r in states
    )
    check(
        "protocol_model_power_bounds",
        bool(states) and bounds,
        {
            "samples": len(states),
            "physical_model": "pvlib_v02"
            if (run_dir / "power_config.json").exists()
            else "fixed_available_power_ramp_test_only",
        },
    )
    for row in chain(master, terminal, states, raw_master_records):
        evidence.count("event_ids", (row["event_id"],))
    event_count, unique_count = evidence.work.execute(
        "SELECT coalesce(sum(n),0),count(*) FROM counts WHERE kind='event_ids'"
    ).fetchone()
    check(
        "event_identity_and_causality",
        event_count == unique_count
        and all(r["available_at"] == r["ts_event_utc_ns"] for r in master),
        {"events": event_count},
    )
    start = [r["ts_mono_ns"] for r in master if r["event_type"] == "master_business_started"]
    end = [r["ts_mono_ns"] for r in master if r["event_type"] == "master_business_finished"]
    duration = (end[0] - start[0]) / 1e9 if len(start) == len(end) == 1 else None
    check(
        "configured_real_duration",
        duration is not None and duration >= config.duration_s - 0.1,
        duration,
    )
    parquet_evidence = verify_parquet(run_dir)
    check("parquet_export", parquet_evidence["passed"], parquet_evidence)
    event = config.interruption
    interruption_evidence: dict[str, Any] | None = None
    if event is not None:
        suspended = [r for r in terminal if r["event_type"] == "terminal_suspended"]
        resumed = [r for r in terminal if r["event_type"] == "terminal_resumed"]
        plans = [r for r in master if r["event_type"] == "master_maintenance_plan"]
        closed = [
            r
            for r in master
            if r["event_type"] == "master_connection_state"
            and r["station_id"] == event.station_id
            and r["state"].startswith("CLOSED")
            and suspended
            and r["ts_event_utc_ns"] >= suspended[0]["ts_event_utc_ns"] - 1_000_000_000
        ]
        recovery = [
            r for r in master if r["event_type"] == "master_recovery_interrogation" and r["success"]
        ]
        restored = next(
            (
                r
                for r in master.for_station(event.station_id, include_context=False).for_types(
                    "master_observed_point"
                )
                if r.get("ioa") == 1001
                and resumed
                and r["ts_event_utc_ns"] > resumed[0]["ts_event_utc_ns"]
            ),
            None,
        )
        legal = bool(
            plans
            and suspended
            and plans[0]["available_at"] < suspended[0]["ts_event_utc_ns"]
            and resumed
            and resumed[0]["ts_event_utc_ns"] <= plans[0]["window_end_utc_ns"] + 15_000_000_000
        )
        interruption_evidence = {
            "fault_applied": not event.planned and bool(suspended),
            "transport_impact": bool(closed),
            "service_violation": bool(closed) and not legal,
            "observable_anomaly": bool(closed) and not legal,
            "operating_context": "maintenance" if legal else "normal_operation",
            "label_status": "confirmed" if closed and restored else "uncertain",
            "scope": [event.station_id],
            "online_decidable_at": closed[0]["available_at"] if closed else None,
            "evidence_event_ids": [
                r["event_id"] for r in [*suspended, *resumed, *closed, *recovery]
            ],
            "recovered": bool(restored and recovery),
            "development_audit_only": True,
        }
        check(
            "interruption_and_recovery",
            bool(suspended and resumed and closed and restored and recovery)
            and (legal == event.planned),
            interruption_evidence,
        )
    return {
        "qc_version": QC_VERSION,
        "run_id": config.run_id,
        "code_version": manifest["code_version"],
        "run_code_dirty": manifest["code_dirty"],
        "checks": checks,
        "passed": all(c["passed"] for c in checks.values()),
        "business_duration_s": duration,
        "normal_30min_candidate": event is None and duration is not None and duration >= 1799.9,
        "interruption_audit": interruption_evidence,
    }


def qc_run(run_dir: Path) -> dict[str, Any]:
    destination = run_dir / "qc" / QC_VERSION
    if destination.exists():
        raise FileExistsError(f"QC output exists: {destination}")
    report = evaluate_run(run_dir)
    destination.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".qc-", dir=destination.parent) as temp:
        stage = Path(temp) / "report"
        stage.mkdir()
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return report
