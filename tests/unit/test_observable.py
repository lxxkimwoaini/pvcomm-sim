"""Causal observable criteria fixtures; these are not protocol gate evidence."""

import json
from pathlib import Path
from typing import Any

import pytest

from pvcomm.pipeline.observable import (
    ObservableRules,
    ObservableTimeline,
    export_observable,
    iter_observable_intervals,
)

NS = 10**9
RULES_PATH = Path("configs/v11-observable-anomaly-rules.json")


def rules() -> ObservableRules:
    return ObservableRules.model_validate_json(RULES_PATH.read_bytes())


def row(kind: str, at: float, **fields: Any) -> dict[str, Any]:
    return dict(
        event_type=kind,
        available_at=int(at * NS),
        event_id=f"{kind}-{at}",
        station_id="PV01",
        **fields,
    )


def initial() -> ObservableTimeline:
    engine = ObservableTimeline({"PV01": 2}, rules())
    engine.consume(row("master_connection_state", 0, state="OPEN"))
    engine.consume(row("master_business_started", 0.1))
    engine.consume(point(0.2, 1001, 25))
    engine.consume(point(0.3, 1006, 30))
    return engine


def point(at: float, ioa: int, value: float) -> dict[str, Any]:
    return row("master_observed_point", at, ioa=ioa, value=value, quality_valid=True)


def sent(at: float = 1, task: str = "task-1", epoch: int | None = 1) -> dict[str, Any]:
    return row(
        "master_command_sent",
        at,
        sent_utc_ns=int((at - 0.1) * NS),
        task_id=task,
        connection_epoch=epoch,
        ioa=3001,
        target_kw=10,
    )


def confirmation(at: float, *, positive: bool = True, **fields: Any) -> dict[str, Any]:
    data = dict(
        task_id="task-1",
        connection_epoch=1,
        ioa=3001,
        target_kw=10,
        matched=True,
        positive_confirmation=positive,
    )
    data.update(fields)
    return row("master_command_confirmation", at, **data)


def test_response_uses_actual_send_and_is_independent_of_three_second_sla() -> None:
    engine = initial()
    engine.consume(sent())
    assert engine.evaluate("PV01", int(1.89 * NS))["rules"]["response_delay"]["state"] == "false"
    result = engine.evaluate("PV01", int(1.9 * NS))
    assert result["observable_anomaly"] == "true"
    engine.consume(confirmation(2.5))
    assert engine.evaluate("PV01", 3 * NS)["observable_anomaly"] == "false"


@pytest.mark.parametrize("positive", [True, False])
def test_matched_confirmation_ends_wait_and_negative_never_assumes_acceptance(
    positive: bool,
) -> None:
    engine = initial()
    engine.consume(sent())
    engine.consume(confirmation(1.2, positive=positive))
    result = engine.evaluate("PV01", 2 * NS)["rules"]
    assert result["response_delay"]["applicable"] is False
    assert result["feedback_gap"]["applicable"] is positive


def test_no_positive_confirmation_means_feedback_criterion_inapplicable() -> None:
    engine = initial()
    engine.consume(sent())
    result = engine.evaluate("PV01", 10 * NS)["rules"]
    assert result["response_delay"]["state"] == "true"
    assert result["feedback_gap"]["applicable"] is False


def test_feedback_accepts_normal_ramp_and_requires_both_new_points() -> None:
    engine = initial()
    engine.consume(sent())
    engine.consume(confirmation(1.2))
    engine.consume(point(3, 1001, 24))  # Still ramping; need not equal 10 kW.
    assert engine.evaluate("PV01", 10 * NS)["rules"]["feedback_gap"]["state"] == "true"
    engine.consume(point(10.1, 1006, 10))
    assert engine.evaluate("PV01", 11 * NS)["rules"]["feedback_gap"]["state"] == "false"


@pytest.mark.parametrize(
    "fields",
    [
        dict(task_id="old-task"),
        dict(connection_epoch=0),
        dict(ioa=3002),
        dict(target_kw=20),
        dict(matched=False),
    ],
)
def test_ambiguous_old_or_wrong_confirmation_cannot_confirm_new_command(
    fields: dict[str, Any],
) -> None:
    engine = initial()
    engine.consume(sent())
    engine.consume(confirmation(1.2, **fields))
    result = engine.evaluate("PV01", 2 * NS)["rules"]
    assert result["response_delay"]["state"] == "unknown"
    assert result["feedback_gap"]["state"] == "unknown"


def test_unknown_epoch_and_repeated_pending_target_remain_unknown_until_reconnect() -> None:
    engine = initial()
    engine.consume(sent(epoch=None))
    engine.consume(sent(2, task="task-2"))
    assert engine.evaluate("PV01", 3 * NS)["rules"]["response_delay"]["state"] == "unknown"
    engine.consume(row("master_connection_state", 3.1, state="CLOSED_AWAIT_OPEN"))
    engine.consume(row("master_connection_state", 3.2, state="OPEN"))
    assert engine.evaluate("PV01", 4 * NS)["rules"]["response_delay"]["applicable"] is False


