"""Generate contracts from Python; --check compares without writing files."""

import argparse
import json
from pathlib import Path

from pvcomm.config import FoundationConfig
from pvcomm.config.batch import BatchConfig
from pvcomm.config.dataset import DatasetPolicy
from pvcomm.config.faults import FaultScenarioConfig
from pvcomm.config.lab import V01Config
from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.longrun_plan import DraftPlanSpecification
from pvcomm.config.multisite import V03Config
from pvcomm.config.pairs import PairConfig
from pvcomm.config.power import V02Config
from pvcomm.config.scenes import ScenarioConfig
from pvcomm.config.similarity import CalibratedSimilarity, SimilarityPolicy
from pvcomm.config.weather import HistoricalInput
from pvcomm.domain.labels import EventLabel
from pvcomm.domain.validity import JointValidityReview, ValidityMask, ValidityReview
from pvcomm.pipeline.longrun_features import MODES as LONGRUN_MODES
from pvcomm.pipeline.master_records import MASTER_FIELDS, ONLINE
from pvcomm.pipeline.phase2 import TX_FIELDS
from pvcomm.power.trajectory import PhysicalConfig
from pvcomm.scenario.formal import Policy as FormalPolicy
from pvcomm.scenario.loopback_probe import ProbeConfig
from pvcomm.scenario.phase2 import LabPlan
from pvcomm.storage.parquet import APDU_FIELDS, EVENT_FIELDS, OBJECT_FIELDS, PACKET_FIELDS, REQUIRED
from pvcomm.storage.power_parquet import TABLES as POWER_TABLES
from pvcomm.storage.retention import RetentionPolicy
from pvcomm.web.app import create_app

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    contracts = {
        "v2-physical.schema.json": PhysicalConfig.model_json_schema(),
        "v2-probe.schema.json": ProbeConfig.model_json_schema(),
        "v2-lab.schema.json": LabPlan.model_json_schema(),
        "v2-formal.schema.json": FormalPolicy.model_json_schema(),
        "v2-records.contract.json": {
            "version": "2.0-records.1",
            "master_records.parquet": MASTER_FIELDS,
            "control_transactions.parquet": TX_FIELDS,
            "formal_additional_fields": {
                "evidence_track": ["real_closed_loop", "record_supplement"]
            },
            "online_allowlist": ONLINE,
            "availability": "available_at < decision_utc_ns",
            "primary_key": "record_id",
            "offline_only": "ground_truth/",
        },
        "foundation.schema.json": FoundationConfig.model_json_schema(),
        "v05-dataset.schema.json": DatasetPolicy.model_json_schema(),
        "v01-lab.schema.json": V01Config.model_json_schema(),
        "v11-longrun.schema.json": LongRunConfig.model_json_schema(),
        "v11-plan-request.schema.json": DraftPlanSpecification.model_json_schema(),
        "v11-validity-mask.schema.json": ValidityMask.model_json_schema(),
        "v11-validity-review.schema.json": ValidityReview.model_json_schema(),
        "v11-joint-validity.schema.json": JointValidityReview.model_json_schema(),
        "v11-longrun-features.contract.json": {
            "feature_version": "v11-longrun-features-development-v1",
            "scope": "single_run_admission_pending_aggregate_dataset_acceptance",
            "formal_release_eligible": "production + independent joint QC + evaluable rows",
            "legacy_development_eligibility": False,
            "production_split_status": "frozen_production_<split>_pending_dataset_acceptance",
            "aggregate_entrypoint": "pvcomm publish-longrun",
            "refresh": {
                "entrypoint": "pvcomm refresh-longrun-features",
                "mask_policy": "rejoin_changed_findings_and_masks_from_retained_causal_context",
                "numeric_tables": "immutable_same_filesystem_hardlinks",
                "original_outputs_modified": False,
                "report_lineage_fields": [
                    "source_directory",
                    "source_report_sha256",
                    "source_code_version",
                    "removed_mask_ids",
                    "added_mask_ids",
                    "changed_mask_ids",
                    "findings_changed",
                    "context_dependencies_reconstructed",
                    "numeric_features_recomputed",
                    "numeric_tables_hardlinked",
                ],
            },
            "release_overlay": {
                "path": "indexes/<member>/<scale>.parquet",
                "identity_fields": ["sample_id", "run_id", "split"],
                "mode_eligibility_fields": [f"eligible_{mode}" for mode in LONGRUN_MODES],
                "scope": "offline_partition_admission_not_model_input",
                "legacy_source_metadata_modified": False,
            },
            "mode_columns": LONGRUN_MODES,
            "identity_column": "sample_id",
            "scales": {"W10": [10, 1], "W30": [30, 1], "W60": [60, 5]},
            "label_fields": [
                "sample_id",
                "service_label_status",
                "service_at_end",
                "service_any",
                "service_overlap_ratio",
                "finding_ids",
                "business_mask_ids",
                "observable_at_end",
                "observable_true_overlap_ratio",
                "observable_unknown_overlap_ratio",
            ],
            "index_fields": [
                "sample_id",
                "run_id",
                "station_id",
                "window_start_utc_ns",
                "window_end_utc_ns",
                "scene_end_s",
                "latest_input_available_at",
                "m0_m1_input_mask_ids",
                "m2_input_mask_ids",
                "evaluation_eligible",
            ],
            "rule_fields": ["sample_id", "business_rule"],
            "availability": "available_at < window_end",
            "business_state": "at window_end - 1ns; interval union overlap on [start,end)",
            "observable_state": "independent complete master axis; true/false/unknown",
            "validity": (
                "preserve findings; mask business labels and feature dependencies separately"
            ),
        },
        "v11-power-stream.schema.json": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "V1.1 physical QC development report with complete external diagnostics",
            "type": "object",
            "additionalProperties": False,
            "required": [
                "qc_version",
                "run_id",
                "checks",
                "passed",
                "limitations",
                "diagnostics_artifact",
                "manifest_sha256",
                "formal_release_eligible",
                "engineering_gate_complete",
                "scope",
            ],
            "properties": {
                "qc_version": {"const": "v11-power-stream-v1"},
                "run_id": {"type": "string"},
                "checks": {"type": "object"},
                "passed": {"type": "boolean"},
                "limitations": {"type": "string"},
                "diagnostics_artifact": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["path", "sha256", "rows", "scope"],
                    "properties": {
                        "path": {"const": "feeder_diagnostics.jsonl"},
                        "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "rows": {"type": "integer", "minimum": 0},
                        "scope": {"const": "Oracle"},
                    },
                },
                "manifest_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                "formal_release_eligible": {"const": False},
                "engineering_gate_complete": {"const": False},
                "scope": {"const": "physical_qc_development_with_complete_streamed_diagnostics"},
            },
        },
        "v11-layer-association.schema.json": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "V1.1 development layer association; never a release authorization",
            "type": "object",
            "additionalProperties": False,
            "required": [
                "association_version",
                "run_id",
                "service_evidence",
                "mechanism_reviews",
                "finding_associations",
                "independent_association_audit",
                "events",
                "observable_timeline",
                "observable_rules_sha256",
                "observable_rules_version",
                "unassociated_positive_finding_ids",
                "scope",
                "formal_release_eligible",
                "engineering_gate_complete",
                "validity_masks_status",
            ],
            "properties": {
                "association_version": {"const": "v11-layer-association-v1"},
                "run_id": {"type": "string", "minLength": 1},
                "service_evidence": {"type": "object"},
                "independent_association_audit": {"type": "object"},
                "mechanism_reviews": {"type": "array", "items": {"type": "object"}},
                "finding_associations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": [
                            "finding_id",
                            "station_id",
                            "fault_event_id",
                            "candidate_event_ids",
                            "association_status",
                            "basis",
                            "exclusive_causation_claimed",
                        ],
                        "properties": {
                            "finding_id": {"type": "string"},
                            "station_id": {"enum": ["PV01", "PV02", "PV03"]},
                            "fault_event_id": {"type": ["string", "null"]},
                            "candidate_event_ids": {
                                "type": "array",
                                "uniqueItems": True,
                                "items": {"type": "string"},
                            },
                            "association_status": {
                                "enum": ["associated", "ambiguous", "unassociated"]
                            },
                            "basis": {
                                "enum": [
                                    "actual_task_transaction",
                                    "verified_effect_onset_overlap",
                                    "no_unique_verified_match",
                                ]
                            },
                            "exclusive_causation_claimed": {"const": False},
                        },
                    },
                },
                "events": {"type": "array", "items": {"type": "object"}},
                "observable_timeline": {
                    "type": "object",
                    "required": [
                        "full_master_timeline_evaluated",
                        "injection_identity_used_for_observable",
                    ],
                    "properties": {
                        "full_master_timeline_evaluated": {"const": True},
                        "injection_identity_used_for_observable": {"const": False},
                    },
                },
                "observable_rules_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                "observable_rules_version": {"const": "1.1-observable-rules.1"},
                "unassociated_positive_finding_ids": {
                    "type": "array",
                    "uniqueItems": True,
                    "items": {"type": "string"},
                },
                "scope": {"const": "offline_layer_association_development_diagnostic"},
                "formal_release_eligible": {"const": False},
                "engineering_gate_complete": {"const": False},
                "validity_masks_status": {"const": "not_evaluated"},
            },
        },
        "v02-power.schema.json": V02Config.model_json_schema(),
        "v03-multisite.schema.json": V03Config.model_json_schema(),
        "v04-scenario.schema.json": ScenarioConfig.model_json_schema(),
        "v04-batch.schema.json": BatchConfig.model_json_schema(),
        "v04-fault.schema.json": FaultScenarioConfig.model_json_schema(),
        "v04-pair.schema.json": PairConfig.model_json_schema(),
        "v04-label.schema.json": EventLabel.model_json_schema(),
        "v04-similarity.schema.json": SimilarityPolicy.model_json_schema(),
        "v04-similarity-calibration.schema.json": CalibratedSimilarity.model_json_schema(),
        "v04-weather-source.schema.json": HistoricalInput.model_json_schema(),
        "v04-retention.schema.json": RetentionPolicy.model_json_schema(),
        "openapi.json": create_app().openapi(),
        "v02-power-parquet.contract.json": {
            "schema_version": "0.2-power-evidence.2",
            "scope": "Oracle",
            "tables": {
                name: {
                    field: {"arrow_type": kind, "nullable": False} for field, kind in fields.items()
                }
                for name, fields in POWER_TABLES.items()
            },
        },
        "v01-parquet.contract.json": {
            "schema_version": "0.1-protocol-evidence",
            "timezone": "UTC",
            "utc_unit": "ns",
            "tables": {
                name: {
                    field: {"arrow_type": kind, "nullable": field not in REQUIRED}
                    for field, kind in fields.items()
                }
                for name, fields in (
                    ("packets", PACKET_FIELDS),
                    ("iec104_apdu", APDU_FIELDS),
                    ("iec104_objects", OBJECT_FIELDS),
                    ("endpoint_events", EVENT_FIELDS),
                )
            },
        },
    }
    for name, contract in contracts.items():
        path = ROOT / "schemas" / name
        content = json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                print(f"outdated contract: {path}")
                return 1
        elif not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
