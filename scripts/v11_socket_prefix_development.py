"""Real 1x c104 prefix-audit regression on occupied development weather only.

This is a short collector/normal-maintenance check, not the formal fault matrix.
"""

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from pvcomm.capture.socket_audit import BOUNDED_VERSION, PREFIX_BYTES
from pvcomm.config.longrun import LongRunConfig
from pvcomm.pipeline.iec104_parser import parse_run
from pvcomm.qc.longrun_clock import evaluate_longrun_clock
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.qc.schedule import qc_schedule
from pvcomm.qc.socket_audit import read_socket_calls
from pvcomm.scenario.isolated_runner import run_isolated
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import export_parquet, iter_jsonl
from pvcomm.storage.power_parquet import export_power_parquet

SOCKET = re.compile(r"(\d+\.\d+\.\d+\.\d+):(\d+)->(\d+\.\d+\.\d+\.\d+):(\d+)")


def build_plan(weather_dir: Path, run_id: str) -> LongRunConfig:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    stations = ("PV01", "PV02", "PV03")
    scene.update(
        schema_version="0.4-scenario.3",
        source_group_id="v11_development_june_socket_prefix",
        business_schedule=[
            dict(
                kind="setpoint",
                schedule_id=f"prefix_control_{i}",
                at_s=at,
                station_ids=list(stations),
                targets_kw=dict(zip(stations, targets, strict=True)),
            )
            for i, (at, targets) in enumerate(
                ((15, (10.0, 30.0, 90.0)), (80, (30.0, 100.0, 300.0)))
            )
        ]
        + [
            dict(
                kind="interrogation",
                schedule_id=f"prefix_post_maintenance_{i}",
                at_s=at,
                station_ids=list(stations),
            )
            for i, at in enumerate((230,))
        ],
        maintenance_windows=[
            dict(
                maintenance_id=f"prefix_maintenance_{i}",
                scope="stations",
                station_ids=["PV01"],
                start_s=at,
                duration_s=10,
            )
            for i, at in enumerate((150, 200))
        ],
    )
    scene["simulation"]["protocol"].update(
        duration_s=292,
        warmup_s=2,
        run_id=run_id,
        interruption=None,
        command_after_s=15,
        release_after_s=80,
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
            effective_duration_s=290,
            background=scene,
            events=[],
            socket_audit_profile="testfr_prefix_v1",
            capture=dict(statistics_interval_s=5),
        )
    )


def compare_wire(
    calls: list[dict[str, Any]], rows: list[dict[str, Any]], role: str
) -> dict[str, Any]:
    """Check accepted byte counts and prefixes against independent TCP reassembly.

    A syscall need not contain exactly one APDU. Preserve the byte stream across
    APDU and syscall boundaries rather than assuming a one-to-one relation.
    """
    wire: dict[tuple[str, int, str, int], bytearray] = defaultdict(bytearray)
    for row in rows:
        key = (row["src_ip"], row["src_port"], row["dst_ip"], row["dst_port"])
        wire[key].extend(bytes.fromhex(row["data_hex"]))
    offsets: Counter[tuple[str, int, str, int]] = Counter()
    failures = []
    sends = 0
    for call in calls:
        if call["role"] != role or call["operation"] != "sendto" or call["returned"] <= 0:
            continue
        sends += 1
        socket = SOCKET.fullmatch(call["socket"])
        if socket is None:
            failures.append(
                dict(evidence_ref=call["evidence_ref"], reason="unresolved_TCP_address")
            )
            continue
        left, lp, right, rp = socket.groups()
        key = (left, int(lp), right, int(rp))
        start, size = offsets[key], call["returned"]
        data = wire.get(key, bytearray())[start : start + size]
        prefix = bytes.fromhex(call["payload_prefix_hex"])[:size]
        if size > call["size"] or len(data) != size or data[: len(prefix)] != prefix:
            failures.append(
                dict(evidence_ref=call["evidence_ref"], reason="accepted_prefix_or_size")
            )
        offsets[key] += size
    # Only outbound flows for this worker are compared. The other direction is
    # checked independently under its own role and endpoint capture.
    outbound = {key: value for key, value in wire.items() if (key[1] != 2404) == (role == "master")}
    unaccounted = [list(key) for key, value in outbound.items() if offsets[key] != len(value)]
    return dict(
        passed=sends > 0 and not failures and not unaccounted,
        accepted_sends=sends,
        accepted_bytes=sum(offsets.values()),
        unmatched_calls=failures,
        unaccounted_outbound_flows=unaccounted,
    )


