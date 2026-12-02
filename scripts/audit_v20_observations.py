"""Read-only audit of retained master observations, separate from feature inputs."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REQUIRED_IOAS = (1001, 1005, 1006, 1008)


def audit_run(root: Path) -> dict[str, Any]:
    config = json.loads((root / "power_config.json").read_bytes())
    capacities = {s["station_id"]: s["capacity_kw"] for s in config["protocol"]["stations"]}
    counts: Counter[str] = Counter()
    invalid: Counter[str] = Counter()
    bad_quality: Counter[str] = Counter()
    causes: dict[str, Counter[str]] = defaultdict(Counter)
    for path in sorted((root / "observed").glob("master_events*.jsonl")):
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if (
                    row.get("event_type") != "master_observed_point"
                    or row.get("ioa") not in REQUIRED_IOAS
                ):
                    continue
                station = row.get("station_id")
                key = f"{station}/{row['ioa']}"
                counts[key] += 1
                causes[key][str(row.get("cot"))] += 1
                checks = {
                    "station": station in capacities,
                    "value": isinstance(row.get("value"), (int, float))
                    and not isinstance(row.get("value"), bool)
                    and math.isfinite(row["value"]),
                    "quality_valid": isinstance(row.get("quality_valid"), bool),
                    "cot": isinstance(row.get("cot"), str) and bool(row["cot"]),
                    "receive_time": isinstance(row.get("ts_event_utc_ns"), int)
                    and row["ts_event_utc_ns"] > 0,
                    "available_at": isinstance(row.get("available_at"), int)
                    and isinstance(row.get("ts_event_utc_ns"), int)
                    and row["available_at"] >= row["ts_event_utc_ns"],
                }
                invalid.update(name for name, passed in checks.items() if not passed)
                if row.get("quality_valid") is False:
                    bad_quality[key] += 1
    missing = [
        f"{s}/{ioa}" for s in capacities for ioa in REQUIRED_IOAS if not counts[f"{s}/{ioa}"]
    ]
    return dict(
        passed=not missing and not invalid,
        root=str(root),
        static_capacity_kw=capacities,
        required_observation_counts=dict(counts),
        missing_station_ioas=missing,
        invalid_fields=dict(invalid),
        received_bad_quality_counts=dict(bad_quality),
        cot_counts={key: dict(values) for key, values in causes.items()},
        scope="actual master receive events; bad quality retained, not filled with Oracle",
    )


def audit(plan: Path, output: Path) -> dict[str, Any]:
    index_path = plan / "parallel-index.json"
    index = json.loads(index_path.read_bytes())
    runs = {
        name: audit_run(Path(worker["audit"]["runs"][0]["root"]))
        for name, worker in index["workers"].items()
        if worker["status"] == "completed"
    }
    report = dict(
        version="v20-master-fields-audit.1",
        plan=str(plan),
        expected_members=len(index["workers"]),
        audited_members=len(runs),
        all_completed=index["status"] == "completed" and len(runs) == len(index["workers"]),
        completed_members_fields_passed=all(r["passed"] for r in runs.values()),
        runs=runs,
        feature_contract_changed=False,
    )
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.plan, args.output)
    print(json.dumps({key: value for key, value in result.items() if key != "runs"}))
