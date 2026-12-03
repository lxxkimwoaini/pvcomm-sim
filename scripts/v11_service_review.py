"""Read-only full-axis service findings and independent business evidence checks."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_services import evaluate_longrun_services


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = evaluate_longrun_services(args.run_dir)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "findings"}, indent=2))
    return 0 if report["independent_service_audit"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
