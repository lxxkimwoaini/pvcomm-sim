"""Read-only inventory of retained run weather, including startup and failed tails.

This inventories evidence; it never allocates production dates or opens test features.
Retired evidence inventories must be supplied separately and are reported, not guessed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(roots: list[Path]) -> dict[str, Any]:
    runs: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    occupied: set[str] = set()
    seen: set[Path] = set()
    for root in roots:
        if not root.is_dir():
            errors.append({"path": str(root), "error": "inventory root is unavailable"})
            continue
        for path in sorted(root.rglob("power_config.json")):
            path = path.resolve()
            if path in seen:
                continue
            seen.add(path)
            try:
                config = json.loads(path.read_bytes())
                manifest_path = path.parent / "manifest.json"
                manifest = json.loads(manifest_path.read_bytes())
                duration = config["protocol"]["duration_s"]
                # Reserve the whole configured interval even for partial/failed runs.
                # This is conservative source exclusion, not claimed actual duration.
                for station, weather in {
                    "shared": config["weather"],
                    **config.get("weather_by_station", {}),
                }.items():
                    start = datetime.fromisoformat(weather["source_start"].replace("Z", "+00:00"))
                    last = start + timedelta(seconds=duration, microseconds=-1)
                    hour = start.replace(minute=0, second=0, microsecond=0)
                    end = last.replace(minute=0, second=0, microsecond=0)
                    dates: set[str] = set()
                    while hour <= end:
                        dates.add(hour.date().isoformat())
                        hour += timedelta(hours=1)
                    occupied.update(dates)
                    runs.append(
                        {
                            "run_id": config["protocol"]["run_id"],
                            "path": str(path.parent),
                            "station": station,
                            "status": manifest["status"],
                            "source_id": weather["source_id"],
                            "source_sha256": weather["sha256"],
                            "start_utc": start.isoformat(),
                            "end_exclusive_utc": (start + timedelta(seconds=duration)).isoformat(),
                            "reservation_basis": (
                                "configured_superset_including_startup_failed_and_teardown"
                            ),
                            "dates": sorted(dates),
                            "config_sha256": digest(path),
                        }
                    )
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append({"path": str(path), "error": str(exc)})
    return {
        "schema_version": "1.1-source-inventory.1",
        "roots": [str(r) for r in roots],
        "occupied_dates": sorted(occupied),
        "sources": runs,
        "errors": errors,
        "retired_or_remote_evidence_reconciliation_required": True,
        "production_freeze_allowed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    report = inventory(args.roots)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
