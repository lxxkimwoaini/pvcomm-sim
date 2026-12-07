"""Read-only short-original equality against fixed full-list schedule/maintenance QC."""

import argparse
import importlib.util
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from pvcomm.config.scenes import ScenarioConfig
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.qc.schedule import audit_normal_evidence, version_for
from pvcomm.qc.schedule_index import ScheduleEvidence
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl

REFERENCE = "8542d0b4417f43e37ee698fd0f584f2bafbc0873"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = args.run_dir.resolve()
    scene = ScenarioConfig.model_validate_json(
        (root / "truth/scenario/effective.json").read_bytes()
    )
    if scene.simulation.protocol.duration_s > 3600:
        raise ValueError("full-list reference is restricted to retained short originals")
    manifest = json.loads((root / "manifest.json").read_bytes())
    recorded_path = root / "qc" / version_for(scene) / "report.json"
    recorded = json.loads(recorded_path.read_bytes())
    assessments = recorded["experiment_quality"]["command_assessments"]
    groups = [
        list((root / "observed").glob("master_events*.jsonl")),
        list((root / "truth").glob("terminal_events*.jsonl")),
        [root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl"],
        list((root / "truth").glob("electrical_state*.jsonl")),
    ]
    files = [
        root / "manifest.json",
        root / "truth/scenario/effective.json",
        recorded_path,
        *(path for group in groups for path in group),
    ]
    hashes = {p.relative_to(root).as_posix(): file_sha256(p) for p in files}
    repository = Path(__file__).resolve().parents[1]
    before = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="pvcomm-schedule-reference-") as temporary:
        modules: dict[str, Any] = {}
        for name in ("schedule", "maintenance"):
            path = Path(temporary) / f"{name}.py"
            path.write_bytes(
                subprocess.check_output(
                    [
                        "git",
                        "-C",
                        str(repository),
                        "show",
                        f"{REFERENCE}:src/pvcomm/qc/{name}.py",
                    ]
                )
            )
            spec = importlib.util.spec_from_file_location(f"pvcomm_{name}_reference", path)
            if spec is None or spec.loader is None:
                raise RuntimeError("could not load fixed schedule reference")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[name] = module
        master, terminal, objects, states = [read_jsonl(group) for group in groups]
        states = [s for s in states if s.get("source") in POWER_STATE_SOURCES]
        business = modules["schedule"].audit_schedule(
            scene, master, terminal, objects, assessments, states
        )
        maintenance = (
            modules["maintenance"].audit_maintenance(
                scene, manifest, master, terminal, objects, states
            )
            if scene.maintenance_windows
            else {"passed": True, "stations": {}}
        )
        reference_duration = time.monotonic() - before
    before = time.monotonic()
    with ScheduleEvidence(root) as indexed:
        actual_business, actual_maintenance, telemetry = audit_normal_evidence(
            scene, manifest, assessments, *(indexed.rows(group) for group in range(4))
        )
    indexed_duration = time.monotonic() - before
    checks = dict(
        scheduled_business_equal=business == actual_business == recorded["scheduled_business"],
        maintenance_equal=maintenance == actual_maintenance == recorded["authorized_maintenance"],
        telemetry_equal=telemetry == recorded["telemetry_and_initial_interrogation"],
        original_sources_unchanged=hashes
        == {p.relative_to(root).as_posix(): file_sha256(p) for p in files},
    )
    report = dict(
        passed=all(checks.values()),
        checks=checks,
        reference_commit=REFERENCE,
        run_id=manifest["run_id"],
        manifest_sha256=hashes["manifest.json"],
        reference_duration_s=reference_duration,
        indexed_duration_s=indexed_duration,
        reference_schedule_overall_passed=recorded["passed"],
        scheduled_business=actual_business,
        authorized_maintenance=actual_maintenance,
        telemetry_and_initial_interrogation=telemetry,
        source_sha256=hashes,
        scope="read_only_short_schedule_equivalence_not_real_protocol_or_168h_gate",
        formal_release_eligible=False,
        **code_record(),
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k
                not in (
                    "scheduled_business",
                    "authorized_maintenance",
                    "telemetry_and_initial_interrogation",
                    "source_sha256",
                )
            },
            indent=2,
        ),
        flush=True,
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
