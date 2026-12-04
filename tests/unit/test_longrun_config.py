"""Static synthetic plans exercise contracts; no claimed real injection outcomes."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pvcomm.config.longrun import LongRunConfig
from pvcomm.scenario.isolated_runner import run_isolated


def template() -> dict[str, Any]:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    scene.update(schema_version="0.4-scenario.3", business_schedule=[], maintenance_windows=[])
    scene["simulation"]["protocol"].update(duration_s=604802, warmup_s=2, interruption=None)
    return dict(
        schema_version="1.1-longrun.1",
        purpose="longrun_development",
        dataset="engineering",
        split="development",
        effective_duration_s=604800,
        background=scene,
        events=[],
    )


def a02(raw: dict[str, Any], station: str, start: int, identifier: str) -> None:
    raw["events"].append(
        dict(
            fault=dict(
                event_id=identifier,
                fault_type="A02",
                start_s=start,
                duration_s=30,
                scope=dict(kind="station", station_ids=[station]),
                additional_delay_ms=3000,
                direction="rtu_to_master",
            ),
            profile="coverage",
            associated_schedule_id=identifier + "_task",
            reserved_start_s=start,
            reserved_end_s=start + 100,
        )
    )
    raw["background"]["business_schedule"].append(
        dict(
            kind="setpoint",
            schedule_id=identifier + "_task",
            at_s=start + 8,
            station_ids=[station],
            targets_kw={station: 10.0},
        )
    )


def test_week_and_three_target_stations_reuse_original_mechanisms() -> None:
    raw = template()
    for index, station in enumerate(("PV01", "PV02", "PV03")):
        a02(raw, station, 100 + index * 800, f"event{index}")
    config = LongRunConfig.model_validate(raw)
    assert config.effective_duration_s == 604800
    assert [config.single_event(event).target_stations() for event in config.events] == [
        ("PV01",),
        ("PV02",),
        ("PV03",),
    ]
    assert LongRunConfig.model_validate_json(config.model_dump_json()) == config


def test_bounded_socket_audit_is_explicit_development_only() -> None:
    raw = template()
    assert LongRunConfig.model_validate(raw).socket_audit_profile == "full_syscall_v1"
    raw["socket_audit_profile"] = "testfr_prefix_v1"
    assert LongRunConfig.model_validate(raw).socket_audit_profile == "testfr_prefix_v1"
    raw.update(purpose="longrun_production", dataset="B", split="supplementary_test")
    with pytest.raises(ValueError, match="not yet certified"):
        LongRunConfig.model_validate(raw)


@pytest.mark.parametrize(
    "dataset,split,seconds", [("A", "train", 86400), ("B", "supplementary_test", 604800)]
)
def test_formal_longrun_reaches_platform_check_without_development_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dataset: str, split: str, seconds: int
) -> None:
    raw = template()
    raw.update(
        purpose="longrun_production", dataset=dataset, split=split, effective_duration_s=seconds
    )
    raw["background"]["simulation"]["protocol"]["duration_s"] = seconds + 2
    plan = LongRunConfig.model_validate(raw)
    source = tmp_path / "plan.json"
    source.write_text(plan.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr("pvcomm.scenario.isolated_runner.sys.platform", "unit_test")
    with pytest.raises(RuntimeError, match="requires Linux"):
        run_isolated(
            plan.background.simulation.protocol,
            source,
            tmp_path / "outputs",
            power=plan.background.simulation,
            scenario=plan.background,
            longrun=plan,
        )
    assert not (tmp_path / "outputs").exists()
    other = plan.model_copy(update={"effective_duration_s": seconds - 1})
    with pytest.raises(ValueError, match="source, compiled background and fault entry disagree"):
        run_isolated(
            plan.background.simulation.protocol,
            source,
            tmp_path / "outputs",
            power=plan.background.simulation,
            scenario=plan.background,
            longrun=other,
        )


@pytest.mark.parametrize(
    "problem",
    [
        "duplicate",
        "overlap",
        "weak",
        "direction",
        "missing_command",
        "late_command",
        "duration",
        "formal_role",
    ],
)
def test_nonconforming_frozen_plan_fails_closed(problem: str) -> None:
    raw = template()
    a02(raw, "PV01", 100, "first")
    a02(raw, "PV02", 900, "second")
    if problem == "duplicate":
        raw["events"][1]["fault"]["event_id"] = "first"
    elif problem == "overlap":
        raw["events"][1]["reserved_start_s"] = 799
    elif problem == "weak":
        raw["events"][0]["fault"]["additional_delay_ms"] = 200
    elif problem == "direction":
        raw["events"][0]["fault"]["direction"] = "master_to_rtu"
    elif problem == "missing_command":
        raw["events"][0]["associated_schedule_id"] = "missing"
    elif problem == "late_command":
        raw["background"]["business_schedule"][0]["at_s"] = 131
    elif problem == "duration":
        raw["effective_duration_s"] = 604799
    else:
        raw.update(purpose="longrun_production", dataset="B", split="train")
    with pytest.raises(ValueError):
        LongRunConfig.model_validate(raw)


def test_a08_associates_one_repeated_maintenance_by_identity() -> None:
    raw = template()
    windows = [
        dict(
            maintenance_id=f"m{i}",
            scope="stations",
            station_ids=["PV01"],
            start_s=100 + i * 1000,
            duration_s=30,
        )
        for i in range(2)
    ]
    raw["background"]["maintenance_windows"] = windows
    raw["events"] = [
        dict(
            fault=dict(
                event_id="recovery2",
                fault_type="A08",
                start_s=1130,
                duration_s=75,
                scope=dict(kind="station", station_ids=["PV01"]),
                recovery_cycles=5,
            ),
            profile="coverage",
            maintenance_id="m1",
            reserved_start_s=1100,
            reserved_end_s=1300,
        )
    ]
    config = LongRunConfig.model_validate(raw)
    assert [
        m.maintenance_id
        for m in config.single_event(config.events[0]).background.expanded_maintenance()
    ] == ["m1"]
    wrong = copy.deepcopy(raw)
    wrong["events"][0]["maintenance_id"] = "m0"
    with pytest.raises(ValueError):
        LongRunConfig.model_validate(wrong)
