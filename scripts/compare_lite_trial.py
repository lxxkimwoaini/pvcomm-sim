"""Fixed-plan comparison of real lightweight and retained component trials."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from bisect import bisect_right
from datetime import datetime
from pathlib import Path
from typing import Any

from pvcomm.config.multisite import V03Config
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.power.spatial_station import footprint_samples
from pvcomm.storage.parquet import iter_jsonl
from pvcomm.weather import field_transmittance

FIELDS = ("ghi_w_m2", "optical_transmittance", "p_avail_kw", "p_actual_kw")


def paired_background(lite: Path, component: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Allow deployment path aliases only after retained weather bytes match."""
    cfgs = [json.loads((r / "power_config.json").read_bytes()) for r in (lite, component)]
    if not cfgs[0].get("station_spatial_pv") or cfgs[1].get("station_spatial_pv"):
        raise ValueError("expected lightweight candidate and original component reference")
    snapshots = []
    stripped = []
    for root, cfg in zip((lite, component), cfgs, strict=True):
        folder = root / "truth/weather"
        hashes = {
            str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*"))
            if p.is_file()
        }
        if not {"weather.json", "source.json", "raw.json"} <= hashes.keys():
            raise ValueError("retained weather evidence missing")
        snapshots.append(hashes)
        normalized = json.loads(json.dumps(cfg))
        normalized.pop("station_spatial_pv", None)
        normalized["protocol"]["run_id"] = "identity_removed"
        normalized["weather"]["directory"] = "retained_weather_content_verified"
        stripped.append(normalized)
    if snapshots[0] != snapshots[1]:
        raise ValueError("retained weather content differs")
    if stripped[0] != stripped[1]:
        raise ValueError("paired non-model simulation configuration differs")
    return cfgs, snapshots[0]


def physical(root: Path, station: str) -> tuple[list[float], list[dict[str, Any]]]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    origin = manifest["scene_clock"]["start_mono_ns"]
    unique: dict[int, dict[str, Any]] = {}
    for row in iter_jsonl(sorted((root / "truth").glob("electrical_state*.jsonl"))):
        if row.get("source") in POWER_STATE_SOURCES and row["station_id"] == station:
            unique[max(0, row["model_mono_ns"] - origin)] = row
    stamps = sorted(unique)
    if not stamps or stamps[0] > 10**9 or stamps[-1] < 1798 * 10**9:
        raise ValueError("insufficient physical coverage for 1800s comparison")
    if max((b - a for a, b in zip(stamps, stamps[1:], strict=False)), default=0) > 2.5e9:
        raise ValueError("physical gap must not be hidden by comparison interpolation")
    return [t / 1e9 for t in stamps], [unique[t] for t in stamps]


def at(times: list[float], values: list[float], t: float) -> float:
    idx = bisect_right(times, t) - 1
    if idx < 0:
        return values[0]
    if idx >= len(times) - 1:
        return values[-1]
    fraction = (t - times[idx]) / (times[idx + 1] - times[idx])
    return values[idx] + fraction * (values[idx + 1] - values[idx])


def quantile(values: list[float], fraction: float) -> float:
    data = sorted(values)
    point = (len(data) - 1) * fraction
    lo, hi = math.floor(point), math.ceil(point)
    return data[lo] + (data[hi] - data[lo]) * (point - lo)


def dispatch_response(root: Path, station: str, capacity: float) -> dict[str, Any]:
    origin = json.loads((root / "manifest.json").read_bytes())["scene_clock"]["start_mono_ns"]
    times, states = physical(root, station)
    result = {}
    for event in iter_jsonl(sorted((root / "truth").glob("terminal_events*.jsonl"))):
        if event.get("station_id") != station or event["event_type"] != "terminal_command_accepted":
            continue
        t = (event["ts_mono_ns"] - origin) / 1e9
        target = event["target_kw"]
        name = (
            "limit"
            if 590 <= t <= 610 and abs(target - 10) < 1e-9
            else ("release" if 890 <= t <= 910 and abs(target - capacity) < 1e-9 else None)
        )
        if name is None:
            continue
        settled = next(
            (
                x
                for x, row in zip(times, states, strict=True)
                if t <= x <= t + 30
                and abs(row["p_set_accepted_kw"] - target) < 0.1
                and abs(row["p_actual_kw"] - min(target, row["p_avail_kw"])) <= 0.1
            ),
            None,
        )
        result[name] = dict(
            accepted_s=t,
            sampled_settled_s=settled,
            sampled_response_s=settled - t if settled is not None else None,
        )
    return result


def sampling_error(component: Path) -> dict[str, Any]:
    """One fixed nine-point diagnostic at original component sample times."""
    cfg = V03Config.model_validate_json((component / "power_config.json").read_bytes())
    assert cfg.cloud_field is not None
    result = {}
    for device, site in zip(cfg.devices, cfg.protocol.stations, strict=True):
        _, raw = physical(component, site.station_id)
        points = footprint_samples(device)
        errors, ghi_errors = [], []
        for row in raw:
            t = (
                datetime.fromisoformat(row["source_weather_ts"]) - cfg.weather.source_start
            ).total_seconds()
            estimate = math.fsum(
                w * field_transmittance(cfg.cloud_field, site.x_m + x, site.y_m + y, t)
                for x, y, w in points
            )
            error = abs(estimate - row["optical_transmittance"])
            errors.append(error)
            ghi_errors.append(error * row["source_ghi_w_m2"])
        result[site.station_id] = dict(
            samples=len(errors),
            sampling_points=9,
            transmittance_mae=sum(errors) / len(errors),
            transmittance_max=max(errors),
            ghi_mae_w_m2=sum(ghi_errors) / len(ghi_errors),
            ghi_max_w_m2=max(ghi_errors),
        )
    return result


