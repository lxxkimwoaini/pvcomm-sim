"""Wait for the frozen normal queue, then export through the existing dataset pipeline.

This is a single production handoff, not a scheduler or model evaluation service.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from build_v10_dataset import export_snapshot

from pvcomm.pipeline.dataset import code_record


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def freeze_release_plan(week: Path, imported: Path, release_plan: Path, legacy: list[Path]) -> None:
    protocol = read(imported / "original_plan/protocol.json")
    frozen = read(week / "protocol.json")
    transfer = read(imported / "transfer-manifest.json")
    if not read(imported / "transfer-verification.json")["passed"]:
        raise ValueError("imported evidence verification failed")
    if code_record()["code_dirty"]:
        raise ValueError("processing checkout must be frozen and clean")
    release_plan.mkdir(parents=True, exist_ok=False)
    for name, expected in protocol["batch_sha256"].items():
        source = imported / f"original_plan/{name}.json"
        if sha(source) != expected:
            raise ValueError("original production batch changed")
        (release_plan / source.name).write_bytes(source.read_bytes())
    protocol.update(
        code_version=frozen["code_version"],
        parent_production_protocol_sha256=sha(imported / "original_plan/protocol.json"),
        week_protocol=str(week / "protocol.json"),
        week_protocol_sha256=sha(week / "protocol.json"),
        original_test_dates=protocol["test_dates"],
        date_roles=frozen["date_roles"],
        test_dates=sorted(
            {
                *protocol["test_dates"],
                *(d for d, role in frozen["date_roles"].items() if role == "test"),
            }
        ),
        development_dataset=str(imported / "development"),
        production_roots=[str(imported / "runs"), frozen["output"], *map(str, legacy)],
        run_relocations={k: str(imported / v) for k, v in transfer["run_relocations"].items()},
        transfer_manifest_sha256=sha(imported / "transfer-manifest.json"),
        processing_code=code_record(),
        processing_entrypoints={
            name: sha(Path(__file__).with_name(name))
            for name in ("finalize_server_week.py", "build_v10_dataset.py")
        },
        production_simulation_code=frozen["code_version"],
        weather_sources={
            "72a8d6275ef89029b6b34e73d0cc68708ee749eef69dcf59abe65d0fe13346bd": str(
                Path.home() / "pvcomm-sim/data/nasa-power-huixian-202406-month"
            )
        },
        continuity="independent initialized segments, no timestamp modification",
    )
    (release_plan / "protocol.json").write_text(
        json.dumps(protocol, indent=2, sort_keys=True) + "\n"
    )


def finalize(week: Path, plan: Path, destination: Path, *, wait: bool) -> dict[str, Any]:
    protocol = read(plan / "protocol.json")
    if sha(week / "protocol.json") != protocol["week_protocol_sha256"]:
        raise ValueError("production protocol changed")
    if code_record() != protocol["processing_code"]:
        raise ValueError("processing source changed")
    for name, expected in protocol["processing_entrypoints"].items():
        if sha(Path(__file__).with_name(name)) != expected:
            raise ValueError("processing entrypoint changed")
    if destination.exists():
        raise FileExistsError("choose a new immutable dataset destination")
    while True:
        index = read(week / "parallel-index.json")
        if index["status"] in ("completed", "completed_with_failures"):
            break
        if not wait:
            raise RuntimeError("production not yet complete; no final dataset claimed")
        time.sleep(30)
    result = export_snapshot(plan, Path(protocol["production_roots"][1]), destination)
    print(json.dumps({k: v for k, v in result.items() if k != "scales"}), flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "export"))
    parser.add_argument("--week", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--imported", type=Path)
    parser.add_argument("--legacy", type=Path, nargs="*", default=[])
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    if args.action == "freeze":
        freeze_release_plan(args.week, args.imported, args.plan, args.legacy)
    else:
        finalize(args.week, args.plan, args.destination, wait=args.wait)


if __name__ == "__main__":
    main()
