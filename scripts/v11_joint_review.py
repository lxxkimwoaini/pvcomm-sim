"""Run retained protocol/physical/business/clock QC and local event qualification."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_certification import export_joint_validity


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = export_joint_validity(args.run_dir, args.rules, args.output_dir)
    print(
        json.dumps(
            dict(
                run_id=result["run_id"],
                quality=result["quality_checks"],
                clocks_passed=result["clock_review"]["passed"],
                events=result["event_reviews"],
                station_timeline=result["station_timeline"],
                formal_release_eligible=False,
            ),
            indent=2,
        ),
        flush=True,
    )
    return (
        0
        if (
            result["protocol_coverage_status"] == result["physical_quality_status"] == "passed"
            and result["clock_review"]["passed"]
            and all(r["event_qc_status"] == "valid" for r in result["event_reviews"])
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
