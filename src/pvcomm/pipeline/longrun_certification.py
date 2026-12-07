"""Joint development QC with conservative, evidence-scoped event qualification.

No finding is rewritten and no dataset publication is authorized here. Global
quality failures cannot be localized using a fault schedule.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pvcomm.domain.labels import EvidenceRef
from pvcomm.domain.validity import JointValidityReview, ValidityMask
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.longrun_admission import production_plan
from pvcomm.pipeline.longrun_layers import evaluate_longrun_layers
from pvcomm.pipeline.longrun_validity import review_longrun_validity, validity_summaries
from pvcomm.qc.experiment import classify_quality
from pvcomm.qc.longrun_a01 import account_a01_quality
from pvcomm.qc.longrun_certification import audit_event_qualification
from pvcomm.qc.power import export_streamed_power
from pvcomm.storage.hashing import file_sha256

VERSION = "v11-validity-review-v2"


def quality_states(quality: dict[str, Any]) -> dict[str, Any]:
    integrity = quality["run_integrity"]
    checks = quality["data_quality"]["checks"]
    complete = checks["check_classification_complete"]["passed"] is True
    protocol = (
        complete
        and integrity["passed"] is True
        and all(
            r["passed"] is True for name, r in checks.items() if not name.startswith("physical/")
        )
    )
    physics = (
        complete
        and any(name.startswith("physical/") for name in checks)
        and all(r["passed"] is True for name, r in checks.items() if name.startswith("physical/"))
    )
    return dict(
        protocol_passed=protocol,
        physical_passed=physics,
        failed_integrity_checks=[k for k, v in integrity["checks"].items() if not v["passed"]],
        failed_data_quality_checks=[k for k, v in checks.items() if not v["passed"]],
        normal_regression_passed=quality["normal_regression"]["passed"],
        normal_regression_retained=True,
    )


def event_scope(review: dict[str, Any], start: int, end: int) -> tuple[int, int, bool]:
    interval = review.get("audited_window_utc_ns")
    if not (
        isinstance(interval, list)
        and len(interval) == 2
        and all(type(value) is int for value in interval)
        and start <= interval[0] < interval[1] <= end
    ):
        return start, end, False
    if review.get("reason") in (
        "event_journal_identity_or_clock_invalid",
        "event_evidence_inconsistent",
        "event_journal_missing",
        "admission_evidence_missing",
        "cross_event_admission",
        "admission_execution_mismatch",
        "admission_clock_mismatch",
        "admission_decision_invalid",
    ):
        return start, end, False
    return interval[0], interval[1], True


def qualify_events(
    layers: dict[str, Any], masks: list[ValidityMask], states: dict[str, Any]
) -> list[dict[str, Any]]:
    service = layers["service_evidence"]
    start, end = service["requested_effective_interval_utc_ns"]
    findings = {f["finding_id"]: f for rows in service["findings"].values() for f in rows}
    links = layers["finding_associations"]
    results = []
    for review in layers["mechanism_reviews"]:
        identity, station = review["fault_event_id"], review["station_id"]
        left, right, bounded = event_scope(review, start, end)
        own_links = [r for r in links if identity in r["candidate_event_ids"]]
        own = [findings[r["finding_id"]] for r in own_links if r["fault_event_id"] == identity]
        positive = [f for f in own if f["service_violation"] is True]
        overlapping = [
            f
            for f in service["findings"][station]
            if f["start_utc_ns"] < right and (f["end_utc_ns"] or end) > left
        ]
        reasons = []
        if not bounded:
            reasons.append("event_scope_not_locatable")
        masked = [
            mask.mask_id
            for mask in masks
            if station in mask.station_ids and mask.start_utc_ns < right and mask.end_utc_ns > left
        ]
        if masked:
            reasons.append("unknown_or_invalid_evidence_interval")
        if not states["protocol_passed"] or not states["physical_passed"]:
            reasons.append("independent_protocol_or_physical_quality_failed")
        if not (
            service["independent_service_audit"]["passed"] is True
            and layers["independent_association_audit"]["passed"] is True
        ):
            reasons.append("independent_business_or_association_audit_failed")
        if any(r["association_status"] != "associated" for r in own_links):
            reasons.append("ambiguous_event_association")
        if any(f["label_status"] != "valid" or f["service_violation"] is None for f in overlapping):
            reasons.append("uncertain_business_finding_in_audit_scope")
        if not positive and any(f["service_violation"] is True for f in overlapping):
            reasons.append("unattributed_business_violation_in_audit_scope")
        if review["fault_type"] in ("A02", "A05", "A06") and not any(
            f["kind"] == "command"
            and f["task_id"] == review.get("actual_command", {}).get("task_id")
            for f in own
        ):
            reasons.append("expected_command_finding_missing")
        phases = review.get("actual_phases", [])
        restored = any(r["event_type"] == "restore_verified" for r in phases)
        finished = any(r["event_type"] == "fault_finished" for r in phases)
        active = [r for r in phases if r["event_type"] == "fault_active"]
        if not (
            len(active) == 1
            and restored
            and finished
            and all(left <= r["ts_event_utc_ns"] < right for r in phases)
        ):
            reasons.append("actual_activation_or_recovery_incomplete")
        if review["event_qc_status"] == "not_executed":
            status = "not_executed"
        elif review["event_qc_status"] != "valid" or not review.get("mechanism_passed"):
            status = "invalid"
        elif any(f["recovery_censored"] for f in positive):
            status = "censored"
        elif reasons:
            status = "uncertain"
        else:
            status = "valid"
        if review.get("fault_applied") is not True and status == "valid":
            status = "uncertain"
            reasons.append("application_not_independently_proven")
        negative = status == "valid" and not positive
        results.append(
            dict(
                fault_event_id=identity,
                station_id=station,
                fault_type=review["fault_type"],
                event_qc_status=status,
                fault_applied=review.get("fault_applied"),
                service_violation=True if positive else False if negative else None,
                negative_event_certified=negative,
                evaluation_eligible=status == "valid",
                audit_interval_utc_ns=[left, right],
                audit_scope_bounded=bounded,
                finding_ids=[f["finding_id"] for f in own],
                positive_finding_ids=[f["finding_id"] for f in positive],
                mask_ids=masked,
                reasons=sorted(reasons),
                original_findings_modified=False,
                exclusive_causation_claimed=False,
            )
        )
    return results


def assemble_joint_validity(
    root: Path,
    layers: dict[str, Any],
    clock_review: dict[str, Any],
    quality: dict[str, Any],
    artifacts: dict[str, str],
) -> dict[str, Any]:
    """Pure report composition after independently executing every QC producer."""
    manifest = json.loads((root / "manifest.json").read_bytes())
    if not (
        manifest["run_id"] == layers["run_id"] == clock_review["run_id"] == quality["run_id"]
        and layers["service_evidence"]["run_id"] == manifest["run_id"]
        and clock_review["manifest_sha256"] == file_sha256(root / "manifest.json")
        and layers["service_evidence"]["manifest_sha256"] == clock_review["manifest_sha256"]
        and clock_review["requested_effective_interval_utc_ns"]
        == layers["service_evidence"]["requested_effective_interval_utc_ns"]
        and set(clock_review["station_timeline"]) == set(layers["service_evidence"]["findings"])
    ):
        raise ValueError("joint QC source identity disagrees")
    states = quality_states(quality)
    start, end = clock_review["requested_effective_interval_utc_ns"]
    stations = tuple(clock_review["station_timeline"])
    masks = [ValidityMask.model_validate(r) for r in clock_review["masks"]]
    reference = EvidenceRef(
        path="manifest.json",
        sha256=file_sha256(root / "manifest.json"),
        tier="Oracle",
        role="retrospective",
    )
    for name in ("protocol", "physical"):
        if not states[f"{name}_passed"]:
            masks.append(
                ValidityMask(
                    mask_id=f"quality:{name}",
                    station_ids=stations,
                    start_utc_ns=start,
                    end_utc_ns=end,
                    status="invalid",
                    reason=f"unlocalized_independent_{name}_quality_failure",
                    coordinate_basis="requested_effective_interval",
                    evidence=(reference,),
                )
            )
    if not (
        layers["service_evidence"]["independent_service_audit"]["passed"] is True
        and layers["independent_association_audit"]["passed"] is True
    ):
        masks.append(
            ValidityMask(
                mask_id="quality:business",
                station_ids=stations,
                start_utc_ns=start,
                end_utc_ns=end,
                status="uncertain",
                reason="unlocalized_independent_business_or_association_audit_failure",
                coordinate_basis="requested_effective_interval",
                evidence=(reference,),
            )
        )
    for event in qualify_events(layers, masks, states):
        missing_evidence = {
            "expected_command_finding_missing",
            "actual_activation_or_recovery_incomplete",
            "application_not_independently_proven",
            "ambiguous_event_association",
        }.intersection(event["reasons"])
        if (
            event["event_qc_status"] not in ("invalid", "not_executed", "censored")
            and event["audit_scope_bounded"]
            and not missing_evidence
        ):
            continue
        review = next(
            r for r in layers["mechanism_reviews"] if r["fault_event_id"] == event["fault_event_id"]
        )
        refs = tuple(
            EvidenceRef(path=path, sha256=digest, tier="Oracle", role="retrospective")
            for path, digest in review.get("source_hashes", {}).items()
        )
        left, right = event["audit_interval_utc_ns"]
        masks.append(
            ValidityMask(
                mask_id=f"event:{event['fault_event_id']}",
                station_ids=(event["station_id"],) if event["audit_scope_bounded"] else stations,
                start_utc_ns=left,
                end_utc_ns=right,
                status="censored" if event["event_qc_status"] == "censored" else "uncertain",
                reason="event_audit_scope_" + event["event_qc_status"],
                coordinate_basis="requested_effective_interval",
                evidence=refs or (reference,),
            )
        )
    events = qualify_events(layers, masks, states)
    audit = audit_event_qualification(layers, masks, states, events)
    report = dict(clock_review)
    report.update(
        validity_version=VERSION,
        protocol_coverage_status="passed" if states["protocol_passed"] else "failed",
        physical_quality_status="passed" if states["physical_passed"] else "failed",
        event_negative_certification_status="evaluated",
        scope="joint_quality_and_event_validity_development_not_formal_release",
        quality_artifacts=artifacts,
        quality_checks=states,
        event_reviews=events,
        independent_event_audit=audit,
        **validity_summaries(masks, stations, start, end),
    )
    joint = JointValidityReview.model_validate(report)
    if production_plan(root) is not None:
        report.update(
            scope="production_run_joint_quality_pending_dataset_acceptance",
            formal_release_eligible=joint.run_quality_eligible,
        )
    return JointValidityReview.model_validate(report).model_dump(mode="json")


def verify_retained_sources(root: Path, layers: dict[str, Any], base: dict[str, Any]) -> None:
    """Reject changed raw references after all independent QC passes have run."""
    refs = [layers["service_evidence"]["source_hashes"]]
    refs.extend(r.get("source_hashes", {}) for r in layers["mechanism_reviews"])
    refs.append({r["path"]: r["sha256"] for r in base["clock_review"]["sources"]})
    for group in refs:
        for relative, digest in group.items():
            EvidenceRef(path=relative, sha256=digest, tier="Oracle", role="retrospective")
            path = (root / relative).resolve()
            if not path.is_relative_to(root.resolve()) or file_sha256(path) != digest:
                raise ValueError("joint QC retained source changed or escaped its run")


def export_joint_validity(
    root: Path, rules: Path, destination: Path, *, retained: Path | None = None
) -> dict[str, Any]:
    if destination.exists():
        raise FileExistsError(f"joint QC output already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".joint-qc-incomplete-", dir=destination.parent))
    try:
        manifest_hash = file_sha256(root / "manifest.json")
        rules_hash = file_sha256(rules)
        if retained is None:
            physical = export_streamed_power(root, stage / "power")
        else:
            old = JointValidityReview.model_validate_json((retained / "validity.json").read_bytes())
            if old.manifest_sha256 != manifest_hash:
                raise ValueError("retained physical QC belongs to another manifest")
            for relative, digest in old.quality_artifacts.items():
                path = (retained / relative).resolve()
                if not path.is_relative_to(retained.resolve()) or file_sha256(path) != digest:
                    raise ValueError("retained joint QC artifact changed or escaped")
            old_layers = json.loads((retained / "layers.json").read_bytes())
            old_base = json.loads((retained / "clock-validity.json").read_bytes())
            verify_retained_sources(root, old_layers, old_base)
            if old_layers["observable_rules_sha256"] != rules_hash:
                raise ValueError("retained observable rules differ")
            for path in (retained / "power").rglob("*"):
                if path.is_file():
                    relative = path.relative_to(retained).as_posix()
                    if relative not in old.quality_artifacts:
                        raise ValueError("unhashed retained physical QC artifact")
                    target = stage / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.link(path, target)
            physical = json.loads((stage / "power/report.json").read_bytes())
        protocol = physical["checks"]["independent_protocol_evidence"]["evidence"]
        quality = classify_quality(protocol, physical)
        assessments: dict[str, Any] = {}
        layers = (
            evaluate_longrun_layers(root, rules, command_assessments=assessments)
            if retained is not None
            else evaluate_longrun_layers(root, rules)
        )
        if retained is not None:
            quality.update(
                command_assessments=assessments,
                evaluation_code_version=code_record()["code_version"],
                retained_physical_qc=dict(
                    directory=str(retained.resolve()),
                    report_sha256=file_sha256(retained / "power/report.json"),
                    recomputed=False,
                ),
            )
        account_a01_quality(root, layers, quality)
        base = review_longrun_validity(root, layers)
        if not (
            physical["manifest_sha256"] == base["manifest_sha256"] == manifest_hash
            and layers["observable_rules_sha256"] == file_sha256(rules) == rules_hash
        ):
            raise ValueError("joint QC manifest or observable rules changed during review")
        verify_retained_sources(root, layers, base)
        for name, report in (("quality", quality), ("layers", layers), ("clock-validity", base)):
            (stage / f"{name}.json").write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
        artifacts = {
            path.relative_to(stage).as_posix(): file_sha256(path)
            for path in stage.rglob("*")
            if path.is_file()
        }
        base["layer_report_sha256"] = artifacts["layers.json"]
        result = assemble_joint_validity(root, layers, base, quality, artifacts)
        (stage / "validity.json").write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        stage.rename(destination)
        return result
    except BaseException as exc:
        (stage / "error.json").write_text(
            json.dumps(
                dict(error_type=type(exc).__name__, error=str(exc), formal_release_eligible=False)
            )
            + "\n",
            encoding="utf-8",
        )
        raise
