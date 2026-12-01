"""Read-only evidence audit; no UI state, simulation, model or dataset writes."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from pvcomm.domain.power import POWER_STATE_SOURCES

FIELDS = (
    "ghi_w_m2",
    "optical_transmittance",
    "p_actual_kw",
    "p_avail_kw",
    "module_mpp_total_kw",
    "mismatch_loss_kw",
)


def rows(paths: Iterable[Path]) -> Iterator[dict[str, Any]]:
    for path in paths:
        with path.open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if line.strip():
                    try:
                        value = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"{path}:{number}: malformed evidence") from exc
                    if not isinstance(value, dict):
                        raise ValueError(f"{path}:{number}: non-object evidence")
                    yield value


def read(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_text(encoding="utf-8")))


def summary(values: Iterable[float]) -> dict[str, Any]:
    vals = sorted(v for v in values if math.isfinite(v))

    def quantile(p: float) -> float | None:
        if not vals:
            return None
        idx = (len(vals) - 1) * p
        lo, hi = math.floor(idx), math.ceil(idx)
        return vals[lo] + (vals[hi] - vals[lo]) * (idx - lo)

    return dict(
        count=len(vals),
        min=min(vals) if vals else None,
        mean=statistics.fmean(vals) if vals else None,
        p05=quantile(0.05),
        median=quantile(0.5),
        p95=quantile(0.95),
        p99=quantile(0.99),
        max=max(vals) if vals else None,
    )


def write_csv(path: Path, records: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def primary(root: Path, name: str) -> list[dict[str, Any]]:
    path = root / f"parsed/tshark-pdml-v2/{name}.jsonl"
    return [r for r in rows([path]) if r["capture_id"] == "primary"]


def causal_features(
    root: Path,
    output: Path,
    config: dict[str, Any],
    manifest: dict[str, Any],
    scene: dict[str, Any],
) -> dict[str, Any]:
    """Exercise original M0/M1/M2 builders, without labels or a formal dataset."""
    import tempfile

    from pvcomm.pipeline.features import FEATURES, Observations, business_features, traffic_features

    records = []
    with tempfile.TemporaryDirectory(prefix="v2-feature-audit-") as temp:
        db = Observations(Path(temp) / "observations.sqlite")
        try:
            db.load(root, {"run_id": manifest["run_id"]})
            origin = scene["start_utc_ns"]
            for t in range(32, config["protocol"]["duration_s"], 10):
                end = origin + t * 10**9
                own = {
                    s["station_id"]: business_features(db, s, end)[0]
                    for s in config["protocol"]["stations"]
                }
                for station in config["protocol"]["stations"]:
                    sid = station["station_id"]
                    result = traffic_features(db, sid, end - 30 * 10**9, end)
                    result.update(own[sid])
                    peers = [v for k, v in own.items() if k != sid]
                    fresh = [
                        v
                        for v in peers
                        if v["power_kw"] is not None
                        and v["power_age_s"] is not None
                        and v["power_age_budget_ratio"] <= 1
                    ]
                    result.update(
                        peer_fresh_power_coverage=len(fresh) / len(peers),
                        peer_mean_power_kw=statistics.fmean(v["power_kw"] for v in fresh)
                        if fresh
                        else None,
                        peer_mean_power_age_s=statistics.fmean(v["power_age_s"] for v in fresh)
                        if fresh
                        else None,
                    )
                    assert set(result) == set(FEATURES["M2"])
                    records.append(dict(station_id=sid, sim_elapsed_s=t, **result))
        finally:
            db.close()
    write_csv(
        output / "features-M2-diagnostic.csv",
        records,
        ["station_id", "sim_elapsed_s", *FEATURES["M2"]],
    )
    return dict(
        windows=len(records),
        window_s=30,
        diagnostic_step_s=10,
        modes={k: len(v) for k, v in FEATURES.items()},
        feature_missing_counts={k: sum(r[k] is None for r in records) for k in FEATURES["M2"]},
        inputs="primary P0 and observed/master_events only; no labels/truth",
        ghi_1005_in_formal_M2=False,
        training_performed=False,
    )


def build_audit(root: Path, output: Path, features: bool = False) -> dict[str, Any]:
    if root.resolve() == output.resolve() or root.resolve() in output.resolve().parents:
        raise ValueError("audit output must be outside the retained run")
    output.mkdir(parents=True, exist_ok=True)
    manifest, config, scene = (
        read(root / n) for n in ("manifest.json", "power_config.json", "scene.json")
    )
    protocol = config["protocol"]
    duration = protocol["duration_s"]
    origin = scene["start_utc_ns"]
    source_files: set[Path] = {
        root / n for n in ("manifest.json", "power_config.json", "scene.json")
    }
    if (root / "truth/spatial_pv.json").exists():
        source_files.add(root / "truth/spatial_pv.json")

    def collect(pattern: str) -> list[dict[str, Any]]:
        paths = sorted(root.glob(pattern))
        source_files.update(paths)
        return list(rows(paths))

    electrical = [
        r
        for r in collect("truth/electrical_state_rtu*.jsonl")
        if r.get("source") in POWER_STATE_SOURCES and r.get("event_type") == "electrical_state"
    ]
    terminal = collect("truth/terminal_events_rtu*.jsonl")
    observed = collect("observed/master_events*.jsonl")
    resources = collect("resources.jsonl")
    for name in ("packets", "iec104_apdu", "iec104_objects"):
        source_files.add(root / f"parsed/tshark-pdml-v2/{name}.jsonl")
    packets, apdus, objects = (
        primary(root, n) for n in ("packets", "iec104_apdu", "iec104_objects")
    )
    component_counts: Counter[str] = Counter()
    for path in sorted(root.glob("truth/component_state_rtu*.jsonl")):
        source_files.add(path)
        for row in rows([path]):
            component_counts[row["station_id"]] += 1

    def elapsed(row: dict[str, Any], model: bool = False) -> float:
        if model:
            return float(row["model_mono_ns"] - scene["start_mono_ns"]) / 1e9
        return float(row.get("available_at", row["ts_event_utc_ns"]) - origin) / 1e9

    station_stats = {}
    time_rows: list[dict[str, Any]] = []
    report_rows: list[dict[str, Any]] = []
    point_rows: list[dict[str, Any]] = []
    relation_rows: list[dict[str, Any]] = []
    for station in protocol["stations"]:
        sid, ca = station["station_id"], station["common_address"]
        physical = sorted(
            [r for r in electrical if r["station_id"] == sid and 0 <= elapsed(r, True) < duration],
            key=lambda r: elapsed(r, True),
        )
        reports = sorted(
            [
                r
                for r in terminal
                if r.get("station_id") == sid
                and r["event_type"] == "terminal_telemetry_report"
                and 0 <= elapsed(r) < duration
            ],
            key=elapsed,
        )
        active = [r for r in reports if r["reason"] == "power_deadband"]
        active_times = [elapsed(r) for r in active]
        accepted_times = sorted(
            elapsed(r)
            for r in terminal
            if r.get("station_id") == sid and r["event_type"] == "terminal_command_accepted"
        )
        physical_times = [elapsed(r, True) for r in physical]
        rates = [
            (b["p_actual_kw"] - a["p_actual_kw"]) / (elapsed(b, True) - elapsed(a, True))
            for a, b in zip(physical, physical[1:], strict=False)
            if elapsed(b, True) > elapsed(a, True)
        ]
        ioa_audit = {}
        for ioa in (1001, 1005, 1008):
            points = sorted(
                [
                    r
                    for r in observed
                    if r.get("station_id") == sid
                    and r["event_type"] == "master_observed_point"
                    and r["ioa"] == ioa
                ],
                key=lambda r: r["available_at"],
            )
            wire = [
                r
                for r in objects
                if r["ca"] == ca and r["ioa"] == ioa and r.get("src_ip") == station["address"]
            ]
            arrivals = [r["available_at"] for r in points]
            ages = []
            # Count unknown/invalid separately; retain startup points for valid age at t=0.
            for sample_second in range(duration):
                idx = bisect_right(arrivals, origin + sample_second * 10**9) - 1
                ages.append(
                    (origin + sample_second * 10**9 - arrivals[idx]) / 1e9 if idx >= 0 else None
                )
            budget = station["telemetry_period_s"] * 2 + 1
            quality = Counter(str(r.get("quality_valid")) for r in points)
            ioa_audit[str(ioa)] = dict(
                master_received=len(points),
                p0_objects=len(wire),
                quality_valid_counts=dict(quality),
                quality_raw_counts=dict(Counter(str(r.get("quality_raw")) for r in wire)),
                cot_counts=dict(Counter(str(r["cot"]) for r in points)),
                receive_gaps_s=summary(
                    (b - a) / 1e9 for a, b in zip(arrivals, arrivals[1:], strict=False)
                ),
                last_value_age_s_at_1hz=summary(a for a in ages if a is not None),
                freshness_budget_s=budget,
                unknown_seconds=sum(a is None for a in ages),
                stale_seconds=sum(a is not None and a > budget for a in ages),
                missing_available_at=sum("available_at" not in r for r in points),
            )
            point_rows.extend(
                dict(
                    station_id=sid,
                    ioa=ioa,
                    sim_elapsed_s=elapsed(r),
                    available_at=r["available_at"],
                    value=r.get("value"),
                    quality_valid=r.get("quality_valid"),
                    cot=r.get("cot"),
                )
                for r in points
            )
        mismatch = [
            r["mismatch_loss_kw"] / r["module_mpp_total_kw"]
            for r in physical
            if r.get("module_mpp_total_kw", 0) > 0 and "mismatch_loss_kw" in r
        ]
        totals: dict[str, Any] = {
            f: summary(float(r[f]) for r in physical if r.get(f) is not None) for f in FIELDS
        }
        totals.update(
            power_rate_kw_s=summary(rates),
            absolute_power_rate_kw_s=summary(abs(v) for v in rates),
            mismatch_fraction=summary(mismatch),
            electrical_samples=len(physical),
            component_records_including_startup=component_counts[sid],
            telemetry_reason_counts=dict(Counter(r["reason"] for r in reports)),
            ioa=ioa_audit,
            station_config=station,
            telemetry_suppressed_point_attempts=sum(
                r.get("station_id") == sid and r["event_type"] == "terminal_report_suppressed"
                for r in terminal
            ),
            wire_cot_counts_in_scene=dict(
                Counter(
                    str(r["cot"])
                    for r in apdus
                    if r.get("ca") == ca
                    and r.get("src_ip") == station["address"]
                    and 0 <= (r["ts_capture_utc_ns"] - origin) / 1e9 < duration
                )
            ),
        )
        station_stats[sid] = totals
        for r in physical:
            time_rows.append(
                dict(
                    station_id=sid,
                    sim_elapsed_s=elapsed(r, True),
                    **{f: r.get(f) for f in FIELDS},
                    p_set_accepted_kw=r.get("p_set_accepted_kw"),
                )
            )
        for r in reports:
            report_rows.append(dict(station_id=sid, sim_elapsed_s=elapsed(r), reason=r["reason"]))
        # Descriptive association, all active reports (no cherry-picked excursions).
        for r in active:
            t = elapsed(r)
            idx = bisect_right(physical_times, t) - 1
            if idx < 1:
                continue
            current, previous = physical[idx], physical[idx - 1]
            receptions = sorted(
                elapsed(p)
                for p in observed
                if p.get("station_id") == sid
                and p["event_type"] == "master_observed_point"
                and p.get("ioa") == 1001
                and p.get("cot") == "SPONTANEOUS"
            )
            j = bisect_left(receptions, t)
            relation_rows.append(
                dict(
                    station_id=sid,
                    active_report_s=t,
                    prior_physical_s=physical_times[idx],
                    model_to_send_lag_s=t - physical_times[idx],
                    next_active_1001_receive_lag_s=receptions[j] - t
                    if j < len(receptions)
                    else None,
                    delta_p_kw=current["p_actual_kw"] - previous["p_actual_kw"],
                    delta_ghi_w_m2=current["ghi_w_m2"] - previous["ghi_w_m2"],
                    p_set_accepted_kw=current.get("p_set_accepted_kw"),
                    diagnostic_context="within_30s_after_command"
                    if any(0 <= t - command_time <= 30 for command_time in accepted_times)
                    else "outside_command_window",
                )
            )
        changes = []
        for a, b in zip(physical, physical[1:], strict=False):
            delta = b["p_actual_kw"] - a["p_actual_kw"]
            if abs(delta) <= station["capacity_kw"] * station.get("deadband_fraction", 0.01):
                continue
            t = elapsed(b, True)
            idx = bisect_left(active_times, t)
            changes.append(active_times[idx] - t if idx < len(active_times) else None)
        totals["single_step_changes_over_deadband"] = dict(
            count=len(changes),
            no_following_active_report=sum(v is None for v in changes),
            next_active_report_lag_s=summary(v for v in changes if v is not None),
        )
        totals["active_report_timing"] = {
            "model_to_send_lag_s": summary(
                r["model_to_send_lag_s"] for r in relation_rows if r["station_id"] == sid
            ),
            "diagnostic_context_counts": dict(
                Counter(r["diagnostic_context"] for r in relation_rows if r["station_id"] == sid)
            ),
            "interpretation": "Descriptive association; nearest next receive is not frame matching",
        }
    packet_times = sorted(r["ts_capture_utc_ns"] for r in packets)
    sizes = Counter(total=0, pcap=0, jsonl=0, parquet=0, other=0)
    for p in root.rglob("*"):
        if p.is_file():
            size = p.stat().st_size
            sizes["total"] += size
            sizes[
                p.suffix.lstrip(".") if p.suffix in (".pcap", ".jsonl", ".parquet") else "other"
            ] += size
    hashes = {}
    for p in sorted(source_files | set(root.glob("raw/pcap/*.pcap"))):
        digest = hashlib.sha256()
        with p.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        hashes[str(p.relative_to(root))] = digest.hexdigest()

    def stamp(value: str) -> float:
        return datetime.fromisoformat(value).timestamp()

    cost = dict(
        disk_bytes=dict(sizes),
        duration_s=duration,
        wall_s=stamp(manifest["finished_at"]) - stamp(manifest["started_at"])
        if manifest.get("finished_at")
        else None,
        rss_bytes=summary(float(r["rss_bytes"]) for r in resources),
        cpu_percent_one_core=summary(
            float(r["cpu_percent_one_core"])
            for r in resources
            if r.get("cpu_percent_one_core") is not None
        ),
        resource_samples=len(resources),
        max_sampling_gap_s=max(
            (
                (b["ts_mono_ns"] - a["ts_mono_ns"]) / 1e9
                for a, b in zip(resources, resources[1:], strict=False)
            ),
            default=None,
        ),
        disk_168h_bytes_linear=sizes["total"] * 168 * 3600 / duration,
    )
    audit = dict(
        run_id=manifest["run_id"],
        status=manifest["status"],
        run_code_version=manifest["code_version"],
        code_dirty=manifest["code_dirty"],
        source_path=str(root),
        config=config,
        stations=station_stats,
        iec104=dict(
            apdus=len(apdus),
            objects=len(objects),
            frame_type_counts=dict(Counter(str(r["frame_type"]) for r in apdus)),
            type_id_counts=dict(Counter(str(r["type_id"]) for r in apdus)),
            cot_counts=dict(Counter(str(r["cot"]) for r in apdus)),
            type_cot_counts=dict(Counter(str(r["type_id"]) + "/" + str(r["cot"]) for r in apdus)),
        ),
        traffic=dict(
            primary_packets=len(packets),
            primary_packet_bytes=sum(r["packet_len"] for r in packets),
            gap_ms=summary(
                (b - a) / 1e6 for a, b in zip(packet_times, packet_times[1:], strict=False)
            ),
        ),
        resources=cost,
        input_sha256=hashes,
        qc_reports={
            str(p.relative_to(root)): read(p).get("passed") for p in root.glob("qc/*/report.json")
        },
    )
    write_csv(
        output / "physical-timeseries.csv",
        time_rows,
        ["station_id", "sim_elapsed_s", *FIELDS, "p_set_accepted_kw"],
    )
    write_csv(
        output / "terminal-reports.csv", report_rows, ["station_id", "sim_elapsed_s", "reason"]
    )
    write_csv(
        output / "master-points.csv",
        point_rows,
        ["station_id", "ioa", "sim_elapsed_s", "available_at", "value", "quality_valid", "cot"],
    )
    write_csv(
        output / "active-report-relations.csv",
        relation_rows,
        [
            "station_id",
            "active_report_s",
            "prior_physical_s",
            "model_to_send_lag_s",
            "next_active_1001_receive_lag_s",
            "delta_p_kw",
            "delta_ghi_w_m2",
            "p_set_accepted_kw",
            "diagnostic_context",
        ],
    )
    if features:
        audit["feature_compatibility"] = causal_features(root, output, config, manifest, scene)
    (output / "audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--features", action="store_true")
    args = parser.parse_args()
    result = build_audit(args.run_dir, args.output, args.features)
    print(json.dumps(dict(run_id=result["run_id"], output=str(args.output))))


if __name__ == "__main__":
    main()
