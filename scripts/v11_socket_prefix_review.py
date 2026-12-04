"""Project retained real full syscall evidence, without changing its source run.

Derived prefix traces are comparison artifacts, never newly collected evidence.
This proves the retained TESTFR semantics, not ptrace overhead or a resource gate.
"""

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from pvcomm.capture.socket_audit import BOUNDED_VERSION, PREFIX_BYTES, VERSION
from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.socket_audit import (
    PREFIX,
    SEND,
    _socket_lines,
    audit_unobserved_tests,
    read_socket_calls,
    resolve_test_attempts,
)
from pvcomm.qc.v01 import _iter_raw_messages
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl


def project_call(row: dict[str, Any]) -> dict[str, Any]:
    result = dict(row)
    if row["operation"] == "sendto":
        complete = row["size"] <= PREFIX_BYTES
        result.update(
            payload_prefix_hex=row["data_hex"][: PREFIX_BYTES * 2],
            payload_complete=complete,
            data_hex=row["data_hex"] if complete else None,
        )
    return result


def project_trace(path: Path, destination: Path) -> None:
    """Keep source line identities; discard only long send payload suffixes."""
    with destination.open("x", encoding="utf-8", newline="\n") as output:
        for line in _socket_lines(path):
            match = PREFIX.fullmatch(line)
            if match is not None and match[2] == "sendto":
                payload = SEND.fullmatch(match[5])
                if payload is None:
                    raise ValueError("source TCP send syntax is unsupported")
                if int(payload[2]) > PREFIX_BYTES:
                    escaped = payload[1]
                    line = line.replace(f'"{escaped}"', f'"{escaped[: PREFIX_BYTES * 4]}"...', 1)
            output.write(line + "\n")


def evaluate(root: Path, destination: Path) -> dict[str, Any]:
    destination.mkdir(parents=True, exist_ok=False)
    try:
        manifest = json.loads((root / "manifest.json").read_bytes())
        if manifest["socket_audit"]["version"] != VERSION:
            raise ValueError("comparison requires retained full syscall evidence")
        expected = read_socket_calls(root, manifest)  # Exhaust and validate the full source first.
        derived = copy.deepcopy(manifest)
        audit = derived["socket_audit"]
        audit.update(
            version=BOUNDED_VERSION,
            profile="testfr_prefix_v1",
            payload_limit_bytes=PREFIX_BYTES,
            payload_semantics="prefix_only_full_payload_in_P0_P1",
        )
        (destination / "truth/socket_audit").mkdir(parents=True)
        source_bytes = prefix_bytes = 0
        for item in audit["files"]:
            original, projected = root / item["path"], destination / item["path"]
            project_trace(original, projected)
            source_bytes += original.stat().st_size
            prefix_bytes += projected.stat().st_size
            item["sha256"] = file_sha256(projected)
        (destination / "projection-manifest.json").write_text(
            json.dumps(derived, indent=2) + "\n", encoding="utf-8"
        )
        actual = read_socket_calls(destination, derived)
        audit_expected = audit_actual = None
        audit_equal: bool | None = None
        fault_path = root / "truth/fault/effective.json"
        if fault_path.exists():
            fault = json.loads(fault_path.read_bytes())
            if fault["fault"]["fault_type"] == "A01":
                events = list(iter_jsonl([root / "truth/fault/events.jsonl"]))
                targets = tuple(fault["fault"]["scope"]["station_ids"])
                audit_expected = audit_unobserved_tests(root, events, targets)
                if not audit_expected["passed"]:
                    raise ValueError(
                        "source A01 audit failed; cannot assert a successful equivalence"
                    )
                ids = {r["raw_event_id"] for r in audit_expected["resolved"]}
                extras = [
                    r
                    for r in _iter_raw_messages(
                        iter_jsonl(sorted((root / "observed").glob("master_apdu_events*.jsonl")))
                    )
                    if r["event_id"] in ids
                ]
                if len(extras) != len(ids):
                    raise ValueError("source unobserved callbacks cannot be identified uniquely")
                start = next(
                    r["ts_event_utc_ns"] for r in events if r["event_type"] == "fault_active"
                )
                end = min(
                    r["ts_event_utc_ns"] for r in events if r["event_type"] == "restore_requested"
                )
                config = json.loads((root / "effective_config.json").read_bytes())
                audit_actual = resolve_test_attempts(
                    extras,
                    [r for r in actual if start <= r["ts_utc_ns"] < end],
                    {
                        s["station_id"]: s["address"]
                        for s in config["stations"]
                        if s["station_id"] in targets
                    },
                    start,
                    end,
                )
                audit_actual.update(syscall_count=len(actual), scope=audit_expected["scope"])
                projected_audit = copy.deepcopy(audit_expected)
                for resolved in projected_audit["resolved"]:
                    resolved["send"] = project_call(resolved["send"])
                audit_equal = projected_audit == audit_actual
        result = dict(
            passed=actual == [project_call(r) for r in expected] and audit_equal is not False,
            complete_call_projection_equal=actual == [project_call(r) for r in expected],
            calls=len(actual),
            full_payloads_removed=sum(r.get("payload_complete") is False for r in actual),
            source_bytes=source_bytes,
            projected_bytes=prefix_bytes,
            A01_audit_equal=audit_equal,
            A01_full_audit=audit_expected,
            A01_prefix_audit=audit_actual,
            source_manifest_sha256=file_sha256(root / "manifest.json"),
            projection_manifest_sha256=file_sha256(destination / "projection-manifest.json"),
            scope="derived_prefix_projection_of_real_source_not_new_collection",
            live_bounded_collection=False,
            engineering_gate_complete=False,
            stress_168h=False,
            formal_release_eligible=False,
            **code_record(),
        )
        (destination / "report.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        return result
    except Exception as exc:
        (destination / "error.json").write_text(
            json.dumps(dict(error=str(exc), formal_release_eligible=False)) + "\n", encoding="utf-8"
        )
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.run_dir, args.output_dir)
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