def evaluate(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    protocol = json.loads((root / "effective_config.json").read_bytes())
    calls = read_socket_calls(root, manifest)
    by_role = Counter(r["role"] for r in calls if r["operation"] == "sendto")
    comparisons, captures = {}, []
    for i, capture in enumerate(manifest["captures"]):
        wire = read_capture_apdus(root, capture)
        role = "master" if i == 0 else f"rtu{i}"
        comparisons[role] = compare_wire(calls, wire["apdus"], role)
        captures.append(
            dict(
                path=capture["path"],
                packets=wire["packet_count"],
                apdus=wire["complete_apdu_count"],
                incomplete_bytes=wire["incomplete_byte_count"],
                statistics=capture["statistics"],
            )
        )
    clocks, masks = evaluate_longrun_clock(root, manifest, protocol)
    resources = list(iter_jsonl([root / "resources.jsonl"]))
    quality = json.loads((root / "qc/v11-normal-schedule-v1/report.json").read_bytes())
    checks = dict(
        clean_completed=manifest["status"] == "completed" and not manifest["cleanup_errors"],
        actual_prefix_contract=manifest["socket_audit"]["version"] == BOUNDED_VERSION,
        four_owned_roles=set(by_role) == {"master", "rtu1", "rtu2", "rtu3"},
        native_truncated_payloads=sum(r.get("payload_complete") is False for r in calls) > 0,
        native_complete_six_byte_sends=sum(
            r.get("payload_complete") is True and r.get("size") == PREFIX_BYTES for r in calls
        )
        > 0,
        every_role_has_TCP_close=all(
            any(r["role"] == role and r["operation"] == "close" for r in calls) for role in by_role
        ),
        all_accepted_sends_match_wire=all(r["passed"] for r in comparisons.values()),
        independent_normal_quality=quality["passed"],
        zero_drops_complete_reassembly=all(
            c["statistics"].get("packets_dropped_by_kernel") == 0
            and c["statistics"].get("drain_complete") == 1
            and c["incomplete_bytes"] == 0
            for c in captures
        ),
        actual_resource_clock_coverage=clocks["passed"] and not masks,
    )
    return dict(
        passed=all(checks.values()),
        checks=checks,
        run_id=manifest["run_id"],
        source_code=manifest["code_version"],
        code_dirty=manifest["code_dirty"],
        manifest_sha256=file_sha256(root / "manifest.json"),
        calls=len(calls),
        sends_by_role=dict(by_role),
        accepted_send_comparisons=comparisons,
        captures=captures,
        clock_review=clocks,
        clock_masks=[m.model_dump(mode="json") for m in masks],
        normal_schedule=dict(
            passed=quality["passed"],
            tasks=quality["scheduled_business"],
            maintenance=quality["authorized_maintenance"],
        ),
        resources=dict(
            samples=len(resources),
            first_mono_ns=resources[0]["ts_mono_ns"],
            last_mono_ns=resources[-1]["ts_mono_ns"],
            sampled_peak_rss_bytes=max(r["rss_bytes"] for r in resources),
            scope="short_protocol_run_owned_workers_captures_tracers_controller_not_168h",
        ),
        scope="real_c104_bounded_collector_and_repeated_maintenance_development",
        engineering_gate_complete=False,
        stress_168h=False,
        formal_release_eligible=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review-run", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--weather-dir", type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    if args.review_run is not None:
        if any(v is not None for v in (args.plan, args.weather_dir, args.run_id)):
            parser.error("review does not accept run creation options")
        root = args.review_run
    else:
        if os.environ.get("PVCOMM_ALLOW_LAB") != "1":
            raise RuntimeError("requires authorized isolated Linux laboratory")
        if None in (args.plan, args.weather_dir, args.run_id):
            parser.error("creation requires --plan, --weather-dir and --run-id")
        plan = build_plan(args.weather_dir, args.run_id)
        args.plan.mkdir(parents=True, exist_ok=False)
        source = args.plan / "plan.json"
        source.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")
        root = run_isolated(
            plan.background.simulation.protocol,
            source,
            args.output.parent / "runs",
            power=plan.background.simulation,
            scenario=plan.background,
            longrun=plan,
        )
        parse_run(root)
        export_parquet(root)
        export_power_parquet(root)
        qc_schedule(root)
    result = evaluate(root)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
