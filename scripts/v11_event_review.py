"""Read-only local event diagnostics for retained real long-run development evidence."""

import argparse
import json
from pathlib import Path

from pvcomm.qc.longrun_events import evaluate_longrun_events


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = evaluate_longrun_events(args.run_dir)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["all_mechanisms_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
