"""Read-only physical QC with complete streaming feeder diagnostics; no release."""

import argparse
import json
from pathlib import Path

from pvcomm.qc.power import export_streamed_power


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = export_streamed_power(args.run_dir, args.output_dir)
    print(
        json.dumps(
            dict(
                run_id=report["run_id"],
                qc_passed=report["passed"],
                diagnostics=report["diagnostics_artifact"],
                formal_release_eligible=False,
            ),
            indent=2,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
