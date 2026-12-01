"""Read-only integrity of the explicit component research trial, never dataset QC."""

import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from pvcomm.config.multisite import V03Config
from pvcomm.power.array import module_layout
from pvcomm.storage.parquet import iter_jsonl
from pvcomm.weather import field_transmittance


def audit_components(root: Path) -> dict[str, Any]:
    config = V03Config.model_validate_json((root / "power_config.json").read_bytes())
    if config.station_spatial_pv is not None:
        raise ValueError("lightweight station model has no component electrical truth")
    if config.cloud_field is None:
        raise ValueError("not a two-scale component trial")
    physical = {
        (row["station_id"], row["source_weather_ts"]): row
        for row in iter_jsonl(sorted((root / "truth").glob("electrical_state*.jsonl")))
        if row.get("source") == "pvlib_module_string_v1"
    }
    devices = {d.station_id: d for d in config.devices}
    sites = {s.station_id: s for s in config.protocol.stations}
    layouts = {
        d.station_id: module_layout(d.component_array) for d in config.devices if d.component_array
    }
    counts: dict[str, int] = defaultdict(int)
    times: dict[str, list[float]] = defaultdict(list)
    max_error = 0.0
    max_spread = 0.0
    energy_valid = True
    for row in iter_jsonl(sorted((root / "truth").glob("component_state*.jsonl"))):
        sid = row["station_id"]
        device = devices[sid]
        site = sites[sid]
        array = device.component_array
        assert array is not None
        state = physical[(sid, row["source_weather_ts"])]
        elapsed = (
            datetime.fromisoformat(row["source_weather_ts"]) - config.weather.source_start
        ).total_seconds()
        counts[sid] += 1
        times[sid].append(elapsed)
        expected = [
            field_transmittance(
                config.cloud_field, site.x_m + float(m["x_m"]), site.y_m + float(m["y_m"]), elapsed
            )
            for m in layouts[sid]
        ]
        if any(
            len(row[k]) != array.module_count
            for k in ("transmittance", "ghi_w_m2", "module_mpp_kw", "module_working_dc_kw")
        ):
            raise ValueError("component evidence inventory mismatch")
        max_spread = max(max_spread, max(row["transmittance"]) - min(row["transmittance"]))
        errors = [abs(a - b) for a, b in zip(expected, row["transmittance"], strict=True)]
        errors.extend(
            abs(g - state["source_ghi_w_m2"] * t)
            for g, t in zip(row["ghi_w_m2"], expected, strict=True)
        )
        errors.extend(
            [
                abs(sum(row["inverter_available_ac_kw"]) - state["p_avail_kw"]),
                abs(sum(row["module_working_dc_kw"]) - sum(row["string_working_dc_kw"])),
                abs(sum(row["inverter_dc_kw"]) - sum(row["string_working_dc_kw"])),
                abs(sum(row["module_mpp_kw"]) - state["module_mpp_total_kw"]),
                abs(sum(expected) / len(expected) - state["optical_transmittance"]),
            ]
        )
        max_error = max(max_error, *errors)
        energy_valid &= all(
            math.isfinite(v) and v >= 0
            for k in (
                "module_mpp_kw",
                "module_working_dc_kw",
                "string_working_dc_kw",
                "inverter_dc_kw",
                "inverter_available_ac_kw",
            )
            for v in row[k]
        )
        energy_valid &= all(
            w <= m + 1e-9
            for w, m in zip(row["module_working_dc_kw"], row["module_mpp_kw"], strict=True)
        )
        energy_valid &= sum(row["inverter_available_ac_kw"]) <= device.rated_kw + 1e-9
    coverage = {
        sid: {
            "records": counts[sid],
            "first_s": min(ts),
            "last_s": max(ts),
            "max_gap_s": max(
                (b - a for a, b in zip(sorted(ts), sorted(ts)[1:], strict=False)), default=0.0
            ),
        }
        for sid, ts in times.items()
    }
    return {
        "scope": "experimental_Oracle_not_V1.0",
        "qc_version": "component-integrity-v1",
        "passed": energy_valid
        and max_error < 1e-6
        and len(coverage) == 3
        and all(
            v["last_s"] - v["first_s"] >= 1798 and v["records"] >= 1799 and v["max_gap_s"] < 2.5
            for v in coverage.values()
        ),
        "coverage": coverage,
        "max_absolute_error": max_error,
        "max_within_station_transmittance_spread": max_spread,
        "component_counts": {sid: len(rows) for sid, rows in layouts.items()},
        "limitations": (
            "PVWatts modules; minimum-current rectangular string approximation, "
            "ideal per-string MPPT; no bypass-diode or I-V sweep calibration."
        ),
    }
