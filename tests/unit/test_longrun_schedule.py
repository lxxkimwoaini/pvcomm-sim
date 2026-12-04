"""Synthetic full-size plans test capacity/accounting, never real gate outcomes."""

from __future__ import annotations

import copy
import json
from array import array
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.longrun_plan import DraftPlanSpecification
from pvcomm.config.scenes import canonical_hash
from pvcomm.pipeline.longrun_plan_audit import review_plan_set, review_timeline, source_dates
from pvcomm.pipeline.longrun_planning import review_station
from pvcomm.pipeline.longrun_schedule import (
    DraftScheduler,
    ScheduleCapacityError,
    allocate_requests,
)


def base(index: int = 0) -> LongRunConfig:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    duration = 604800 if index == 7 else 86400
    scene.update(
        schema_version="0.4-scenario.3",
        business_schedule=[],
        maintenance_windows=[],
        source_group_id=f"synthetic_source_{index}",
        pair_id=None,
    )
    simulation = scene["simulation"]
    simulation["protocol"].update(
        run_id=f"synthetic_v11_{index}",
        seed=2026120300 + index,
        duration_s=duration + 60,
        warmup_s=60,
        interruption=None,
    )
    simulation["device_operations"] = []
    simulation["cloud_field"]["correlated"]["seed"] = 2026120400 + index
    day = 18 if index == 7 else 2 + 2 * index
    simulation["weather"]["source_start"] = (
        datetime(2024, 7, day, tzinfo=UTC) - timedelta(seconds=60)
    ).isoformat()
    return LongRunConfig.model_validate(
        dict(
            schema_version="1.1-longrun.1",
            purpose="longrun_production",
            dataset="B" if index == 7 else "A",
            split="supplementary_test"
            if index == 7
            else "train"
            if index < 4
            else "validation"
            if index == 4
            else "test",
            effective_duration_s=duration,
            background=scene,
            events=[],
        )
    )


def constant(plan: LongRunConfig, fraction: float = 0.8) -> dict[str, array[float]]:
    return {
        s.station_id: array("d", [s.capacity_kw * fraction])
        * plan.background.simulation.protocol.duration_s
        for s in plan.background.simulation.protocol.stations
    }


def timeline(plan: LongRunConfig, values: dict[str, array[float]]) -> dict[str, Any]:
    return review_timeline(
        plan, [review_station(plan, station, iter(enumerate(v))) for station, v in values.items()]
    )


@pytest.fixture(scope="module")
def complete() -> tuple[list[LongRunConfig], list[dict[str, Any]]]:
    requests = allocate_requests(20261203)
    plans, reports = [], []
    for index, key in enumerate(requests):
        original = base(index)
        values = constant(original)
        generated = DraftScheduler(original, values).build(requests[key])
        plans.append(generated)
        reports.append(timeline(generated, values))
    return plans, reports


def test_complete_synthetic_capacity_and_exact_frozen_quotas(complete: Any) -> None:
    plans, reports = complete
    report = review_plan_set(plans, reports, {"2024-06-23"})
    assert report["issues"] == []
    assert report["static_plan_passed"] is True
    assert report["planned_injections_by_dataset"] == {"A": 126, "B": 126}
    assert len(report["coverage_matrix"]) == 144
    assert all(r["passed"] for r in report["coverage_matrix"])
    assert report["production_freeze_allowed"] is False
    assert report["engineering_gate_complete"] is False
    for split, linked, normal in (
        ("train", 11, 22),
        ("validation", 5, 10),
        ("test", 8, 16),
        ("supplementary_test", 24, 48),
    ):
        rows = [r for r in report["normal_business"] if r["split"] == split]
        assert len(rows) == 3
        assert all(r["associated_controls"] == linked for r in rows)
        assert all(r["qualifying_normal_controls"] >= normal for r in rows)
    assert len(plans[4].events) == 24
    assert len(plans[7].events) == 126


