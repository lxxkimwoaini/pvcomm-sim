"""Retained validity review layered over immutable business and observable evidence.

This is the clock/uncertain-business slice. Capture completeness, global continuity
and physical quality still need independent certification before formal eligibility.
"""

import json
from pathlib import Path
from typing import Any

from pvcomm.domain.labels import EvidenceRef
from pvcomm.domain.validity import (
    ValidityMask,
    ValidityReview,
    evaluable_intervals,
    window_end_exclusions,
)
from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.longrun_clock import evaluate_longrun_clock
from pvcomm.storage.hashing import file_sha256

VERSION = "v11-validity-review-v1"
SCALES = dict(W10=(10, 1), W30=(30, 1), W60=(60, 5))


def validity_summaries(
    masks: list[ValidityMask], stations: tuple[str, ...], start: int, end: int
) -> dict[str, Any]:
    """One shared exact union/grid calculation for clock-only and joint reviews."""
    timeline = {}
    for station in stations:
        intervals = evaluable_intervals(masks, station, start, end)
        duration = sum(right - left for left, right in intervals)
        timeline[station] = dict(
            requested_duration_ns=end - start,
            provisional_evaluable_duration_ns=duration,
            excluded_duration_ns=end - start - duration,
            provisional_evaluable_intervals_utc_ns=intervals,
        )
    window_masks = {}
    for scale, (window_s, step_s) in SCALES.items():
        window_ns = window_s * 10**9
        window_masks[scale] = dict(
            window_s=window_s,
            step_s=step_s,
            insufficient_history_window_ends_utc_ns=[start, min(end + 1, start + window_ns)],
            exclusions=[
                dict(
                    mask_id=mask.mask_id,
                    station_ids=mask.station_ids,
                    window_end_interval_utc_ns=window_end_exclusions(mask, window_ns),
                )
                for mask in masks
            ],
            context_dependencies_must_also_be_checked=True,
            m2_peer_masks_must_also_be_checked=True,
            grid_anchor_utc_ns=start + window_ns,
        )
    return dict(
        masks=[mask.model_dump(mode="json") for mask in masks],
        station_timeline=timeline,
        window_masks=window_masks,
    )


def review_longrun_validity(root: Path, layers: dict[str, Any]) -> dict[str, Any]:
    """Do not silently reclassify a raw finding or an independent observable unknown."""
    manifest = json.loads((root / "manifest.json").read_bytes())
    config = json.loads((root / "power_config.json").read_bytes())
    service = layers["service_evidence"]
    if layers["run_id"] != manifest["run_id"] or service["run_id"] != manifest["run_id"]:
        raise ValueError("cross-run validity evidence")
    if service["manifest_sha256"] != file_sha256(root / "manifest.json"):
        raise ValueError("validity source manifest changed")
    for relative, digest in service["source_hashes"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root.resolve()) or file_sha256(path) != digest:
            raise ValueError("validity source evidence changed or escaped its run")
    clocks, masks = evaluate_longrun_clock(root, manifest, config["protocol"])
    start, end = service["requested_effective_interval_utc_ns"]
    stations = tuple(s["station_id"] for s in config["protocol"]["stations"])
    expected = [
        manifest["scene_clock"]["start_utc_ns"] + config["protocol"][key] * 10**9
        for key in ("warmup_s", "duration_s")
    ]
    if [start, end] != expected:
        raise ValueError("validity interval differs from the frozen effective interval")
    for station, findings in service["findings"].items():
        if station not in stations:
            raise ValueError("validity finding has an unknown station")
        for finding in findings:
            if finding["station_id"] != station:
                raise ValueError("cross-station validity finding")
            if finding["label_status"] == "valid" and finding["service_violation"] is not None:
                continue
            left = max(start, finding["start_utc_ns"])
            right = min(end, finding["end_utc_ns"] or end)
            if left < right:
                masks.append(
                    ValidityMask(
                        mask_id=f"business:{finding['finding_id']}",
                        station_ids=(station,),
                        start_utc_ns=left,
                        end_utc_ns=right,
                        status="invalid" if finding["label_status"] == "invalid" else "uncertain",
                        reason="independent_business_finding_not_evaluable",
                        coordinate_basis="raw_clock_envelope",
                        evidence=tuple(EvidenceRef.model_validate(r) for r in finding["evidence"]),
                    )
                )
    report = dict(
        validity_version=VERSION,
        run_id=manifest["run_id"],
        manifest_sha256=service["manifest_sha256"],
        clock_review=clocks,
        **validity_summaries(masks, stations, start, end),
        requested_effective_interval_utc_ns=[start, end],
        original_business_findings_modified=False,
        observable_unknown_used_as_business_mask=False,
        protocol_coverage_status="not_certified",
        physical_quality_status="not_certified",
        event_negative_certification_status="not_evaluated",
        scope="clock_and_uncertain_business_validity_development_not_formal_release",
        formal_release_eligible=False,
        engineering_gate_complete=False,
        **code_record(),
    )
    return ValidityReview.model_validate(report).model_dump(mode="json")
