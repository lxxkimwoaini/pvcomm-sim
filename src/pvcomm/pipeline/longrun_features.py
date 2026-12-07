"""Causal multi-event feature export with independent Oracle joins after construction.

Clock-only development exports remain ineligible. Production run admission still
requires the separate aggregate release gate before use as a formal dataset.
"""

import hashlib
import importlib
import json
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack, closing
from itertools import zip_longest
from pathlib import Path
from typing import Any

from pvcomm.domain.feature_contract import RULE_PROXIES, RULE_PROXY_VERSION
from pvcomm.domain.labels import ServiceFinding
from pvcomm.domain.validity import JointValidityReview, ValidityMask, ValidityReview, window_reasons
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.features import FEATURES, Observations, observation_windows, window_label
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.pipeline.longrun_admission import production_plan, row_eligibility
from pvcomm.pipeline.longrun_validity import SCALES
from pvcomm.pipeline.observable import (
    ObservableRules,
    iter_observable_intervals,
    master_observable_rows,
)
from pvcomm.storage.hashing import file_sha256

VERSION = "v11-longrun-features-development-v1"
MODES = {
    **FEATURES,
    "M2-without-rule-proxies": tuple(k for k in FEATURES["M2"] if k not in RULE_PROXIES),
}


class FindingCursor:
    """Advance a station's measured findings once, retaining only window overlaps."""

    def __init__(self, findings: list[ServiceFinding]) -> None:
        self.source = iter(sorted(findings, key=lambda finding: finding.start_utc_ns))
        self.next = next(self.source, None)
        self.active: list[ServiceFinding] = []
        self.previous_start: int | None = None
        self.previous_end: int | None = None

    def window(self, start: int, end: int) -> list[ServiceFinding]:
        if (
            start >= end
            or self.previous_start is not None
            and start < self.previous_start
            or self.previous_end is not None
            and end < self.previous_end
        ):
            raise ValueError("finding cursor requires forward nonempty windows")
        self.previous_start = start
        self.previous_end = end
        while self.next is not None and self.next.start_utc_ns < end:
            self.active.append(self.next)
            self.next = next(self.source, None)
        self.active = [
            finding
            for finding in self.active
            if finding.end_utc_ns is None or finding.end_utc_ns > start
        ]
        return self.active


def verify_tables(stage: Path, parquet: Any, schemas: dict[str, Any], expected_rows: int) -> None:
    """Bounded readback of every vector, identity and causal index; no fitted values."""
    with ExitStack() as stack:
        files = {
            name: stack.enter_context(closing(parquet.ParquetFile(stage / f"{name}.parquet")))
            for name in schemas
        }
        for name, source in files.items():
            if source.schema_arrow != schemas[name] or source.metadata.num_rows != expected_rows:
                raise ValueError("long-run table schema or row count changed on readback")
        for batches in zip_longest(
            *(source.iter_batches(batch_size=512) for source in files.values())
        ):
            if any(batch is None for batch in batches):
                raise ValueError("long-run companion table ended before other modes")
            by_name = dict(zip(files, batches, strict=True))
            full = by_name["M2"]
            for name, batch in by_name.items():
                if not batch.column(0).equals(full.column(0)):
                    raise ValueError("long-run sample identities differ between modes")
                if name in MODES and not batch.equals(
                    full.select(batch.schema.names), check_metadata=False
                ):
                    raise ValueError("long-run mode is not an exact projection of full M2")
            for row in by_name["index"].to_pylist():
                latest = row["latest_input_available_at"]
                if latest is not None and latest >= row["window_end_utc_ns"]:
                    raise ValueError("future input found on feature index readback")


