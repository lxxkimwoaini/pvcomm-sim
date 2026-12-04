"""Compare indexed command QC against the retained pre-change implementation.

Short retained development evidence only; this is not the 168h stress gate.
"""

import argparse
import json
import subprocess
import time
from bisect import bisect_right
from pathlib import Path
from typing import Any

from pvcomm.config.lab import load_v01_config
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.qc.commands import audit_commands
from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRows
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

REFERENCE = "f4666b0d4194922b4a9aa1b61009faf32d222563"


def evaluate(root: Path) -> dict[str, Any]:
    with EvidenceIndex(root) as evidence:
        return evaluate_indexed(root, evidence)


def evaluate_indexed(root: Path, evidence: EvidenceIndex) -> dict[str, Any]:
    reference_bytes = subprocess.check_output(
        ["git", "show", f"{REFERENCE}:src/pvcomm/qc/commands.py"]
    )
    reference: dict[str, Any] = {}
    exec(compile(reference_bytes, "retained_reference_commands.py", "exec"), reference)
    old_audit = reference["audit_commands"]
    config = load_v01_config(root / "scenario.yaml")
    manifest = json.loads((root / "manifest.json").read_bytes())
    master = read_jsonl(sorted((root / "observed").glob("master_events*.jsonl")))
    terminal = read_jsonl(sorted((root / "truth").glob("terminal_events*.jsonl")))
    objects_path = root / f"parsed/{PARSER_VERSION}/iec104_objects.jsonl"
    objects = read_jsonl([objects_path])
    states = read_jsonl(sorted((root / "truth").glob("electrical_state*.jsonl")))
    sources = (
        sorted((root / "observed").glob("master_events*.jsonl")),
        sorted((root / "truth").glob("terminal_events*.jsonl")),
        [objects_path],
    )
    for group, paths in enumerate(sources):
        ordinal = 0
        for path in paths:
            for row, location in evidence.file_records(path):
                if row.get("run_id") != manifest["run_id"]:
                    raise ValueError("cross-run evidence")
                evidence.add(
                    f"{group}:{ordinal}",
                    path.relative_to(root).as_posix(),
                    group,
                    row.get("station_id"),
                    row,
                    location=location,
                )
                ordinal += 1
    evidence.freeze()
    results = {}
    for index, station in enumerate(config.stations):
        physical = sorted(
            (
                s
                for s in states
                if s.get("source") in POWER_STATE_SOURCES and s["station_id"] == station.station_id
            ),
            key=lambda s: s["model_mono_ns"],
        )
        physical_times = [s["model_mono_ns"] for s in physical]

        def reachable(
            target: float,
            row: dict[str, Any],
            physical_times: list[int] = physical_times,
            physical: list[dict[str, Any]] = physical,
        ) -> float | None:
            i = bisect_right(physical_times, row["ts_mono_ns"]) - 1
            return min(target, physical[i]["p_avail_kw"]) if i >= 0 else None

        args = (
            master,
            terminal,
            objects,
            station.station_id,
            station.common_address,
            manifest["network"]["addresses"][index],
            reachable,
        )
        before = time.monotonic()
        expected = old_audit(*args)
        reference_s = time.monotonic() - before
        before = time.monotonic()
        actual = audit_commands(
            EvidenceRows(evidence, 0),
            EvidenceRows(evidence, 1),
            EvidenceRows(evidence, 2),
            station.station_id,
            station.common_address,
            manifest["network"]["addresses"][index],
            reachable,
        )
        results[station.station_id] = dict(
            exact_equal=actual == expected,
            commands=len(actual),
            reference_s=reference_s,
            indexed_s=time.monotonic() - before,
            outcomes=[r["outcome"] for r in actual],
        )
    return dict(
        passed=all(r["exact_equal"] for r in results.values()),
        stations=results,
        reference_code=REFERENCE,
        objects_sha256=file_sha256(objects_path),
        run_manifest_sha256=file_sha256(root / "manifest.json"),
        real_protocol_rerun=False,
        full_engineering_gate=False,
        stress_168h=False,
        source="independent_memory_reference_versus_immutable_offset_windows",
        **code_record(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.run_dir)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
