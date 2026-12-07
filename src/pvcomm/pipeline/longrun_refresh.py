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
from pvcomm.pipeline.features import MASTER_TYPES, REQUIRED_IOAS, Observations, window_label
from pvcomm.pipeline.longrun_admission import production_plan, row_eligibility
from pvcomm.pipeline.longrun_features import (
    MODES,
    VERSION,
    FindingCursor,
    label_and_mask_window,
    verify_tables,
)
from pvcomm.pipeline.longrun_release import RetainedHashes, contained, require
from pvcomm.pipeline.observable import master_observable_rows


class RefreshContexts:
    """从主站账本重建历史索引缺失的依赖，不读取标签或重算数值特征。"""

    def __init__(self, root: Path, temporary: Path) -> None:
        self.db = Observations(temporary / "master-context.sqlite")
        self.stations = [
            s["station_id"] for s in read_json(root / "power_config.json")["protocol"]["stations"]
        ]
        self.previous: int | None = None
        self.cached: dict[str, Any] = {}
        try:
            run_id = read_json(root / "manifest.json")["run_id"]
            for row in master_observable_rows(root, run_id):
                if row["event_type"] in MASTER_TYPES:
                    self.db.insert(
                        "master",
                        row.get("station_id", ""),
                        max(row["available_at"], row["ts_event_utc_ns"]),
                        row,
                    )
            self.db.create_indexes()
            self.db.connection.commit()
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self.db.close()

    def at(self, end: int) -> dict[str, Any]:
        if self.previous is not None and end < self.previous:
            raise ValueError("refresh context windows must be forward")
        if end == self.previous:
            return self.cached
        dependencies = []
        for station in self.stations:
            command, confirmation = self.db.command_context(station, end)
            rows = [
                *(self.db.latest_point(station, ioa, end) for ioa in (*REQUIRED_IOAS, 1006)),
                self.db.maintenance(station, end, grace=False),
                self.db.maintenance(station, end, grace=True),
                command,
                confirmation,
            ]
            available = [
                max(row["available_at"], row.get("ts_event_utc_ns", 0))
                for row in rows
                if row is not None
            ]
            if available:
                if max(available) >= end:
                    raise ValueError("future refresh context")
                dependencies.append(
                    dict(station_id=station, start_utc_ns=min(available), end_utc_ns=end)
                )
        self.previous = end
        self.cached = dict(context_station_ids=self.stations, context_dependencies=dependencies)
        return self.cached


def refresh_longrun_features(
    root: Path, source: Path, joint: Path, destination: Path
) -> dict[str, Any]:
    """仅重建离线伴随文件；在线数值表与原始证据均保持不可变。

    历史索引缺失的跨窗口依赖从同一主站观测恢复，不提取流量或数值特征。
    业务 findings 和掩码可变，来源、规则、观测与有效区间必须一致。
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
        "requested_effective_interval_utc_ns",
        "injection_times_used_for_service_labels",
    ):
        require(service[key] == old_service[key], f"refresh service evidence changed: {key}")
    require(
        all(
            service["source_hashes"].get(path) == digest
            for path, digest in old_service["source_hashes"].items()
        ),
        "refresh retained service sources changed",
    )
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
    old_cursors = {
        station: FindingCursor([ServiceFinding.model_validate(r) for r in rows])
        for station, rows in old_service["findings"].items()
    }
    require(set(cursors) == set(old_cursors), "refresh business station coverage changed")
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
            temporary = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=stage)))
            contexts = stack.enter_context(closing(RefreshContexts(root, temporary)))
            require(set(contexts.stations) == set(cursors), "observation station coverage differs")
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
                    raw = window_label(old_cursors[station].window(left, right), left, right)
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
                    causal_index = dict(index, **contexts.at(right))
                    observable = {
                        key: label[key]
                        for key in (
                            "observable_at_end",
                            "observable_true_overlap_ratio",
                            "observable_unknown_overlap_ratio",
                        )
                    }
                    _, original_index = label_and_mask_window(
                        [],
                        list(old.masks),
                        causal_index,
                        observable,
                        start,
                        end,
                    )
                    require(
                        index["m2_input_mask_ids"] == original_index["m2_input_mask_ids"],
                        "retained peer context mask join differs",
                    )
                    label, index = label_and_mask_window(
                        cursors[station].window(left, right),
                        list(new.masks),
                        causal_index,
                        observable,
                        start,
                        end,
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
                added_mask_ids=sorted(set(new_masks) - set(old_masks)),
                changed_mask_ids=sorted(
                    k for k in set(old_masks) & set(new_masks) if old_masks[k] != new_masks[k]
                ),
                findings_changed=service["findings"] != old_service["findings"],
                context_dependencies_reconstructed=True,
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