def test_authorized_maintenance_exempts_then_checks_actual_business_recovery() -> None:
    engine = initial()
    engine.consume(
        row("master_maintenance_plan", 1, window_start_utc_ns=2 * NS, window_end_utc_ns=10 * NS)
    )
    engine.consume(row("master_connection_state", 3, state="CLOSED"))
    assert engine.evaluate("PV01", 15 * NS)["observable_anomaly"] == "false"
    engine.consume(row("master_connection_state", 16.1, state="OPEN"))
    result = engine.evaluate("PV01", 18 * NS)["rules"]
    assert result["post_maintenance_gap"]["state"] == "true"
    engine.consume(point(18.1, 1001, 25))
    engine.consume(point(18.2, 1006, 30))
    assert engine.evaluate("PV01", 19 * NS)["observable_anomaly"] == "false"


def test_unknown_coverage_and_initial_history_are_not_normal() -> None:
    engine = ObservableTimeline({"PV01": 2}, rules())
    assert engine.evaluate("PV01", NS)["observable_anomaly"] == "unknown"
    engine = initial()
    assert engine.evaluate("PV01", NS, coverage_valid=False)["observable_anomaly"] == "unknown"
    result = engine.evaluate("PV01", NS)["rules"]
    assert result["response_delay"]["state"] == "false"
    assert result["response_delay"]["applicable"] is False


def test_periodic_gap_is_station_specific_and_invalid_values_do_not_reset_it() -> None:
    engine = initial()
    assert engine.evaluate("PV01", 8 * NS)["rules"]["periodic_gap"]["state"] == "false"
    engine.consume(dict(point(8.1, 1001, 25), quality_valid=False))
    assert engine.evaluate("PV01", 8 * NS + 200_000_000)["rules"]["periodic_gap"]["state"] == "true"


def test_clock_errors_and_future_evidence_are_rejected() -> None:
    engine = initial()
    with pytest.raises(ValueError, match="future"):
        engine.evaluate("PV01", int(0.3 * NS))
    with pytest.raises(ValueError, match="clock step"):
        engine.consume(point(0.1, 1001, 25))


def test_whole_axis_strict_cutoff_and_no_injection_identity_dependency() -> None:
    rows = [
        row("master_business_started", 0),
        row("master_connection_state", 0.1, state="OPEN"),
        point(0.2, 1001, 20),
        sent(2),
        confirmation(4),
    ]
    intervals = list(iter_observable_intervals(rows, {"PV01": 2}, rules(), NS, 8 * NS))
    assert intervals[0]["start_utc_ns"] == NS
    assert intervals[-1]["end_utc_ns"] == 8 * NS
    assert all(
        a["end_utc_ns"] == b["start_utc_ns"] for a, b in zip(intervals, intervals[1:], strict=False)
    )
    at_four = next(r for r in intervals if r["start_utc_ns"] <= 4 * NS < r["end_utc_ns"])
    assert at_four["rules"]["response_delay"]["state"] == "true"  # ACT_CON at t=4 excluded.
    assert all(r["latest_input_available_at"] < r["evaluated_at_utc_ns"] for r in intervals)
    changed = [dict(r, fault_event_id="forbidden", service_violation=True) for r in rows]
    assert intervals == list(iter_observable_intervals(changed, {"PV01": 2}, rules(), NS, 8 * NS))


def write_run(root: Path, *, source_run_id: str = "fixture") -> None:
    (root / "observed").mkdir()
    (root / "manifest.json").write_text(
        json.dumps(
            dict(
                status="completed",
                run_id="fixture",
                scene_clock=dict(start_utc_ns=0),
            )
        )
    )
    (root / "effective_config.json").write_text(
        json.dumps(
            dict(
                stations=[dict(station_id="PV01", telemetry_period_s=2)],
                warmup_s=1,
                duration_s=5,
            )
        )
    )
    rows = [
        row("master_business_started", 0),
        row("master_connection_state", 0.1, state="OPEN"),
        point(0.2, 1001, 20),
    ]
    (root / "observed/master_events.jsonl").write_text(
        "".join(json.dumps(dict(r, run_id=source_run_id)) + "\n" for r in rows)
    )


def test_export_is_atomic_provisional_and_refuses_overwrite(tmp_path: Path) -> None:
    from pvcomm.cli import main

    write_run(tmp_path)
    assert main(["observable", "--run-dir", str(tmp_path), "--rules", str(RULES_PATH)]) == 0
    report = json.loads((tmp_path / "labels/v11-observable-v1/report.json").read_bytes())
    assert report["formal_release_eligible"] is False
    assert report["station_nanoseconds"]["false"] == 4 * NS
    assert not list((tmp_path / "labels").glob(".observable-incomplete-*"))
    with pytest.raises(FileExistsError):
        export_observable(tmp_path, RULES_PATH)


def test_bad_source_keeps_incomplete_diagnostics_without_final_output(tmp_path: Path) -> None:
    write_run(tmp_path, source_run_id="other-run")
    with pytest.raises(ValueError, match="another run"):
        export_observable(tmp_path, RULES_PATH)
    assert not (tmp_path / "labels/v11-observable-v1").exists()
    assert len(list((tmp_path / "labels").glob(".observable-incomplete-*"))) == 1
