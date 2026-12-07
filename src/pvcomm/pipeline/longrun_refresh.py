"""Refresh QC-derived companions without recomputing retained observation vectors."""

import importlib
import os
import shutil
import tempfile
from contextlib import ExitStack, closing
from itertools import zip_longest
from pathlib import Path
from typing import Any

from pvcomm.domain.labels import ServiceFinding
from pvcomm.domain.validity import JointValidityReview, window_reasons
from pvcomm.pipeline.dataset import code_record, read_json, write_json
from pvcomm.pipeline.features import window_label
from pvcomm.pipeline.longrun_admission import production_plan, row_eligibility
from pvcomm.pipeline.longrun_features import MODES, VERSION, FindingCursor, verify_tables
from pvcomm.pipeline.longrun_release import RetainedHashes, contained, require


def refresh_longrun_features(
    root: Path, source: Path, joint: Path, destination: Path
) -> dict[str, Any]:
    """Remove resolved masks only; preserve all other local and peer-context reasons.

    Legacy indexes do not retain context dependency intervals. Therefore changed
    or added masks cannot safely be refreshed and require a complete export.
    Source evidence, findings, observable rules and the effective interval must
    remain identical. Output is a new atomic directory; originals stay intact.
    """
    if destination.exists():
        raise FileExistsError(f"refresh destination already exists: {destination}")
    hashes = RetainedHashes()
    report = read_json(source / "report.json")
    original_report_hash = hashes.verify(source / "report.json")
    old = JointValidityReview.model_validate_json((source / "validity.json").read_bytes())
    new = JointValidityReview.model_validate_json((joint / "validity.json").read_bytes())
    new_validity_hash = hashes.verify(joint / "validity.json")
    manifest_hash = hashes.verify(root / "manifest.json")
    manifest = read_json(root / "manifest.json")
    require(
        report["feature_version"] == VERSION
        and report["mode_columns"] == {k: list(v) for k, v in MODES.items()}
        and report["strict_availability_before_window_end"] is True
        and report["exact_projection_and_causal_index_readback"] is True
        and report["all_modes_share_sample_ids"] is True
        and report["oracle_feature_columns"] == [],
        "retained feature contract is not certified",
    )
    require(
        old.run_id == new.run_id == report["run_id"] == manifest["run_id"]
        and old.manifest_sha256 == new.manifest_sha256 == report["manifest_sha256"] == manifest_hash
        and old.requested_effective_interval_utc_ns == new.requested_effective_interval_utc_ns,
        "refresh source identity or effective interval changed",
    )
    require(new.run_quality_eligible, "new joint QC is not eligible")
    for directory, validity in ((source, old), (joint, new)):
        for relative, digest in validity.quality_artifacts.items():
            hashes.verify(contained(directory, relative), digest)
        hashes.verify(directory / "layers.json", validity.layer_report_sha256)
    require(
        report["joint_quality_artifacts_sha256"] == old.quality_artifacts,
        "retained feature QC differs",
    )
    for key, filename in (
        ("layers", "layers.json"),
        ("validity", "validity.json"),
        ("rules", "observable_rules.json"),
    ):
        hashes.verify(source / filename, report["source_sha256"][key])
    for relative, digest in report["observation_input_sha256"].items():
        hashes.verify(contained(root, relative), digest)
    layers, old_layers = read_json(joint / "layers.json"), read_json(source / "layers.json")
    service, old_service = layers["service_evidence"], old_layers["service_evidence"]
    for key in (
        "run_id",
        "manifest_sha256",
        "source_hashes",
        "findings",
        "requested_effective_interval_utc_ns",
        "injection_times_used_for_service_labels",
    ):
        require(service[key] == old_service[key], f"refresh service evidence changed: {key}")
    require(
        service["run_id"] == new.run_id
        and service["manifest_sha256"] == manifest_hash
        and service["requested_effective_interval_utc_ns"]
        == list(new.requested_effective_interval_utc_ns)
        and service["independent_service_audit"]["passed"] is True
        and service["injection_times_used_for_service_labels"] is False
        and layers["independent_association_audit"]["passed"] is True,
        "new independent service/association audit failed",
    )
    for relative, digest in service["source_hashes"].items():
        hashes.verify(contained(root, relative), digest)
    require(
        layers["observable_rules_sha256"]
        == old_layers["observable_rules_sha256"]
        == report["source_sha256"]["rules"]
        and layers["observable_timeline"] == old_layers["observable_timeline"]
        and layers["observable_timeline"]["canonical_timeline_sha256"]
        == report["full_observable_timeline_digest"],
        "refresh observable evidence changed",
    )
    for item in new.clock_review["sources"]:
        hashes.verify(contained(root, item["path"]), item["sha256"])
    old_masks = {m.mask_id: m for m in old.masks}
    new_masks = {m.mask_id: m for m in new.masks}
    require(
        len(old_masks) == len(old.masks) and len(new_masks) == len(new.masks),
        "duplicate validity mask",
    )
    require(
        all(old_masks.get(k) == v for k, v in new_masks.items()),
        "added or changed masks require complete feature export",
    )
    removed = set(old_masks) - set(new_masks)
    hashes.verify(source / "observable_intervals.jsonl", report["observable_intervals_sha256"])
    names = [*MODES, "rules", "labels", "index"]
    require(set(report["tables"]) == set(names), "missing retained feature companion")
    for name in names:
        hashes.verify(source / f"{name}.parquet", report["tables"][name])
    pa, pq = importlib.import_module("pyarrow"), importlib.import_module("pyarrow.parquet")
    plan = production_plan(root)
    require(
        plan is None or plan.background.simulation.protocol.run_id == new.run_id,
        "refresh production plan belongs to another run",
    )
    cursors = {
        station: FindingCursor([ServiceFinding.model_validate(r) for r in rows])
        for station, rows in service["findings"].items()
    }
    start, end = new.requested_effective_interval_utc_ns
    counts = dict.fromkeys(MODES, 0)
    count = masked = positive = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".longrun-refresh-incomplete-", dir=destination.parent))
    try:
        # Same-filesystem hard links share immutable vectors, rules and timeline.
        # EXDEV/permission errors remain explicit: never silently copy large files.
        for name in (*MODES, "rules"):
            os.link(source / f"{name}.parquet", stage / f"{name}.parquet")
        os.link(source / "observable_intervals.jsonl", stage / "observable_intervals.jsonl")
        with ExitStack() as stack:
            sources = {
                name: stack.enter_context(closing(pq.ParquetFile(source / f"{name}.parquet")))
                for name in names
            }
            schemas = {name: f.schema_arrow for name, f in sources.items()}
            require(
                all(f.metadata.num_rows == report["rows"] for f in sources.values()),
                "retained companion cardinality differs",
            )
            verify_tables(source, pq, schemas, report["rows"])
            writers = {
                name: stack.enter_context(
                    pq.ParquetWriter(stage / f"{name}.parquet", schemas[name], compression="zstd")
                )
                for name in ("labels", "index")
            }
            for batches in zip_longest(
                *(sources[name].iter_batches(batch_size=512) for name in ("index", "labels"))
            ):
                require(all(b is not None for b in batches), "unaligned retained companions")
                indexes, labels = (b.to_pylist() for b in batches)
                output: dict[str, list[dict[str, Any]]] = {"index": [], "labels": []}
                for index, label in zip(indexes, labels, strict=True):
                    left, right, station = (
                        index[k] for k in ("window_start_utc_ns", "window_end_utc_ns", "station_id")
                    )
                    require(
                        index["sample_id"] == label["sample_id"]
                        and index["run_id"] == new.run_id
                        and station in cursors,
                        "retained row identity changed",
                    )
                    expected = window_reasons(old.masks, (station,), left, right, start, end)
                    require(
                        label["business_mask_ids"] == expected
                        and index["m0_m1_input_mask_ids"] == expected,
                        "retained local mask join differs",
                    )
                    raw = window_label(cursors[station].window(left, right), left, right)
                    require(
                        label["finding_ids"] == raw["finding_ids"], "retained finding join differs"
                    )
                    require(
                        label["service_label_status"]
                        == ("uncertain" if expected else raw["label_status"])
                        and label["service_at_end"] == (None if expected else raw["label_at_end"])
                        and label["service_any"] == (None if expected else raw["label_any"])
                        and label["service_overlap_ratio"]
                        == (None if expected else raw["anomaly_overlap_ratio"]),
                        "retained labels differ from original evidence",
                    )
                    for key in ("m0_m1_input_mask_ids", "m2_input_mask_ids"):
                        require(
                            set(index[key])
                            <= {
                                *old_masks,
                                "insufficient_initial_history",
                                "outside_effective_run",
                            },
                            "unknown retained mask reason",
                        )
                        index[key] = sorted(set(index[key]) - removed)
                    local = window_reasons(new.masks, (station,), left, right, start, end)
                    require(
                        index["m0_m1_input_mask_ids"] == local, "refreshed local mask join differs"
                    )
                    label.update(
                        business_mask_ids=local,
                        service_label_status="uncertain" if local else raw["label_status"],
                        service_at_end=None if local else raw["label_at_end"],
                        service_any=None if local else raw["label_any"],
                        service_overlap_ratio=None if local else raw["anomaly_overlap_ratio"],
                    )
                    eligibility = (
                        row_eligibility(index, label) if plan else dict.fromkeys(MODES, False)
                    )
                    index["evaluation_eligible"] = eligibility["M2"]
                    for mode, admitted in eligibility.items():
                        counts[mode] += admitted
                    count += 1
                    masked += bool(index["m2_input_mask_ids"])
                    positive += label["service_at_end"] == 1
                    output["index"].append(index)
                    output["labels"].append(label)
                for name, rows in output.items():
                    writers[name].write_table(pa.Table.from_pylist(rows, schema=schemas[name]))
        for relative in new.quality_artifacts:
            target = contained(stage, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(contained(joint, relative), target)
            hashes.verify(target, new.quality_artifacts[relative])
        shutil.copyfile(joint / "validity.json", stage / "validity.json")
        shutil.copyfile(source / "observable_rules.json", stage / "observable_rules.json")
        hashes.verify(stage / "validity.json", new_validity_hash)
        hashes.verify(stage / "observable_rules.json", report["source_sha256"]["rules"])
        require(count == report["rows"], "refresh lost retained samples")
        verify_tables(stage, pq, schemas, count)
        report.update(
            source_sha256=dict(
                layers=new.layer_report_sha256,
                validity=new_validity_hash,
                rules=report["source_sha256"]["rules"],
            ),
            tables={name: hashes.verify(stage / f"{name}.parquet") for name in names},
            joint_quality_artifacts_sha256=new.quality_artifacts,
            protocol_quality_status=new.protocol_coverage_status,
            physical_quality_status=new.physical_quality_status,
            parsed_source_validation_status="joint_independent_protocol_QC_"
            + new.protocol_coverage_status,
            m2_input_masked_rows=masked,
            provisional_business_positive_at_end=positive,
            evaluation_eligible_rows=counts["M2"],
            evaluation_eligible_rows_by_mode=counts,
            formal_release_eligible=bool(plan and counts["M2"] > 0),
            split_status=f"frozen_production_{plan.split}_pending_dataset_acceptance"
            if plan
            else report["split_status"],
            refresh=dict(
                source_directory=str(source.resolve()),
                source_report_sha256=original_report_hash,
                source_code_version=report["code_version"],
                removed_mask_ids=sorted(removed),
                numeric_features_recomputed=False,
                numeric_tables_hardlinked=True,
            ),
            **code_record(),
        )
        hashes.references()  # Recheck every hashed input before atomic publication.
        write_json(stage / "report.json", report)
        stage.rename(destination)
        return report
    except BaseException as exc:
        write_json(stage / "error.json", dict(error_type=type(exc).__name__, error=str(exc)))
        raise
