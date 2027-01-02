"""Deterministic terminal decisions and correlation. No network proof is inferred."""

import time
from typing import Any

import pytest

from pvcomm.protocol.confirmation import Confirmation, ConfirmationTracker
from pvcomm.protocol.reporting import PointReports, ReportingPolicy


def test_baseline_drift_on_packet_loss() -> None:
    log: list[dict[str, Any]] = []
    r = PointReports("PV01", ReportingPolicy(deadbands={1001: 5, 1002: 1}), log.append)
    emitted = []

    def sent(cot: int) -> bool:
        emitted.append(cot)
        return True

    r.sample(1001, 100, 120, None, sent)
    r.sample(1002, 4, 120, None, sent)
    r.sample(1001, 105, 120, None, sent)
    assert emitted == []
    r.sample(1001, 108, 120, None, sent)
    # The submitted 108 is absent from the simulated receiving history.
    r.sample(1001, 110, 120, None, sent)
    assert emitted == [3]
    assert r.baselines == {1001: 108, 1002: 4}
    assert log[-2]["g_k_mono_ns"] and log[-2]["send_status"] == "sent_attempt"
    assert log[-1]["baseline_before"] == 108 and log[-1]["send_status"] == "not_triggered"
    r.sample(1001, 117, 120, None, lambda cot: False)
    assert log[-1]["send_status"] == "local_failed"
    r.sample(1001, 117, 120, None, None)
    assert log[-1]["send_status"] == "suppressed" and r.baselines[1001] == 108
    other = PointReports("PV02", r.policy, log.append)
    other.sample(1001, 60, 120, None, sent)
    assert r.baselines[1001] == 108 and other.baselines[1001] == 60


def test_gi_not_filling_periodic_round() -> None:
    log: list[dict[str, Any]] = []
    r = PointReports("PV01", ReportingPolicy(deadbands={1001: 5}), log.append)
    r.sample(1001, 100, 120, None, None)
    r.sample(1001, 104, 120, 1, lambda _: True)
    r.gi_submitted(1001, 106, 120, time.monotonic_ns())
    assert r.baselines[1001] == 100
    r.sample(1001, 108, 120, 2, lambda _: True)
    assert [(e["cot"], e["true_round_id"]) for e in log[1:]] == [
        (1, 1),
        (20, None),
        (1, 2),
        (3, None),
    ]
    assert log[-2]["baseline_after"] == 100 and log[-1]["baseline_after"] == 108
    ablation = PointReports(
        "PV01",
        ReportingPolicy(
            deadbands={1001: 5}, baseline_update_on_periodic=True, baseline_update_on_gi=True
        ),
        log.append,
    )
    ablation.sample(1001, 100, 120, None, None)
    ablation.sample(1001, 104, 120, 1, lambda _: True)
    assert ablation.baselines[1001] == 104
    ablation.gi_submitted(1001, 106, 120, time.monotonic_ns())
    assert ablation.baselines[1001] == 106


def test_consecutive_cmd_overlap() -> None:
    tracker = ConfirmationTracker(max_inflight=2)
    tracker.state("PV01", "OPEN")
    now = time.monotonic_ns()
    for task, target in (("a", 60), ("b", 70)):
        assert tracker.begin("PV01", task, 1, target, now, now + 3_000_000_000) is None
    with pytest.raises(RuntimeError):
        tracker.begin("PV01", "c", 1, 80, now, now + 10)
    assert tracker.observe("PV01", Confirmation(1, 1001, 60, True, "power"), now) is None
    assert tracker.observe("PV01", Confirmation(1, 1006, 60, True, "report"), now) is None
    assert tracker.observe("PV01", Confirmation(1, 3001, 70, False, "second"), now) == "b"
    assert tracker.observe("PV01", Confirmation(1, 3001, 60, True, "first"), now) == "a"
    assert tracker.finish("PV01", "a") == ("accepted", True)
    assert tracker.finish("PV01", "b") == ("negative_confirmation", False)
    for task in ("x", "y"):
        tracker.begin("PV01", task, 1, 60, now, now + 1_000_000_000)
    assert tracker.observe("PV01", Confirmation(1, 3001, 60, True, "ambiguous"), now) is None
    assert all(tracker.finish("PV01", k)[0] == "ambiguous_confirmation" for k in ("x", "y"))


def test_inflight_restart_and_failure() -> None:
    tracker = ConfirmationTracker(max_inflight=2)
    tracker.state("PV01", "OPEN")
    tracker.begin("PV01", "a", 1, 60, 1, 200)
    tracker.begin("PV01", "b", 1, 70, 1, 200)
    tracker.cancel("PV01", "b")
    tracker.state("PV01", "CLOSED")
    tracker.state("PV01", "OPEN")
    assert tracker.observe("PV01", Confirmation(1, 3001, 60, True, "old"), 2) is None
    assert tracker.finish("PV01", "a") == ("connection_lost", None)
    assert not tracker.pending
