"""Independent reconstruction of development finding associations, never release QC."""

from typing import Any


def audit_associations(
    findings: dict[str, list[dict[str, Any]]],
    reviews: list[dict[str, Any]],
    associations: list[dict[str, Any]],
) -> dict[str, Any]:
    # Do not call the association producer or its measured-interval helper.
    rows = [r for station in findings.values() for r in station]
    identities = [r["finding_id"] for r in rows]
    event_ids = [r["fault_event_id"] for r in reviews]
    checks = dict(
        unique_source_identity=len(identities) == len(set(identities))
        and len(event_ids) == len(set(event_ids)),
        complete_finding_coverage=len(associations) == len(rows)
        and {r["finding_id"] for r in associations} == set(identities),
        independent_evidence_association=True,
    )
    originals = {r["finding_id"]: r for r in rows}
    for relation in associations:
        finding = originals.get(relation["finding_id"])
        if finding is None:
            checks["independent_evidence_association"] = False
            continue
        expected = {}
        for event in reviews:
            if not event.get("mechanism_passed") or event["station_id"] != finding["station_id"]:
                continue
            if finding["kind"] == "command":
                actual = event.get("actual_command", {})
                assessment = event.get("command_assessment", {})
                send_refs = {
                    r.get("record_id") for r in finding["evidence"] if r.get("role") == "online"
                }
                valid = (
                    event.get("command_association_passed") is True
                    and actual.get("task_id") == finding["task_id"]
                    and actual.get("station_id") == finding["station_id"]
                    and actual.get("event_id") == assessment.get("command_event")
                    and actual.get("event_id") in send_refs
                    and assessment.get("transaction_evidence_valid") is True
                )
                if valid:
                    expected[event["fault_event_id"]] = "actual_task_transaction"
            else:
                effects = event.get("communication_effects", {})
                effect = effects.get("stations", {}).get(finding["station_id"], {})
                interval = None
                if event["fault_type"] == "A01" and effect.get("withheld_evidence"):
                    interval = effects.get("verified_blocked_interval_utc_ns")
                elif (
                    event["fault_type"] in ("A04", "A06", "A08")
                    and effect.get("passed")
                    and finding["ioa"] in effect.get("suppressed_ioas", [])
                ):
                    interval = [effect["begin_utc_ns"], effect["end_utc_ns"]]
                if interval is not None and interval[0] <= finding["start_utc_ns"] < interval[1]:
                    expected[event["fault_event_id"]] = "verified_effect_onset_overlap"
        status = "associated" if len(expected) == 1 else "ambiguous" if expected else "unassociated"
        identity, basis = (
            next(iter(expected.items()))
            if len(expected) == 1
            else (None, "no_unique_verified_match")
        )
        checks["independent_evidence_association"] &= (
            relation["station_id"] == finding["station_id"]
            and relation["association_status"] == status
            and relation["fault_event_id"] == identity
            and relation["basis"] == basis
            and len(relation["candidate_event_ids"]) == len(expected)
            and set(relation["candidate_event_ids"]) == set(expected)
            and relation["exclusive_causation_claimed"] is False
        )
    return dict(
        checks=checks,
        passed=all(checks.values()),
        scope="finding_association_only_not_clock_protocol_or_observable_certification",
        formal_release_eligible=False,
    )
