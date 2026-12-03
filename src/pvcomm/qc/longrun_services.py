"""Independent full-timeline business finding audit; no fault schedule or producer call."""

from typing import Any

from pvcomm.config.power import power_document
from pvcomm.domain.labels import ServiceFinding
from pvcomm.pipeline.labels import LabelInputs
from pvcomm.qc.labels import audit_command_finding, expected_freshness
from pvcomm.storage.evidence_index import EvidenceRows


def audit_service_findings(
    inputs: LabelInputs, findings: dict[str, list[ServiceFinding]]
) -> dict[str, Any]:
    sites = power_document(inputs.root / "power_config.json").protocol.stations
    checks = dict(
        station_coverage=set(findings) == {s.station_id for s in sites},
        unique_finding_identity=True,
        evidence_references=True,
        required_evidence_coverage=True,
        online_causality=True,
        command_evidence=True,
        freshness_evidence=True,
    )
    identities: list[str] = []
    for site in sites:
        own = inputs.for_station(site.station_id)
        rows = findings.get(site.station_id, [])
        identities.extend(r.finding_id for r in rows)
        checks["station_coverage"] &= all(r.station_id == site.station_id for r in rows)
        master = (
            own.master.for_types("master_command_sent")
            if isinstance(own.master, EvidenceRows)
            else own.master
        )
        tasks = [
            r["task_id"]
            for r in master
            if r["event_type"] == "master_command_sent" and r.get("station_id") == site.station_id
        ]
        commands = [r for r in rows if r.kind == "command"]
        checks["command_evidence"] &= (
            len(commands) == len(tasks)
            and {r.task_id for r in commands} == set(tasks)
            and all(audit_command_finding(own, r) for r in commands)
        )
        stale = [r for r in rows if r.kind == "reception_freshness"]
        actual = {(r.ioa, r.start_utc_ns, r.end_utc_ns) for r in stale}
        checks["freshness_evidence"] &= (
            actual == expected_freshness(own, site.station_id, site.telemetry_period_s)
            and len(stale) == len(actual)
            and all(
                r.label_status == "valid"
                and r.service_violation is True
                and r.observable_at_utc_ns == r.start_utc_ns
                for r in stale
            )
        )
        for finding in rows:
            online = [
                inputs.records[r.record_id][1]
                for r in finding.evidence
                if r.role == "online" and r.record_id is not None and r.record_id in inputs.records
            ]
            checks["required_evidence_coverage"] &= any(
                r.get("station_id") == site.station_id
                and r.get("task_id") == finding.task_id
                and r["event_type"] == "master_command_sent"
                if finding.kind == "command"
                else r["event_type"] == "master_business_started"
                or (
                    r["event_type"] == "master_observed_point"
                    and r.get("station_id") == site.station_id
                    and r.get("ioa") == finding.ioa
                    and r.get("quality_valid") is True
                    and r.get("value") is not None
                )
                for r in online
                if "event_type" in r
            )
            checks["evidence_references"] &= bool(finding.evidence)
            checks["evidence_references"] &= len(
                {(r.path, r.record_id, r.role) for r in finding.evidence}
            ) == len(finding.evidence)
            for ref in finding.evidence:
                actual_record = inputs.records.get(ref.record_id or "")
                checks["evidence_references"] &= (
                    actual_record is not None
                    and actual_record[0] == ref.path
                    and inputs.hashes.get(ref.path) == ref.sha256
                    and actual_record[1].get("available_at") == ref.available_at
                    and ref.tier
                    == (
                        "M2"
                        if ref.path.startswith("observed/")
                        else "M1"
                        if ref.path.startswith("parsed/")
                        else "Oracle"
                    )
                )
                if ref.role == "online" and finding.service_violation:
                    checks["online_causality"] &= (
                        ref.tier != "Oracle"
                        and ref.available_at is not None
                        and finding.observable_at_utc_ns is not None
                        and ref.available_at <= finding.observable_at_utc_ns
                    )
            if finding.kind == "reception_freshness":
                end = finding.end_utc_ns
                received = False
                if end is not None:
                    observations = (
                        own.master.time_window(
                            inputs.manifest["run_id"], "available_at", end, end + 1
                        )
                        if isinstance(own.master, EvidenceRows)
                        else own.master
                    )
                    received = any(
                        r["event_type"] == "master_observed_point"
                        and r.get("station_id") == site.station_id
                        and r.get("ioa") == finding.ioa
                        and r.get("quality_valid") is True
                        and r.get("value") is not None
                        and r["available_at"] == end
                        for r in observations
                    )
                checks["freshness_evidence"] &= finding.recovery_utc_ns == (
                    end if received else None
                ) and finding.recovery_censored == (not received)
    checks["unique_finding_identity"] = len(identities) == len(set(identities))
    return dict(
        checks=checks,
        passed=all(checks.values()),
        scope="service_constraints_and_references_only",
        protocol_quality_status="not_evaluated",
        clock_quality_status="not_evaluated",
        formal_release_eligible=False,
    )
