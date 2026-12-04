"""Synthetic forecasts verify state inheritance; not real protocol evidence."""

import json
from pathlib import Path

import pytest

from pvcomm.business.planning import StationStateChain
from pvcomm.config.scenes import ScenarioConfig


def chain(index: int = 0, fraction: float = 0.8) -> StationStateChain:
    scene = ScenarioConfig.model_validate_json(Path("configs/trials/v2-lite-30m.json").read_bytes())
    device = scene.simulation.devices[index]
    return StationStateChain(
        device, scene.simulation.protocol.stations[index], device.rated_kw * fraction
    )


def advance(state: StationStateChain, end_s: int, fraction: float = 0.8) -> None:
    for second in range(state.elapsed_s + 1, end_s + 1):
        state.advance(second, state.site.capacity_kw * fraction)


def test_previous_curtailment_changes_next_target_and_eligibility() -> None:
    state = chain()
    assert state.propose_target() == 0
    state.submit("curtail", 0)
    advance(state, 60)
    assert state.inverter.actual_kw == 0
    assert state.assess(0)["checks"]["power_change"] is False
    assert state.propose_target() == 24
    state.submit("release", 30)
    advance(state, 120)
    assert state.inverter.actual_kw == 24
    assert state.inverter.accepted_setpoint_kw == 30


def test_a05_continues_old_target_until_actual_planned_acceptance() -> None:
    state = chain()
    state.submit("delayed", 0, acceptance_delay_s=15)
    advance(state, 14)
    assert state.inverter.actual_kw == 24
    assert state.snapshot()["pending_command"]["accept_s"] == 15
    advance(state, 15)
    assert state.inverter.actual_kw == 24
    assert state.inverter.accepted_setpoint_kw == 0
    assert state.snapshot()["last_acceptance"]["accepted"] is True
    advance(state, 16)
    assert state.inverter.actual_kw == 21
    with pytest.raises(ValueError, match="unresolved"):
        state.submit("too_early", 24)


def test_a06_missing_feedback_does_not_undo_physical_acceptance() -> None:
    state = chain(2)
    command = state.submit("held", 0, feedback_suppression_s=60)
    assert command.feedback_suppressed_until_s == 60
    advance(state, 20)
    assert state.inverter.actual_kw == 0
    assert state.snapshot()["accepted_target_kw"] == 0
    assert state.snapshot()["pending_command"] is None
    assert state.propose_target() is None
    advance(state, 60)
    assert state.propose_target() == 240


def test_maintenance_and_midnight_preserve_target_and_ramp_state() -> None:
    state = chain()
    state.submit("curtail_before_midnight", 5)
    advance(state, 86400)
    result = state.snapshot()
    assert result["at_s"] == 86400
    assert result["accepted_target_kw"] == result["expected_actual_kw"] == 5
    assert result["ramp_remaining_s"] == 0
    assert state.inverter.command_count == 1


def test_availability_and_local_disable_are_applied_during_pending_a05() -> None:
    state = chain()
    state.submit("pending_then_unavailable", 0, acceptance_delay_s=15)
    advance(state, 14)
    state.advance(15, 24, enabled=False)
    assert state.snapshot()["last_acceptance"]["accepted"] is False
    assert state.inverter.accepted_setpoint_kw == 30
    assert state.inverter.actual_kw == 0
    assert state.assess(10)["checks"]["device_available"] is False
    state.advance(16, 6, enabled=True)
    assert state.inverter.actual_kw == 3
    assert state.assess(0)["checks"]["available_power"] is False


def test_deadlines_match_master_formula_and_disclose_stale_fallback() -> None:
    state = chain(2)
    row = state.assess(0, a06=True)
    assert row["expected_execution_deadline_ms"] == 29000
    assert row["fallback_execution_deadline_ms"] == 31000
    assert row["passed"] is True
    assert json.loads(json.dumps(row, allow_nan=False)) == row


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 31])
def test_invalid_physical_availability_rejected(value: float) -> None:
    state = chain()
    with pytest.raises(ValueError, match="availability"):
        state.advance(1, value)
    assert state.elapsed_s == 0


def test_missing_seconds_and_insufficient_reservation_fail_closed() -> None:
    state = chain()
    with pytest.raises(ValueError, match="consecutive"):
        state.advance(2, 24)
    with pytest.raises(ValueError, match="reservation"):
        state.submit("short", 0, acceptance_delay_s=15, reservation_s=16)
    with pytest.raises(ValueError, match="reservation"):
        state.submit("short_hold", 0, feedback_suppression_s=60, reservation_s=59)
    assert state.inverter.command_count == 0
    assert state.pending is None


def test_repeated_target_still_advances_legitimate_state_without_counting_as_large_change() -> None:
    state = chain()
    state.submit("same_target", 30)
    advance(state, 60)
    state.submit("same_target_again", 30)
    assert state.inverter.command_count == 2
    assert state.assess(30)["checks"]["power_change"] is False
