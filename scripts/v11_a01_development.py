"""Real 1x repeated A01 development, with frozen plan and occupied June input only."""

import argparse
import json
import os
from pathlib import Path
from typing import Any

from v11_socket_prefix_development import build_plan as prefix_plan

from pvcomm.config.longrun import LongRunConfig, load_longrun
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.iec104_parser import parse_run
from pvcomm.pipeline.longrun_certification import export_joint_validity
from pvcomm.pipeline.longrun_features import export_longrun_features
from pvcomm.qc.schedule import qc_schedule
from pvcomm.scenario.isolated_runner import run_isolated
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import export_parquet
from pvcomm.storage.power_parquet import export_power_parquet

RULES = Path("configs/v11-observable-anomaly-rules.json")


def build_plan(weather_dir: Path, run_id: str) -> LongRunConfig:
    document = prefix_plan(weather_dir, run_id).model_dump(mode="json")
    scene = document["background"]
    scene["source_group_id"] = "v11_development_june_repeated_a01"
    scene["simulation"]["protocol"]["duration_s"] = 962
    scene["business_schedule"] = scene["business_schedule"][:2] + [
        dict(
            kind="interrogation",
            schedule_id=f"a01_recovery_{i}",
            at_s=t,
            station_ids=["PV01", "PV02", "PV03"],
        )
        for i, t in enumerate((165, 885))
    ]
    for window, start in zip(scene["maintenance_windows"], (300, 350), strict=True):
        window["start_s"] = start
    document.update(
        effective_duration_s=960,
        capture=dict(rotation_size_mb=1, statistics_interval_s=5),
        events=[
            dict(
                fault=dict(
                    event_id=f"repeat_a01_{i}",
                    fault_type="A01",
                    start_s=t,
                    duration_s=60,
                    scope=dict(kind="station", station_ids=["PV01"]),
                ),
                profile="coverage",
                reserved_start_s=t,
                reserved_end_s=t + 90,
            )
            for i, t in enumerate((90, 810))
        ],
    )
    return LongRunConfig.model_validate(document)


def freeze(plan: LongRunConfig, path: Path) -> None:
    provenance = code_record()
    if provenance["code_dirty"]:
        raise ValueError("development source must be clean before freezing")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(plan.model_dump_json(indent=2) + "\n")
    weather = Path(plan.background.simulation.weather.directory)
    metadata = dict(
        **provenance,
        plan_sha256=file_sha256(path),
        rules_sha256=file_sha256(RULES),
        weather_sha256=file_sha256(weather / "weather.json"),
        source_sha256=file_sha256(weather / "source.json"),
        scope="development_only_not_A_B_freeze",
        formal_release_eligible=False,
    )
    with path.with_suffix(".freeze.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2), flush=True)


def execute(path: Path, output_root: Path) -> dict[str, Any]:
    if os.environ.get("PVCOMM_ALLOW_LAB") != "1":
        raise RuntimeError("requires authorized isolated Linux laboratory")
    plan = load_longrun(path)
    saved = json.loads(path.with_suffix(".freeze.json").read_bytes())
    current = code_record()
    weather = Path(plan.background.simulation.weather.directory)
    if not (
        saved["plan_sha256"] == file_sha256(path)
        and saved["rules_sha256"] == file_sha256(RULES)
        and saved["weather_sha256"] == file_sha256(weather / "weather.json")
        and saved["source_sha256"] == file_sha256(weather / "source.json")
        and saved["code_version"] == current["code_version"]
        and current["code_dirty"] is False
        and plan == build_plan(weather, plan.background.simulation.protocol.run_id)
    ):
        raise ValueError("development freeze identity changed")
    root = run_isolated(
        plan.background.simulation.protocol,
        path,
        output_root,
        power=plan.background.simulation,
        scenario=plan.background,
        longrun=plan,
    )
    parse_run(root)
    export_parquet(root)
    export_power_parquet(root)
    schedule = qc_schedule(root)
    joint = export_joint_validity(root, RULES, path.parent / "joint")
    features = export_longrun_features(
        root,
        path.parent / "joint/layers.json",
        path.parent / "joint/validity.json",
        RULES,
        path.parent / "features-W30",
        "W30",
    )
    layers = json.loads((path.parent / "joint/layers.json").read_bytes())
    checks = dict(
        protocol_physical=joint["protocol_coverage_status"]
        == joint["physical_quality_status"]
        == "passed",
        clocks=joint["clock_review"]["passed"],
        two_actual_A01_events=len(joint["event_reviews"]) == 2
        and all(
            r["event_qc_status"] == "valid" and r["service_violation"] is True
            for r in joint["event_reviews"]
        ),
        healthy_stations_have_no_business_violation=not any(
            f["service_violation"] is True
            for station in ("PV02", "PV03")
            for f in layers["service_evidence"]["findings"][station]
        ),
        normal_tasks=schedule["scheduled_business"]["passed"],
        repeated_maintenance=schedule["authorized_maintenance"]["passed"],
        feature_readback=features["exact_projection_and_causal_index_readback"],
    )
    report = dict(
        passed=all(checks.values()),
        checks=checks,
        run_dir=str(root),
        manifest_sha256=file_sha256(root / "manifest.json"),
        plan_sha256=saved["plan_sha256"],
        event_reviews=joint["event_reviews"],
        feature_rows=features["rows"],
        scope="real_1x_repeated_A01_development_not_full_18_matrix",
        engineering_gate_complete=False,
        formal_release_eligible=False,
        **current,
    )
    with (path.parent / "result.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--weather-dir", type=Path, required=True)
    prepare.add_argument("--run-id", required=True)
    prepare.add_argument("--plan-file", type=Path, required=True)
    run = commands.add_parser("run")
    run.add_argument("--plan-file", type=Path, required=True)
    run.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        freeze(build_plan(args.weather_dir, args.run_id), args.plan_file)
        return 0
    result = execute(args.plan_file, args.output_root)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
