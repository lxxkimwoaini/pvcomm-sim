"""Offline association of independently measured mechanism, service and observable layers.

This development ledger does not authorize release or certify clock/coverage quality.
Temporal associations explicitly describe co-occurrence, not proof of exclusive causation.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.pipeline.longrun_services import review_service_evidence
from pvcomm.pipeline.observable import (
    ObservableRules,
    iter_observable_intervals,
    master_observable_rows,
)
from pvcomm.qc.longrun_events import assess_longrun_commands, collect_event_reviews
from pvcomm.qc.longrun_layers import audit_associations
from pvcomm.storage.hashing import file_sha256

VERSION = "v11-layer-association-v1"


def measured_intervals(event: dict[str, Any]) -> dict[str, Any]:
    """Only verified actual phases/effects; never reserved or scheduled timestamps."""
    phases = event.get("actual_phases", [])
    starts = [r["ts_event_utc_ns"] for r in phases if r["event_type"] == "fault_active"]
    stops = [r["ts_event_utc_ns"] for r in phases if r["event_type"] == "restore_verified"]
    activation = (
        [starts[0], max(stops)] if len(starts) == 1 and stops and starts[0] < max(stops) else None
    )
    effects = event.get("communication_effects", {})
    effect = effects.get("stations", {}).get(event["station_id"], {})
    impact = None
    basis = "unknown"
    if event.get("mechanism_passed"):
        kind = event["fault_type"]
        if kind == "A01" and effect.get("withheld_evidence"):
            impact = effects.get("verified_blocked_interval_utc_ns")
            basis = "verified_block_and_withheld_dual_capture_evidence"
        elif kind == "A02" and effects.get("passed"):
            impact = effects.get("windows_utc_ns", {}).get("active")
            basis = "measured_dual_capture_inner_delay_window"
        elif kind in ("A04", "A06", "A08") and effect.get("passed"):
            impact = [effect["begin_utc_ns"], effect["end_utc_ns"]]
            basis = "verified_terminal_suppression_and_dual_captures"
        elif kind == "A05":
            # The activation window is not the actual command processing wait.
            impact = event.get("actual_processing_wait_interval_utc_ns")
            basis = "actual_terminal_processing_wait" if impact else "unknown"
    return dict(activation=activation, communication_impact=impact, impact_basis=basis)


def associate_findings(
    findings: dict[str, list[dict[str, Any]]], events: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Keep every business finding, including unrelated and ambiguous outcomes."""
    result = []
    for station, rows in findings.items():
        for finding in rows:
            matches = []
            for event in events:
                if event["station_id"] != station or not event.get("mechanism_passed"):
                    continue
                if finding["kind"] == "command":
                    actual = event.get("actual_command", {})
                    assessment = event.get("command_assessment", {})
                    if (
                        event.get("command_association_passed") is True
                        and actual.get("task_id") == finding["task_id"]
                        and actual.get("station_id") == station
                        and actual.get("event_id") == assessment.get("command_event")
                        and assessment.get("transaction_evidence_valid") is True
                        and any(
                            r.get("record_id") == actual["event_id"] and r.get("role") == "online"
                            for r in finding["evidence"]
                        )
                    ):
                        matches.append((event["fault_event_id"], "actual_task_transaction"))
                else:
                    interval = measured_intervals(event)["communication_impact"]
                    effect = (
                        event.get("communication_effects", {}).get("stations", {}).get(station, {})
                    )
                    eligible = (
                        event["fault_type"] == "A01" and bool(effect.get("withheld_evidence"))
                    ) or (
                        event["fault_type"] in ("A04", "A06", "A08")
                        and finding["ioa"] in effect.get("suppressed_ioas", [])
                    )
                    if (
                        eligible
                        and interval is not None
                        and interval[0] <= finding["start_utc_ns"] < interval[1]
                    ):
                        matches.append((event["fault_event_id"], "verified_effect_onset_overlap"))
            result.append(
                dict(
                    finding_id=finding["finding_id"],
                    station_id=station,
                    fault_event_id=matches[0][0] if len(matches) == 1 else None,
                    candidate_event_ids=[identity for identity, _ in matches],
                    association_status="associated"
                    if len(matches) == 1
                    else "ambiguous"
                    if matches
                    else "unassociated",
                    basis=matches[0][1] if len(matches) == 1 else "no_unique_verified_match",
                    exclusive_causation_claimed=False,
                )
            )
    return result


