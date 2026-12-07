"""Read-only business feature equivalence on retained short protocol evidence."""

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.features import Observations, business_features
from pvcomm.storage.hashing import file_sha256

REFERENCE = "70964d6a639dd55c50524efffa211881e8e26db2"


def evaluate(root: Path) -> dict[str, Any]:
    source = subprocess.check_output(
        ["git", "show", f"{REFERENCE}:src/pvcomm/pipeline/features.py"]
    )
    namespace: dict[str, Any] = {"__name__": "retained_feature_reference"}
    exec(compile(source, "retained_feature_reference.py", "exec"), namespace)
    previous = namespace["business_features"]
    manifest = json.loads((root / "manifest.json").read_bytes())
    timings = {"reference_s": 0.0, "indexed_s": 0.0}
    differences: list[dict[str, Any]] = []
    checked = 0
    with tempfile.TemporaryDirectory(prefix=".feature-equivalence-", dir=root) as temporary:
        db = Observations(Path(temporary) / "working.sqlite")
        try:
            config = db.load(root, dict(run_id=manifest["run_id"]))
            bounds = db.connection.execute("SELECT min(ts),max(ts) FROM r").fetchone()
            # Strict cursor equality and immediately-after arrival, plus full 1s axis.
            cursors = {
                t
                for (t,) in db.connection.execute(
                    "SELECT ts FROM r WHERE kind='master' "
                    "AND json_extract(detail,'$.event_type')!='master_observed_point'"
                )
            }
            cursors |= {t + 1 for t in cursors}
            cursors.update(range(bounds[0], bounds[1] + 1, 10**9))
            for end in sorted(cursors):
                for station in config["protocol"]["stations"]:
                    before = time.monotonic()
                    expected = previous(db, station, end)
                    timings["reference_s"] += time.monotonic() - before
                    before = time.monotonic()
                    actual = business_features(db, station, end)
                    timings["indexed_s"] += time.monotonic() - before
                    checked += 1
                    if expected != actual and len(differences) < 100:
                        differences.append(dict(station=station["station_id"], end=end))
        finally:
            db.close()
    return dict(
        passed=not differences,
        checked_station_cursors=checked,
        differences=differences,
        timings=timings,
        reference_code=REFERENCE,
        run_manifest_sha256=file_sha256(root / "manifest.json"),
        feature_contract_changed=False,
        real_protocol_rerun=False,
        stress_168h=False,
        **code_record(),
    )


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