def metrics(actual: list[float], reference: list[float], capacity: float) -> dict[str, Any]:
    errors = [a - b for a, b in zip(actual, reference, strict=True)]
    absolute = [abs(e) for e in errors]

    def energy(vals: list[float]) -> float:
        return sum((a + b) / 2 for a, b in zip(vals, vals[1:], strict=False)) / 3600

    ea, er = energy(actual), energy(reference)
    return dict(
        mae=sum(absolute) / len(absolute),
        rmse=(sum(e * e for e in errors) / len(errors)) ** 0.5,
        absolute_p95=quantile(absolute, 0.95),
        absolute_max=max(absolute),
        capacity_normalized_mae=sum(absolute) / len(absolute) / capacity,
        capacity_normalized_p95=quantile(absolute, 0.95) / capacity,
        lite_energy_kwh=ea,
        component_energy_kwh=er,
        relative_energy_bias=(ea - er) / er if er else None,
    )


def comparison(lite: Path, component: Path, output: Path) -> dict[str, Any]:
    for root in (lite, component):
        if json.loads((root / "manifest.json").read_bytes())["status"] != "completed":
            raise ValueError("comparison requires completed real runs")
    output.mkdir(parents=True, exist_ok=True)
    cfgs, weather_hashes = paired_background(lite, component)
    report: dict[str, Any] = dict(
        scope="offline_Oracle_physical_comparison_not_M2_features",
        reference_run=component.name,
        lite_run=lite.name,
        unchanged_background=True,
        weather_snapshot_sha256=weather_hashes,
        configuration_exceptions=["protocol.run_id", "station_spatial_pv", "weather.directory"],
        alignment="model monotonic scene time; last duplicate retained; 1s linear grid",
        endpoint="hold outside support for final boundary only; coverage reported",
        thresholds=dict(capacity_mae=0.01, capacity_p95=0.03, energy_relative=0.02),
        stations={},
        fixed_sampling_diagnostic=sampling_error(component),
    )
    grid = list(range(1801))
    combined = []
    for site in cfgs[0]["protocol"]["stations"]:
        sid = site["station_id"]
        allcurves = []
        coverage = []
        for root in (lite, component):
            times, raw = physical(root, sid)
            values = {f: [float(r[f]) for r in raw] for f in FIELDS}
            curves = {f: [at(times, values[f], float(t)) for t in grid] for f in FIELDS}
            # First exact rows, including accepted-target snapshots, remain available for audit.
            coverage.append(
                dict(
                    first_s=times[0],
                    last_s=times[-1],
                    unique_samples=len(times),
                    end_hold_s=max(0, 1800 - times[-1]),
                )
            )
            allcurves.append(curves)
        current, reference = allcurves
        results = {
            f: metrics(current[f], reference[f], site["capacity_kw"])
            for f in ("p_actual_kw", "p_avail_kw")
        }
        for f in ("ghi_w_m2", "optical_transmittance"):
            delta = [abs(a - b) for a, b in zip(current[f], reference[f], strict=True)]
            results[f] = dict(
                mae=sum(delta) / len(delta),
                absolute_p95=quantile(delta, 0.95),
                absolute_max=max(delta),
            )
        outside = [t for t in grid if not (570 <= t <= 630 or 870 <= t <= 930)]
        results["outside_dispatch_windows"] = {
            f: dict(
                capacity_normalized_mae=sum(abs(current[f][t] - reference[f][t]) for t in outside)
                / len(outside)
                / site["capacity_kw"],
                capacity_normalized_p95=quantile(
                    [abs(current[f][t] - reference[f][t]) / site["capacity_kw"] for t in outside],
                    0.95,
                ),
            )
            for f in ("p_actual_kw", "p_avail_kw")
        }
        responses = {}
        for name, curves in zip(("lite", "component"), allcurves, strict=True):
            changes = [
                abs(b - a)
                for a, b in zip(curves["p_actual_kw"], curves["p_actual_kw"][1:], strict=False)
            ]
            responses[name] = dict(
                first_transmission_below_08_s=next(
                    (t for t in grid if curves["optical_transmittance"][t] < 0.8), None
                ),
                minimum_ghi_s=min(grid, key=lambda t: curves["ghi_w_m2"][t]),
                absolute_power_rate_p95_kw_s=quantile(changes, 0.95),
                absolute_power_rate_max_kw_s=max(changes),
                dispatch=dispatch_response(
                    lite if name == "lite" else component, sid, site["capacity_kw"]
                ),
            )
        passing = all(
            results[f]["capacity_normalized_mae"] <= 0.01
            and results[f]["capacity_normalized_p95"] <= 0.03
            for f in ("p_actual_kw", "p_avail_kw")
        ) and (abs(results["p_actual_kw"]["relative_energy_bias"]) <= 0.02)
        report["stations"][sid] = dict(
            capacity_kw=site["capacity_kw"],
            passed=passing,
            metrics=results,
            responses=responses,
            coverage=dict(zip(("lite", "component"), coverage, strict=True)),
        )
        for t in grid:
            combined.append(
                dict(
                    station_id=sid,
                    sim_elapsed_s=t,
                    **{
                        name + "_" + f: curves[f][t]
                        for name, curves in zip(("lite", "component"), allcurves, strict=True)
                        for f in FIELDS
                    },
                )
            )
    report["passed"] = all(v["passed"] for v in report["stations"].values())
    with (output / "comparison-grid.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(combined[0]))
        writer.writeheader()
        writer.writerows(combined)
    (output / "physical-comparison.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lite-run", type=Path, required=True)
    parser.add_argument("--component-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = comparison(args.lite_run, args.component_run, args.output)
    print(json.dumps(result))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