def join_observable(
    intervals: Iterable[dict[str, Any]], events: list[dict[str, Any]]
) -> dict[str, Any]:
    """Consume the whole independently evaluated axis, then clip for offline review."""
    totals: dict[str, dict[str, int]] = {}
    coverage: dict[str, list[int]] = {}
    digest = hashlib.sha256()
    count = 0
    for event in events:
        event["observable_overlap"] = dict(
            station_nanoseconds=dict(true=0, false=0, unknown=0),
            first_true_utc_ns=None,
            first_true_evidence=None,
            role="offline_cooccurrence_not_causal_attribution",
        )
    for interval in intervals:
        station = interval["station_id"]
        start, end = interval["start_utc_ns"], interval["end_utc_ns"]
        if start >= end or interval["observable_anomaly"] not in ("true", "false", "unknown"):
            raise ValueError("invalid observable interval")
        previous = coverage.get(station)
        if previous is not None and previous[1] != start:
            raise ValueError("observable timeline is not contiguous for its station")
        coverage[station] = [previous[0] if previous else start, end]
        digest.update((json.dumps(interval, sort_keys=True, allow_nan=False) + "\n").encode())
        count += 1
        state = interval["observable_anomaly"]
        totals.setdefault(station, dict(true=0, false=0, unknown=0))[state] += end - start
        for event in events:
            window = event["association_interval_utc_ns"]
            if station != event["station_id"] or window is None:
                continue
            left, right = max(start, window[0]), min(end, window[1])
            if left >= right:
                continue
            overlap = event["observable_overlap"]
            overlap["station_nanoseconds"][state] += right - left
            if state == "true" and overlap["first_true_utc_ns"] is None:
                overlap["first_true_utc_ns"] = left
                # Preserve original evaluation time and causal references even when clipped.
                overlap["first_true_evidence"] = dict(interval)
    return dict(
        intervals=count,
        canonical_timeline_sha256=digest.hexdigest(),
        station_nanoseconds=totals,
        station_intervals_utc_ns=coverage,
        full_master_timeline_evaluated=True,
        injection_identity_used_for_observable=False,
        input_coverage="provisional_until_clock_and_protocol_coverage_are_certified",
    )


