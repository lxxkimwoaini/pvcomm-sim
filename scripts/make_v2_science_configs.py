"""Create explicit paired normal/A02/A04/A06 audit configurations.

The source JSON is the already validated correlated-cloud trial.  This helper
only wraps it in the explicit V0.4 schedule/fault contracts; it does not alter
the weather, cloud, station, or component parameters.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from pvcomm.config.faults import FaultScenarioConfig
from pvcomm.config.scenes import ScenarioConfig

STATIONS = ["PV01", "PV02", "PV03"]
TARGETS = {"PV01": 10.0, "PV02": 10.0, "PV03": 10.0}
RESTORE = {"PV01": 30.0, "PV02": 100.0, "PV03": 300.0}


def background(base: dict[str, Any], pair_id: str) -> dict[str, Any]:
    simulation = json.loads(json.dumps(base))
    protocol = simulation["protocol"]
    protocol["duration_s"] = 1800
    protocol["run_id"] = "template_only"
    protocol["command_after_s"] = 600
    protocol["release_after_s"] = 900
    protocol["command_kw"] = 10.0
    simulation["dispatch_tasks"] = []
    simulation["repeat_command_after_s"] = None
    return {
        "schema_version": "0.4-scenario.1",
        "purpose": "normal_scenario_development",
        "source_group_id": "weather_72a8d6275ef8_20240623",
        "pair_id": pair_id,
        "normal_scene": "N03",
        "simulation": simulation,
        "business_schedule": [
            {
                "kind": "interrogation",
                "schedule_id": "during_hold",
                "at_s": 301,
                "station_ids": ["PV01"],
            },
            {
                "kind": "setpoint",
                "schedule_id": "cloud_audit_limit",
                "at_s": 600,
                "station_ids": STATIONS,
                "targets_kw": TARGETS,
            },
            {
                "kind": "setpoint",
                "schedule_id": "cloud_audit_restore",
                "at_s": 900,
                "station_ids": STATIONS,
                "targets_kw": RESTORE,
            },
            {
                "kind": "interrogation",
                "schedule_id": "recovery",
                "at_s": 1050,
                "station_ids": STATIONS,
            },
        ],
    }


def make(base: dict[str, Any], kind: str) -> dict[str, Any]:
    pair = "v2_science_shared_20261201"
    bg = background(base, pair)
    if kind == "normal":
        return ScenarioConfig.model_validate(bg).model_dump(mode="json")
    if kind == "A02":
        fault = {
            "event_id": "v2_a02_delay",
            "fault_type": "A02",
            "start_s": 595,
            "duration_s": 30,
            "additional_delay_ms": 1000,
            "direction": "rtu_to_master",
            "scope": {"kind": "station", "station_ids": ["PV01"]},
        }
        payload = {
            "schema_version": "0.4-fault.2",
            "purpose": "single_fault_development",
            "background": bg,
            "fault": fault,
        }
    elif kind == "A04":
        fault = {
            "event_id": "v2_a04_missing",
            "fault_type": "A04",
            "start_s": 300,
            "duration_s": 10,
            "scope": {"kind": "station", "station_ids": ["PV01"]},
            "missing_cycles": 5,
        }
        payload = {
            "schema_version": "0.4-fault.3",
            "purpose": "single_fault_development",
            "background": bg,
            "fault": fault,
        }
    elif kind == "A06":
        fault = {
            "event_id": "v2_a06_feedback",
            "fault_type": "A06",
            "start_s": 595,
            "duration_s": 30,
            "scope": {"kind": "station", "station_ids": ["PV01"]},
            "feedback_duration_s": 30,
        }
        payload = {
            "schema_version": "0.4-fault.3",
            "purpose": "single_fault_development",
            "background": bg,
            "fault": fault,
        }
    else:
        raise ValueError(kind)
    return FaultScenarioConfig.model_validate(payload).model_dump(mode="json")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    base = json.loads(args.source.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for kind in ("normal", "A02", "A04", "A06"):
        result = make(base, kind)
        path = args.output_dir / f"v2-audit-{kind.lower()}-30m.json"
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
