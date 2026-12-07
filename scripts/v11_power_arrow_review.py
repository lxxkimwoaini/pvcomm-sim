"""Short-original Arrow equivalence; derived copies are never production evidence."""

import argparse
import hashlib
import importlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from pvcomm.pipeline.dataset import code_record
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.power_parquet import (
    TABLES,
    VERSION,
    export_power_parquet,
    schema,
    source_paths,
    verify_power_parquet,
)

REFERENCE = "6cb5593724612c934b0e67017ad29fede7f5195b"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.run_dir.resolve()
    duration = json.loads((root / "power_config.json").read_bytes())["protocol"]["duration_s"]
    if not 0 < duration <= 3600:
        raise ValueError("full legacy comparison is restricted to short originals <=3600s")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    manifest_hash = file_sha256(root / "manifest.json")
    sources = {p.relative_to(root).as_posix(): file_sha256(p) for p in source_paths(root)}
    repository = Path(__file__).resolve().parents[1]
    reference_source = subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{REFERENCE}:src/pvcomm/storage/power_parquet.py"]
    )
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    with tempfile.TemporaryDirectory(prefix="power-arrow-reference-") as temporary:
        path = Path(temporary) / "reference.py"
        path.write_bytes(reference_source)
        spec = importlib.util.spec_from_file_location("pvcomm_power_arrow_reference", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("fixed Arrow reference could not be loaded")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        old_passed = module.verify_power_parquet(root)
        expected: dict[str, Any] = module.source_rows(root)
    new_passed = verify_power_parquet(root)
    snapshot = args.output_dir / "derived-source-copy"
    for relative in sources:
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, target)
    exported = export_power_parquet(snapshot)
    differences = []
    for name, fields in TABLES.items():
        table = pq.read_table(snapshot / "parsed" / VERSION / f"{name}.parquet")
        if not table.equals(pa.Table.from_pylist(expected[name], schema=schema(fields)), True):
            differences.append(name)
    unchanged = manifest_hash == file_sha256(root / "manifest.json") and sources == {
        p.relative_to(root).as_posix(): file_sha256(p) for p in source_paths(root)
    }
    copied = all(file_sha256(snapshot / relative) == digest for relative, digest in sources.items())
    report = dict(
        original_run_dir=str(root),
        manifest_sha256=manifest_hash,
        reference_commit=REFERENCE,
        reference_source_sha256=hashlib.sha256(reference_source).hexdigest(),
        legacy_verification_passed=old_passed,
        streaming_verification_passed=new_passed,
        streaming_export_verification_passed=verify_power_parquet(snapshot),
        differing_tables=differences,
        tables=exported["tables"],
        original_sources_unchanged=unchanged,
        copied_sources_hash_equal=copied,
        passed=old_passed and new_passed and not differences and unchanged and copied,
        scope="short_original_equivalence_not_168h_resource_acceptance",
        formal_release_eligible=False,
        **code_record(),
    )
    report["passed"] &= report["streaming_export_verification_passed"]
    with (args.output_dir / "report.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
