"""Check actual lightweight run fields, reconstruction metadata and storage bounds."""

import argparse
import json
import math
from pathlib import Path
from typing import Any

from pvcomm.config.multisite import V03Config
from pvcomm.domain.power import POWER_STATE_SOURCES, SPATIAL_STATION_SOURCE
from pvcomm.power.spatial_station import footprint_samples
from pvcomm.storage.parquet import iter_jsonl, source_hash


def verify(root: Path) -> dict[str, Any]:
    cfg = V03Config.model_validate_json((root / "power_config.json").read_bytes())
    if cfg.station_spatial_pv is None or cfg.cloud_field is None:
        raise ValueError("requires lightweight spatial config")
    meta = json.loads((root / "truth/spatial_pv.json").read_bytes())
    metadata_ok = (
        meta["model"] == cfg.station_spatial_pv.model_dump(mode="json")
        and meta["cloud_field"] == cfg.cloud_field.model_dump(mode="json")
        and meta["time_origin_source"] == "scene.json"
        and meta["weather_source_start"] == cfg.weather.source_start.isoformat()
        and all(
            meta["station_local_samples_x_y_weight"][d.station_id]
            == [list(p) for p in footprint_samples(d)]
            for d in cfg.devices
        )
    )
    fields = (
        "ghi_w_m2",
        "source_ghi_w_m2",
        "dni_w_m2",
        "dhi_w_m2",
        "optical_transmittance",
        "p_actual_kw",
        "p_avail_kw",
        "p_set_accepted_kw",
        "p_dc_available_kw",
        "poa_w_m2",
        "cell_temp_c",
        "model_mono_ns",
    )
    counts = dict.fromkeys((s.station_id for s in cfg.protocol.stations), 0)
    valid = True
    for row in iter_jsonl(sorted((root / "truth").glob("electrical_state*.jsonl"))):
        if row.get("source") not in POWER_STATE_SOURCES:
            continue
        counts[row["station_id"]] += 1
        valid &= row["source"] == SPATIAL_STATION_SOURCE
        valid &= all(
            k in row and isinstance(row[k], (int, float)) and math.isfinite(row[k]) for k in fields
        )
        valid &= 0 <= row["optical_transmittance"] <= 1
        valid &= row["p_dc_available_kw"] >= 0
        valid &= not any(
            k in row
            for k in (
                "module_mpp_total_kw",
                "mismatch_loss_kw",
                "module_working_dc_kw",
                "inverter_dc_kw",
            )
        )
    component_files = list((root / "truth").glob("component_state*.jsonl"))
    return dict(
        passed=metadata_ok
        and valid
        and not component_files
        and all(c >= 1799 for c in counts.values()),
        model=cfg.station_spatial_pv.model,
        physical_rows=counts,
        reconstruction_metadata_valid=metadata_ok,
        required_fields_valid=valid,
        component_timeseries_files=len(component_files),
        samples_per_station=9,
        metadata_sha256=source_hash(root / "truth/spatial_pv.json"),
        scope="Oracle_storage_and_model_capability_not_M2",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.run_dir)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
