"""Synthetic UTC steps/drift; never changes the host clock."""

import pytest

from pvcomm.clock import ClockOrigin
from pvcomm.qc.clock import ClockSegment, audit_clock_records, iter_clock_segments

NS = 10**9


def test_piecewise_mapping_interpolates_and_never_extrapolates() -> None:
    segment = ClockSegment(
        ClockOrigin(100 * NS, NS, 10), ClockOrigin(110 * NS + 1000, 11 * NS, 20), 100_000_000
    )
    assert segment.mapped
    assert segment.utc_from_monotonic(6 * NS) == 105 * NS + 500
    assert segment.utc_from_monotonic(0) is None
    assert segment.utc_from_monotonic(12 * NS) is None


@pytest.mark.parametrize("offset", [NS, -NS, -2 * NS])
def test_forward_backward_wall_steps_are_unmapped(offset: int) -> None:
    first = ClockOrigin(100 * NS, NS, 10)
    after = ClockOrigin(101 * NS + offset, 2 * NS, 10)
    segment = next(iter_clock_segments([first, after]))
    assert not segment.mapped
    assert segment.utc_from_monotonic(NS + 1) is None


def test_monotonic_reversal_is_continuity_error_and_not_sorted_away() -> None:
    with pytest.raises(ValueError, match="not strictly monotonic"):
        list(iter_clock_segments([ClockOrigin(100, 10, 0), ClockOrigin(101, 9, 0)]))


def test_capture_bracketing_uncertainty_counts_against_existing_alignment_budget() -> None:
    segment = ClockSegment(
        ClockOrigin(100 * NS, NS, 1),
        ClockOrigin(101 * NS + 99_000_000, 2 * NS, 2_000_000),
        100_000_000,
    )
    assert not segment.mapped


def test_clock_audit_distinguishes_origin_drift_from_usable_piecewise_segments() -> None:
    origin = ClockOrigin(100 * NS, NS, 0)
    rows = [
        dict(
            ts_mono_ns=(i + 1) * NS,
            ts_utc_ns=(i + 100) * NS + i * 10_000_000,
            clock_uncertainty_ns=10,
        )
        for i in range(20)
    ]
    report = audit_clock_records(rows, origin)
    assert report["anchor_coverage_valid"] and report["piecewise_alignment_valid"]
    assert not report["origin_alignment_valid"]
    assert report["max_absolute_offset_ns"] == 190_000_010
    assert not report["raw_times_rewritten"]


def test_unknown_intervals_keep_exact_monotonic_bounds() -> None:
    rows = [
        dict(ts_mono_ns=(i + 1) * NS, ts_utc_ns=(i + 100) * NS + step, clock_uncertainty_ns=0)
        for i, step in enumerate([0, NS, 2 * NS, 2 * NS])
    ]
    report = audit_clock_records(rows, ClockOrigin(100 * NS, NS, 0))
    assert report["unmapped_segments"] == 2
    assert len(report["unknown_intervals"]) == 1
    assert report["unknown_intervals"][0]["start_mono_ns"] == NS
    assert report["unknown_intervals"][0]["end_mono_ns"] == 3 * NS


def test_legacy_unbracketed_anchors_and_empty_input_cannot_certify_alignment() -> None:
    origin = ClockOrigin(100 * NS, NS, 0)
    report = audit_clock_records(
        [
            dict(ts_mono_ns=NS, ts_event_utc_ns=100 * NS),
            dict(ts_mono_ns=2 * NS, ts_event_utc_ns=101 * NS),
        ],
        origin,
    )
    assert report["unbracketed"] == 2 and not report["anchor_coverage_valid"]
    assert not audit_clock_records([], origin)["piecewise_alignment_valid"]
