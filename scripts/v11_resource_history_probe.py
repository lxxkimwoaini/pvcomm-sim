"""Exercise real Linux /proc sampling without starting or replaying any protocol run."""

import argparse
import json
import time
from pathlib import Path

from pvcomm.clock import ClockOrigin
from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.clock import audit_clock_records
from pvcomm.scenario.resources import ResourceSampler
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    origin = ClockOrigin.capture()
    sampler = ResourceSampler(args.output, origin)
    for i in range(4):
        if i:
            time.sleep(1.05)
        sampler.sample([])
    # Final anchor must be retained even inside the regular one-second throttle.
    sampler.sample([], force=True)
    source = args.output / "resources.jsonl"
    rows = list(iter_jsonl([source]))
    clock = audit_clock_records(rows, origin)
    checks = dict(
        five_retained_samples_including_forced_tail=len(rows) == 5,
        increasing_samples=all(
            a["ts_mono_ns"] < b["ts_mono_ns"] for a, b in zip(rows, rows[1:], strict=False)
        ),
        actual_proc_rss=all(r["rss_bytes"] > 0 and r["owned_pids"] for r in rows),
        clock_alignment=clock["origin_alignment_valid"] and clock["piecewise_alignment_valid"],
    )
    report = dict(
        passed=all(checks.values()),
        checks=checks,
        clock=clock,
        resources_sha256=file_sha256(source),
        samples=rows,
        protocol_run=False,
        stress_168h=False,
        engineering_gate_complete=False,
        **code_record(),
    )
    with (args.output / "result.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
