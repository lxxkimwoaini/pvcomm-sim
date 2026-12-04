"""Compare complete retained window vectors/labels with the frozen pre-refactor generator."""

import argparse
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from itertools import zip_longest
from pathlib import Path

from pvcomm.config.dataset import DatasetPolicy
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.features import Observations, sample_windows
from pvcomm.pipeline.longrun_validity import SCALES
from pvcomm.storage.hashing import file_sha256

REFERENCE = "58acf3a"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    source = subprocess.check_output(
        ["git", "show", f"{REFERENCE}:src/pvcomm/pipeline/features.py"]
    )
    manifest = json.loads((args.run_dir / "manifest.json").read_bytes())
    with tempfile.TemporaryDirectory(prefix=".window-equivalence-", dir=args.run_dir) as temporary:
        path = Path(temporary) / "reference.py"
        path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("retained_windows", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("frozen window generator unavailable")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        db = Observations(Path(temporary) / "observations.sqlite")
        try:
            config = db.load(args.run_dir, dict(run_id=manifest["run_id"]))
            record = dict(
                run_id=manifest["run_id"],
                path=str(args.run_dir),
                scene_clock=manifest["scene_clock"],
                duration_s=config["protocol"]["duration_s"],
            )
            counts = {}
            differences = []
            summaries = {}
            for scale, (window_s, step_s) in SCALES.items():
                policy = DatasetPolicy.model_validate(
                    dict(
                        schema_version="0.5.1-dataset.1",
                        training_protocol="S1_stratified_development",
                        window_s=window_s,
                        step_s=step_s,
                    )
                )
                counts[scale] = 0
                digest = hashlib.sha256()
                for old, new in zip_longest(
                    module.sample_windows(db, record, config, policy),
                    sample_windows(db, record, config, policy),
                ):
                    counts[scale] += 1
                    if old != new:
                        differences.append(dict(scale=scale, ordinal=counts[scale]))
                    digest.update(
                        (json.dumps(new, sort_keys=True, allow_nan=False) + "\n").encode()
                    )
                summaries[scale] = digest.hexdigest()
        finally:
            db.close()
    report = dict(
        reference_commit=REFERENCE,
        run_id=manifest["run_id"],
        passed=not differences,
        complete_window_rows=counts,
        canonical_row_sha256=summaries,
        differences=differences,
        manifest_sha256=file_sha256(args.run_dir / "manifest.json"),
        formal_release_eligible=False,
        scope="complete_short_window_storage_refactor_equivalence_not_model_or_resource_gate",
        **code_record(),
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
