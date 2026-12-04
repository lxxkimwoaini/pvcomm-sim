"""Short-original comparison of streamed diagnostics against fixed full-list physical QC."""

import argparse
import importlib.util
import json
import subprocess
import tempfile
import time
from pathlib import Path

from v11_power_equivalence import differences

from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.power import export_streamed_power
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

REFERENCE = "0a714e6"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--diagnostics-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.diagnostics_dir.exists():
        raise FileExistsError("physical comparison output already exists")
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(
        ["git", "-C", str(root), "show", f"{REFERENCE}:src/pvcomm/qc/power.py"]
    )
    with tempfile.TemporaryDirectory(prefix="pvcomm-physical-reference-") as temporary:
        path = Path(temporary) / "reference.py"
        path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("pvcomm_physical_reference", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("fixed physical QC reference could not be loaded")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        before = time.monotonic()
        reference = module.evaluate_power(args.run_dir, require_normal_business=False)
        old_duration = time.monotonic() - before
    before = time.monotonic()
    streamed = export_streamed_power(args.run_dir, args.diagnostics_dir)
    new_duration = time.monotonic() - before
    actual = {key: streamed[key] for key in reference}
    actual["qc_version"] = reference["qc_version"]
    artifact = streamed["diagnostics_artifact"]
    # This materialization is only the short comparison oracle, never the streamed exporter.
    actual["checks"]["feeder_power_balance"]["evidence"]["rows"] = read_jsonl(
        [args.diagnostics_dir / artifact["path"]]
    )
    delta = differences(reference, actual)
    report = dict(
        run_id=reference["run_id"],
        reference_commit=REFERENCE,
        full_physical_report_equal_within_existing_tolerance=not delta,
        diagnostic_rows=artifact["rows"],
        diagnostics_sha256=artifact["sha256"],
        reference_passed=reference["passed"],
        streamed_passed=streamed["passed"],
        differences=delta,
        reference_duration_s=old_duration,
        streamed_duration_s=new_duration,
        manifest_sha256=file_sha256(args.run_dir / "manifest.json"),
        scope="short_physical_qc_storage_equivalence_not_model_comparison_or_resource_gate",
        formal_release_eligible=False,
        **code_record(),
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if not delta else 1


if __name__ == "__main__":
    raise SystemExit(main())
