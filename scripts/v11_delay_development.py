"""Real 1x PV02 A02 regression with all three prebuilt segments and clock anchors.

Uses occupied June development weather. This cannot pass the full V1.1 gate or
start production, and never publishes legacy single-event labels for a long run.
"""

import argparse
import json
import os
from bisect import bisect_right
from pathlib import Path
from typing import Any

from pvcomm.clock import ClockOrigin
from pvcomm.config.longrun import LongRunConfig
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.iec104_parser import PARSER_VERSION, parse_run
from pvcomm.qc.clock import audit_clock_records
from pvcomm.qc.commands import audit_commands
from pvcomm.qc.delay import audit_delay_operations, measure_delays
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.scenario.isolated_runner import run_isolated
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl


def build_plan(weather_dir: Path, run_id: str) -> LongRunConfig:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    scene.update(
        schema_version="0.4-scenario.3",
        source_group_id="v11_development_june14_a02",
        maintenance_windows=[],
        business_schedule=[
            dict(
                kind="setpoint",
                schedule_id=name,
                at_s=t,
                station_ids=["PV02"],
                targets_kw={"PV02": target},
            )
            for name, t, target in (
                ("normal_limit", 20, 20.0),
                ("normal_release", 85, 100.0),
                ("delayed_command", 157, 20.0),
                ("normal_release_after", 290, 100.0),
                ("normal_repeat_target", 355, 20.0),
            )
        ]
        + [
            dict(
                kind="interrogation",
                schedule_id="recovery_all",
                at_s=225,
                station_ids=["PV01", "PV02", "PV03"],
            )
        ],
    )
    scene["business_schedule"].sort(key=lambda t: t["at_s"])
    scene["simulation"]["protocol"].update(
        duration_s=442,
        warmup_s=2,
        run_id=run_id,
        interruption=None,
        command_after_s=10,
        release_after_s=45,
    )
    scene["simulation"]["weather"].update(
        directory=str(weather_dir.resolve()), source_start="2024-06-14T03:00:00+00:00"
    )
    return LongRunConfig.model_validate(
        dict(
            schema_version="1.1-longrun.1",
            purpose="longrun_development",
            dataset="engineering",
            split="development",
            effective_duration_s=440,
            background=scene,
            capture=dict(rotation_size_mb=1, statistics_interval_s=5),
            events=[
                dict(
                    fault=dict(
                        event_id="pv02_a02_coverage",
                        fault_type="A02",
                        start_s=150,
                        duration_s=30,
                        scope=dict(kind="station", station_ids=["PV02"]),
                        additional_delay_ms=3000,
                        direction="rtu_to_master",
                    ),
                    profile="coverage",
                    associated_schedule_id="delayed_command",
                    reserved_start_s=150,
                    reserved_end_s=220,
                )
            ],
        )
    )


