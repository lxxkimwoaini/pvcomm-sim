"""Read-only association of actual event, business and independent observable evidence."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_layers import evaluate_longrun_layers


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = evaluate_longrun_layers(args.run_dir, args.rules)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            dict(run_id=report["run_id"], events=report["events"], formal_release_eligible=False),
            indent=2,
        )
    )
    return (
        0
        if report["service_evidence"]["independent_service_audit"]["passed"]
        and report["independent_association_audit"]["passed"]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