def assemble_event_layers(
    service: dict[str, Any], reviews: list[dict[str, Any]], links: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    all_findings = {f["finding_id"]: f for rows in service["findings"].values() for f in rows}
    summaries = []
    for review in reviews:
        event_id = review["fault_event_id"]
        associated = [
            all_findings[r["finding_id"]] for r in links if r["fault_event_id"] == event_id
        ]
        positives = [f for f in associated if f["service_violation"] is True]
        facts = measured_intervals(review)
        window = facts["activation"]
        if window is not None:
            window = [
                window[0],
                max(
                    [window[1]]
                    + [
                        f["end_utc_ns"] or service["observed_business_interval_utc_ns"][1]
                        for f in positives
                    ],
                ),
            ]
        first_violation = min((f["start_utc_ns"] for f in positives), default=None)
        impact = facts["communication_impact"]
        pre_service = (
            [impact[0], min(impact[1], first_violation)]
            if impact is not None and first_violation is not None and impact[0] < first_violation
            else None
        )
        if pre_service is not None and any(
            f["service_violation"] is True
            and f["start_utc_ns"] < pre_service[1]
            and (f["end_utc_ns"] or service["observed_business_interval_utc_ns"][1])
            > pre_service[0]
            for f in service["findings"].get(review["station_id"], [])
        ):
            # Existing unrelated violations cannot be presented as healthy lead time.
            pre_service = None
        summaries.append(
            dict(
                fault_event_id=event_id,
                station_id=review["station_id"],
                fault_type=review["fault_type"],
                event_qc_status=review["event_qc_status"],
                fault_applied=review.get("fault_applied"),
                actual_intervals_utc_ns=facts,
                association_interval_utc_ns=window,
                finding_ids=[f["finding_id"] for f in associated],
                positive_finding_ids=[f["finding_id"] for f in positives],
                service_violation=True if positives else None,
                negative_event_certified=False,
                first_service_violation_utc_ns=first_violation,
                pre_service_communication_degradation_interval_utc_ns=pre_service,
                business_recovery_utc_ns=max(f["recovery_utc_ns"] for f in positives)
                if positives and all(f["recovery_utc_ns"] is not None for f in positives)
                else None,
                business_recovery_censored=any(f["recovery_censored"] for f in positives)
                if positives
                else None,
                uncertainty_reasons=["clock_and_protocol_coverage_not_certified"],
            )
        )
    return summaries


def evaluate_longrun_layers(
    root: Path, rules_path: Path, *, command_assessments: dict[str, Any] | None = None
) -> dict[str, Any]:
    rules = ObservableRules.model_validate_json(rules_path.read_bytes())
    rules_hash = file_sha256(rules_path)
    with LongRunEvidence(root) as evidence:
        assessments = assess_longrun_commands(evidence)
        service = review_service_evidence(evidence, assessments)
        if command_assessments is not None:
            command_assessments.update(
                {
                    site.station_id: [
                        assessments[row["event_id"]]
                        for row in evidence.rows(0)
                        .for_station(site.station_id, include_context=False)
                        .for_types("master_command_sent")
                    ]
                    for site in evidence.plan.background.simulation.protocol.stations
                }
            )
        reviews = collect_event_reviews(evidence, assessments)
        for review in reviews:
            if review["fault_type"] != "A05" or not review.get("mechanism_passed"):
                continue
            start, end = review["audited_window_utc_ns"]
            waits = [
                r
                for r in evidence.rows(1)
                .for_station(review["station_id"], include_context=False)
                .for_types("terminal_response_delay_started", "terminal_response_delay_finished")
                .time_window(evidence.run_id, "available_at", start, end)
                if r.get("fault_event_id") == review["fault_event_id"]
            ]
            if len(waits) == 2 and waits[0]["ts_event_utc_ns"] < waits[1]["ts_event_utc_ns"]:
                review["actual_processing_wait_interval_utc_ns"] = [
                    r["ts_event_utc_ns"] for r in waits
                ]
                review["actual_processing_wait_event_refs"] = [r["event_id"] for r in waits]
        links = associate_findings(service["findings"], reviews)
        summaries = assemble_event_layers(service, reviews, links)
        start, end = service["requested_effective_interval_utc_ns"]
        periods = {
            s.station_id: s.telemetry_period_s
            for s in evidence.plan.background.simulation.protocol.stations
        }
        master = master_observable_rows(root, evidence.run_id)
        observable = join_observable(
            iter_observable_intervals(master, periods, rules, start, end), summaries
        )
        linked_ids = {r["finding_id"] for r in links if r["association_status"] == "associated"}
        return dict(
            association_version=VERSION,
            run_id=evidence.run_id,
            service_evidence=service,
            mechanism_reviews=reviews,
            finding_associations=links,
            independent_association_audit=audit_associations(service["findings"], reviews, links),
            events=summaries,
            observable_timeline=observable,
            observable_rules_sha256=rules_hash,
            observable_rules_version=rules.schema_version,
            unassociated_positive_finding_ids=[
                f["finding_id"]
                for rows in service["findings"].values()
                for f in rows
                if f["service_violation"] is True and f["finding_id"] not in linked_ids
            ],
            scope="offline_layer_association_development_diagnostic",
            formal_release_eligible=False,
            engineering_gate_complete=False,
            validity_masks_status="not_evaluated",
        )