def evaluate(root: Path, plan: LongRunConfig) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    event = plan.events[0]
    config = plan.single_event(event)
    journal = list(
        iter_jsonl([root / "truth/longrun/events" / event.fault.event_id / "events.jsonl"])
    )
    operations = audit_delay_operations(config, manifest, journal)
    captures = {Path(c["path"]).stem: read_capture_apdus(root, c) for c in manifest["captures"]}
    measured = measure_delays(config, manifest, journal, captures)
    master = list(iter_jsonl(sorted((root / "observed").glob("master_events*.jsonl"))))
    terminal = list(iter_jsonl(sorted((root / "truth").glob("terminal_events*.jsonl"))))
    objects = list(iter_jsonl([root / f"parsed/{PARSER_VERSION}/iec104_objects.jsonl"]))
    physical = sorted(
        (
            r
            for r in iter_jsonl(sorted((root / "truth").glob("electrical_state*.jsonl")))
            if r.get("source") in POWER_STATE_SOURCES and r["station_id"] == "PV02"
        ),
        key=lambda r: r["model_mono_ns"],
    )
    physical_times = [r["model_mono_ns"] for r in physical]

    def reachable(target: float, row: dict[str, Any]) -> float | None:
        index = bisect_right(physical_times, row["ts_mono_ns"]) - 1
        return min(target, physical[index]["p_avail_kw"]) if index >= 0 else None

    commands = audit_commands(master, terminal, objects, "PV02", 2, "10.204.2.2", reachable)
    sent = [r for r in master if r["event_type"] == "master_command_sent"]
    related = [r for r in sent if r.get("dispatch_id") == event.associated_schedule_id]
    causal = False
    physics: dict[str, Any] = {"passed": False}
    if len(related) == 1:
        command = related[0]
        active = next(r for r in journal if r["event_type"] == "fault_active")
        restored = next(r for r in journal if r["event_type"] == "restore_requested")
        causal = active["ts_mono_ns"] <= command["sent_mono_ns"] < restored["ts_mono_ns"]
        previous = max(
            (r for r in physical if r["model_mono_ns"] <= command["sent_mono_ns"]),
            key=lambda r: r["model_mono_ns"],
        )
        physics = dict(
            passed=previous["p_avail_kw"] >= 30
            and abs(previous["p_actual_kw"] - min(previous["p_avail_kw"], command["target_kw"]))
            >= 20,
            state_event=previous["event_id"],
            p_avail_kw=previous["p_avail_kw"],
            p_actual_kw=previous["p_actual_kw"],
            target_kw=command["target_kw"],
            execution_deadline_ms=command["execution_deadline_ms"],
        )
    normal_ids = {r["task_id"] for r in sent if r.get("dispatch_id") != "delayed_command"}
    associated_ids = {r["task_id"] for r in related}
    command_check = (
        len(associated_ids) == 1
        and sum(
            r["task_id"] in associated_ids and r["outcome"] == "confirmation_timeout"
            for r in commands
        )
        == 1
        and len(normal_ids) == 4
        and all(r["passed"] for r in commands if r["task_id"] in normal_ids)
    )
    origin = ClockOrigin(**manifest["clock_origin"])
    clocks = {}
    for pattern in (
        "resources.jsonl",
        "observed/master_events*.jsonl",
        "observed/master_apdu_events*.jsonl",
        "truth/terminal_events*.jsonl",
        "truth/electrical_state*.jsonl",
    ):
        for path in sorted(root.glob(pattern)):
            if path.stat().st_size:
                clocks[path.relative_to(root).as_posix()] = audit_clock_records(
                    iter_jsonl([path]), origin
                )
    checks = dict(
        completed_clean=manifest["status"] == "completed" and not manifest["cleanup_errors"],
        three_prebuilt_segments=len(manifest["network"]["delay_segments"]) == 3,
        operations=operations["passed"],
        measured_delay=measured["passed"],
        command_inside_actual_activation=causal,
        actual_physical_preconditions=physics["passed"],
        actual_command_outcomes=command_check,
        clocks=bool(clocks)
        and all(
            r["origin_alignment_valid"] and r["piecewise_alignment_valid"] for r in clocks.values()
        ),
        captures=all(
            c["statistics"].get("packets_dropped_by_kernel") == 0
            and c["statistics"].get("drain_complete") == 1
            for c in manifest["captures"]
        )
        and all(c["incomplete_byte_count"] == 0 for c in captures.values()),
    )
    # Keep bounded summary, with packet-level details in the retained captures.
    for direction in measured["directions"]:
        direction.pop("matched", None)
    return dict(
        passed=all(checks.values()),
        checks=checks,
        operations=operations,
        measured=measured,
        physics=physics,
        commands=commands,
        clocks=clocks,
        manifest_sha256=file_sha256(root / "manifest.json"),
        code_version=manifest["code_version"],
        run_id=manifest["run_id"],
        engineering_gate_complete=False,
        formal_A_started=False,
        formal_B_started=False,
        formal_labels_published=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--weather-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if os.environ.get("PVCOMM_ALLOW_LAB") != "1":
        raise RuntimeError("authorized isolated server lab is required")
    plan = build_plan(args.weather_dir, args.run_id)
    args.plan.mkdir(parents=True, exist_ok=False)
    source = args.plan / "longrun.json"
    source.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")
    root = run_isolated(
        plan.background.simulation.protocol,
        source,
        args.output,
        power=plan.background.simulation,
        scenario=plan.background,
        longrun=plan,
    )
    parse_run(root)
    report = evaluate(root, plan)
    report["plan_sha256"] = file_sha256(source)
    with (args.plan / "result.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
