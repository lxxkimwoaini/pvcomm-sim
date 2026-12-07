"""Original causal window/feature functions, single-run acceptance with no split."""

from __future__ import annotations

import argparse
import importlib
import json
import math
import tempfile
from pathlib import Path
from typing import Any

from pvcomm.config.dataset import DatasetPolicy
from pvcomm.pipeline.dataset import inspect_run
from pvcomm.pipeline.features import FEATURES, Observations, sample_windows
from pvcomm.qc.feature_evidence import check_feature_evidence
from pvcomm.storage.parquet import iter_jsonl, source_hash


def export_compatibility(root: Path, destination: Path) -> dict[str, Any]:
    if destination.resolve() == root.resolve() or root.resolve() in destination.resolve().parents:
        raise ValueError("compatibility output must be outside the retained run")
    destination.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((root / "manifest.json").read_bytes())
    config = json.loads((root / "power_config.json").read_bytes())
    if manifest["status"] != "completed":
        raise ValueError("compatibility requires a completed run")
    label_qc = json.loads((root / "qc/v04-label-qc-v4/report.json").read_bytes())
    if label_qc["run_id"] != manifest["run_id"] or not label_qc["passed"]:
        raise ValueError("independent label QC must pass before compatibility export")
    record = inspect_run(root.resolve())
    if not record["eligible"]:
        raise ValueError(f"existing formal inventory gate rejected run: {record['reasons']}")
    pq = importlib.import_module("pyarrow.parquet")
    pa = importlib.import_module("pyarrow")
    probes = [
        dict(
            run_id=record["run_id"],
            station_id=r["station_id"],
            start_utc_ns=r["sent_utc_ns"],
            observable_at_utc_ns=r["sent_utc_ns"] + r["deadline_ms"] * 10**6,
            end_utc_ns=r["sent_utc_ns"] + r["execution_deadline_ms"] * 10**6,
        )
        for r in iter_jsonl(sorted((root / "observed").glob("master_events*.jsonl")))
        if r["event_type"] == "master_command_sent"
    ]
    policy = DatasetPolicy(
        schema_version="0.5.1-dataset.1",
        window_s=30,
        step_s=1,
        training_protocol="S1_stratified_development",
    )
    reports = {}
    with tempfile.TemporaryDirectory(prefix="lite-window-acceptance-") as temporary:
        db = Observations(Path(temporary) / "working.sqlite")
        try:
            db.load(root, record)
            for scale in ("W10", "W30", "W60"):
                selected = policy.for_scale(scale)
                folder = destination / scale
                folder.mkdir()
                full, labels, rules, indices = [], [], [], []
                for feature, label, rule, index in sample_windows(db, record, config, selected):
                    if index["latest_input_available_at"] is not None and (
                        index["latest_input_available_at"] >= index["window_end_utc_ns"]
                    ):
                        raise ValueError("future input in compatibility window")
                    if set(feature) != {"sample_id", *FEATURES["M2"]}:
                        raise ValueError("feature whitelist drift")
                    if any(
                        v is not None and not math.isfinite(v)
                        for k, v in feature.items()
                        if k != "sample_id"
                    ):
                        raise ValueError("non-finite feature")
                    full.append(feature)
                    labels.append(label)
                    rules.append(rule)
                    indices.append(index)
                evidence = check_feature_evidence({record["run_id"]: record}, indices, full, probes)
                if not evidence["passed"]:
                    raise ValueError(f"independent feature evidence failed: {evidence}")
                hashes = {}
                for mode, whitelist in FEATURES.items():
                    schema = pa.schema(
                        [("sample_id", pa.string()), *((name, pa.float64()) for name in whitelist)],
                        metadata={b"scope": mode.encode(), b"contract": b"0.5.1-features.1"},
                    )
                    values = [{k: r[k] for k in ("sample_id", *whitelist)} for r in full]
                    table = pa.Table.from_pylist(values, schema=schema)
                    path = folder / (mode + ".parquet")
                    pq.write_table(table, path, compression="zstd")
                    if not pq.read_table(path).equals(table, check_metadata=True):
                        raise ValueError("feature Arrow roundtrip failed")
                    hashes[path.name] = source_hash(path)
                auxiliary = {
                    "labels": pa.schema(
                        [
                            ("sample_id", pa.string()),
                            ("label_status", pa.string()),
                            ("label_at_end", pa.int8()),
                            ("label_any", pa.int8()),
                            ("observable_at_end", pa.int8()),
                            ("anomaly_overlap_ratio", pa.float64()),
                            ("finding_ids", pa.list_(pa.field("element", pa.string()))),
                        ],
                        metadata={b"scope": b"Oracle_labels_only"},
                    ),
                    "rules": pa.schema([("sample_id", pa.string()), ("business_rule", pa.int8())]),
                    "index": pa.schema(
                        [
                            ("sample_id", pa.string()),
                            ("run_id", pa.string()),
                            ("station_id", pa.string()),
                            ("window_start_utc_ns", pa.int64()),
                            ("window_end_utc_ns", pa.int64()),
                            ("scene_end_s", pa.float64()),
                            ("latest_input_available_at", pa.int64()),
                        ],
                        metadata={b"scope": b"compatibility_only_no_partition"},
                    ),
                }
                for name, values in (("labels", labels), ("rules", rules), ("index", indices)):
                    table = pa.Table.from_pylist(values, schema=auxiliary[name])
                    path = folder / (name + ".parquet")
                    pq.write_table(table, path, compression="zstd")
                    if not pq.read_table(path).equals(table, check_metadata=True):
                        raise ValueError("auxiliary Arrow roundtrip failed")
                    hashes[path.name] = source_hash(path)
                positive = sum(r["label_at_end"] == 1 for r in labels)
                uncertain = sum(r["label_status"] != "valid" for r in labels)
                reports[scale] = dict(
                    passed=bool(full) and positive == 0 and uncertain == 0,
                    window_s=selected.window_s,
                    step_s=selected.step_s,
                    rows_per_mode=len(full),
                    columns={k: len(v) for k, v in FEATURES.items()},
                    positive_windows=positive,
                    uncertain_or_invalid=uncertain,
                    future_inputs=0,
                    independent_evidence=evidence,
                    sha256=hashes,
                )
        finally:
            db.close()
    result = dict(
        passed=all(v["passed"] for v in reports.values()),
        run_id=record["run_id"],
        scope="single_run_compatibility_no_training_validation_test_partition",
        feature_contract_unchanged=True,
        oracle_features=False,
        scales=reports,
        whitelist=FEATURES,
        formal_dataset_modified=False,
        formal_inventory_eligible=record["eligible"],
        grouping_keys=record["group_keys"],
    )
    (destination / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export_compatibility(args.run_dir, args.output)
    print(json.dumps(result))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
