"""Bounded offline physical feasibility and per-station control state review."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pvcomm.business.planning import StationStateChain
from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.scenes import AllocationTask, SetpointTask
from pvcomm.pipeline.dataset import code_record
from pvcomm.power.batch import MAX_BATCH, calculate_power_batch
from pvcomm.power.spatial_station import SpatialStationSolarModel
from pvcomm.storage.hashing import file_sha256
from pvcomm.weather import HistoricalWeather

VERSION = "v11-station-planning-v1"


def physical_availability(plan: LongRunConfig, station_id: str) -> Iterator[tuple[int, float]]:
    """Use the unchanged accepted model, one cloud origin for the entire run."""
    config = plan.background.simulation
    device = next(d for d in config.devices if d.station_id == station_id)
    site = next(s for s in config.protocol.stations if s.station_id == station_id)
    if config.cloud_field is None or config.station_spatial_pv is None:
        raise ValueError("V1.1 planning requires the accepted spatial station model")
    weather = HistoricalWeather(Path(config.weather.directory) / "weather.json", config.weather)
    model = SpatialStationSolarModel(device, config.weather, config.cloud_field, site.x_m, site.y_m)
    for start in range(0, config.protocol.duration_s, MAX_BATCH):
        seconds = range(start, min(start + MAX_BATCH, config.protocol.duration_s))
        samples = [weather.sample(second) for second in seconds]
        values = calculate_power_batch(model, samples)
        for second, value in zip(seconds, values, strict=True):
            yield second, value["p_avail_kw"]


def review_station(
    plan: LongRunConfig, station_id: str, availability: Iterator[tuple[int, float]]
) -> dict[str, Any]:
    """Forecast full state history; all normal controls use the same checks.

    The input iterator is injectable for synthetic tests only. The public plan
    entry point always supplies the unchanged physical model above.
    """
    config = plan.background.simulation
    device = next(d for d in config.devices if d.station_id == station_id)
    site = next(s for s in config.protocol.stations if s.station_id == station_id)
    try:
        first_s, first_kw = next(availability)
    except StopIteration as exc:
        raise ValueError("empty physical forecast") from exc
    if first_s != 0:
        raise ValueError("physical forecast must include its initial state")
    chain = StationStateChain(device, site, first_kw)
    tasks = {t.at_s: t for t in plan.background.expanded_schedule() if station_id in t.station_ids}
    operations = {
        op.at_s: op.enabled for op in config.device_operations if op.station_id == station_id
    }
    associated = {e.associated_schedule_id: e for e in plan.events if e.associated_schedule_id}
    own_events = [e for e in plan.events if station_id in plan.single_event(e).target_stations()]
    maintenance = [m for m in plan.background.expanded_maintenance() if m.station_id == station_id]
    rows: list[dict[str, Any]] = []
    rows_by_id: dict[str, dict[str, Any]] = {}
    intervals: list[list[int]] = []
    interval_start = 0 if first_kw >= 0.30 * device.rated_kw and chain.inverter.running else None
    last_second = 0
    for second, available_kw in availability:
        chain.advance(second, available_kw, enabled=operations.get(second))
        acceptance = chain.last_acceptance
        if acceptance is not None and acceptance["at_s"] == second:
            rows_by_id[acceptance["schedule_id"]]["acceptance_forecast_confirmed"] = acceptance[
                "accepted"
            ]
        last_second = second
        eligible = available_kw >= 0.30 * device.rated_kw and chain.inverter.running
        if eligible and interval_start is None:
            interval_start = second
        elif not eligible and interval_start is not None:
            intervals.append([interval_start, second])
            interval_start = None
        task = tasks.get(second)
        if task is None:
            continue
        if isinstance(task, AllocationTask):
            raise ValueError("freeze explicit station targets before state-chain review")
        if not isinstance(task, SetpointTask):
            continue
        event = associated.get(task.schedule_id)
        assessment = chain.assess(
            task.targets_kw[station_id], a06=bool(event and event.fault.fault_type == "A06")
        )
        overlaps = [e for e in own_events if e.reserved_start_s <= second < e.reserved_end_s]
        maintenance_overlap = any(
            m.start_s <= second < m.start_s + m.duration_s + 15 for m in maintenance
        )
        record = dict(
            schedule_id=task.schedule_id,
            at_s=second,
            fault_event_id=event.fault.event_id if event else None,
            physical_assessment=assessment,
            no_unassociated_fault_overlap=all(e == event for e in overlaps),
            no_maintenance_overlap=not maintenance_overlap,
            eligible_normal_control=event is None
            and not overlaps
            and not maintenance_overlap
            and assessment["passed"],
        )
        if maintenance_overlap or any(e != event for e in overlaps):
            raise ValueError(
                f"cannot forecast command delivery in unrelated disruption: {task.schedule_id}"
            )
        if chain.inverter.running:
            command = chain.submit(
                task.schedule_id,
                task.targets_kw[station_id],
                acceptance_delay_s=int(getattr(event.fault, "response_delay_s", 0) or 0)
                if event
                else 0,
                feedback_suppression_s=60 if event and event.fault.fault_type == "A06" else 0,
            )
            record.update(expected_accepted=True, expected_accept_s=command.accept_s)
            record["acceptance_forecast_confirmed"] = True if command.accept_s == second else None
        else:
            record.update(
                expected_accepted=False, expected_accept_s=None, acceptance_forecast_confirmed=False
            )
        record["after"] = chain.snapshot()
        rows.append(record)
        rows_by_id[task.schedule_id] = record
    if last_second != config.protocol.duration_s - 1:
        raise ValueError("physical forecast does not cover the complete declared interval")
    if interval_start is not None:
        intervals.append([interval_start, last_second + 1])
    return dict(
        station_id=station_id,
        sample_count=last_second + 1,
        feasible_availability_intervals_s=intervals,
        availability_seconds=sum(end - start for start, end in intervals),
        control_state_chain=rows,
        associated_controls_passed=all(
            r["physical_assessment"]["passed"] and r["acceptance_forecast_confirmed"] is True
            for r in rows
            if r["fault_event_id"] is not None
        ),
        eligible_normal_control_count=sum(r["eligible_normal_control"] for r in rows),
        normal_predicted_rejection_count=sum(
            not r["expected_accepted"] for r in rows if r["fault_event_id"] is None
        ),
        final_state=chain.snapshot(),
    )


def review_plan(path: Path) -> dict[str, Any]:
    from pvcomm.config.longrun import load_longrun

    plan = load_longrun(path)
    directory = Path(plan.background.simulation.weather.directory)
    provenance = json.loads((directory / "source.json").read_bytes())
    if (
        provenance["source_id"] != plan.background.simulation.weather.source_id
        or provenance["canonical_sha256"] != plan.background.simulation.weather.sha256
    ):
        raise ValueError("planning weather provenance descriptor mismatch")
    paths = {
        "plan": path,
        "weather": directory / "weather.json",
        "source": directory / "source.json",
    }
    for name, entry in provenance["files"].items():
        member = directory / name
        if Path(name).name != name or "\\" in name or member.is_symlink():
            raise ValueError("invalid planning weather source member")
        if file_sha256(member) != entry["sha256"]:
            raise ValueError("planning weather source hash mismatch")
        paths["source_member/" + name] = member
    hashes = {name: file_sha256(member) for name, member in paths.items()}
    stations = [
        review_station(plan, s.station_id, physical_availability(plan, s.station_id))
        for s in plan.background.simulation.protocol.stations
    ]
    if hashes != {name: file_sha256(member) for name, member in paths.items()}:
        raise ValueError("planning input changed during physical forecast")
    return dict(
        version=VERSION,
        scope="offline_physical_forecast_not_actual_execution",
        input_hashes=hashes,
        source_start=plan.background.simulation.weather.source_start.isoformat(),
        physical_sampling_s=1,
        batch_size=MAX_BATCH,
        cloud_origin_reset_at_midnight=False,
        stations=stations,
        associated_controls_passed=all(s["associated_controls_passed"] for s in stations),
        production_freeze_allowed=False,
        engineering_gate_complete=False,
        outstanding="quotas, source isolation, scheduling capacity and real protocol gates",
        **code_record(),
    )


def write_plan_review(path: Path, output: Path) -> dict[str, Any]:
    report = review_plan(path)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report
