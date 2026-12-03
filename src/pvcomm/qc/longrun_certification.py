"""Independent audit of event qualification; never call its producer."""

from typing import Any

from pvcomm.domain.validity import ValidityMask


def audit_event_qualification(
    layers: dict[str, Any],
    masks: list[ValidityMask],
    states: dict[str, Any],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    reviews = {r["fault_event_id"]: r for r in layers["mechanism_reviews"]}
    service = layers["service_evidence"]
    findings = {r["finding_id"]: r for rows in service["findings"].values() for r in rows}
    checks = dict(
        unique_and_complete_event_coverage=len(events) == len(reviews)
        and len(reviews) == len(layers["mechanism_reviews"])
        and {r["fault_event_id"] for r in events} == set(reviews),
        independent_classification=True,
    )
    effective_start, effective_end = service["requested_effective_interval_utc_ns"]
    for event in events:
        source = reviews.get(event["fault_event_id"])
        if source is None:
            checks["independent_classification"] = False
            continue
        interval = source.get("audited_window_utc_ns")
        bounded = (
            isinstance(interval, list)
            and len(interval) == 2
            and all(type(value) is int for value in interval)
            and effective_start <= interval[0] < interval[1] <= effective_end
            and source.get("reason")
            not in {
                "event_journal_identity_or_clock_invalid",
                "event_evidence_inconsistent",
                "event_journal_missing",
                "admission_evidence_missing",
                "cross_event_admission",
                "admission_execution_mismatch",
                "admission_clock_mismatch",
                "admission_decision_invalid",
            }
        )
        start, end = interval if bounded else (effective_start, effective_end)
        station = source["station_id"]
        relations = [
            r
            for r in layers["finding_associations"]
            if source["fault_event_id"] in r["candidate_event_ids"]
        ]
        linked = [
            findings[r["finding_id"]]
            for r in relations
            if r["fault_event_id"] == source["fault_event_id"]
        ]
        positive = [r for r in linked if r["service_violation"] is True]
        nearby = [
            r
            for r in service["findings"][station]
            if r["start_utc_ns"] < end and (r["end_utc_ns"] or effective_end) > start
        ]
        invalid_intervals = [
            r.mask_id
            for r in masks
            if station in r.station_ids and r.start_utc_ns < end and r.end_utc_ns > start
        ]
        reasons = set()
        if not bounded:
            reasons.add("event_scope_not_locatable")
        if invalid_intervals:
            reasons.add("unknown_or_invalid_evidence_interval")
        if not (states["protocol_passed"] and states["physical_passed"]):
            reasons.add("independent_protocol_or_physical_quality_failed")
        if not (
            service["independent_service_audit"]["passed"] is True
            and layers["independent_association_audit"]["passed"] is True
        ):
            reasons.add("independent_business_or_association_audit_failed")
        if any(r["association_status"] != "associated" for r in relations):
            reasons.add("ambiguous_event_association")
        if any(r["label_status"] != "valid" or r["service_violation"] is None for r in nearby):
            reasons.add("uncertain_business_finding_in_audit_scope")
        if not positive and any(r["service_violation"] is True for r in nearby):
            reasons.add("unattributed_business_violation_in_audit_scope")
        if source["fault_type"] in ("A02", "A05", "A06") and not any(
            r["kind"] == "command"
            and r["task_id"] == source.get("actual_command", {}).get("task_id")
            for r in linked
        ):
            reasons.add("expected_command_finding_missing")
        phase_names = [r["event_type"] for r in source.get("actual_phases", [])]
        if (
            phase_names.count("fault_active") != 1
            or "restore_verified" not in phase_names
            or "fault_finished" not in phase_names
            or any(not start <= r["ts_event_utc_ns"] < end for r in source.get("actual_phases", []))
        ):
            reasons.add("actual_activation_or_recovery_incomplete")
        if source["event_qc_status"] == "not_executed":
            status = "not_executed"
        elif source["event_qc_status"] != "valid" or not source.get("mechanism_passed"):
            status = "invalid"
        elif any(r["recovery_censored"] for r in positive):
            status = "censored"
        elif reasons:
            status = "uncertain"
        elif source.get("fault_applied") is not True:
            status = "uncertain"
            reasons.add("application_not_independently_proven")
        else:
            status = "valid"
        negative = status == "valid" and not positive
        expected_label = True if positive else False if negative else None
        checks["independent_classification"] &= (
            effective_start <= start < end <= effective_end
            and event["station_id"] == station
            and event["fault_type"] == source["fault_type"]
            and event["fault_applied"] is source.get("fault_applied")
            and event["audit_interval_utc_ns"] == [start, end]
            and event["audit_scope_bounded"] is bounded
            and event["event_qc_status"] == status
            and event["negative_event_certified"] is negative
            and event["evaluation_eligible"] is (status == "valid")
            and event["service_violation"] is expected_label
            and event["finding_ids"] == [r["finding_id"] for r in linked]
            and event["positive_finding_ids"] == [r["finding_id"] for r in positive]
            and event["mask_ids"] == invalid_intervals
            and event["reasons"] == sorted(reasons)
            and event["original_findings_modified"] is False
            and event["exclusive_causation_claimed"] is False
        )
    return dict(
        checks=checks,
        passed=all(checks.values()),
        observable_unknown_disqualifies_business=False,
        scope="independent_event_qualification_only_not_dataset_acceptance",
        formal_release_eligible=False,
    )
