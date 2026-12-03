"""Generate all A/B draft plans and physical accounting; never starts production."""

from __future__ import annotations

import argparse
import json
from array import array
from datetime import timedelta
from pathlib import Path
from typing import Any

from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.longrun_plan import DraftPlanSpecification, DraftRunSource
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.longrun_plan_audit import review_plan_set, review_timeline, source_dates
from pvcomm.pipeline.longrun_planning import physical_availability, review_station
from pvcomm.pipeline.longrun_schedule import (
    DraftScheduler,
    ScheduleCapacityError,
    allocate_requests,
)
from pvcomm.storage.hashing import file_sha256


def write_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def candidate_intervals(values: array[float], capacity_kw: float) -> list[list[int]]:
    intervals: list[list[int]] = []
    start = None
    for second, value in enumerate(values):
        if value >= 0.30 * capacity_kw:
            if start is None:
                start = second
        elif start is not None:
            intervals.append([start, second])
            start = None
    if start is not None:
        intervals.append([start, len(values)])
    return intervals


def base_plan(
    scene: dict[str, Any], member: DraftRunSource, source: dict[str, Any], directory: Path
) -> LongRunConfig:
    scene = json.loads(json.dumps(scene))
    name = member.name
    duration = 604800 if name == "B" else 86400
    identity = f"v11_{name}_{member.effective_start_utc:%Y%m%d}"
    scene.update(
        schema_version="0.4-scenario.3",
        business_schedule=[],
        maintenance_windows=[],
        pair_id=None,
        source_group_id=identity + "_source",
    )
    simulation = scene["simulation"]
    simulation["protocol"].update(
        run_id=identity,
        seed=member.event_seed,
        duration_s=duration + 60,
        warmup_s=60,
        interruption=None,
    )
    simulation["cloud_field"]["correlated"]["seed"] = member.cloud_seed
    simulation["device_operations"] = []
    simulation["weather"].update(
        directory=str(directory),
        source_id=source["source_id"],
        sha256=source["canonical_sha256"],
        source_start=(member.effective_start_utc - timedelta(seconds=60)).isoformat(),
    )
    return LongRunConfig.model_validate(
        dict(
            schema_version="1.1-longrun.1",
            purpose="longrun_production",
            dataset="B" if name == "B" else "A",
            split="supplementary_test"
            if name == "B"
            else "train"
            if name in ("A1", "A2", "A3", "A4")
            else "validation"
            if name == "A5"
            else "test",
            effective_duration_s=duration,
            background=scene,
            events=[],
        )
    )


