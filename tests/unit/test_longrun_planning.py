"""Synthetic physical forecasts, distinct from runtime or production evidence."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pvcomm.config.longrun import LongRunConfig
from pvcomm.pipeline.longrun_planning import physical_availability, review_station


def plan_raw() -> dict[str, Any]:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    scene.update(schema_version="0.4-scenario.3", business_schedule=[], maintenance_windows=[])
    scene["simulation"]["protocol"].update(duration_s=962, warmup_s=2, interruption=None)
    return dict(
        schema_version="1.1-longrun.1",
        purpose="longrun_development",
        dataset="engineering",
        split="development",
        effective_duration_s=960,
        background=scene,
        events=[],
    )


def task(raw: dict[str, Any], at_s: int, target_kw: float, identity: str) -> None:
    raw["background"]["business_schedule"].append(
        dict(
            kind="setpoint",
            schedule_id=identity,
            at_s=at_s,
            station_ids=["PV01"],
            targets_kw={"PV01": target_kw},
        )
    )


def samples(count: int = 962) -> Iterator[tuple[int, float]]:
    return ((second, 24.0) for second in range(count))


def test_complete_control_chain_rejects_assumption_of_full_output_per_task() -> None:
    raw = plan_raw()
    task(raw, 15, 5, "first")
    task(raw, 80, 5, "same")
    task(raw, 145, 30, "release")
    report = review_station(LongRunConfig.model_validate(raw), "PV01", samples())
    rows = report["control_state_chain"]
    assert rows[1]["physical_assessment"]["before"]["expected_actual_kw"] == 5
    assert rows[1]["physical_assessment"]["checks"]["power_change"] is False
    assert report["eligible_normal_control_count"] == 2
    assert report["final_state"]["accepted_target_kw"] == 30
    assert report["feasible_availability_intervals_s"] == [[0, 962]]


def delayed_raw() -> dict[str, Any]:
    raw = plan_raw()
    task(raw, 30, 0, "prior_curtailment")
    task(raw, 98, 10, "delayed")
    raw["events"] = [
        dict(
            fault=dict(
                event_id="a05",
                fault_type="A05",
                start_s=90,
                duration_s=30,
                response_delay_s=15,
                scope=dict(kind="station", station_ids=["PV01"]),
            ),
            profile="coverage",
            associated_schedule_id="delayed",
            reserved_start_s=90,
            reserved_end_s=180,
        )
    ]
    return raw


def test_a05_delayed_negative_configuration_remains_forbidden() -> None:
    raw = delayed_raw()
    raw["background"]["simulation"]["device_operations"] = [
        dict(station_id="PV01", at_s=110, enabled=False),
        dict(station_id="PV01", at_s=120, enabled=True),
    ]
    with pytest.raises(ValueError, match="delayed negative"):
        LongRunConfig.model_validate(raw)


def test_normal_local_operations_bound_candidate_intervals_and_legal_rejection() -> None:
    raw = plan_raw()
    task(raw, 115, 10, "normal_rejection")
    raw["background"]["simulation"]["device_operations"] = [
        dict(station_id="PV01", at_s=110, enabled=False),
        dict(station_id="PV01", at_s=120, enabled=True),
    ]
    result = review_station(LongRunConfig.model_validate(raw), "PV01", samples())
    row = result["control_state_chain"][0]
    assert row["expected_accepted"] is False
    assert row["acceptance_forecast_confirmed"] is False
    assert result["normal_predicted_rejection_count"] == 1
    assert result["eligible_normal_control_count"] == 0
    assert result["feasible_availability_intervals_s"] == [[0, 110], [120, 962]]


def test_a05_valid_chain_accepts_late_without_resetting_prior_power() -> None:
    result = review_station(LongRunConfig.model_validate(delayed_raw()), "PV01", samples())
    row = result["control_state_chain"][1]
    assert row["physical_assessment"]["before"]["expected_actual_kw"] == 0
    assert row["after"]["accepted_target_kw"] == 0
    assert row["after"]["pending_command"]["target_kw"] == 10
    assert row["acceptance_forecast_confirmed"] is True
    assert result["associated_controls_passed"] is True
    assert result["final_state"]["expected_actual_kw"] == 10


@pytest.mark.parametrize("count", [0, 961, 963])
def test_missing_or_extra_physical_history_is_rejected(count: int) -> None:
    with pytest.raises(ValueError, match="forecast"):
        review_station(LongRunConfig.model_validate(plan_raw()), "PV01", samples(count))


def test_sparse_physical_history_cannot_jump_ramp_or_midnight() -> None:
    with pytest.raises(ValueError, match="consecutive"):
        review_station(LongRunConfig.model_validate(plan_raw()), "PV01", iter([(0, 24), (2, 24)]))


@pytest.mark.power
def test_physical_stream_keeps_scalar_model_values_across_batch_and_hour() -> None:
    from pvcomm.power.spatial_station import SpatialStationSolarModel
    from pvcomm.weather import HistoricalWeather

    raw = plan_raw()
    weather_path = Path("data/nasa-power-huixian-202406-month/weather.json")
    if not weather_path.exists():
        pytest.skip("retained NASA development input unavailable")
    config = raw["background"]["simulation"]
    config["weather"].update(
        directory=str(weather_path.parent.resolve()), source_start="2024-06-14T03:59:00+00:00"
    )
    plan = LongRunConfig.model_validate(raw)
    simulation = plan.background.simulation
    device, site = simulation.devices[0], simulation.protocol.stations[0]
    assert simulation.cloud_field is not None
    weather = HistoricalWeather(weather_path, simulation.weather)
    scalar = SpatialStationSolarModel(
        device, simulation.weather, simulation.cloud_field, site.x_m, site.y_m
    )
    values = dict(physical_availability(plan, "PV01"))
    for second in (0, 59, 60, 511, 512, 961):
        expected = scalar.calculate(weather.sample(second))["p_avail_kw"]
        assert values[second] == pytest.approx(expected, abs=1e-9)
