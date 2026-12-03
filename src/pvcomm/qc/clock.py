"""Streaming wall/monotonic anchor audit; raw capture times are never rewritten."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from pvcomm.clock import ClockOrigin


@dataclass(frozen=True)
class ClockSegment:
    before: ClockOrigin
    after: ClockOrigin
    tolerance_ns: int

    @property
    def offset_change_ns(self) -> int:
        return (
            self.after.ts_utc_ns
            - self.after.ts_mono_ns
            - self.before.ts_utc_ns
            + self.before.ts_mono_ns
        )

    @property
    def mapped(self) -> bool:
        return (
            self.after.ts_mono_ns > self.before.ts_mono_ns
            and self.after.ts_utc_ns > self.before.ts_utc_ns
            and abs(self.offset_change_ns) + self.uncertainty_ns <= self.tolerance_ns
        )

    @property
    def uncertainty_ns(self) -> int:
        return max(self.before.mapping_uncertainty_ns, self.after.mapping_uncertainty_ns)

    def utc_from_monotonic(self, timestamp: int) -> int | None:
        """Auditable interpolation, with no extrapolation across unknown segments."""
        if not self.mapped or not self.before.ts_mono_ns <= timestamp <= self.after.ts_mono_ns:
            return None
        elapsed = timestamp - self.before.ts_mono_ns
        return self.before.ts_utc_ns + elapsed * (self.after.ts_utc_ns - self.before.ts_utc_ns) // (
            self.after.ts_mono_ns - self.before.ts_mono_ns
        )


def iter_clock_segments(
    anchors: Iterable[ClockOrigin],
    *,
    tolerance_ns: int = 100_000_000,
) -> Iterator[ClockSegment]:
    if tolerance_ns <= 0:
        raise ValueError("clock audit tolerance must be positive")
    previous = None
    for anchor in anchors:
        if anchor.mapping_uncertainty_ns < 0:
            raise ValueError("clock uncertainty cannot be negative")
        if previous is not None:
            if anchor.ts_mono_ns <= previous.ts_mono_ns:
                raise ValueError("clock anchors are not strictly monotonic; source not continuous")
            yield ClockSegment(previous, anchor, tolerance_ns)
        previous = anchor


def audit_clock_records(
    rows: Iterable[dict[str, Any]],
    origin: ClockOrigin,
    *,
    tolerance_ns: int = 100_000_000,
) -> dict[str, Any]:
    """100ms comes from the existing log/PCAP alignment gate, not a new SLA.

    Legacy unbracketed records remain inspectable but cannot certify mapping.
    Offset drift and jumps are observations; they do not prove an NTP cause.
    """
    counts = dict(anchors=0, unbracketed=0, segments=0, unmapped_segments=0)
    max_absolute_offset = 0
    max_offset_change = 0
    first: ClockOrigin | None = None
    last: ClockOrigin | None = None
    unknown_intervals: list[dict[str, Any]] = []

    def anchors() -> Iterator[ClockOrigin]:
        nonlocal first, last, max_absolute_offset
        for row in rows:
            utc = row.get("ts_utc_ns", row.get("ts_event_utc_ns"))
            if not isinstance(utc, int) or not isinstance(row.get("ts_mono_ns"), int):
                raise ValueError("clock record lacks integer UTC/monotonic coordinates")
            uncertainty = row.get("clock_uncertainty_ns")
            if uncertainty is None:
                counts["unbracketed"] += 1
                uncertainty = 0
            if type(uncertainty) is not int:
                raise ValueError("clock uncertainty must be integer nanoseconds")
            anchor = ClockOrigin(utc, row["ts_mono_ns"], uncertainty)
            max_absolute_offset = max(
                max_absolute_offset,
                abs(utc - origin.utc_ns(anchor.ts_mono_ns)) + anchor.mapping_uncertainty_ns,
            )
            first = first or anchor
            last = anchor
            counts["anchors"] += 1
            yield anchor

    for segment in iter_clock_segments(anchors(), tolerance_ns=tolerance_ns):
        counts["segments"] += 1
        max_offset_change = max(max_offset_change, abs(segment.offset_change_ns))
        if not segment.mapped:
            counts["unmapped_segments"] += 1
            # Consecutive unknown pieces compact without losing their bounds.
            if (
                unknown_intervals
                and unknown_intervals[-1]["end_mono_ns"] == segment.before.ts_mono_ns
            ):
                unknown_intervals[-1]["end_mono_ns"] = segment.after.ts_mono_ns
            else:
                unknown_intervals.append(
                    dict(
                        start_mono_ns=segment.before.ts_mono_ns,
                        end_mono_ns=segment.after.ts_mono_ns,
                        reason="wall_monotonic_offset_change_or_uncertainty_exceeds_alignment_budget",
                    )
                )
    coverage_valid = counts["anchors"] >= 2 and counts["unbracketed"] == 0
    return dict(
        **counts,
        anchor_coverage_valid=coverage_valid,
        origin_alignment_valid=coverage_valid and max_absolute_offset <= tolerance_ns,
        piecewise_alignment_valid=coverage_valid and counts["unmapped_segments"] == 0,
        tolerance_ns=tolerance_ns,
        max_absolute_offset_ns=max_absolute_offset,
        max_adjacent_offset_change_ns=max_offset_change,
        first_mono_ns=first.ts_mono_ns if first else None,
        last_mono_ns=last.ts_mono_ns if last else None,
        unknown_intervals=unknown_intervals,
        raw_times_rewritten=False,
        extrapolation_allowed=False,
        formal_release_eligible=False,
    )