class ObservableTimeline:
    """Independent auxiliary labels, physically separate from the observation database."""

    def __init__(self, path: Path) -> None:
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA cache_size=-8192")
        self.connection.execute("PRAGMA temp_store=FILE")
        self.connection.execute(
            "CREATE TABLE intervals(station TEXT,start_ns INTEGER,end_ns INTEGER,state TEXT)"
        )

    def close(self) -> None:
        self.connection.close()

    def load(
        self,
        rows: Iterator[dict[str, Any]],
        destination: Path,
        stations: tuple[str, ...],
        start: int,
        end: int,
    ) -> str:
        previous = {station: start for station in stations}
        digest = hashlib.sha256()
        with destination.open("x", encoding="utf-8") as stream:
            for row in rows:
                station, left, right, state = (
                    row[k]
                    for k in ("station_id", "start_utc_ns", "end_utc_ns", "observable_anomaly")
                )
                if (
                    station not in previous
                    or left != previous[station]
                    or not left < right <= end
                    or state not in ("true", "false", "unknown")
                ):
                    raise ValueError(
                        "independent observable timeline is incomplete or not contiguous"
                    )
                if (
                    row["latest_input_available_at"] is not None
                    and row["latest_input_available_at"] >= row["evaluated_at_utc_ns"]
                ):
                    raise ValueError("future observable input")
                previous[station] = right
                raw = json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                stream.write(raw)
                digest.update(raw.encode())
                self.connection.execute(
                    "INSERT INTO intervals VALUES (?,?,?,?)", (station, left, right, state)
                )
        if any(value != end for value in previous.values()):
            raise ValueError("independent observable timeline omits an effective suffix")
        self.connection.execute(
            "CREATE INDEX cursor_intervals ON intervals(station,start_ns,end_ns)"
        )
        self.connection.commit()
        return digest.hexdigest()

    def window(self, station: str, start: int, end: int) -> dict[str, Any]:
        rows = self.connection.execute(
            "SELECT start_ns,end_ns,state FROM intervals "
            "WHERE station=? AND start_ns<? AND end_ns>? ORDER BY start_ns",
            (station, end, start),
        )
        totals = dict(true=0, false=0, unknown=0)
        cursor = start
        at_end = "unknown"
        for left, right, state in rows:
            if max(start, left) != cursor:
                raise ValueError("observable window crosses missing coverage")
            cursor = min(end, right)
            totals[state] += cursor - max(left, start)
            if left <= end - 1 < right:
                at_end = state
        if cursor != end:
            raise ValueError("observable window lacks coverage")
        return dict(
            observable_at_end=at_end,
            observable_true_overlap_ratio=totals["true"] / (end - start),
            observable_unknown_overlap_ratio=totals["unknown"] / (end - start),
        )


