"""Real 1x development regression: repeated A04 and size-based PCAP rotation.

This uses occupied June development input, never formal A/B sources. It cannot
pass the full V1.1 gate or invoke the legacy single-event label publisher.
"""

import argparse
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from pvcomm.config.longrun import LongRunConfig
from pvcomm.pipeline.iec104_parser import PARSER_VERSION, parse_run
from pvcomm.qc.pcap import read_apdus
from pvcomm.qc.v01 import SIGNATURE
from pvcomm.scenario.isolated_runner import run_isolated
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl


def build_plan(weather_dir: Path, run_id: str) -> LongRunConfig:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    scene.update(
        schema_version="0.4-scenario.3",
        maintenance_windows=[],
        business_schedule=[
            dict(
                kind="interrogation",
                schedule_id=f"recovery_{i}",
                at_s=t,
                station_ids=["PV01", "PV02", "PV03"],
            )
            for i, t in enumerate((150, 810))
        ],
    )
    scene["simulation"]["protocol"].update(
        duration_s=902,
        warmup_s=2,
        run_id=run_id,
        interruption=None,
        command_after_s=10,
        release_after_s=45,
    )
    scene["simulation"]["weather"].update(
        directory=str(weather_dir.resolve()),
        source_start="2024-06-14T03:00:00+00:00",
    )
    return LongRunConfig.model_validate(
        dict(
            schema_version="1.1-longrun.1",
            purpose="longrun_development",
            dataset="engineering",
            split="development",
            effective_duration_s=900,
            background=scene,
            capture=dict(rotation_size_mb=1, statistics_interval_s=5),
            events=[
                dict(
                    fault=dict(
                        event_id=f"repeat_a04_{i}",
                        fault_type="A04",
                        start_s=t,
                        duration_s=24,
                        scope=dict(kind="station", station_ids=["PV01"]),
                        missing_cycles=12,
                    ),
                    profile="coverage",
                    reserved_start_s=t,
                    reserved_end_s=t + 60,
                )
                for i, t in enumerate((90, 750))
            ],
        )
    )


def evaluate(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    execution = json.loads((root / "truth/longrun/execution.json").read_bytes())
    captures = []
    primary: dict[str, Any] | None = None
    for capture in manifest["captures"]:
        shards = [root / p["path"] for p in capture["shards"]]
        with tempfile.TemporaryDirectory(prefix=".development-pcap-", dir=root) as temporary:
            independent = read_apdus(shards, work_directory=Path(temporary))
        if capture["path"] == "raw/pcap/primary.pcap":
            primary = independent
        captures.append(
            dict(
                path=capture["path"],
                shards=len(shards),
                packets=independent["packet_count"],
                apdus=independent["complete_apdu_count"],
                incomplete_bytes=independent["incomplete_byte_count"],
                statistics=capture["statistics"],
            )
        )
    assert primary is not None
    parsed = list(iter_jsonl([root / f"parsed/{PARSER_VERSION}/iec104_apdu.jsonl"]))
    signatures_equal = Counter(tuple(r[k] for k in SIGNATURE) for r in parsed) == Counter(
        tuple(r[k] for k in SIGNATURE) for r in primary["apdus"]
    )
    terminal = list(iter_jsonl(sorted((root / "truth").glob("terminal_events*.jsonl"))))
    events = {}
    for event_id, admission in execution["events"].items():
        journal_path = root / "truth/longrun/events" / event_id / "events.jsonl"
        journal = list(iter_jsonl([journal_path])) if journal_path.exists() else []
        own = [r for r in terminal if r.get("fault_event_id") == event_id]
        lifecycle = {
            kind: sum(r["event_type"] == kind for r in own)
            for kind in ("terminal_fault_applied", "terminal_fault_restored")
        }
        good = (
            admission["admitted"]
            and all(n == 1 for n in lifecycle.values())
            and all(
                sum(r["event_type"] == kind for r in journal) == 1
                for kind in ("fault_active", "fault_finished", "restore_verified")
            )
        )
        events[event_id] = dict(
            passed=bool(good),
            admission=admission,
            terminal_counts=lifecycle,
            journal_present=journal_path.exists(),
        )
    checks = dict(
        completed_clean=manifest["status"] == "completed" and not manifest["cleanup_errors"],
        independent_parser_equal=signatures_equal,
        actual_primary_rotation=next(
            c["shards"] for c in captures if c["path"] == "raw/pcap/primary.pcap"
        )
        >= 2,
        zero_drops_and_drained=all(
            c["statistics"].get("packets_dropped_by_kernel") == 0
            and c["statistics"].get("drain_complete") == 1
            for c in captures
        ),
        complete_reassembly=all(c["incomplete_bytes"] == 0 for c in captures),
        both_repeated_events_verified=len(events) == 2
        and all(e["passed"] for e in events.values()),
    )
    return dict(
        passed=all(checks.values()),
        checks=checks,
        events=events,
        captures=captures,
        engineering_gate_complete=False,
        formal_A_started=False,
        formal_B_started=False,
        source_code=manifest["code_version"],
        code_dirty=manifest["code_dirty"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review-run", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--weather-dir", type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if args.review_run is not None:
        if any(v is not None for v in (args.plan, args.weather_dir, args.run_id)):
            parser.error("review does not accept run creation options")
        report = evaluate(args.review_run)
        report["manifest_sha256"] = file_sha256(args.review_run / "manifest.json")
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1
    if any(v is None for v in (args.plan, args.weather_dir, args.run_id)):
        parser.error("new run requires --plan, --weather-dir and --run-id")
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
    report = evaluate(root)
    report["plan_sha256"] = file_sha256(source)
    with (args.plan / "result.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
