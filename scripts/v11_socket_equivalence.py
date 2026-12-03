"""Compare streamed syscall validation with the retained full-file reader."""

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from pvcomm.pipeline.dataset import code_record
from pvcomm.qc.socket_audit import audit_unobserved_tests, read_socket_calls, socket_call_window
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

REFERENCE = "76f8bacdebe910964c33aadb59066b50e0b3d348"


def evaluate(root: Path) -> dict[str, Any]:
    source = subprocess.check_output(["git", "show", f"{REFERENCE}:src/pvcomm/qc/socket_audit.py"])
    namespace: dict[str, Any] = {"__name__": "retained_socket_reference"}
    exec(compile(source, "retained_socket_reference.py", "exec"), namespace)
    manifest = json.loads((root / "manifest.json").read_bytes())
    before = time.monotonic()
    expected = namespace["read_socket_calls"](root, manifest)
    reference_s = time.monotonic() - before
    before = time.monotonic()
    actual = read_socket_calls(root, manifest)
    streamed_s = time.monotonic() - before
    exact = expected == actual
    del actual
    start = min(r["ts_utc_ns"] for r in expected)
    end = max(r["ts_utc_ns"] for r in expected) + 1
    middle = (start + end) // 2
    selected, count = socket_call_window(root, manifest, middle, end)
    window_equal = selected == [r for r in expected if middle <= r["ts_utc_ns"] < end]
    window_equal &= count == len(expected)
    audit_equal: bool | None = None
    audit: dict[str, Any] | None = None
    fault = root / "truth/fault/effective.json"
    if fault.exists():
        config = json.loads(fault.read_bytes())
        if config["fault"]["fault_type"] == "A01":
            events = read_jsonl([root / "truth/fault/events.jsonl"])
            targets = tuple(config["fault"]["scope"]["station_ids"])
            audit = audit_unobserved_tests(root, events, targets)
            audit_equal = audit == namespace["audit_unobserved_tests"](root, events, targets)
    return dict(
        passed=exact and window_equal and audit_equal is not False,
        complete_calls_equal=exact,
        event_window_equal=window_equal,
        calls=count,
        audit_equal=audit_equal,
        audit=audit,
        timings=dict(full_reader_s=reference_s, streamed_reader_s=streamed_s),
        reference_code=REFERENCE,
        run_manifest_sha256=file_sha256(root / "manifest.json"),
        strace_disabled=False,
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