def generate(spec_file: Path, template: Path, output: Path) -> dict[str, Any]:
    spec = DraftPlanSpecification.model_validate_json(spec_file.read_bytes())
    inventory_path = Path(spec.source_inventory_path)
    if file_sha256(inventory_path) != spec.source_inventory_sha256:
        raise ValueError("source inventory bytes differ from draft request")
    inventory = json.loads(inventory_path.read_bytes())
    if (
        inventory["errors"]
        or not inventory["occupied_dates"]
        or not inventory["retained_date_maps"]
    ):
        raise ValueError("require current inventory and retained pre-retirement date maps")
    directory = Path(spec.weather_directory)
    source_path = directory / "source.json"
    source = json.loads(source_path.read_bytes())
    paths = {
        "request": spec_file,
        "template": template,
        "source_inventory": inventory_path,
        "source": source_path,
        "weather": directory / "weather.json",
    }
    for name, record in source["files"].items():
        path = directory / name
        if Path(name).name != name or "\\" in name or path.is_symlink():
            raise ValueError("invalid retained weather provenance member")
        if file_sha256(path) != record["sha256"]:
            raise ValueError("retained weather provenance hash mismatch")
        paths["source_member/" + name] = path
    before = {name: file_sha256(path) for name, path in paths.items()}
    if before["weather"] != source["canonical_sha256"]:
        raise ValueError("normalized weather hash differs from source descriptor")
    scene = json.loads(template.read_bytes())
    bases = [base_plan(scene, member, source, directory) for member in spec.runs]
    occupied = set(inventory["occupied_dates"])
    occupied_clouds = {r["seed"] for r in inventory["cloud_realizations"]}
    if any(member.cloud_seed in occupied_clouds for member in spec.runs):
        raise ValueError("draft cloud realization conflicts with historical evidence")
    for plan in bases:
        dates = set(source_dates(plan))
        if dates & occupied:
            raise ValueError(
                f"source date conflict before physical calculation: {sorted(dates & occupied)}"
            )
        occupied.update(dates)
    code = code_record()
    if code["code_dirty"]:
        raise ValueError("physical planning requires a recorded clean source version")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "inputs.json", dict(input_hashes=before, **code))
    requests = allocate_requests(spec.allocation_seed)
    plans, timelines, members = [], [], []
    for member, base in zip(spec.runs, bases, strict=True):
        print(
            json.dumps(
                dict(
                    stage="physical_forecast",
                    member=member.name,
                    seconds=base.background.simulation.protocol.duration_s,
                )
            ),
            flush=True,
        )
        values = {
            s.station_id: array("d", (kw for _, kw in physical_availability(base, s.station_id)))
            for s in base.background.simulation.protocol.stations
        }
        write_json(
            output / f"{member.name}-candidates.json",
            dict(
                scope="physical_availability_only_not_state_chain_or_run_evidence",
                input_hashes=before,
                requested_events=[vars(r) for r in requests[member.name]],
                stations=[
                    dict(
                        station_id=s.station_id,
                        intervals_s=candidate_intervals(values[s.station_id], s.capacity_kw),
                    )
                    for s in base.background.simulation.protocol.stations
                ],
                production_freeze_allowed=False,
                **code,
            ),
        )
        try:
            plan = DraftScheduler(base, values).build(requests[member.name])
        except ScheduleCapacityError as exc:
            write_json(
                output / f"{member.name}-capacity-failure.json",
                dict(
                    reason=str(exc),
                    requested_events=len(requests[member.name]),
                    partial_draft=exc.draft,
                    production_freeze_allowed=False,
                    scope="failed_static_draft_not_run_evidence",
                ),
            )
            raise
        forecasts = [review_station(plan, s, iter(enumerate(v))) for s, v in values.items()]
        timeline = review_timeline(plan, forecasts)
        plan_path = output / f"{member.name}-plan.json"
        forecast_path = output / f"{member.name}-forecast.json"
        timeline_path = output / f"{member.name}-timeline.json"
        write_json(plan_path, plan.model_dump(mode="json"))
        write_json(
            forecast_path,
            dict(
                scope="offline_physical_forecast_not_actual_execution",
                stations=forecasts,
                input_hashes=before,
                **code,
            ),
        )
        write_json(timeline_path, timeline)
        plans.append(plan)
        timelines.append(timeline)
        members.append(
            dict(
                name=member.name,
                run_id=plan.background.simulation.protocol.run_id,
                files={p.name: file_sha256(p) for p in (plan_path, forecast_path, timeline_path)},
            )
        )
        print(
            json.dumps(
                dict(
                    stage="draft_complete",
                    member=member.name,
                    events=len(plan.events),
                    tasks=len(plan.background.business_schedule),
                    timeline_passed=timeline["passed"],
                )
            ),
            flush=True,
        )
    if before != {name: file_sha256(path) for name, path in paths.items()}:
        raise ValueError("planning source changed during forecast")
    report = review_plan_set(plans, timelines, set(inventory["occupied_dates"]), occupied_clouds)
    report.update(input_hashes=before, members=members, **code)
    write_json(output / "draft-review.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec-file", type=Path, required=True)
    parser.add_argument("--template", type=Path, default=Path("configs/trials/v2-lite-30m.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = generate(args.spec_file, args.template, args.output)
    print(
        json.dumps(
            dict(
                static_plan_passed=report["static_plan_passed"],
                issues=report["issues"],
                production_freeze_allowed=False,
            )
        ),
        flush=True,
    )
    return 0 if report["static_plan_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
