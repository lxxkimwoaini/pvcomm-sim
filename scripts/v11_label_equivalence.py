"""Compare complete legacy labels against the retained pre-streaming evaluator.

Short existing evidence only. This never publishes labels or certifies the
still-unimplemented long-run event label/QC pipeline.
"""

import argparse
import json
import subprocess
import sys
import time
import types
from pathlib import Path
from typing import Any

from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.labels import build_labels, load_label_inputs
from pvcomm.qc.labels import audit_label_records
from pvcomm.storage.hashing import file_sha256

REFERENCE = "61fa4acd883c9ccd21f2a6c0db267da4a1954a0b"


def evaluate(root: Path) -> dict[str, Any]:
    source = subprocess.check_output(["git", "show", f"{REFERENCE}:src/pvcomm/pipeline/labels.py"])
    module = types.ModuleType("retained_label_reference")
    sys.modules[module.__name__] = module
    exec(compile(source, "retained_label_reference.py", "exec"), module.__dict__)
    qc_source = subprocess.check_output(["git", "show", f"{REFERENCE}:src/pvcomm/qc/labels.py"])
    qc_reference = types.ModuleType("retained_label_qc_reference")
    sys.modules[qc_reference.__name__] = qc_reference
    exec(compile(qc_source, "retained_label_qc_reference.py", "exec"), qc_reference.__dict__)
    with (
        load_label_inputs(root, indexed=False) as reference_inputs,
        load_label_inputs(root) as inputs,
    ):
        input_equivalence = inputs.hashes == reference_inputs.hashes and all(
            len(expected_rows) == len(actual_rows)
            and all(a == b for a, b in zip(expected_rows, actual_rows, strict=True))
            for expected_rows, actual_rows in (
                (reference_inputs.master, inputs.master),
                (reference_inputs.terminal, inputs.terminal),
                (reference_inputs.states, inputs.states),
                (reference_inputs.objects, inputs.objects),
            )
        )
        before = time.monotonic()
        expected = module.__dict__["build_labels"](reference_inputs)
        reference_s = time.monotonic() - before
        before = time.monotonic()
        actual = build_labels(inputs)
        streamed_s = time.monotonic() - before
        expected_qc = qc_reference.__dict__["audit_label_records"](reference_inputs, expected)
        actual_qc = audit_label_records(inputs, actual)
        result = dict(
            passed=input_equivalence
            and actual == expected
            and actual_qc == expected_qc
            and actual_qc["passed"],
            complete_input_rows_equal=input_equivalence,
            exact_labels_equal=actual == expected,
            independent_qc_equal=actual_qc == expected_qc,
            independent_qc=actual_qc,
            stations=len(actual),
            findings=sum(len(r.findings) for r in actual),
            timings=dict(full_sort_s=reference_s, streamed_points_s=streamed_s),
            reference_code=REFERENCE,
            independent_qc_reference_code=REFERENCE,
            run_manifest_sha256=file_sha256(root / "manifest.json"),
            labels_written=False,
            real_protocol_rerun=False,
            stress_168h=False,
            longrun_labels_ready=False,
            temporary_index_bytes=sum(
                p.stat().st_size
                for p in Path(inputs.index.temporary.name).rglob("*")
                if p.is_file()
            )
            if inputs.index
            else None,
            **code_record(),
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = evaluate(args.run_dir)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