def test_request_allocation_is_deterministic_and_not_based_on_outcomes() -> None:
    requests = allocate_requests(20261203)
    assert requests == allocate_requests(20261203)
    assert requests != allocate_requests(20261204)
    for station in ("PV01", "PV02", "PV03"):
        counts = Counter(
            (r.fault_type, r.profile) for r in requests["B"] if r.station_id == station
        )
        assert counts["A01", "coverage"] == 6
        assert counts["A02", "degradation"] == 3


def test_occupied_startup_date_is_not_hidden_by_effective_midnight(complete: Any) -> None:
    plans, reports = complete
    assert source_dates(plans[0]) == ["2024-07-01", "2024-07-02"]
    assert source_dates(plans[7]) == [f"2024-07-{i:02d}" for i in range(17, 25)]
    result = review_plan_set(plans, reports, {"2024-07-01"})
    assert not result["static_plan_passed"]
    assert any("occupied source" in issue for issue in result["issues"])


def test_missing_combination_and_nominal_tasks_cannot_pass_on_totals(complete: Any) -> None:
    plans, reports = complete
    altered = plans.copy()
    raw = altered[4].model_dump(mode="json")
    raw["events"] = raw["events"][1:]
    altered[4] = LongRunConfig.model_validate(raw)
    modified_reports = copy.deepcopy(reports)
    # A real entry point always recomputes the physical forecast. This test
    # changes only accounting, while keeping a separate stale-report test.
    modified_reports[4]["plan_canonical_sha256"] = canonical_hash(
        altered[4].model_dump(mode="json")
    )
    result = review_plan_set(altered, modified_reports, set())
    assert not result["static_plan_passed"]
    assert any("quota" in issue for issue in result["issues"])


def test_shared_cloud_and_pair_are_rejected(complete: Any) -> None:
    plans, reports = complete
    historical = review_plan_set(plans, reports, set(), {2026120400})
    assert "cloud realization already used by historical evidence" in historical["issues"]
    altered = plans.copy()
    raw = altered[1].model_dump(mode="json")
    raw["background"]["simulation"]["cloud_field"]["correlated"]["seed"] = plans[
        0
    ].background.simulation.cloud_field.correlated.seed
    altered[1] = LongRunConfig.model_validate(raw)
    modified_reports = copy.deepcopy(reports)
    modified_reports[1]["plan_canonical_sha256"] = canonical_hash(
        altered[1].model_dump(mode="json")
    )
    result = review_plan_set(altered, modified_reports, set())
    assert "reused or missing cloud_realization" in result["issues"]
    raw["background"]["pair_id"] = "shared_pair"
    altered[1] = LongRunConfig.model_validate(raw)
    first = altered[0].model_dump(mode="json")
    first["background"]["pair_id"] = "shared_pair"
    altered[0] = LongRunConfig.model_validate(first)
    for index in (0, 1):
        modified_reports[index]["plan_canonical_sha256"] = canonical_hash(
            altered[index].model_dump(mode="json")
        )
    assert (
        "shared pair identity across independent runs"
        in review_plan_set(altered, modified_reports, set())["issues"]
    )


def test_changed_plan_cannot_reuse_passed_forecast(complete: Any) -> None:
    plans, reports = complete
    altered = plans.copy()
    raw = altered[0].model_dump(mode="json")
    raw["background"]["simulation"]["protocol"]["seed"] += 1
    altered[0] = LongRunConfig.model_validate(raw)
    with pytest.raises(ValueError, match="exact plan"):
        review_plan_set(altered, reports, set())


def test_infeasible_pool_retains_failed_draft_and_does_not_reduce_quotas() -> None:
    original = base(4)
    values = constant(original, 0)
    requests = allocate_requests(20261203)["A5"]
    with pytest.raises(ScheduleCapacityError, match="no separated physical") as caught:
        DraftScheduler(original, values).build(requests)
    assert caught.value.draft["background"]["simulation"]["protocol"]["run_id"] == "synthetic_v11_4"
    assert len(requests) == 24