def label_and_mask_window(
    findings: list[ServiceFinding],
    masks: list[ValidityMask],
    index: dict[str, Any],
    observable: dict[str, Any],
    start: int,
    end: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Oracle join only after the feature vector is complete; never mutate findings."""
    left, right, station = (
        index[k] for k in ("window_start_utc_ns", "window_end_utc_ns", "station_id")
    )
    raw = window_label(findings, left, right)
    business_masks = window_reasons(masks, (station,), left, right, start, end)
    m2_masks = set(business_masks)
    for context in index["context_dependencies"]:
        m2_masks.update(
            window_reasons(
                masks,
                (context["station_id"],),
                left,
                right,
                start,
                end,
                context_intervals=[(context["start_utc_ns"], context["end_utc_ns"])],
            )
        )
    # All peer latest-state inputs use this window; no peer is presumed healthy.
    peers = tuple(index["context_station_ids"])
    if peers:
        m2_masks.update(window_reasons(masks, peers, left, right, start, end))
    label = dict(
        sample_id=index["sample_id"],
        service_label_status="uncertain" if business_masks else raw["label_status"],
        service_at_end=None if business_masks else raw["label_at_end"],
        service_any=None if business_masks else raw["label_any"],
        service_overlap_ratio=None if business_masks else raw["anomaly_overlap_ratio"],
        finding_ids=raw["finding_ids"],
        business_mask_ids=business_masks,
        **observable,
    )
    sample_index = {
        key: value
        for key, value in index.items()
        if key not in ("context_dependencies", "context_station_ids")
    }
    sample_index.update(
        m0_m1_input_mask_ids=business_masks,
        m2_input_mask_ids=sorted(m2_masks),
        evaluation_eligible=False,
    )
    return label, sample_index


def export_longrun_features(
    root: Path,
    layers_path: Path,
    validity_path: Path,
    rules_path: Path,
    destination: Path,
    scale: str,
) -> dict[str, Any]:
    if destination.exists():
        raise FileExistsError(f"long-run feature output exists: {destination}")
    if scale not in SCALES:
        raise ValueError("unregistered long-run feature scale")
    manifest = json.loads((root / "manifest.json").read_bytes())
    plan = production_plan(root)
    if plan is not None and plan.background.simulation.protocol.run_id != manifest["run_id"]:
        raise ValueError("production feature plan belongs to another run")
    layers = json.loads(layers_path.read_bytes())
    validity_document = json.loads(validity_path.read_bytes())
    validity: ValidityReview | JointValidityReview = (
        ValidityReview.model_validate(validity_document)
        if validity_document.get("validity_version") == "v11-validity-review-v1"
        else JointValidityReview.model_validate(validity_document)
    )
    rules = ObservableRules.model_validate_json(rules_path.read_bytes())
    eligible_run = (
        plan is not None
        and isinstance(validity, JointValidityReview)
        and validity.run_quality_eligible
    )
    eligible_counts = dict.fromkeys(MODES, 0)
    hashes = dict(
        layers=file_sha256(layers_path),
        validity=file_sha256(validity_path),
        rules=file_sha256(rules_path),
    )
    quality_artifacts: dict[str, Path] = {}
    quality_digests: dict[str, str] = {}
    if isinstance(validity, JointValidityReview):
        quality_digests = validity.quality_artifacts
        for relative, digest in validity.quality_artifacts.items():
            path = (validity_path.parent / relative).resolve()
            if (
                not path.is_relative_to(validity_path.parent.resolve())
                or file_sha256(path) != digest
            ):
                raise ValueError("joint quality evidence changed or escaped its directory")
            quality_artifacts[relative] = path
    if (
        layers["run_id"] != manifest["run_id"]
        or validity.run_id != manifest["run_id"]
        or validity.manifest_sha256 != file_sha256(root / "manifest.json")
        or validity.layer_report_sha256 != hashes["layers"]
        or layers["observable_rules_sha256"] != hashes["rules"]
    ):
        raise ValueError("long-run feature source identity or frozen rule integrity failed")
    service = layers["service_evidence"]
    if not (
        service["independent_service_audit"]["passed"] is True
        and service["injection_times_used_for_service_labels"] is False
        and layers["independent_association_audit"]["passed"] is True
    ):
        raise ValueError("independent multi-event service or association audit did not pass")
    if service["manifest_sha256"] != validity.manifest_sha256:
        raise ValueError("business and validity source manifests disagree")
    for relative, digest in service["source_hashes"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root.resolve()) or file_sha256(path) != digest:
            raise ValueError("long-run feature source changed")
    for source in validity.clock_review["sources"]:
        path = (root / source["path"]).resolve()
        if not path.is_relative_to(root.resolve()) or file_sha256(path) != source["sha256"]:
            raise ValueError("clock-mask source changed")
    primary = next(
        capture for capture in manifest["captures"] if capture["path"] == "raw/pcap/primary.pcap"
    )
    parsed = root / "parsed" / PARSER_VERSION
    summary = json.loads((parsed / "summary.json").read_bytes())
    if (
        summary["run_id"] != manifest["run_id"]
        or summary["parser_version"] != PARSER_VERSION
        or (
            summary.get("pcap_shards") != primary["shards"]
            if "shards" in primary
            else summary["pcap_sha256"] != primary["sha256"]
        )
    ):
        raise ValueError("retained primary parse identity disagrees with the capture manifest")
    input_paths = [
        root / "manifest.json",
        root / "power_config.json",
        parsed / "summary.json",
        *(parsed / f"{name}.jsonl" for name in ("packets", "iec104_apdu", "iec104_objects")),
        *sorted((root / "observed").glob("master_events*.jsonl")),
    ]
    input_hashes = {path.relative_to(root).as_posix(): file_sha256(path) for path in input_paths}
    findings = {
        station: [ServiceFinding.model_validate(r) for r in rows]
        for station, rows in service["findings"].items()
    }
    finding_cursors = {station: FindingCursor(rows) for station, rows in findings.items()}
    masks = list(validity.masks)
    start, end = validity.requested_effective_interval_utc_ns
    if service["requested_effective_interval_utc_ns"] != [start, end]:
        raise ValueError("feature validity interval differs from the service ledger")
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    schemas = {
        mode: pa.schema(
            [("sample_id", pa.string()), *((name, pa.float64()) for name in columns)],
            metadata={b"scope": mode.encode(), b"contract": VERSION.encode()},
        )
        for mode, columns in MODES.items()
    }
    schemas["labels"] = pa.schema(
        [
            ("sample_id", pa.string()),
            ("service_label_status", pa.string()),
            ("service_at_end", pa.int8()),
            ("service_any", pa.int8()),
            ("service_overlap_ratio", pa.float64()),
            ("finding_ids", pa.list_(pa.string())),
            ("business_mask_ids", pa.list_(pa.string())),
            ("observable_at_end", pa.string()),
            ("observable_true_overlap_ratio", pa.float64()),
            ("observable_unknown_overlap_ratio", pa.float64()),
        ],
        metadata={b"scope": b"Oracle_labels_only"},
    )
    schemas["rules"] = pa.schema(
        [("sample_id", pa.string()), ("business_rule", pa.int8())],
        metadata={b"scope": b"online_rule_baseline_not_model_input"},
    )
    schemas["index"] = pa.schema(
        [
            ("sample_id", pa.string()),
            ("run_id", pa.string()),
            ("station_id", pa.string()),
            ("window_start_utc_ns", pa.int64()),
            ("window_end_utc_ns", pa.int64()),
            ("scene_end_s", pa.float64()),
            ("latest_input_available_at", pa.int64()),
            ("m0_m1_input_mask_ids", pa.list_(pa.string())),
            ("m2_input_mask_ids", pa.list_(pa.string())),
            ("evaluation_eligible", pa.bool_()),
        ],
        metadata={b"scope": b"offline_sample_index_not_model_input"},
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".longrun-features-incomplete-", dir=destination.parent))
    count, masked, positive = 0, 0, 0
    try:
        with tempfile.TemporaryDirectory(prefix=".working-", dir=stage) as temporary:
            db = Observations(Path(temporary) / "observations.sqlite")
            timeline = ObservableTimeline(Path(temporary) / "labels.sqlite")
            try:
                record = dict(run_id=manifest["run_id"], scene_clock=manifest["scene_clock"])
                config = db.load(root, record)
                protocol = config["protocol"]
                record["duration_s"] = protocol["duration_s"]
                periods = {s["station_id"]: s["telemetry_period_s"] for s in protocol["stations"]}
                if set(periods) != set(findings):
                    raise ValueError("long-run business ledger omits a station")
                digest = timeline.load(
                    iter_observable_intervals(
                        master_observable_rows(root, manifest["run_id"]), periods, rules, start, end
                    ),
                    stage / "observable_intervals.jsonl",
                    tuple(periods),
                    start,
                    end,
                )
                if digest != layers["observable_timeline"]["canonical_timeline_sha256"]:
                    raise ValueError("independent observable full-axis digest changed")
                writers = {}
                buffers: dict[str, list[dict[str, Any]]] = {name: [] for name in schemas}
                try:
                    for name, schema in schemas.items():
                        writers[name] = pq.ParquetWriter(
                            stage / f"{name}.parquet", schema, compression="zstd"
                        )
                    window_s, step_s = SCALES[scale]
                    for feature, rule, index in observation_windows(
                        db,
                        record,
                        config,
                        window_s=window_s,
                        step_s=step_s,
                        include_context_dependencies=True,
                    ):
                        left, right, station = (
                            index[k]
                            for k in ("window_start_utc_ns", "window_end_utc_ns", "station_id")
                        )
                        if (
                            index["latest_input_available_at"] is not None
                            and index["latest_input_available_at"] >= right
                        ):
                            raise ValueError("future observation in long-run feature window")
                        # No Oracle-derived argument reaches observation_windows.
                        label, sample = label_and_mask_window(
                            finding_cursors[station].window(left, right),
                            masks,
                            index,
                            timeline.window(station, left, right),
                            start,
                            end,
                        )
                        if eligible_run:
                            eligibility = row_eligibility(sample, label)
                            sample["evaluation_eligible"] = eligibility["M2"]
                            for mode, admitted in eligibility.items():
                                eligible_counts[mode] += admitted
                        for mode, columns in MODES.items():
                            buffers[mode].append({k: feature[k] for k in ("sample_id", *columns)})
                        buffers["labels"].append(label)
                        buffers["rules"].append(rule)
                        buffers["index"].append(sample)
                        count += 1
                        masked += bool(sample["m2_input_mask_ids"])
                        positive += label["service_at_end"] == 1
                        if len(buffers["index"]) >= 512:
                            for name, schema in schemas.items():
                                writers[name].write_table(
                                    pa.Table.from_pylist(buffers[name], schema=schema)
                                )
                                buffers[name].clear()
                    for name, schema in schemas.items():
                        if buffers[name]:
                            writers[name].write_table(
                                pa.Table.from_pylist(buffers[name], schema=schema)
                            )
                finally:
                    for writer in writers.values():
                        writer.close()
            finally:
                db.close()
                timeline.close()
        for name, source in (
            ("observable_rules.json", rules_path),
            ("layers.json", layers_path),
            ("validity.json", validity_path),
        ):
            (stage / name).write_bytes(source.read_bytes())
        for name, key in (
            ("observable_rules.json", "rules"),
            ("layers.json", "layers"),
            ("validity.json", "validity"),
        ):
            if file_sha256(stage / name) != hashes[key]:
                raise ValueError("feature Oracle companion changed during export")
        for relative, source in quality_artifacts.items():
            target = stage / relative
            if target.exists():
                if file_sha256(target) != quality_digests[relative]:
                    raise ValueError("joint quality artifact conflicts with feature companions")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            if file_sha256(target) != quality_digests[relative]:
                raise ValueError("joint quality artifact changed during export")
        for relative, digest_at_start in input_hashes.items():
            if file_sha256(root / relative) != digest_at_start:
                raise ValueError("feature input changed during export")
        verify_tables(stage, pq, schemas, count)
        report = dict(
            feature_version=VERSION,
            run_id=manifest["run_id"],
            scale=scale,
            rows=count,
            m2_input_masked_rows=masked,
            provisional_business_positive_at_end=positive,
            mode_columns=MODES,
            excluded_rule_proxies=RULE_PROXIES,
            exclusion_version=RULE_PROXY_VERSION,
            exclusion_sha256=hashlib.sha256(
                json.dumps(list(RULE_PROXIES), separators=(",", ":")).encode()
            ).hexdigest(),
            source_sha256=hashes,
            observation_input_sha256=input_hashes,
            parsed_source_validation_status=(
                "joint_independent_protocol_QC_" + validity.protocol_coverage_status
                if isinstance(validity, JointValidityReview)
                else "retained_parse_identity_only_pending_complete_protocol_QC"
            ),
            manifest_sha256=validity.manifest_sha256,
            tables={name: file_sha256(stage / f"{name}.parquet") for name in schemas},
            observable_intervals_sha256=file_sha256(stage / "observable_intervals.jsonl"),
            full_observable_timeline_digest=digest,
            strict_availability_before_window_end=True,
            oracle_feature_columns=[],
            all_modes_share_sample_ids=True,
            exact_projection_and_causal_index_readback=True,
            protocol_quality_status=validity.protocol_coverage_status,
            physical_quality_status=validity.physical_quality_status,
            joint_quality_artifacts_sha256=validity.quality_artifacts
            if isinstance(validity, JointValidityReview)
            else {},
            split_status=(
                f"frozen_production_{plan.split}_pending_dataset_acceptance"
                if plan
                else "single_development_run_no_training_assignment"
            ),
            evaluation_eligible_rows=eligible_counts["M2"],
            evaluation_eligible_rows_by_mode=eligible_counts,
            formal_release_eligible=eligible_run and eligible_counts["M2"] > 0,
            engineering_gate_complete=False,
            **code_record(),
        )
        (stage / "report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        stage.rename(destination)
        return report
    except BaseException as exc:
        (stage / "error.json").write_text(
            json.dumps(dict(error_type=type(exc).__name__, error=str(exc))) + "\n", encoding="utf-8"
        )
        raise
