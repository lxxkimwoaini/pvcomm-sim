"""Compare indexed protocol QC against a fixed pre-index implementation on one original."""

import argparse
import importlib.util
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.v01 import evaluate_run
from pvcomm.storage.hashing import file_sha256

REFERENCE = "93daff3"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(
        ["git", "-C", str(root), "show", f"{REFERENCE}:src/pvcomm/qc/v01.py"]
    )
    with tempfile.TemporaryDirectory(prefix="pvcomm-protocol-reference-") as temporary:
        path = Path(temporary) / "reference.py"
        path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("pvcomm_protocol_reference", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("fixed protocol reference could not be loaded")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        before = time.monotonic()
        old: dict[str, Any] = module.evaluate_run(args.run_dir)
        old_duration = time.monotonic() - before
    before = time.monotonic()
    actual = evaluate_run(args.run_dir)
    duration = time.monotonic() - before
    report = dict(
        run_id=old["run_id"],
        reference_commit=REFERENCE,
        manifest_sha256=file_sha256(args.run_dir / "manifest.json"),
        full_protocol_report_equal=actual == old,
        reference_passed=old["passed"],
        indexed_passed=actual["passed"],
        reference_duration_s=old_duration,
        indexed_duration_s=duration,
        differing_checks=[k for k in old["checks"] if old["checks"][k] != actual["checks"].get(k)],
        scope="short_original_protocol_equivalence_not_168h_resource_acceptance",
        formal_release_eligible=False,
        **code_record(),
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["full_protocol_report_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
