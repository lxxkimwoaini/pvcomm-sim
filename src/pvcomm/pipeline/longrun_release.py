"""Assemble V1.1 releases from retained QC and Arrow, without parsing or extraction.

Large immutable tables stay in their original locations. A release contains hashed
references plus new, small partition/admission indexes; legacy false admission bits
are preserved as evidence and are never used as a substitute for this acceptance.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import tempfile
from collections import Counter
from contextlib import ExitStack, closing
from itertools import zip_longest
from pathlib import Path
from typing import Any

from pvcomm.capture.artifacts import capture_members
from pvcomm.config.longrun import LongRunConfig, load_longrun
from pvcomm.config.scenes import canonical_hash
from pvcomm.domain.labels import ServiceFinding
from pvcomm.domain.validity import JointValidityReview, window_reasons
from pvcomm.pipeline.dataset import code_record, grouping_keys, read_json, write_json
from pvcomm.pipeline.features import window_label
from pvcomm.pipeline.longrun_admission import row_eligibility
from pvcomm.pipeline.longrun_certification import quality_states
from pvcomm.pipeline.longrun_features import MODES, FindingCursor
from pvcomm.pipeline.longrun_plan_audit import FAULTS, STATIONS, review_plan_set
from pvcomm.pipeline.longrun_validity import SCALES
from pvcomm.qc.longrun_certification import audit_event_qualification
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import (
    APDU_FIELDS,
    EVENT_FIELDS,
    OBJECT_FIELDS,
    PACKET_FIELDS,
    arrow_schema,
)
from pvcomm.storage.parquet import VERSION as PROTOCOL_ARROW
from pvcomm.storage.power_parquet import TABLES as POWER_TABLES
from pvcomm.storage.power_parquet import VERSION as POWER_ARROW
from pvcomm.storage.power_parquet import schema as power_schema

VERSION = "v11-aggregate-release-v1"
NS = 10**9


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def contained(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    require(
        not Path(relative).is_absolute() and path.is_relative_to(root.resolve()),
        f"unsafe artifact path: {relative}",
    )
    return path


class RetainedHashes:
    """Hash each shared source once, reject changes during release assembly."""

    def __init__(self) -> None:
        self.files: dict[Path, tuple[str, int, int]] = {}

    def verify(self, path: Path, expected: str | None = None) -> str:
        path = path.resolve()
        stat = path.stat()
        if path not in self.files:
            digest = file_sha256(path)
            after = path.stat()
            require(
                (stat.st_size, stat.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                f"artifact changed while hashing: {path}",
            )
            self.files[path] = (digest, stat.st_size, stat.st_mtime_ns)
        digest, size, modified = self.files[path]
        require(
            (size, modified) == (stat.st_size, stat.st_mtime_ns),
            f"artifact changed during publication: {path}",
        )
        require(expected is None or digest == expected, f"SHA256 mismatch: {path}")
        return digest

    def references(self) -> list[dict[str, Any]]:
        for path, (digest, _, _) in self.files.items():
            self.verify(path, digest)
        return [
            dict(path=str(p), sha256=h, bytes=size)
            for p, (h, size, _) in sorted(self.files.items())
        ]


def frozen_plans(
    freeze_path: Path,
    planning_review: Path,
    hashes: RetainedHashes,
) -> tuple[dict[str, Any], dict[str, LongRunConfig], dict[str, dict[str, Any]]]:
    freeze = read_json(freeze_path)
    hashes.verify(freeze_path)
    original = Path(freeze["original_freeze"])
    hashes.verify(original, freeze["original_freeze_sha256"])
    original_document = read_json(original)
    review_hash = hashes.verify(planning_review)
    # Historical operational freezes used different containers for the file map.
    # The exact digest must still be present in that immutable original record.
    require(
        review_hash in json.dumps(original_document), "planning review is not in original freeze"
    )
    review = read_json(planning_review)
    require(
        review["static_plan_passed"] is True and not review["issues"], "frozen plan audit failed"
    )
    plans, timelines = {}, {}
    for member in review["members"]:
        name = member["name"]
        require(name not in plans, "duplicate frozen plan member")
        for relative, digest in member["files"].items():
            hashes.verify(contained(planning_review.parent, relative), digest)
        require(
            all(
                f"{name}-{suffix}.json" in member["files"]
                for suffix in ("plan", "forecast", "timeline")
            ),
            "incomplete frozen plan evidence",
        )
        plans[name] = load_longrun(planning_review.parent / f"{name}-plan.json")
        timelines[name] = read_json(planning_review.parent / f"{name}-timeline.json")
    require(
        set(plans) == {*(f"A{i}" for i in range(1, 8)), "B"},
        "A/B freeze must contain all eight plans",
    )
    static = review_plan_set(list(plans.values()), list(timelines.values()), set())
    require(static["static_plan_passed"], f"frozen plan recheck failed: {static['issues']}")
    require(freeze.get("code_dirty") is False, "production source was not frozen cleanly")
    for filename, digest in freeze.get("execution_hashes", {}).items():
        if Path(filename).name in (
            "v11-observable-anomaly-rules.json",
            "weather.json",
            "source.json",
        ):
            hashes.verify(Path(filename), digest)
    approval = freeze.get("approval", {})
    require(
        approval.get("coverage_combinations") == 18
        and approval.get("A01_real_chain_accepted") is True
        and approval.get("QC_and_scientific_thresholds_unchanged") is True,
        "missing accepted real protocol engineering gate",
    )
    return freeze, plans, timelines


def leakage_check(plans: dict[str, LongRunConfig]) -> dict[str, Any]:
    owners: dict[str, str] = {}
    for name, plan in plans.items():
        config = plan.background.simulation.model_dump(mode="json")
        keys = grouping_keys(config, plan.background.model_dump(mode="json"))
        cloud = config["cloud_field"]["correlated"]["seed"]
        keys.extend((f"cloud:{cloud}", f"seed:{config['protocol']['seed']}"))
        for key in keys:
            require(key not in owners, f"source leakage: {key}: {owners.get(key)} / {name}")
            owners[key] = name
    return dict(passed=True, groups=owners, scope="all_frozen_A_and_B_before_windows")


def verify_member(
    worker: dict[str, Any],
    plan: LongRunConfig,
    directory: Path,
    hashes: RetainedHashes,
    source_version: str,
) -> dict[str, Any]:
    root = Path(worker["run_dir"])
    manifest = read_json(root / "manifest.json")
    hashes.verify(root / "manifest.json")
    require(
        manifest["status"] == "completed" and not manifest.get("cleanup_errors"),
        "incomplete run or failed cleanup",
    )
    require(
        manifest["code_version"] == source_version and manifest["code_dirty"] is False,
        "collector differs from production freeze",
    )
    require(
        manifest["capture_topology"] == "isolated_master_P0_and_RTU_P1",
        "missing real endpoint topology",
    )
    require(
        manifest["run_id"] == worker["run_id"] == plan.background.simulation.protocol.run_id,
        "cross-run production identity",
    )
    effective = root / "truth/longrun/effective.json"
    require(
        LongRunConfig.model_validate_json(effective.read_bytes()) == plan,
        "run differs from frozen plan",
    )
    require(
        read_json(root / "power_config.json") == plan.background.simulation.model_dump(mode="json"),
        "physical configuration differs from frozen plan",
    )
    hashes.verify(effective)
    hashes.verify(root / "power_config.json")
    contract = manifest["longrun_contract"]
    require(
        contract["effective_sha256"] == canonical_hash(read_json(effective)),
        "effective plan is not bound to collector manifest",
    )
    hashes.verify(root / "truth/longrun/source.yaml", contract["source_sha256"])
    hashes.verify(root / "truth/longrun/execution.json", contract["execution_sha256"])
    require(
        load_longrun(root / "truth/longrun/source.yaml") == plan, "retained source plan differs"
    )
    hashes.verify(Path(worker["plan"]), worker["plan_sha256"])
    require(load_longrun(Path(worker["plan"])) == plan, "worker plan differs from original freeze")
    for capture in manifest["captures"]:
        for path, digest in capture_members(root, capture):
            hashes.verify(path, digest)
    verify_retained_arrow(root, hashes)
    joint = directory / "joint"
    validity = JointValidityReview.model_validate_json((joint / "validity.json").read_bytes())
    hashes.verify(joint / "validity.json")
    require(
        validity.run_id == manifest["run_id"]
        and validity.manifest_sha256 == hashes.verify(root / "manifest.json"),
        "stale QC manifest",
    )
    for relative, digest in validity.quality_artifacts.items():
        hashes.verify(contained(joint, relative), digest)
    quality, layers = read_json(joint / "quality.json"), read_json(joint / "layers.json")
    states = quality_states(quality)
    require(
        states == validity.quality_checks and validity.run_quality_eligible,
        "joint protocol/physics/clock QC failed",
    )
    require(validity.layer_report_sha256 == hashes.verify(joint / "layers.json"), "stale layers")
    service = layers["service_evidence"]
    require(
        service["independent_service_audit"]["passed"] is True
        and service["injection_times_used_for_service_labels"] is False
        and layers["independent_association_audit"]["passed"] is True,
        "independent label audit failed",
    )
    audit = audit_event_qualification(
        layers, list(validity.masks), states, list(validity.event_reviews)
    )
    require(audit["passed"] is True, "independent event recheck failed")
    refs = [
        service["source_hashes"],
        *[r.get("source_hashes", {}) for r in layers["mechanism_reviews"]],
    ]
    refs.append({r["path"]: r["sha256"] for r in validity.clock_review["sources"]})
    for group in refs:
        for relative, digest in group.items():
            hashes.verify(contained(root, relative), digest)
    events = {r["fault_event_id"]: r for r in validity.event_reviews}
    require(
        set(events) == {e.fault.event_id for e in plan.events},
        "QC events differ from frozen injections",
    )
    for event in plan.events:
        actual = events[event.fault.event_id]
        require(
            actual["fault_type"] == event.fault.fault_type
            and actual["station_id"] in plan.single_event(event).target_stations(),
            "event station/type mismatch",
        )
    start = (
        manifest["scene_clock"]["start_utc_ns"] + plan.background.simulation.protocol.warmup_s * NS
    )
    require(
        list(validity.requested_effective_interval_utc_ns)
        == [start, start + plan.effective_duration_s * NS],
        "effective duration/continuity differs from frozen plan",
    )
    schedule_path = directory / "schedule/report.json"
    schedule = read_json(schedule_path)
    hashes.verify(schedule_path)
    require(
        schedule["run_id"] == manifest["run_id"] and schedule["configuration_integrity"] is True,
        "schedule source integrity failed",
    )
    require(schedule["experiment_quality"] == quality, "schedule used different joint QC")
    require(
        schedule["normal_controls"]["passed"] is True
        and schedule["normal_controls"]["local_negative_confirmations"]["passed"] is True,
        "normal controls or legal negative confirmation failed",
    )
    require(
        all(r["passed"] is True for r in schedule["telemetry_and_initial_interrogation"].values())
        and all(r["passed"] is True for r in schedule["normal_context"].values()),
        "normal context/telemetry failed",
    )
    result = read_json(directory / "result.json")
    hashes.verify(directory / "result.json")
    require(
        result["passed"] is True and result["run_dir"] == str(root),
        "member postprocessing incomplete or failed",
    )
    require(
        result["code_version"] == source_version,
        "postprocessor source differs from collector freeze",
    )
    require(
        result["checks"] and all(v is True for v in result["checks"].values()),
        "member acceptance checks failed",
    )
    return dict(
        root=root,
        manifest=manifest,
        validity=validity,
        layers=layers,
        schedule=schedule,
        result=result,
    )


def verify_retained_arrow(root: Path, hashes: RetainedHashes) -> None:
    """Verify existing export hashes/schemas/footers, never reconstruct table rows."""
    pq = importlib.import_module("pyarrow.parquet")
    protocol = {
        "packets": arrow_schema(PACKET_FIELDS, "M1_primary"),
        "iec104_apdu": arrow_schema(APDU_FIELDS, "M1_primary"),
        "iec104_objects": arrow_schema(OBJECT_FIELDS, "M1_primary"),
        "master_events": arrow_schema(EVENT_FIELDS, "M2"),
        "terminal_events": arrow_schema(EVENT_FIELDS, "Oracle"),
        "electrical_state": arrow_schema(EVENT_FIELDS, "Oracle"),
    }
    power = {name: power_schema(fields) for name, fields in POWER_TABLES.items()}
    for version, contracts, source_key in (
        (PROTOCOL_ARROW, protocol, "source_sha256"),
        (POWER_ARROW, power, "sources"),
    ):
        directory = root / "parsed" / version
        manifest = read_json(directory / "manifest.json")
        hashes.verify(directory / "manifest.json")
        require(
            set(manifest["tables"]) == set(contracts) and manifest[source_key],
            "incomplete retained protocol/power Arrow export",
        )
        for relative, digest in manifest[source_key].items():
            hashes.verify(contained(root, relative), digest)
        for name, contract in contracts.items():
            path = directory / f"{name}.parquet"
            entry = manifest["tables"][name]
            hashes.verify(path, entry["sha256"])
            with closing(pq.ParquetFile(path)) as source:
                require(
                    source.schema_arrow == contract
                    and source.metadata.num_rows == entry["rows"]
                    and entry["rows"] > 0,
                    "retained Arrow schema/cardinality mismatch",
                )


def normal_business(
    plan: LongRunConfig,
    timeline: dict[str, Any],
    schedule: dict[str, Any],
) -> list[dict[str, Any]]:
    """Count unique actual normal transactions against frozen physical qualifications."""
    details = {t["schedule_id"]: t for t in schedule["scheduled_business"]["tasks"]}
    require(
        len(details) == len(schedule["scheduled_business"]["tasks"]), "duplicate schedule audit"
    )
    maintenance = schedule["authorized_maintenance"]
    entries = maintenance.get("events", maintenance["stations"])
    rows = []
    for station in STATIONS:
        static = next(r for r in timeline["stations"] if r["station_id"] == station)
        actual = schedule["normal_controls"]["stations"][station]
        tasks = {t["schedule_id"]: t for t in actual["tasks"]}
        require(len(tasks) == len(actual["tasks"]), "duplicate normal transaction")
        normal = [
            identifier
            for identifier in static["qualifying_normal_control_ids"]
            if identifier in tasks
            and tasks[identifier]["passed"] is True
            and tasks[identifier]["sent"] == 1
        ]
        require(
            len(normal) == len(static["qualifying_normal_control_ids"]),
            "qualifying normal control failed/missing",
        )
        recovered = []
        for identifier in static["normal_maintenance_ids"]:
            matching = [
                r
                for r in entries.values()
                if r.get("station_id") == station and r.get("maintenance_id") == identifier
            ]
            require(
                len(matching) == 1
                and matching[0]["passed"] is True
                and matching[0]["business_recovered_within_deadline"] is True,
                f"normal maintenance failed: {station}/{identifier}",
            )
            recovered.append(identifier)
        gi = [
            identifier
            for identifier in static["normal_gi_ids"]
            if identifier in details and details[identifier]["passed"] is True
        ]
        require(len(gi) == len(static["normal_gi_ids"]), "normal GI failed/missing")
        negative = static["predicted_legal_rejection_ids"]
        require(
            all(
                identifier in details and details[identifier]["passed"] is True
                for identifier in negative
            ),
            "legal rejection failed/missing",
        )
        control_details = []
        planned_tasks = {t.schedule_id: t for t in plan.background.expanded_schedule()}
        for identifier in normal:
            task = planned_tasks[identifier]
            require(
                identifier in details and details[identifier]["passed"] is True,
                "normal transaction lacks independent schedule evidence",
            )
            control_details.append(
                dict(
                    schedule_id=identifier,
                    scheduled_at_s=task.at_s,
                    targets_kw=getattr(task, "targets_kw", {}),
                    actual_audit=details[identifier],
                )
            )
        rows.append(
            dict(
                split=plan.split,
                station_id=station,
                normal_controls=len(normal),
                normal_control_ids=normal,
                normal_control_details=control_details,
                associated_controls=len(static["associated_control_ids"]),
                normal_maintenance=len(recovered),
                normal_maintenance_ids=recovered,
                a08=sum(
                    e.fault.fault_type == "A08"
                    and station in plan.single_event(e).target_stations()
                    for e in plan.events
                ),
                normal_gi=len(gi),
                legal_rejections=len(negative),
            )
        )
    return rows


def coverage_table(
    plans: dict[str, LongRunConfig],
    bundles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    planned: Counter[tuple[str, str, str, str]] = Counter()
    positives: Counter[tuple[str, str, str]] = Counter()
    for name, plan in plans.items():
        reviews = {r["fault_event_id"]: r for r in bundles[name]["validity"].event_reviews}
        for event in plan.events:
            actual = reviews[event.fault.event_id]
            for station in plan.single_event(event).target_stations():
                planned[(plan.split, station, event.fault.fault_type, event.profile)] += 1
                if (
                    actual["event_qc_status"] == "valid"
                    and actual["evaluation_eligible"] is True
                    and actual["service_violation"] is True
                    and actual["positive_finding_ids"]
                ):
                    positives[(plan.split, station, event.fault.fault_type)] += 1
    rows = []
    repeats = dict(train=3, validation=1, test=2, supplementary_test=6)
    for split in sorted({p.split for p in plans.values()}):
        for station in STATIONS:
            for fault in FAULTS:
                coverage = planned[(split, station, fault, "coverage")]
                degradation = planned[(split, station, fault, "degradation")]
                expected = (
                    (3 if split == "supplementary_test" else 1) if fault in ("A02", "A05") else 0
                )
                count = positives[(split, station, fault)]
                require(
                    coverage == repeats[split] and degradation == expected and count > 0,
                    f"coverage failed: {split}/{station}/{fault}: "
                    f"planned={coverage}+{degradation}, valid positives={count}",
                )
                rows.append(
                    dict(
                        split=split,
                        station_id=station,
                        fault_type=fault,
                        planned_coverage=coverage,
                        planned_degradation=degradation,
                        valid_service_violation_events=count,
                    )
                )
    return rows


def assemble_scale(
    directory: Path,
    target: Path,
    bundle: dict[str, Any],
    plan: LongRunConfig,
    scale: str,
    hashes: RetainedHashes,
) -> dict[str, Any]:
    """Read existing vectors; write only split/admission overlay. No feature computation."""
    pa, pq = importlib.import_module("pyarrow"), importlib.import_module("pyarrow.parquet")
    report = read_json(directory / "report.json")
    hashes.verify(directory / "report.json")
    validity: JointValidityReview = bundle["validity"]
    require(
        report["run_id"] == validity.run_id and report["scale"] == scale, "cross-run/scale features"
    )
    require(report["manifest_sha256"] == validity.manifest_sha256, "feature manifest mismatch")
    require(
        report["strict_availability_before_window_end"] is True
        and report["exact_projection_and_causal_index_readback"] is True
        and report["all_modes_share_sample_ids"] is True
        and report["oracle_feature_columns"] == [],
        "causal feature certification missing",
    )
    require(
        report["mode_columns"] == {k: list(v) for k, v in MODES.items()},
        "feature whitelist differs",
    )
    require(
        report["joint_quality_artifacts_sha256"] == validity.quality_artifacts, "feature QC differs"
    )
    for relative, digest in report["joint_quality_artifacts_sha256"].items():
        hashes.verify(contained(directory, relative), digest)
    for key, filename in (
        ("layers", "layers.json"),
        ("validity", "validity.json"),
        ("rules", "observable_rules.json"),
    ):
        hashes.verify(directory / filename, report["source_sha256"][key])
    require(
        report["source_sha256"]["validity"]
        == hashes.verify(directory.parent / "joint/validity.json"),
        "feature validity differs",
    )
    require(
        report["source_sha256"]["rules"] == bundle["layers"]["observable_rules_sha256"],
        "observable rule mismatch",
    )
    for relative, digest in report["observation_input_sha256"].items():
        hashes.verify(contained(bundle["root"], relative), digest)
    hashes.verify(directory / "observable_intervals.jsonl", report["observable_intervals_sha256"])
    require(
        report["full_observable_timeline_digest"]
        == bundle["layers"]["observable_timeline"]["canonical_timeline_sha256"],
        "independent observable timeline mismatch",
    )
    names = [*MODES, "index", "labels", "rules"]
    require(set(report["tables"]) == set(names), "missing feature companion")
    for name, digest in report["tables"].items():
        hashes.verify(directory / f"{name}.parquet", digest)
    start, end = validity.requested_effective_interval_utc_ns
    window, step = SCALES[scale]
    expected = ((end - start - window * NS) // (step * NS) + 1) * len(STATIONS)
    require(report["rows"] == expected, "incomplete effective feature grid")
    counts = dict.fromkeys(MODES, 0)
    finding_cursors = {
        station: FindingCursor([ServiceFinding.model_validate(r) for r in rows])
        for station, rows in bundle["layers"]["service_evidence"]["findings"].items()
    }
    schema = pa.schema(
        [
            ("sample_id", pa.string()),
            ("run_id", pa.string()),
            ("split", pa.string()),
            *((f"eligible_{mode}", pa.bool_()) for mode in MODES),
        ],
        metadata={b"scope": b"offline_partition_admission_not_model_input"},
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        files = {
            name: stack.enter_context(closing(pq.ParquetFile(directory / f"{name}.parquet")))
            for name in names
        }
        require(
            all(f.metadata.num_rows == expected for f in files.values()),
            "companion row count mismatch",
        )
        for mode, columns in MODES.items():
            require(
                files[mode].schema_arrow.names == ["sample_id", *columns],
                "Oracle/unknown feature columns",
            )
        writer = stack.enter_context(pq.ParquetWriter(target, schema, compression="zstd"))
        count = 0
        for batches in zip_longest(*(f.iter_batches(batch_size=512) for f in files.values())):
            require(all(b is not None for b in batches), "unaligned feature companions")
            by_name = dict(zip(files, batches, strict=True))
            full = by_name["M2"]
            for name, batch in by_name.items():
                require(
                    batch.column(0).equals(full.column(0)), "companion sample identity mismatch"
                )
                if name in MODES:
                    require(
                        batch.equals(full.select(batch.schema.names), check_metadata=False),
                        "mode projection mismatch",
                    )
            overlay = []
            for index, label in zip(
                by_name["index"].to_pylist(), by_name["labels"].to_pylist(), strict=True
            ):
                station = STATIONS[count % len(STATIONS)]
                right = start + window * NS + count // len(STATIONS) * step * NS
                identity = f"{validity.run_id}:{station}:{right}:{window}:{step}"
                require(
                    index["sample_id"] == hashlib.sha256(identity.encode()).hexdigest()
                    and index["run_id"] == validity.run_id
                    and index["station_id"] == station
                    and index["window_start_utc_ns"] == right - window * NS
                    and index["window_end_utc_ns"] == right,
                    "duplicate, crossing or missing sample grid",
                )
                latest = index["latest_input_available_at"]
                require(latest is None or latest < right, "future input in release")
                local_masks = window_reasons(
                    validity.masks, (station,), right - window * NS, right, start, end
                )
                peer_masks = window_reasons(
                    validity.masks, STATIONS, right - window * NS, right, start, end
                )
                require(
                    set(local_masks) <= set(label["business_mask_ids"])
                    and set(local_masks) <= set(index["m0_m1_input_mask_ids"])
                    and set(peer_masks) <= set(index["m2_input_mask_ids"]),
                    "validity mask omitted from existing features",
                )
                raw = window_label(
                    finding_cursors[station].window(right - window * NS, right),
                    right - window * NS,
                    right,
                )
                require(label["finding_ids"] == raw["finding_ids"], "business finding join changed")
                if not label["business_mask_ids"]:
                    require(
                        label["service_label_status"] == raw["label_status"]
                        and label["service_at_end"] == raw["label_at_end"]
                        and label["service_any"] == raw["label_any"]
                        and label["service_overlap_ratio"] == raw["anomaly_overlap_ratio"],
                        "business labels differ from retained findings",
                    )
                eligibility = row_eligibility(index, label)
                for mode, value in eligibility.items():
                    counts[mode] += value
                overlay.append(
                    dict(
                        sample_id=index["sample_id"],
                        run_id=validity.run_id,
                        split=plan.split,
                        **{f"eligible_{mode}": value for mode, value in eligibility.items()},
                    )
                )
                count += 1
            writer.write_table(pa.Table.from_pylist(overlay, schema=schema))
        require(
            count == expected and all(value > 0 for value in counts.values()),
            "no complete evaluable feature scale",
        )
    return dict(
        scale=scale,
        rows=count,
        evaluation_eligible_rows_by_mode=counts,
        partition_index=target.name,
        source_directory=str(directory.resolve()),
        tables=report["tables"],
        legacy_metadata_preserved=True,
    )


def resource_check(directory: Path) -> dict[str, Any]:
    candidates = [
        directory / name
        for name in (
            "resource-summary.json",
            "resources-summary.json",
            "completion.json",
            "resource.json",
        )
        if (directory / name).is_file()
    ]
    require(len(candidates) == 1, "missing or ambiguous postprocessing resource summary")
    report = read_json(candidates[0])
    report = dict(report, source_file=str(candidates[0]))
    report["rss_peak_bytes"] = report.get(
        "rss_peak_bytes", report.get("process_tree_peak_rss_bytes")
    )
    require(
        report["returncode"] == 0 and report.get("limit_reason") is None,
        "postprocessing resource task failed",
    )
    require(
        0 < report["rss_peak_bytes"] <= 8 * 1024**3,
        "postprocessing RSS exceeds 8 GiB or unmeasured",
    )
    require(
        0 < report["temporary_peak_bytes"] <= 15 * 1024**3,
        "temporary space exceeds approved 15 GiB or unmeasured",
    )
    return report


def publish_longrun(
    freeze_path: Path,
    postprocess_root: Path,
    destination: Path,
    *,
    planning_review: Path | None = None,
    prior_release: Path | None = None,
    stress_report: Path | None = None,
) -> dict[str, Any]:
    if destination.exists():
        raise FileExistsError(f"release destination already exists: {destination}")
    hashes = RetainedHashes()
    freeze_doc = read_json(freeze_path)
    planning_review = (
        planning_review or Path(freeze_doc["original_freeze"]).parent / "draft-review.json"
    )
    freeze, all_plans, timelines = frozen_plans(freeze_path, planning_review, hashes)
    leakage = leakage_check(all_plans)
    workers = freeze["workers"]
    members = [w["member"] for w in workers]
    dataset = "B" if members == ["B"] else "A"
    expected = {"B"} if dataset == "B" else {f"A{i}" for i in range(1, 8)}
    require(
        set(members) == expected and len(members) == len(expected),
        "incomplete/duplicate release members",
    )
    plans = {name: all_plans[name] for name in members}
    require(
        sum(len(p.events) for p in plans.values()) == 126,
        "planned injection count differs from frozen 126",
    )
    approval = freeze["approval"]
    if dataset == "A":
        require(
            approval.get("stress_168h_deferred_until_A_acceptance_before_B") is True,
            "missing principal approval of deferred engineering stress",
        )
    else:
        require(
            prior_release is not None and stress_report is not None,
            "B requires accepted A and full 168h stress",
        )
        assert prior_release is not None and stress_report is not None
        previous = read_json(prior_release)
        require(
            previous["formal_release_eligible"] is True and previous["dataset"] == "pvcomm_daily",
            "A has not been accepted",
        )
        require(
            previous["frozen_plan_sha256"]["B"]
            == hashes.verify(planning_review.parent / "B-plan.json"),
            "B plan changed after A",
        )
        hashes.verify(prior_release)
        stress = read_json(stress_report)
        hashes.verify(stress_report)
        require(
            stress["passed"] is True
            and stress["equivalent_duration_s"] >= 604800
            and 0 < stress["rss_peak_bytes"] <= 8 * 1024**3
            and 0 < stress["temporary_peak_bytes"] <= 15 * 1024**3,
            "B full 168h engineering stress not passed",
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".release-incomplete-", dir=destination.parent))
    try:
        bundles, records, business = {}, [], []
        evaluation_versions = set()
        for worker in workers:
            name = worker["member"]
            plan = plans[name]
            require(worker["split"] == plan.split, "worker partition differs from frozen plan")
            directory = postprocess_root / name
            bundle = verify_member(worker, plan, directory, hashes, freeze["code_version"])
            frozen_rules = [
                digest
                for filename, digest in freeze.get("execution_hashes", {}).items()
                if Path(filename).name == "v11-observable-anomaly-rules.json"
            ]
            require(
                len(frozen_rules) == 1
                and bundle["layers"]["observable_rules_sha256"] == frozen_rules[0],
                "observable rules differ from production freeze",
            )
            evaluation = bundle["result"].get("evaluation_code_version")
            evaluation_versions.add(evaluation)
            require(len(evaluation_versions) == 1, "mixed member evaluation versions")
            if evaluation is not None:
                require(
                    evaluation == code_record()["code_version"],
                    "member evaluation differs from publisher version",
                )
                require(
                    bundle["validity"].code_version == evaluation
                    and bundle["validity"].code_dirty is False
                    and bundle["layers"]["service_evidence"]["code_version"] == evaluation,
                    "member QC and labels use different versions",
                )
                for scale in SCALES:
                    retained_report = read_json(directory / f"features-{scale}" / "report.json")
                    require(
                        retained_report["code_version"] == evaluation
                        and retained_report["code_dirty"] is False,
                        "feature companions use a different evaluation version",
                    )
            bundles[name] = bundle
            resource = resource_check(directory)
            hashes.verify(Path(resource["source_file"]))
            business.extend(normal_business(plan, timelines[name], bundle["schedule"]))
            scales = [
                assemble_scale(
                    directory / f"features-{scale}",
                    stage / "indexes" / name / f"{scale}.parquet",
                    bundle,
                    plan,
                    scale,
                    hashes,
                )
                for scale in SCALES
            ]
            validity = bundle["validity"]
            record = dict(
                member=name,
                run_id=validity.run_id,
                split=plan.split,
                effective_duration_s=plan.effective_duration_s,
                requested_effective_interval_utc_ns=list(
                    validity.requested_effective_interval_utc_ns
                ),
                raw_directory=str(bundle["root"].resolve()),
                postprocess_directory=str(directory.resolve()),
                masks=[m.model_dump(mode="json") for m in validity.masks],
                station_timeline=validity.station_timeline,
                events=list(validity.event_reviews),
                features=scales,
                resources=resource,
            )
            records.append(record)
        coverage = coverage_table(plans, bundles)
        for split in {p.split for p in plans.values()}:
            for station in STATIONS:
                rows = [r for r in business if r["split"] == split and r["station_id"] == station]
                require(
                    sum(r["normal_controls"] for r in rows)
                    >= 2 * sum(r["associated_controls"] for r in rows)
                    and sum(r["normal_maintenance"] for r in rows)
                    >= 2 * sum(r["a08"] for r in rows)
                    and sum(r["normal_gi"] for r in rows) > 0,
                    f"normal business ratio failed: {split}/{station}",
                )
            require(
                any(r["legal_rejections"] > 0 for r in business if r["split"] == split),
                "missing actual legal rejection",
            )
        write_json(stage / "runs.json", records)
        write_json(stage / "coverage.json", coverage)
        write_json(stage / "normal-business.json", business)
        write_json(stage / "leakage.json", leakage)
        write_json(stage / "sources.json", hashes.references())
        (stage / "data-dictionary.md").write_text(
            "# V1.1 release dictionary\n\n"
            "All UTC coordinates use nanoseconds and half-open intervals.\n"
            "runs.json preserves event QC, masks, durations, "
            "resource measurements and external paths.\n"
            "coverage.json counts planned profiles separately from valid service violations.\n"
            "sources.json lists immutable external files with SHA256 and bytes.\n"
            "indexes/<member>/<scale>.parquet joins existing tables by sample_id; "
            "split and eligible_* are offline only.\n"
            "Use eligible_M0/M1 for local inputs and "
            "eligible_M2/eligible_M2-without-rule-proxies for peer inputs.\n"
            "Legacy index.evaluation_eligible=false is retained; "
            "this release overlay supplies audited admission.\n"
            "labels.parquet: service_at_end/service_any are 0/1/null; "
            "service_label_status and business_mask_ids preserve uncertainty.\n"
            "observable_at_end is independent true/false/unknown "
            "and does not replace service labels.\n"
            "M0/M1/M2/M2-without-rule-proxies contain only the versioned observation whitelist; "
            "rules and Oracle labels are separate.\n",
            encoding="utf-8",
        )
        (stage / "data-card.md").write_text(
            f"# {'pvcomm_daily' if dataset == 'A' else 'pvcomm_continuous'}\n\n"
            "Three simulated PV stations, six injected fault mechanisms, "
            "real IEC 104/TCP and retained PCAP.\n"
            "Effective duration: 604800 seconds; warmup excluded. "
            "A: seven independent 24h runs, 4/1/2 train/validation/test; "
            "B: one continuous 168h supplementary test. "
            "Runs are never concatenated into a continuous trace.\n"
            "126 planned injections do not imply 126 service violations. "
            "Invalid, uncertain and censored events remain recorded.\n"
            "Historical NASA POWER hourly inputs use zero-order hold "
            "plus synthetic correlated optical-depth clouds.\n"
            "Fault density and service deadlines are simulation assumptions, "
            "not validated field prevalence/SLA. "
            "No claim of generalization to unseen physical stations. "
            "M2 is the primary observation mode.\n"
            "Large sources are referenced in place; preserve sources.json paths, "
            "verify hashes, join by sample_id, "
            "and filter with the mode-specific release index. "
            "Never use offline indexes/Oracle labels as features.\n"
            "A's complete 168h engineering stress was explicitly deferred "
            "by the principal until after A acceptance; "
            "it is mandatory before B. RSS budget 8 GiB, approved temporary-space budget 15 GiB.\n",
            encoding="utf-8",
        )
        release = dict(
            release_version=VERSION,
            dataset="pvcomm_daily" if dataset == "A" else "pvcomm_continuous",
            formal_release_eligible=True,
            passed=True,
            effective_duration_s=604800,
            planned_injections=126,
            members=members,
            collector_code_version=freeze["code_version"],
            publisher=code_record(),
            production_freeze_sha256=hashes.verify(freeze_path),
            frozen_plan_sha256={
                name: hashes.verify(planning_review.parent / f"{name}-plan.json")
                for name in all_plans
            },
            engineering_approval=approval,
            original_artifacts_modified=False,
            feature_extraction_repeated=False,
            raw_or_feature_bytes_copied=False,
            source_catalog="sources.json",
            run_catalog="runs.json",
            coverage="coverage.json",
            normal_business="normal-business.json",
            leakage="leakage.json",
            sha256_manifest="SHA256SUMS",
            prior_A_release_sha256=hashes.verify(prior_release) if prior_release else None,
            stress_report_sha256=hashes.verify(stress_report) if stress_report else None,
        )
        write_json(stage / "release.json", release)
        hashes.references()  # Recheck retained file sizes/mtimes before atomic admission.
        checksum_lines = [
            f"{file_sha256(path)}  {path.relative_to(stage).as_posix()}\n"
            for path in sorted(stage.rglob("*"))
            if path.is_file()
        ]
        (stage / "SHA256SUMS").write_text("".join(checksum_lines), encoding="utf-8")
        stage.rename(destination)
        return release
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        if (stage / "release.json").exists():
            blocked = read_json(stage / "release.json")
            blocked.update(formal_release_eligible=False, passed=False, error=str(exc))
            (stage / "release.json").write_text(json.dumps(blocked) + "\n", encoding="utf-8")
        write_json(
            stage / "acceptance.json",
            dict(formal_release_eligible=False, error=str(exc), error_type=type(exc).__name__),
        )
        raise ValueError(f"release blocked; evidence retained at {stage}: {exc}") from exc
