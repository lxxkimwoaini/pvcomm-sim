"""Real 1x development regression for repeated maintenance across UTC midnight.

This is not the V1.1 18-combination engineering gate and cannot start A or B.
Uses already occupied June development weather, never the new July input.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from pvcomm.config.scenes import ScenarioConfig
from pvcomm.pipeline.iec104_parser import parse_run
from pvcomm.pipeline.labels import label_run
from pvcomm.qc.labels import qc_labels
from pvcomm.qc.schedule import qc_schedule
from pvcomm.scenario.isolated_runner import run_isolated
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import export_parquet
from pvcomm.storage.power_parquet import export_power_parquet


def build_scene(weather_dir: Path, run_id: str) -> ScenarioConfig:
    raw = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    raw.update(
        schema_version="0.4-scenario.3",
        source_group_id="v11_development_june_midnight",
        business_schedule=[
            dict(
                kind="setpoint",
                schedule_id="night_control",
                at_s=10,
                station_ids=["PV01"],
                targets_kw={"PV01": 0.0},
            ),
            dict(
                kind="interrogation",
                schedule_id="post_repeated_recovery",
                at_s=185,
                station_ids=["PV01", "PV02", "PV03"],
            ),
        ],
        maintenance_windows=[
            dict(
                maintenance_id=f"same_station_{index}",
                scope="stations",
                station_ids=["PV01"],
                start_s=90 + 50 * index,
                duration_s=15,
            )
            for index in range(2)
        ],
    )
    simulation = raw["simulation"]
    simulation["protocol"].update(
        duration_s=270,
        warmup_s=2,
        run_id=run_id,
        interruption=None,
        command_after_s=10,
        release_after_s=45,
    )
    simulation["weather"].update(
        directory=str(weather_dir.resolve()), source_start="2024-06-14T23:58:00+00:00"
    )
    return ScenarioConfig.model_validate(raw)


def main() -> int:
    if os.environ.get("PVCOMM_ALLOW_LAB") != "1":
        raise RuntimeError("requires the authorized isolated server laboratory")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--weather-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    scene = build_scene(args.weather_dir, args.run_id)
    args.plan.mkdir(parents=True, exist_ok=False)
    source = args.plan / "scenario.json"
    source.write_text(scene.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (args.plan / "admission.json").write_text(
        json.dumps(
            dict(
                purpose="development_regression_not_formal_gate_or_production",
                source_sha256=file_sha256(source),
                dataset_A_started=False,
                dataset_B_started=False,
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    root = run_isolated(
        scene.simulation.protocol, source, args.output, power=scene.simulation, scenario=scene
    )
    parse_run(root)
    export_parquet(root)
    export_power_parquet(root)
    quality = qc_schedule(root)
    label_run(root)
    labels = qc_labels(root)
    summary: dict[str, Any] = dict(
        run_id=scene.simulation.protocol.run_id,
        path=str(root),
        engineering_gate_complete=False,
        development_quality_passed=quality["passed"],
        label_qc=labels,
        maintenance=quality["authorized_maintenance"],
    )
    (args.plan / "result.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if quality["passed"] and labels["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
