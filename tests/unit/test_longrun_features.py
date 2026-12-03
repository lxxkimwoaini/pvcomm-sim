"""Synthetic observation/label separation; never production evidence or protocol QC."""

import copy
from pathlib import Path
from typing import Any

import pytest

from pvcomm.domain.labels import EvidenceRef, ServiceFinding
from pvcomm.domain.validity import ValidityMask
from pvcomm.pipeline.features import FEATURES, Observations, observation_windows
from pvcomm.pipeline.longrun_features import (
    MODES,
    FindingCursor,
    ObservableTimeline,
    label_and_mask_window,
)

NS = 10**9
UTC = 1700000000 * NS


def setup_observations(path: Path) -> tuple[Observations, dict[str, Any], dict[str, Any]]:
    db = Observations(path)
    sites: list[dict[str, Any]] = [
        dict(station_id=f"PV0{i}", telemetry_period_s=period, capacity_kw=capacity)
        for i, period, capacity in ((1, 2, 30), (2, 5, 100), (3, 10, 300))
    ]
    config = dict(protocol=dict(stations=sites, warmup_s=2, duration_s=100))
    record = dict(run_id="fixture", scene_clock=dict(start_utc_ns=UTC), duration_s=100)
    for kind, at in (("master_business_started", 0), ("master_business_finished", 100)):
        db.insert("master", "", UTC + at * NS, dict(event_type=kind, available_at=UTC + at * NS))
    for site in sites:
        for at in range(0, 100, 10):
            for ioa in (1001, 1002, 1003, 1006, 1008, 2001):
                db.insert(
                    "master",
                    site["station_id"],
                    UTC + at * NS,
                    dict(
                        event_type="master_observed_point",
                        available_at=UTC + at * NS,
                        ioa=ioa,
                        quality_valid=True,
                        value=10.0,
                    ),
                )
        command: dict[str, Any] = dict(
            event_type="master_command_sent",
            task_id="task",
            connection_epoch=1,
            ioa=3001,
            target_kw=10.0,
            available_at=UTC + 5 * NS,
            sent_utc_ns=UTC + 5 * NS,
            deadline_ms=3000,
            execution_deadline_ms=10000,
        )
        db.insert("master", site["station_id"], command["available_at"], command)
        db.insert(
            "master",
            site["station_id"],
            UTC + 6 * NS,
            dict(
                command,
                event_type="master_command_confirmation",
                available_at=UTC + 6 * NS,
                matched=True,
                positive_confirmation=True,
            ),
        )
    db.create_indexes()
    return db, record, config


def finding(start: int, end: int) -> ServiceFinding:
    return ServiceFinding(
        finding_id="business",
        station_id="PV01",
        kind="reception_freshness",
        ioa=1001,
        outcome="synthetic",
        service_violation=True,
        label_status="valid",
        start_utc_ns=start,
        end_utc_ns=end,
        observable_at_utc_ns=start,
        recovery_utc_ns=end,
        recovery_censored=False,
        evidence=(),
    )


def invalid(station: str, start: int, end: int) -> ValidityMask:
    return ValidityMask(
        mask_id=f"gap-{station}",
        station_ids=(station,),
        start_utc_ns=start,
        end_utc_ns=end,
        status="uncertain",
        reason="synthetic_gap",
        coordinate_basis="raw_clock_envelope",
        evidence=(
            EvidenceRef(path="manifest.json", sha256="0" * 64, tier="Oracle", role="retrospective"),
        ),
    )


def test_observation_generator_needs_no_oracle_or_label_files_and_keeps_causal_context(
    tmp_path: Path,
) -> None:
    db, record, config = setup_observations(tmp_path / "observed.sqlite")
    try:
        rows = list(
            observation_windows(
                db, record, config, window_s=30, step_s=1, include_context_dependencies=True
            )
        )
        assert len(rows) == 69 * 3
        assert len(set(r[0]["sample_id"] for r in rows)) == len(rows)
        feature, _, index = next(
            r
            for r in rows
            if r[2]["station_id"] == "PV01" and r[2]["window_end_utc_ns"] == UTC + 70 * NS
        )
        assert set(feature) == {"sample_id", *FEATURES["M2"]}
        assert index["window_start_utc_ns"] == UTC + 40 * NS
        assert index["latest_input_available_at"] < UTC + 70 * NS
        assert index["context_station_ids"] == ["PV01", "PV02", "PV03"]
        assert all(r["start_utc_ns"] == UTC + 5 * NS for r in index["context_dependencies"])
        assert feature["power_age_s"] == 10.0  # Point at 70s is not available before t=70.
        before = copy.deepcopy(rows)
        label_and_mask_window(
            [finding(UTC + 50 * NS, UTC + 80 * NS)],
            [],
            index,
            dict(
                observable_at_end="false",
                observable_true_overlap_ratio=0.0,
                observable_unknown_overlap_ratio=0.0,
            ),
            UTC + 2 * NS,
            UTC + 100 * NS,
        )
        assert before == rows
    finally:
        db.close()


