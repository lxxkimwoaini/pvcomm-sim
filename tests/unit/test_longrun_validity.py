"""Synthetic clocks/masks only; never a real protocol or long-run resource gate."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from pvcomm.domain.labels import EvidenceRef
from pvcomm.domain.validity import (
    ValidityMask,
    evaluable_intervals,
    union_intervals,
    window_end_exclusions,
    window_reasons,
)
from pvcomm.pipeline.longrun_validity import review_longrun_validity
from pvcomm.qc.longrun_clock import audit_source, evaluate_longrun_clock
from pvcomm.storage.hashing import file_sha256

NS = 10**9
UTC = 1700000000 * NS


def mask(start: int = 10, end: int = 20, identity: str = "gap") -> ValidityMask:
    return ValidityMask(
        mask_id=identity,
        station_ids=("PV01",),
        start_utc_ns=start,
        end_utc_ns=end,
        status="uncertain",
        reason="synthetic_fixture",
        coordinate_basis="raw_clock_envelope",
        evidence=(
            EvidenceRef(path="manifest.json", sha256="0" * 64, tier="Oracle", role="retrospective"),
        ),
    )


def test_half_open_union_and_evaluable_duration_do_not_double_count_or_multiply_stations() -> None:
    masks = [mask(), mask(15, 25, "overlap"), mask(25, 30, "adjacent")]
    assert union_intervals([(10, 20), (15, 25), (25, 30)]) == [(10, 30)]
    assert evaluable_intervals(masks, "PV01", 0, 40) == [(0, 10), (30, 40)]
    assert evaluable_intervals(masks, "PV02", 0, 40) == [(0, 40)]
    assert evaluable_intervals(masks, "PV01", 11, 19) == []
    with pytest.raises(ValidationError, match="half open"):
        mask(10, 10)


def test_window_mask_exact_nanosecond_boundaries_initial_history_and_peer_context() -> None:
    invalid = mask()
    assert window_end_exclusions(invalid, 30) == (11, 50)
    for end, excluded in ((10, False), (11, True), (20, True), (49, True), (50, False)):
        assert bool(window_reasons([invalid], ("PV01",), end - 30, end, -100, 100)) == excluded
    assert not window_reasons([invalid], ("PV02",), 15, 45, 0, 100)
    assert window_reasons([invalid], ("PV01", "PV02"), 15, 45, 0, 100) == ["gap"]
    assert not window_reasons([invalid], ("PV01",), 50, 80, 0, 100)
    assert window_reasons([invalid], ("PV01",), 50, 80, 0, 100, context_intervals=[(11, 12)]) == [
        "gap"
    ]
    assert window_reasons([], ("PV01",), -1, 29, 0, 100) == ["insufficient_initial_history"]
    assert window_reasons([], ("PV01",), 80, 101, 0, 100) == ["outside_effective_run"]
    with pytest.raises(ValueError, match="causal"):
        window_reasons([], ("PV01",), 50, 80, 0, 100, context_intervals=[(79, 81)])


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def anchors(offsets: tuple[int, ...] = (0, 0, 0, 0, 0)) -> list[dict[str, Any]]:
    return [
        dict(
            run_id="fixture",
            ts_mono_ns=i * NS,
            ts_utc_ns=UTC + i * NS + offset,
            clock_uncertainty_ns=1,
        )
        for i, offset in enumerate(offsets)
    ]


def manifest() -> dict[str, Any]:
    return dict(
        run_id="fixture",
        clock_origin=dict(ts_utc_ns=UTC, ts_mono_ns=0, mapping_uncertainty_ns=1),
        scene_clock=dict(start_mono_ns=0, start_utc_ns=UTC),
    )


def source_audit(path: Path, root: Path) -> tuple[dict[str, Any], list[ValidityMask]]:
    return audit_source(
        path,
        root,
        manifest(),
        ("PV01", "PV02", "PV03"),
        (UTC + NS, UTC + 3 * NS),
        (NS, 3 * NS),
        require_full_coverage=True,
    )


def test_clean_full_clock_history_does_not_mask_business(tmp_path: Path) -> None:
    path = tmp_path / "resources.jsonl"
    write_rows(path, anchors())
    report, masks = source_audit(path, tmp_path)
    assert report["passed"] and not masks
    assert report["effective_interval_covered"]


def test_local_drift_isolated_with_raw_and_fixed_coordinate_envelope(tmp_path: Path) -> None:
    path = tmp_path / "resources.jsonl"
    # UTC still strictly increases; a bounded transient exceeds the fixed-origin budget.
    write_rows(path, anchors((0, 0, 200_000_000, 0, 0)))
    report, masks = source_audit(path, tmp_path)
    assert not report["passed"] and not report["unbounded_failure_reasons"]
    assert report["incompatible_segments"] == 2 and len(masks) == 1
    assert masks[0].coordinate_basis == "raw_clock_envelope"
    assert masks[0].start_utc_ns == UTC + NS
    assert masks[0].end_utc_ns == UTC + 3 * NS


@pytest.mark.parametrize(
    "problem",
    ["last_only", "unbracketed", "utc_reversal", "mono_reversal", "cross_run", "missing_time"],
)
def test_unbounded_clock_problem_masks_whole_run_and_never_sorts_it_away(
    tmp_path: Path, problem: str
) -> None:
    path = tmp_path / "resources.jsonl"
    rows = anchors()
    if problem == "last_only":
        rows = rows[-1:]
    elif problem == "unbracketed":
        del rows[2]["clock_uncertainty_ns"]
    elif problem == "utc_reversal":
        rows[2]["ts_utc_ns"] = UTC
    elif problem == "mono_reversal":
        rows[2]["ts_mono_ns"] = 0
    elif problem == "cross_run":
        rows[2]["run_id"] = "other"
    else:
        del rows[2]["ts_utc_ns"]
    write_rows(path, rows)
    report, masks = source_audit(path, tmp_path)
    assert not report["passed"] and report["unbounded_failure_reasons"]
    assert len(masks) == 1
    assert (masks[0].start_utc_ns, masks[0].end_utc_ns) == (UTC + NS, UTC + 3 * NS)
    assert masks[0].coordinate_basis == "requested_effective_interval"


def build_sources(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    data = manifest()
    (root / "manifest.json").write_text(json.dumps(data))
    protocol = dict(
        warmup_s=1, duration_s=3, stations=[dict(station_id=f"PV0{i}") for i in range(1, 4)]
    )
    paths = [
        "resources.jsonl",
        "observed/master_events_master.jsonl",
        "observed/master_apdu_events_master.jsonl",
        *(
            f"truth/{kind}_rtu{i}.jsonl"
            for i in range(1, 4)
            for kind in ("terminal_events", "terminal_apdu_events", "electrical_state")
        ),
    ]
    for relative in paths:
        write_rows(root / relative, anchors())
    return data, protocol


def test_missing_required_source_not_hidden_by_inactive_empty_recorder_files(
    tmp_path: Path,
) -> None:
    data, protocol = build_sources(tmp_path)
    empty = tmp_path / "observed/master_events_controller.jsonl"
    empty.write_text("")
    report, masks = evaluate_longrun_clock(tmp_path, data, protocol)
    assert report["passed"] and not masks
    assert report["inactive_empty_sources"] == [empty.relative_to(tmp_path).as_posix()]
    (tmp_path / "truth/terminal_apdu_events_rtu2.jsonl").unlink()
    report, masks = evaluate_longrun_clock(tmp_path, data, protocol)
    assert not report["passed"] and report["missing_required_sources"] == [
        "truth/terminal_apdu_events_rtu2.jsonl"
    ]
    assert len(masks) == 1


def test_business_uncertainty_masks_actual_interval_without_overwriting_labels_or_observable(
    tmp_path: Path,
) -> None:
    data, protocol = build_sources(tmp_path)
    (tmp_path / "power_config.json").write_text(json.dumps(dict(protocol=protocol)))
    reference = dict(
        path="manifest.json",
        sha256=file_sha256(tmp_path / "manifest.json"),
        tier="Oracle",
        role="retrospective",
    )
    layers: dict[str, Any] = dict(
        run_id="fixture",
        observable_timeline=dict(station_nanoseconds=dict(unknown=999)),
        service_evidence=dict(
            run_id="fixture",
            manifest_sha256=reference["sha256"],
            source_hashes={},
            requested_effective_interval_utc_ns=[UTC + NS, UTC + 3 * NS],
            findings=dict(
                PV01=[
                    dict(
                        finding_id="uncertain",
                        station_id="PV01",
                        label_status="uncertain",
                        service_violation=None,
                        start_utc_ns=UTC + NS,
                        end_utc_ns=UTC + 2 * NS,
                        evidence=[reference],
                    )
                ],
                PV02=[],
                PV03=[],
            ),
        ),
    )
    original = copy.deepcopy(layers)
    report = review_longrun_validity(tmp_path, layers)
    Draft202012Validator(
        json.loads(Path("schemas/v11-validity-review.schema.json").read_bytes())
    ).validate(report)
    assert layers == original
    assert not report["observable_unknown_used_as_business_mask"]
    assert report["station_timeline"]["PV01"]["provisional_evaluable_duration_ns"] == NS
    assert report["station_timeline"]["PV02"]["provisional_evaluable_duration_ns"] == 2 * NS
    assert (
        not report["formal_release_eligible"]
        and report["protocol_coverage_status"] == "not_certified"
    )
    layers["service_evidence"]["manifest_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="manifest changed"):
        review_longrun_validity(tmp_path, layers)
