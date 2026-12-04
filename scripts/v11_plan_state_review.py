"""Read-only offline forecast of one plan; never starts protocol or production."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_planning import write_plan_review


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = write_plan_review(args.plan_file, args.output)
    print(
        json.dumps(
            dict(
                version=report["version"],
                associated_controls_passed=report["associated_controls_passed"],
                stations=[
                    dict(
                        station_id=s["station_id"],
                        samples=s["sample_count"],
                        controls=len(s["control_state_chain"]),
                        available_seconds=s["availability_seconds"],
                    )
                    for s in report["stations"]
                ],
                production_freeze_allowed=False,
            ),
            indent=2,
        ),
        flush=True,
    )
    return 0 if report["associated_controls_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