def test_auxiliary_unknown_and_lag_do_not_copy_or_erase_business_labels(tmp_path: Path) -> None:
    db, record, config = setup_observations(tmp_path / "observed.sqlite")
    try:
        _, _, index = next(
            r
            for r in observation_windows(
                db, record, config, window_s=30, step_s=1, include_context_dependencies=True
            )
            if r[2]["station_id"] == "PV01" and r[2]["window_end_utc_ns"] == UTC + 70 * NS
        )
        for state in ("unknown", "false", "true"):
            label, sample = label_and_mask_window(
                [finding(UTC + 50 * NS, UTC + 80 * NS)],
                [],
                index,
                dict(observable_at_end=state),
                UTC + 2 * NS,
                UTC + 100 * NS,
            )
            assert label["service_at_end"] == 1 and label["service_label_status"] == "valid"
            assert label["observable_at_end"] == state
            assert not sample["evaluation_eligible"]
        label, _ = label_and_mask_window(
            [], [], index, dict(observable_at_end="true"), UTC + 2 * NS, UTC + 100 * NS
        )
        assert label["service_at_end"] == 0 and label["observable_at_end"] == "true"
    finally:
        db.close()


def test_old_context_and_peer_masks_affect_inputs_without_inventing_business_unknown(
    tmp_path: Path,
) -> None:
    db, record, config = setup_observations(tmp_path / "observed.sqlite")
    try:
        _, _, index = next(
            r
            for r in observation_windows(
                db, record, config, window_s=30, step_s=1, include_context_dependencies=True
            )
            if r[2]["station_id"] == "PV01" and r[2]["window_end_utc_ns"] == UTC + 70 * NS
        )
        for station in ("PV01", "PV02"):
            label, sample = label_and_mask_window(
                [],
                [invalid(station, UTC + 10 * NS, UTC + 11 * NS)],
                index,
                dict(observable_at_end="unknown"),
                UTC + 2 * NS,
                UTC + 100 * NS,
            )
            assert label["service_label_status"] == "valid" and label["service_at_end"] == 0
            assert sample["m0_m1_input_mask_ids"] == []
            assert sample["m2_input_mask_ids"] == [f"gap-{station}"]
        # Even a peer with no retained context cannot bypass its invalid window.
        index["context_dependencies"] = [
            r for r in index["context_dependencies"] if r["station_id"] != "PV02"
        ]
        _, sample = label_and_mask_window(
            [],
            [invalid("PV02", UTC + 60 * NS, UTC + 61 * NS)],
            index,
            dict(observable_at_end="unknown"),
            UTC + 2 * NS,
            UTC + 100 * NS,
        )
        assert sample["m2_input_mask_ids"] == ["gap-PV02"]
    finally:
        db.close()


def intervals() -> list[dict[str, Any]]:
    return [
        dict(
            station_id=station,
            start_utc_ns=left,
            end_utc_ns=right,
            observable_anomaly=state,
            evaluated_at_utc_ns=left,
            latest_input_available_at=left - 1,
        )
        for station in ("PV01", "PV02", "PV03")
        for left, right, state in ((0, 15, "unknown"), (15, 25, "true"), (25, 40, "false"))
    ]


def test_observable_label_timeline_full_coverage_exact_boundaries_and_disk_state(
    tmp_path: Path,
) -> None:
    timeline = ObservableTimeline(tmp_path / "labels.sqlite")
    try:
        digest = timeline.load(
            iter(intervals()), tmp_path / "intervals.jsonl", ("PV01", "PV02", "PV03"), 0, 40
        )
        assert len(digest) == 64
        label = timeline.window("PV01", 10, 30)
        assert label["observable_at_end"] == "false"
        assert label["observable_true_overlap_ratio"] == 0.5
        assert label["observable_unknown_overlap_ratio"] == 0.25
        assert timeline.window("PV01", 5, 15)["observable_at_end"] == "unknown"
        assert timeline.window("PV01", 5, 16)["observable_at_end"] == "true"
    finally:
        timeline.close()


@pytest.mark.parametrize("problem", ["gap", "suffix", "future"])
def test_independent_timeline_missing_or_noncausal_evidence_is_rejected(
    tmp_path: Path, problem: str
) -> None:
    rows = intervals()
    if problem == "gap":
        rows[1]["start_utc_ns"] += 1
    elif problem == "suffix":
        rows.pop()
    else:
        rows[0]["latest_input_available_at"] = rows[0]["evaluated_at_utc_ns"]
    timeline = ObservableTimeline(tmp_path / "labels.sqlite")
    try:
        with pytest.raises(ValueError):
            timeline.load(iter(rows), tmp_path / "intervals.jsonl", ("PV01", "PV02", "PV03"), 0, 40)
    finally:
        timeline.close()


def test_projection_columns_match_frozen_counts_and_do_not_include_oracle_labels() -> None:
    assert [len(columns) for columns in MODES.values()] == [13, 22, 39, 30]
    assert not any(
        "label" in name or "fault" in name for columns in MODES.values() for name in columns
    )


def test_finding_cursor_preserves_overlap_and_unknown_without_scanning_prior_history() -> None:
    measured = [finding(10, 20), finding(40, 50), finding(80, 90)]
    cursor = FindingCursor(list(reversed(measured)))
    assert cursor.window(0, 10) == []
    assert cursor.window(0, 11) == measured[:1]
    assert cursor.window(20, 40) == []
    assert cursor.window(21, 41) == measured[1:2]
    assert cursor.window(80, 100) == measured[2:]
    assert cursor.window(90, 110) == []
    with pytest.raises(ValueError, match="forward"):
        cursor.window(0, 30)
