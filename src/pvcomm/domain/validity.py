"""Offline validity coordinates; these contracts authorize no online observation."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Any, Literal, Self

from pydantic import Field, model_validator

from pvcomm.domain.labels import EvidenceRef, LabelContract, Nanoseconds


class ValidityMask(LabelContract):
    mask_id: str
    station_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    start_utc_ns: Nanoseconds
    end_utc_ns: Nanoseconds
    status: Literal["invalid", "uncertain", "censored"]
    reason: str
    coordinate_basis: Literal["raw_clock_envelope", "requested_effective_interval"]
    evidence: tuple[EvidenceRef, ...]
    approval_basis: Literal["frozen_V1.1_section_8_event_QC"] = "frozen_V1.1_section_8_event_QC"

    @model_validator(mode="after")
    def nonempty_interval(self) -> Self:
        if self.start_utc_ns >= self.end_utc_ns:
            raise ValueError("validity mask must be nonempty and half open")
        if len(self.station_ids) != len(set(self.station_ids)):
            raise ValueError("validity mask stations must be unique")
        if not self.evidence:
            raise ValueError("validity mask requires retained evidence")
        return self


class BaseValidityReview(LabelContract):
    run_id: str
    manifest_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    layer_report_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    clock_review: dict[str, Any]
    masks: tuple[ValidityMask, ...]
    station_timeline: dict[str, dict[str, Any]]
    window_masks: dict[str, dict[str, Any]]
    requested_effective_interval_utc_ns: tuple[Nanoseconds, Nanoseconds]
    original_business_findings_modified: Literal[False]
    observable_unknown_used_as_business_mask: Literal[False]
    formal_release_eligible: bool
    engineering_gate_complete: Literal[False]
    code_version: str
    code_dirty: bool

    @model_validator(mode="after")
    def nonempty_effective_interval(self) -> Self:
        if (
            self.requested_effective_interval_utc_ns[0]
            >= self.requested_effective_interval_utc_ns[1]
        ):
            raise ValueError("effective validity interval must be nonempty")
        if len({mask.mask_id for mask in self.masks}) != len(self.masks):
            raise ValueError("validity mask identities must be unique")
        return self


class ValidityReview(BaseValidityReview):
    formal_release_eligible: Literal[False]
    validity_version: Literal["v11-validity-review-v1"]
    protocol_coverage_status: Literal["not_certified"]
    physical_quality_status: Literal["not_certified"]
    event_negative_certification_status: Literal["not_evaluated"]
    scope: Literal["clock_and_uncertain_business_validity_development_not_formal_release"]


class JointValidityReview(BaseValidityReview):
    validity_version: Literal["v11-validity-review-v2"]
    protocol_coverage_status: Literal["passed", "failed"]
    physical_quality_status: Literal["passed", "failed"]
    event_negative_certification_status: Literal["evaluated"]
    scope: Literal[
        "joint_quality_and_event_validity_development_not_formal_release",
        "production_run_joint_quality_pending_dataset_acceptance",
    ]
    quality_artifacts: dict[str, str]
    quality_checks: dict[str, Any]
    event_reviews: tuple[dict[str, Any], ...]
    independent_event_audit: dict[str, Any]

    @model_validator(mode="after")
    def certified_negatives_require_independent_audit(self) -> Self:
        required = {
            "quality.json",
            "layers.json",
            "clock-validity.json",
            "power/report.json",
            "power/feeder_diagnostics.jsonl",
        }
        if not required.issubset(self.quality_artifacts):
            raise ValueError("joint review omits independent quality artifacts")
        for path, digest in self.quality_artifacts.items():
            EvidenceRef(path=path, sha256=digest, tier="Oracle", role="retrospective")
        ids = [r["fault_event_id"] for r in self.event_reviews]
        if len(ids) != len(set(ids)):
            raise ValueError("joint review event identities must be unique")
        if not self.independent_event_audit.get("passed"):
            raise ValueError("joint event classification requires an independent audit")
        if self.formal_release_eligible and (
            self.scope != "production_run_joint_quality_pending_dataset_acceptance"
            or not self.run_quality_eligible
        ):
            raise ValueError("formal run eligibility requires production and independent joint QC")
        return self

    @property
    def run_quality_eligible(self) -> bool:
        """Run admission only; dataset coverage, splits and normal business are separate gates."""
        start, end = self.requested_effective_interval_utc_ns
        return (
            self.protocol_coverage_status == self.physical_quality_status == "passed"
            and self.quality_checks.get("protocol_passed") is True
            and self.quality_checks.get("physical_passed") is True
            and self.clock_review.get("passed") is True
            and self.independent_event_audit.get("passed") is True
            and not any(
                mask.start_utc_ns <= start and mask.end_utc_ns >= end for mask in self.masks
            )
        )


def union_intervals(intervals: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    """Exact half-open union; overlapping reasons remain in the original mask table."""
    result: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if start >= end:
            raise ValueError("invalid interval")
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def evaluable_intervals(
    masks: Iterable[ValidityMask], station_id: str, start: int, end: int
) -> list[tuple[int, int]]:
    if start >= end:
        raise ValueError("effective interval must be nonempty")
    excluded = union_intervals(
        (max(start, mask.start_utc_ns), min(end, mask.end_utc_ns))
        for mask in masks
        if station_id in mask.station_ids and mask.start_utc_ns < end and mask.end_utc_ns > start
    )
    result = []
    cursor = start
    for left, right in excluded:
        if cursor < left:
            result.append((cursor, left))
        cursor = right
    if cursor < end:
        result.append((cursor, end))
    return result


def window_end_exclusions(mask: ValidityMask, window_ns: int) -> tuple[int, int]:
    """[t-W,t) intersects [a,b) exactly when integer t is in [a+1,b+W)."""
    if window_ns <= 0:
        raise ValueError("window duration must be positive")
    return mask.start_utc_ns + 1, mask.end_utc_ns + window_ns


def window_reasons(
    masks: Iterable[ValidityMask],
    station_ids: tuple[str, ...],
    window_start: int,
    window_end: int,
    effective_start: int,
    effective_end: int,
    *,
    context_intervals: Iterable[tuple[int, int]] = (),
) -> list[str]:
    """Check both sliding history and retained context dependencies before a window.

    M2 callers include peer station identities and actual context dependency intervals.
    Passing only the local station cannot certify a feature that consumes peer context.
    """
    if window_start >= window_end or effective_start >= effective_end or not station_ids:
        raise ValueError("invalid window or station scope")
    reasons = set()
    if window_start < effective_start:
        reasons.add("insufficient_initial_history")
    if window_end > effective_end:
        reasons.add("outside_effective_run")
    dependencies = [(window_start, window_end), *context_intervals]
    if any(a >= b or b > window_end for a, b in dependencies):
        raise ValueError("context dependencies must be nonempty and causal")
    for mask in masks:
        if set(station_ids).intersection(mask.station_ids) and any(
            mask.start_utc_ns < right and mask.end_utc_ns > left for left, right in dependencies
        ):
            reasons.add(mask.mask_id)
    return sorted(reasons)
