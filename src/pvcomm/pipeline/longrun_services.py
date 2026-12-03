"""Full-axis service evidence for multi-event runs, independent of injection times."""

from pathlib import Path
from typing import Any

from pvcomm.config.power import power_document
from pvcomm.domain.labels import ServiceFinding
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.labels import LabelInputs, command_findings, reception_findings
from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.qc.longrun_events import assess_longrun_commands
from pvcomm.qc.longrun_services import audit_service_findings
from pvcomm.storage.evidence_index import EvidenceRecords
from pvcomm.storage.hashing import file_sha256

VERSION = "v11-service-evidence-v1"


def collect_service_findings(inputs: LabelInputs) -> dict[str, list[ServiceFinding]]:
    """No injection log, fault identity or schedule is read by this calculation."""
    result = {}
    for site in power_document(inputs.root / "power_config.json").protocol.stations:
        own = inputs.for_station(site.station_id)
        findings = command_findings(own, site.station_id)
        findings.extend(reception_findings(own, site.station_id, site.telemetry_period_s))
        # Legacy IDs are local to a station; the long-run ledger has run-wide keys.
        result[site.station_id] = [
            r.model_copy(update={"finding_id": f"{site.station_id}:{r.finding_id}"})
            for r in findings
        ]
    return result


def evaluate_longrun_services(root: Path) -> dict[str, Any]:
    with LongRunEvidence(root) as evidence:
        assessments = assess_longrun_commands(evidence)
        by_station = {}
        for site in evidence.plan.background.simulation.protocol.stations:
            by_station[site.station_id] = [
                assessments[r["event_id"]]
                for r in evidence.rows(0)
                .for_station(site.station_id, include_context=False)
                .for_types("master_command_sent")
            ]
        inputs = LabelInputs(
            root,
            evidence.manifest,
            evidence.rows(0),
            evidence.rows(1),
            evidence.rows(2),
            evidence.rows(3),
            dict(experiment_quality=dict(command_assessments=by_station)),
            root / "manifest.json",
            evidence.hashes,
            EvidenceRecords(evidence.index),
            evidence.index,
        )
        findings = collect_service_findings(inputs)
        audit = audit_service_findings(inputs, findings)
        lifecycle = list(
            evidence.rows(0).for_types("master_business_started", "master_business_finished")
        )
        beginning = next(
            r["available_at"] for r in lifecycle if r["event_type"] == "master_business_started"
        )
        ending = next(
            r["available_at"] for r in lifecycle if r["event_type"] == "master_business_finished"
        )
        origin = evidence.manifest["scene_clock"]["start_utc_ns"]
        protocol = evidence.plan.background.simulation.protocol
        return dict(
            label_version=VERSION,
            run_id=evidence.run_id,
            observed_business_interval_utc_ns=[beginning, ending],
            requested_effective_interval_utc_ns=[
                origin + protocol.warmup_s * 10**9,
                origin + protocol.duration_s * 10**9,
            ],
            full_business_timeline=True,
            findings={
                station: [r.model_dump(mode="json") for r in rows]
                for station, rows in findings.items()
            },
            finding_counts={
                station: dict(
                    total_findings=len(rows),
                    positive_findings=sum(r.service_violation is True for r in rows),
                    negative_findings=sum(r.service_violation is False for r in rows),
                    uncertain_findings=sum(r.service_violation is None for r in rows),
                )
                for station, rows in findings.items()
            },
            independent_service_audit=audit,
            source_hashes=evidence.hashes,
            manifest_sha256=file_sha256(root / "manifest.json"),
            injection_times_used_for_service_labels=False,
            observable_anomaly_status="separate_timeline_not_joined",
            event_attribution_status="not_evaluated",
            validity_masks_status="not_evaluated",
            protocol_quality_status="not_evaluated",
            clock_quality_status="not_evaluated",
            formal_release_eligible=False,
            engineering_gate_complete=False,
            **code_record(),
        )
