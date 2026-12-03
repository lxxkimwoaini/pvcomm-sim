"""Short retained-evidence QC equivalence; no physical model candidate comparison."""

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any

from pvcomm.qc.experiment import classify_quality
from pvcomm.qc.power import TOLERANCE, evaluate_power
from pvcomm.storage.hashing import file_sha256


def differences(reference: Any, actual: Any, path: str = "") -> list[str]:
    if isinstance(reference, dict) and isinstance(actual, dict):
        if reference.keys() != actual.keys():
            return [path + ":keys"]
        return [d for k in reference for d in differences(reference[k], actual[k], path + "/" + k)]
    if isinstance(reference, list) and isinstance(actual, list):
        if len(reference) != len(actual):
            return [path + ":length"]
        return [
            d
            for i, (r, a) in enumerate(zip(reference, actual, strict=True))
            for d in differences(r, a, path + f"/{i}")
        ]
    if (
        type(reference) in (int, float)
        and type(actual) in (int, float)
        and math.isfinite(reference)
        and math.isfinite(actual)
    ):
        return [] if abs(reference - actual) <= TOLERANCE else [path + ":numeric"]
    return [] if reference == actual else [path + ":value"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    timings = {}
    before = time.monotonic()
    reference = evaluate_power(
        args.run_dir, require_normal_business=False, indexed=False, vectorized=False
    )
    timings["scalar_in_memory_s"] = time.monotonic() - before
    before = time.monotonic()
    actual = evaluate_power(
        args.run_dir, require_normal_business=False, indexed=True, vectorized=True
    )
    timings["indexed_vectorized_s"] = time.monotonic() - before
    delta = differences(reference, actual)
    result = dict(
        passed=not delta,
        reference_passed=reference["passed"],
        actual_passed=actual["passed"],
        profile="existing_experiment_quality_not_legacy_fixed_normal_command_script",
        experiment_quality={
            name: classify_quality(
                report["checks"]["independent_protocol_evidence"]["evidence"], report
            )["passed"]
            for name, report in (("reference", reference), ("indexed", actual))
        },
        reference_failed_checks={k: v for k, v in reference["checks"].items() if not v["passed"]},
        actual_failed_checks={k: v for k, v in actual["checks"].items() if not v["passed"]},
        tolerance=TOLERANCE,
        differences=delta,
        timings=timings,
        run_manifest_sha256=file_sha256(args.run_dir / "manifest.json"),
        reference="retained_scalar_and_in_memory_paths_in_same_evaluator",
        physical_model_changed=False,
        real_protocol_rerun=False,
        stress_168h=False,
        historical_pvlib_recalculation=actual["checks"]["historical_pvlib_recalculation"],
        scalar_pvlib_recalculation=reference["checks"]["historical_pvlib_recalculation"],
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
