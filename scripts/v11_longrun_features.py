"""Export one development run; no training, dataset assignment or formal release."""

import argparse
import json
from pathlib import Path

from pvcomm.pipeline.longrun_features import export_longrun_features
from pvcomm.pipeline.longrun_validity import SCALES


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run-dir", "layers", "validity", "rules", "output-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--scale", choices=list(SCALES), required=True)
    args = parser.parse_args()
    report = export_longrun_features(
        args.run_dir, args.layers, args.validity, args.rules, args.output_dir, args.scale
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
