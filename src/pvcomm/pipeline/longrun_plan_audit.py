"""Pre-production static accounting, separate from real gates and actual labels."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import Any

from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.scenes import InterrogationTask, SetpointTask, canonical_hash

VERSION = "v11-production-plan-audit-v1"
STATIONS = ("PV01", "PV02", "PV03")
FAULTS = ("A01", "A02", "A04", "A05", "A06", "A08")
PARTITIONS = ("train", "validation", "test", "supplementary_test")


def overlap(left: tuple[int, int], right: tuple[int, int]) -> bool:
    return left[0] < right[1] and right[0] < left[1]


def source_dates(plan: LongRunConfig) -> list[str]:
    """All actually readable UTC hours, including startup; dates are conservative."""
    config = plan.background.simulation
    if config.weather_by_station:
        raise ValueError("V1.1 planning requires the shared retained weather source")
    start = config.weather.source_start
    end = start + timedelta(seconds=config.protocol.duration_s, microseconds=-1)
    return [
        (start.date() + timedelta(days=i)).isoformat()
        for i in range((end.date() - start.date()).days + 1)
    ]


def review_timeline(plan: LongRunConfig, forecasts: list[dict[str, Any]]) -> dict[str, Any]:
    """Account complete task reservations, not just command instants or counts.

    Forecasts come from the accepted model's complete state chain. This pure
    part also accepts synthetic forecasts for code tests; none are run evidence.
    """
    config = plan.background.simulation
    tasks = plan.background.expanded_schedule()
    events = plan.events
    reservations = [(e.reserved_start_s, e.reserved_end_s) for e in events]
    associated = {e.associated_schedule_id: e for e in events if e.associated_schedule_id}
    associated_maintenance = {e.maintenance_id for e in events if e.maintenance_id}
    forecast_by_station = {f["station_id"]: f for f in forecasts}
    if set(forecast_by_station) != set(STATIONS) or len(forecasts) != 3:
        raise ValueError("three distinct station forecasts required")
    issues: list[str] = []
    rows = []
    for station in STATIONS:
        forecast = forecast_by_station[station]
        controls = forecast["control_state_chain"]
        own_tasks = {
            t.schedule_id: t
            for t in tasks
            if isinstance(t, SetpointTask) and station in t.station_ids
        }
        if (
            forecast["sample_count"] != config.protocol.duration_s
            or len(controls) != len(own_tasks)
            or {r["schedule_id"] for r in controls} != set(own_tasks)
        ):
            raise ValueError("forecast must cover every declared command and physical sample")
        normal, linked, rejected, excluded = [], [], [], []
        for row in controls:
            task = own_tasks[row["schedule_id"]]
            if row["at_s"] != task.at_s:
                raise ValueError("forecast task time differs from explicit schedule")
            interval = (task.at_s, task.at_s + 60)
            event = associated.get(task.schedule_id)
            if event:
                linked.append(task.schedule_id)
                if (
                    not row["physical_assessment"]["passed"]
                    or row["acceptance_forecast_confirmed"] is not True
                    or row["fault_event_id"] != event.fault.event_id
                    or interval[1] > event.reserved_end_s
                ):
                    issues.append(f"{station}/{task.schedule_id}: associated control infeasible")
            elif not row["expected_accepted"]:
                rejected.append(task.schedule_id)
                if any(overlap(interval, r) for r in reservations):
                    issues.append(f"{station}/{task.schedule_id}: rejection overlaps fault")
            elif row["eligible_normal_control"] and not any(
                overlap(interval, r) for r in reservations
            ):
                normal.append(task.schedule_id)
            else:
                excluded.append(task.schedule_id)
        normal_maintenance = []
        for window in plan.background.maintenance_windows:
            if station not in window.station_ids or window.maintenance_id in associated_maintenance:
                continue
            interval = (window.start_s, window.start_s + window.duration_s + 15)
            if any(overlap(interval, r) for r in reservations):
                issues.append(
                    f"{station}/{window.maintenance_id}: normal maintenance overlaps fault"
                )
            else:
                normal_maintenance.append(window.maintenance_id)
        normal_gi = [
            t.schedule_id
            for t in tasks
            if isinstance(t, InterrogationTask)
            and station in t.station_ids
            and not any(overlap((t.at_s, t.at_s + 60), r) for r in reservations)
        ]
        days = []
        for day in range(plan.effective_duration_s // 86400):
            left = config.protocol.warmup_s + day * 86400
            right = left + 86400
            day_controls = [r for r in controls if left <= r["at_s"] < right]
            day_business = [
                t.schedule_id for t in tasks if station in t.station_ids and left <= t.at_s < right
            ]
            day_maintenance = [
                m.maintenance_id
                for m in plan.background.maintenance_windows
                if station in m.station_ids and left <= m.start_s < right
            ]
            available = [
                [max(left, a), min(right, b)]
                for a, b in forecast["feasible_availability_intervals_s"]
                if a < right and left < b
            ]
            days.append(
                dict(
                    effective_day=day,
                    interval_s=[left, right],
                    available_intervals_s=available,
                    available_seconds=sum(b - a for a, b in available),
                    associated_control_count=sum(r["schedule_id"] in linked for r in day_controls),
                    qualifying_normal_control_count=sum(
                        r["schedule_id"] in normal for r in day_controls
                    ),
                    control_task_ids=[r["schedule_id"] for r in day_controls],
                    business_task_ids=day_business,
                    maintenance_ids=day_maintenance,
                )
            )
            if not day_business and not day_maintenance:
                issues.append(f"{station}/day{day}: missing daily business")
        rows.append(
            dict(
                station_id=station,
                associated_control_ids=linked,
                qualifying_normal_control_ids=normal,
                nonquota_control_ids=excluded,
                predicted_legal_rejection_ids=rejected,
                normal_maintenance_ids=normal_maintenance,
                normal_gi_ids=normal_gi,
                days=days,
            )
        )
    return dict(
        run_id=config.protocol.run_id,
        plan_canonical_sha256=canonical_hash(plan.model_dump(mode="json")),
        dataset=plan.dataset,
        split=plan.split,
        planned_events=len(events),
        stations=rows,
        issues=issues,
        passed=not issues,
        scope="static_forecast_not_actual_execution_or_gate",
    )


def review_plan_set(
    plans: list[LongRunConfig],
    timelines: list[dict[str, Any]],
    occupied_dates: set[str],
    occupied_cloud_seeds: set[int] | None = None,
) -> dict[str, Any]:
    """Exact frozen quotas and source isolation; never authorizes production."""
    issues: list[str] = []
    a = [p for p in plans if p.dataset == "A"]
    b = [p for p in plans if p.dataset == "B"]
    if (
        len(plans) != 8
        or Counter(p.split for p in a) != Counter(train=4, validation=1, test=2)
        or len(b) != 1
        or any(p.effective_duration_s != 86400 for p in a)
        or any(p.effective_duration_s != 604800 or p.split != "supplementary_test" for p in b)
        or any(p.purpose != "longrun_production" for p in plans)
    ):
        issues.append("A/B identities, roles or complete 7x24h/168h durations differ")
    run_ids = [p.background.simulation.protocol.run_id for p in plans]
    report_ids = [t["run_id"] for t in timelines]
    if len(set(run_ids)) != len(run_ids) or Counter(run_ids) != Counter(report_ids):
        raise ValueError("exactly one timeline per distinct run is required")
    by_run = {t["run_id"]: t for t in timelines}
    for plan in plans:
        if by_run[plan.background.simulation.protocol.run_id][
            "plan_canonical_sha256"
        ] != canonical_hash(plan.model_dump(mode="json")):
            raise ValueError("timeline is not bound to the exact plan content")
    identity_groups: dict[str, list[Any]] = {
        "source_group": [p.background.source_group_id for p in plans],
        "event_seed": [p.background.simulation.protocol.seed for p in plans],
        "cloud_realization": [
            p.background.simulation.cloud_field.correlated.seed
            if p.background.simulation.cloud_field is not None
            and p.background.simulation.cloud_field.correlated is not None
            else None
            for p in plans
        ],
        "fault_identity": [e.fault.event_id for p in plans for e in p.events],
    }
    for name, identities in identity_groups.items():
        if None in identities or len(identities) != len(set(identities)):
            issues.append(f"reused or missing {name}")
    if set(identity_groups["cloud_realization"]) & (occupied_cloud_seeds or set()):
        issues.append("cloud realization already used by historical evidence")
    pairs = [p.background.pair_id for p in plans if p.background.pair_id is not None]
    if len(pairs) != len(set(pairs)):
        issues.append("shared pair identity across independent runs")
    sources = []
    used: set[str] = set()
    for plan in plans:
        config = plan.background.simulation
        dates = set(source_dates(plan))
        conflicts = sorted(dates & (used | occupied_dates))
        if conflicts:
            issues.append(f"{config.protocol.run_id}: occupied source dates {conflicts}")
        used.update(dates)
        sources.append(
            dict(
                run_id=config.protocol.run_id,
                source_id=config.weather.source_id,
                source_sha256=config.weather.sha256,
                source_start_utc=config.weather.source_start.isoformat(),
                read_hour_start_utc=config.weather.source_start.replace(
                    minute=0, second=0, microsecond=0
                ).isoformat(),
                read_hour_end_exclusive_utc=(
                    (
                        config.weather.source_start
                        + timedelta(seconds=config.protocol.duration_s, microseconds=-1)
                    ).replace(minute=0, second=0, microsecond=0)
                    + timedelta(hours=1)
                ).isoformat(),
                end_exclusive_utc=(
                    config.weather.source_start + timedelta(seconds=config.protocol.duration_s)
                ).isoformat(),
                utc_dates_including_startup=sorted(dates),
                conflicts=conflicts,
                timezone="UTC",
            )
        )
        if not by_run[config.protocol.run_id]["passed"]:
            issues.extend(by_run[config.protocol.run_id]["issues"])
    matrix = []
    business = []
    for split, repetitions in zip(PARTITIONS, (3, 1, 2, 6), strict=True):
        own = [p for p in plans if p.split == split]
        for station in STATIONS:
            for code in FAULTS:
                for profile in ("coverage", "degradation"):
                    expected = (
                        repetitions
                        if profile == "coverage"
                        else (1 if split != "supplementary_test" else 3)
                        if code in ("A02", "A05")
                        else 0
                    )
                    actual = sum(
                        e.profile == profile
                        and e.fault.fault_type == code
                        and station in p.single_event(e).target_stations()
                        for p in own
                        for e in p.events
                    )
                    matrix.append(
                        dict(
                            split=split,
                            station_id=station,
                            fault_type=code,
                            profile=profile,
                            expected=expected,
                            planned=actual,
                            passed=actual == expected,
                        )
                    )
                    if actual != expected:
                        issues.append(
                            f"{split}/{station}/{code}/{profile}: quota {actual} != {expected}"
                        )
            station_rows = [
                next(
                    r
                    for r in by_run[p.background.simulation.protocol.run_id]["stations"]
                    if r["station_id"] == station
                )
                for p in own
            ]
            linked = sum(len(r["associated_control_ids"]) for r in station_rows)
            normal = sum(len(r["qualifying_normal_control_ids"]) for r in station_rows)
            maintenance = sum(len(r["normal_maintenance_ids"]) for r in station_rows)
            a08 = sum(
                e.fault.fault_type == "A08" and station in p.single_event(e).target_stations()
                for p in own
                for e in p.events
            )
            gi = sum(len(r["normal_gi_ids"]) for r in station_rows)
            rejections = sum(len(r["predicted_legal_rejection_ids"]) for r in station_rows)
            passed = normal >= 2 * linked and maintenance >= 2 * a08 and gi > 0
            business.append(
                dict(
                    split=split,
                    station_id=station,
                    associated_controls=linked,
                    qualifying_normal_controls=normal,
                    normal_control_minimum=2 * linked,
                    normal_maintenance=maintenance,
                    normal_maintenance_minimum=2 * a08,
                    normal_gi=gi,
                    predicted_rejections=rejections,
                    passed=passed,
                )
            )
            if not passed:
                issues.append(f"{split}/{station}: insufficient qualifying normal business")
        if not any(r["predicted_rejections"] for r in business if r["split"] == split):
            issues.append(f"{split}: no planned legal rejection")
    return dict(
        version=VERSION,
        static_plan_passed=not issues,
        issues=issues,
        planned_injections_by_dataset={
            d: sum(len(p.events) for p in plans if p.dataset == d) for d in ("A", "B")
        },
        sources=sources,
        coverage_matrix=matrix,
        normal_business=business,
        production_freeze_allowed=False,
        engineering_gate_complete=False,
        scope="static_forecast_not_actual_injections_or_service_labels",
    )
