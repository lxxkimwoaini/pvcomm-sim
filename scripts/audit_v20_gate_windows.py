"""Real compatibility members through unchanged causal features; no fake split."""

from __future__ import annotations

import argparse
import importlib
import json
import math
import tempfile
from pathlib import Path
from typing import Any

from pvcomm.config.dataset import DatasetPolicy
from pvcomm.pipeline.coverage import classify_event, run_bounds, service_events
from pvcomm.pipeline.dataset import inspect_run
from pvcomm.pipeline.features import FEATURES, Observations, sample_windows
from pvcomm.qc.feature_evidence import check_feature_evidence
from pvcomm.storage.parquet import source_hash


def audit(plan: Path, output: Path) -> dict[str, Any]:
    gate = json.loads((plan / "six-fault-acceptance.json").read_bytes())
    if not gate["passed"]:
        raise ValueError("real compatibility gate must pass")
    records = [inspect_run(Path(w["audit"]["runs"][0]["root"])) for w in gate["workers"]]
    if not all(r["eligible"] for r in records):
        raise ValueError("unqualified gate member")
    output.mkdir(parents=True, exist_ok=False)
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    policy = DatasetPolicy(
        schema_version="0.5.1-dataset.1",
        window_s=30,
        step_s=1,
        training_protocol="S1_stratified_development",
    )
    results = []
    for record in records:
        root = Path(record["path"])
        folder = output / record["run_id"]
        folder.mkdir()
        cfg = json.loads((root / "power_config.json").read_bytes())
        events = service_events({record["run_id"]: record})
        with tempfile.TemporaryDirectory(prefix="gate-causal-", dir=output) as tmp:
            db = Observations(Path(tmp) / "working.sqlite")
            try:
                db.load(root, record)
                for scale in ("W10", "W30", "W60"):
                    selected = policy.for_scale(scale)
                    destination = folder / scale
                    destination.mkdir()
                    full = []
                    labels = []
                    indices = []
                    rules = []
                    for feature, label, rule, index in sample_windows(db, record, cfg, selected):
                        if (
                            index["latest_input_available_at"] is not None
                            and index["latest_input_available_at"] >= index["window_end_utc_ns"]
                        ):
                            raise ValueError("future input")
                        if set(feature) != {"sample_id", *FEATURES["M2"]}:
                            raise ValueError("whitelist drift")
                        if label["label_status"] != "valid":
                            raise ValueError("invalid/uncertain window")
                        if any(
                            v is not None and not math.isfinite(v)
                            for k, v in feature.items()
                            if k != "sample_id"
                        ):
                            raise ValueError("nonfinite feature")
                        full.append(feature)
                        labels.append(label)
                        indices.append(index)
                        rules.append(rule)
                    check = check_feature_evidence(
                        {record["run_id"]: record}, indices, full, events
                    )
                    if not check["passed"]:
                        raise ValueError(f"independent feature evidence failed: {check}")
                    _, warm, end = run_bounds(record)
                    expected = list(
                        range(warm + selected.window_s * 10**9, end + 1, selected.step_s * 10**9)
                    )
                    endpoints = {
                        site["station_id"]: [
                            r["window_end_utc_ns"]
                            for r in indices
                            if r["station_id"] == site["station_id"]
                        ]
                        for site in cfg["protocol"]["stations"]
                    }
                    if not all(times == expected for times in endpoints.values()):
                        raise ValueError("actual window grid differs")
                    hashes = {}
                    for mode, columns in FEATURES.items():
                        schema = pa.schema(
                            [
                                ("sample_id", pa.string()),
                                *((name, pa.float64()) for name in columns),
                            ],
                            metadata={b"scope": mode.encode(), b"contract": b"0.5.1-features.1"},
                        )
                        table = pa.Table.from_pylist(
                            [{k: r[k] for k in ["sample_id", *columns]} for r in full],
                            schema=schema,
                        )
                        path = destination / (mode + ".parquet")
                        pq.write_table(table, path, compression="zstd")
                        if not pq.read_table(path).equals(table, check_metadata=True):
                            raise ValueError("feature roundtrip failed")
                        hashes[path.name] = source_hash(path)
                    # Indices/rules/labels remain outside all feature matrices.
                    for name, values in [("labels", labels), ("index", indices), ("rules", rules)]:
                        pq.write_table(
                            pa.Table.from_pylist(values),
                            destination / (name + ".parquet"),
                            compression="zstd",
                        )
                    classifications = [
                        dict(
                            event_id=e["event_id"],
                            status=classify_event(e, endpoints[e["station_id"]]),
                        )
                        for e in events
                    ]
                    results.append(
                        dict(
                            run_id=record["run_id"],
                            fault_types=record["fault_types"],
                            scale=scale,
                            rows_per_mode=len(full),
                            positive_at_end=sum(r["label_at_end"] == 1 for r in labels),
                            positive_any=sum(r["label_any"] == 1 for r in labels),
                            events=classifications,
                            independent_evidence=check,
                            hashes=hashes,
                            passed=True,
                        )
                    )
            finally:
                db.close()
    result = dict(
        passed=True,
        scope=("real gate compatibility only; frozen train role; no invented split"),
        oracle_features=False,
        contract_unchanged=True,
        runs=len(records),
        scales=results,
        script_sha256=source_hash(Path(__file__)),
    )
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.plan, args.output)
    print(
        json.dumps(
            dict(passed=result["passed"], runs=result["runs"], scale_checks=len(result["scales"]))
        )
    )
