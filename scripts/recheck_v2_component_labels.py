"""Separate research derivation; original labels/QC and V1.0 are never overwritten."""

import argparse
import json
from pathlib import Path
from typing import Any

from pvcomm.pipeline.labels import load_label_inputs, write_labels
from pvcomm.qc.labels import audit_label_files


def recheck(root: Path, output: Path) -> dict[str, Any]:
    if output.resolve() == root.resolve() or root.resolve() in output.resolve().parents:
        raise ValueError("research recheck must be outside the retained run")
    output.mkdir(parents=True, exist_ok=False)
    with load_label_inputs(root) as inputs:
        labels = write_labels(root, inputs, destination=output / "labels")
        qc = audit_label_files(
            root, inputs, label_folder=output / "labels", destination=output / "qc"
        )
    result = dict(labels=labels, qc=qc, scope="component_source_compatibility_recheck_not_V1.0")
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = recheck(args.run_dir, args.output)
    print(json.dumps(result))
    raise SystemExit(0 if result["qc"]["passed"] else 1)


if __name__ == "__main__":
    main()