def test_forecast_cannot_drop_command_or_physical_history(complete: Any) -> None:
    plans, reports = complete
    original = plans[4]
    values = constant(original)
    forecasts = [
        review_station(original, station, iter(enumerate(v))) for station, v in values.items()
    ]
    broken = copy.deepcopy(forecasts)
    broken[0]["control_state_chain"].pop()
    with pytest.raises(ValueError, match="every declared command"):
        review_timeline(original, broken)
    broken = copy.deepcopy(forecasts)
    broken[0]["sample_count"] -= 1
    with pytest.raises(ValueError, match="physical sample"):
        review_timeline(original, broken)


def test_normal_command_transaction_cannot_overlap_upcoming_fault() -> None:
    raw = base().model_dump(mode="json")
    raw["events"] = [
        dict(
            fault=dict(
                event_id="future_fault",
                fault_type="A01",
                start_s=110,
                duration_s=60,
                scope=dict(kind="station", station_ids=["PV02"]),
            ),
            profile="coverage",
            reserved_start_s=110,
            reserved_end_s=230,
        )
    ]
    raw["background"]["business_schedule"] = [
        dict(
            kind="setpoint",
            schedule_id="normal_before_fault",
            at_s=90,
            station_ids=["PV01"],
            targets_kw={"PV01": 0},
        )
    ]
    plan = LongRunConfig.model_validate(raw)
    report = timeline(plan, constant(plan))
    station = report["stations"][0]
    assert station["qualifying_normal_control_ids"] == []
    assert station["nonquota_control_ids"] == ["normal_before_fault"]


def test_draft_contract_requires_exact_members_independent_seeds_and_utc() -> None:
    raw: dict[str, Any] = dict(
        schema_version="1.1-plan-request.1",
        status="draft",
        weather_directory="retained_input",
        source_inventory_path="inventory.json",
        source_inventory_sha256="a" * 64,
        allocation_seed=123,
        runs=[
            dict(
                name=key,
                effective_start_utc=f"2024-07-{i + 1:02d}T00:00:00+00:00",
                event_seed=i,
                cloud_seed=i + 10,
            )
            for i, key in enumerate(allocate_requests(123))
        ],
    )
    assert DraftPlanSpecification.model_validate(raw).status == "draft"
    for key, value in (
        ("name", "A1"),
        ("event_seed", 0),
        ("cloud_seed", 10),
        ("effective_start_utc", "2024-07-02T00:00:00"),
    ):
        broken = copy.deepcopy(raw)
        broken["runs"][1][key] = value
        with pytest.raises(ValueError):
            DraftPlanSpecification.model_validate(broken)
    raw["status"] = "frozen"
    with pytest.raises(ValueError):
        DraftPlanSpecification.model_validate(raw)


def test_rainy_day_can_keep_daily_gi_and_maintenance_without_forced_control() -> None:
    original = base()
    plan = DraftScheduler(original, constant(original, 0)).build([])
    assert not plan.events
    assert all(
        t.kind == "interrogation"
        for t in plan.background.business_schedule
        if t.schedule_id.endswith("_gi")
    )
    report = timeline(plan, constant(original, 0))
    assert report["issues"] == []
    assert all(r["normal_gi_ids"] and r["normal_maintenance_ids"] for r in report["stations"])
    assert sum(len(r["qualifying_normal_control_ids"]) for r in report["stations"]) == 0


def test_b_preserves_zero_output_day_and_places_controls_in_whole_week_pool() -> None:
    original = base(7)
    values = constant(original)
    for station in values:
        values[station][:86460] = array("d", [0.0]) * 86460
    plan = DraftScheduler(original, values).build(allocate_requests(20261203)["B"])
    linked = {e.associated_schedule_id for e in plan.events if e.associated_schedule_id}
    assert len(plan.events) == 126
    assert all(
        t.at_s >= 86460 for t in plan.background.business_schedule if t.schedule_id in linked
    )
    report = timeline(plan, values)
    assert report["issues"] == []
    assert all(r["days"][0]["available_seconds"] == 0 for r in report["stations"])
    assert all(r["days"][0]["qualifying_normal_control_count"] == 0 for r in report["stations"])
    assert all(r["days"][0]["business_task_ids"] for r in report["stations"])
