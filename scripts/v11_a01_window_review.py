"""Fixed legacy A01 comparison on a short original; no new protocol or production."""

import argparse
import copy
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

from pvcomm.config.faults import FaultScenarioConfig
from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.experiment import classify_quality
from pvcomm.qc.fault import audit_operations
from pvcomm.qc.longrun_a01 import audit_windowed_socket, windowed_fragments
from pvcomm.qc.protocol_index import ProtocolIndex
from pvcomm.qc.v01 import evaluate_run
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

REFERENCE = "fe857c22f1e8d5a4d593678ebfd4218500afefb8"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = args.run_dir.resolve()
    manifest_hash = file_sha256(root / "manifest.json")
    manifest = json.loads((root / "manifest.json").read_bytes())
    config = FaultScenarioConfig.model_validate_json(
        (root / "truth/fault/effective.json").read_bytes()
    )
    if config.fault.fault_type != "A01" or config.background.simulation.protocol.duration_s > 3600:
        raise ValueError("legacy equivalence requires a short original A01")
    events = read_jsonl([root / "truth/fault/events.jsonl"])
    if not audit_operations(config, manifest, events)["passed"]:
        raise ValueError("actual original A01 operations did not pass")
    start = next(r["ts_event_utc_ns"] for r in events if r["event_type"] == "fault_active")
    end = min(r["ts_event_utc_ns"] for r in events if r["event_type"] == "restore_requested")
    stations = {s.station_id: s.address for s in config.background.simulation.protocol.stations}
    windows = [
        dict(
            fault_event_id=config.fault.event_id,
            station_id=s,
            address=stations[s],
            start_utc_ns=start,
            end_utc_ns=end,
        )
        for s in config.target_stations()
    ]
    repository = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="a01-window-reference-") as temporary:
        modules = {}
        for name in ("socket_audit", "fault_fragments"):
            path = Path(temporary) / f"{name}.py"
            path.write_bytes(
                subprocess.check_output(
                    ["git", "-C", str(repository), "show", f"{REFERENCE}:src/pvcomm/qc/{name}.py"]
                )
            )
            spec = importlib.util.spec_from_file_location(f"pvcomm_a01_reference_{name}", path)
            if spec is None or spec.loader is None:
                raise RuntimeError("fixed A01 reference could not be loaded")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[name] = module
        legacy_socket = modules["socket_audit"].audit_unobserved_tests(
            root, events, config.target_stations()
        )
        strict = classify_quality(evaluate_run(root))
        with ProtocolIndex(root, manifest) as index:
            actual_socket = audit_windowed_socket(root, manifest, index.captures, windows, stations)
            actual_fragments = windowed_fragments(strict, index.captures, windows, tuple(stations))
            legacy_fragments = modules["fault_fragments"].account_control_gaps(
                copy.deepcopy(strict),
                index.captures,
                list(stations.items()),
                config.target_stations(),
                start,
                end,
            )
    resolved = [
        {k: v for k, v in row.items() if k != "fault_event_id"}
        for row in actual_socket.get("resolved", [])
    ]
    equal = (
        actual_socket.get("passed") is legacy_socket.get("passed") is True
        and actual_socket["count"] == legacy_socket["count"]
        and actual_socket["syscall_count"] == legacy_socket["syscall_count"]
        and resolved == legacy_socket["resolved"]
        and actual_fragments["passed"] is legacy_fragments["passed"] is True
        and manifest_hash == file_sha256(root / "manifest.json")
    )
    report = dict(
        manifest_sha256=manifest_hash,
        original_run_dir=str(root),
        reference_commit=REFERENCE,
        legacy_socket=legacy_socket,
        windowed_socket=actual_socket,
        legacy_fragments=legacy_fragments,
        windowed_fragments=actual_fragments,
        strict_normal_protocol_quality_passed=strict["passed"],
        exact_socket_resolution_equal=resolved == legacy_socket.get("resolved"),
        passed=equal,
        scope="short_legacy_A01_equivalence_not_live_multievent_acceptance",
        formal_release_eligible=False,
        **code_record(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if equal else 1


if __name__ == "__main__":
    raise SystemExit(main())
