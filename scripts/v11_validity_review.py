"""Read-only validity review; retained layer evidence and original logs are never edited."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_validity import review_longrun_validity
from pvcomm.storage.hashing import file_sha256


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--layers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    layers = json.loads(args.layers.read_bytes())
    report = review_longrun_validity(args.run_dir, layers)
    report["layer_report_sha256"] = file_sha256(args.layers)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            dict(
                run_id=report["run_id"],
                clocks_passed=report["clock_review"]["passed"],
                station_timeline=report["station_timeline"],
                formal_release_eligible=False,
            ),
            indent=2,
        )
    )
    return 0 if report["clock_review"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
