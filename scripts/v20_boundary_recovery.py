"""Freeze one bounded corrective rerun; keep the original V2 queue immutable."""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

import server_parallel as base

TARGET = "item_419"
RUNTIME = "src/pvcomm/power/runtime.py"
# The existing read-only web lookup fix was already frozen/validated in b8d40bf.
# It is not imported by laboratory workers; freeze its exact bytes as well.
EXISTING_WEB = {
    "src/pvcomm/web/runs.py": "a0127283aa7574e345ee97b7eb06caffb96396b21beea470e487950c34c673fa"
}


def approved_source_change(name: str, hashes: list[str]) -> bool:
    return name == RUNTIME or hashes[0] == hashes[1] or EXISTING_WEB.get(name) == hashes[1]


def verify_recovery(plan: Path, protocol: dict[str, Any]) -> None:
    reference = protocol["boundary_recovery"]
    evidence_path = Path(reference["path"])
    if base.digest(evidence_path) != reference["sha256"]:
        raise ValueError("recovery evidence changed")
    evidence = base.read(evidence_path)
    for name, digest in evidence["original_files"].items():
        if base.digest(Path(name)) != digest:
            raise ValueError("original production evidence changed")
    original = base.verify(Path(evidence["original_plan"]))
    old = {w["worker_id"]: w for w in original["workers"]}
    if len(protocol["workers"]) != len(old) or len(old) != 420:
        raise ValueError("recovery membership changed")
    if len({w["worker_id"] for w in protocol["workers"]}) != len(old):
        raise ValueError("duplicate recovery member")
    for worker in protocol["workers"]:
        previous = old[worker["worker_id"]]
        expected = dict(previous, code_version=original["code_version"])
        if worker["worker_id"] == TARGET:
            expected.update(
                output=evidence["corrective_output"],
                attempt_run_ids=evidence["corrective_attempt_run_ids"],
                code_version=protocol["code_version"],
            )
        if worker != expected:
            raise ValueError("unapproved recovery member/config/source change")
    old_app, new_app = Path(original["application"]), Path(protocol["application"])
    for name, hashes in evidence["source_files"].items():
        if [base.digest(old_app / name), base.digest(new_app / name)] != hashes:
            raise ValueError("recovery source comparison changed")
        if not approved_source_change(name, hashes):
            raise ValueError("scientific model/label/feature source changed")
    if set(evidence["source_files"]) != {
        p.relative_to(new_app).as_posix() for p in (new_app / "src").rglob("*.py")
    }:
        raise ValueError("unverified scientific source file")


def freeze(original_plan: Path, application: Path, plan: Path, output: Path) -> None:
    from server_v20 import verify

    from pvcomm.config.batch import BatchConfig
    from pvcomm.scenario.batch import validate_resume

    original = verify(original_plan)
    index = base.read(original_plan / "parallel-index.json")
    failed = [w for w in index["workers"].values() if w["status"] != "completed"]
    if (
        index["status"] != "completed_with_failures"
        or len(failed) != 1
        or failed[0]["worker_id"] != TARGET
        or base.identity_alive(failed[0])
    ):
        raise ValueError("expected exactly the stopped boundary failure")
    identity = base.read(original_plan / "coordinator-identity.json")
    if base.identity_alive(identity):
        raise ValueError("original coordinator is still running")
    state_path = Path(failed[0]["output"]) / "manifest.json"
    state = base.read(state_path)
    validate_resume(
        BatchConfig.model_validate(base.read(Path(failed[0]["config"]))),
        state_path.parent,
        state,
    )
    attempts = state["tasks"][0]["attempts"]
    if len(attempts) != 2 or any(
        a.get("error") != "ValueError: weather interval does not cover simulation time"
        or a["status"] != "failed"
        or a["elapsed_s"] >= 1
        for a in attempts
    ):
        raise ValueError("failure is not the pre-communication weather boundary defect")
    code = base.source_record(application)
    if code["code_dirty"]:
        raise ValueError("corrective source must be clean and frozen")
    if plan.exists() or output.exists():
        raise FileExistsError("recovery must use fresh plan and output paths")
    original_files = {
        str(p): base.digest(p)
        for p in [
            original_plan / "protocol.json",
            original_plan / "parallel-index.json",
            original_plan / "task-metadata.json",
            state_path,
        ]
    }
    source_files = {
        p.relative_to(application).as_posix(): [
            base.digest(Path(original["application"]) / p.relative_to(application)),
            base.digest(p),
        ]
        for p in (application / "src").rglob("*.py")
    }
    if source_files[RUNTIME][0] == source_files[RUNTIME][1] or any(
        not approved_source_change(name, hashes) for name, hashes in source_files.items()
    ):
        raise ValueError("only the reviewed interval lifecycle correction is allowed")
    new_ids = [f"run_{uuid.uuid4().hex}" for _ in range(2)]
    evidence = dict(
        version="v20-boundary-correction.1",
        created_at=base.now(),
        reason="preflight incorrectly required future weather beyond the physical interval",
        original_plan=str(original_plan),
        original_files=original_files,
        original_failed_output=failed[0]["output"],
        original_failed_attempts=attempts,
        corrective_output=str(output / TARGET),
        corrective_attempt_run_ids=new_ids,
        source_files=source_files,
        unchanged="all scenarios, weather bytes, seeds, roles, physics equations and contracts",
        retries="original two exhausted and retained; separate corrective job capped at two",
    )
    plan.mkdir(parents=True)
    output.mkdir(parents=True)
    base.save(plan / "recovery.json", evidence)
    for name in (
        "tasks.json",
        "date-audit.json",
        "six-fault-acceptance.json",
        "eight-worker-acceptance.json",
    ):
        shutil.copyfile(original_plan / name, plan / name)
    meta = base.read(original_plan / "task-metadata.json")
    for task_id in failed[0]["task_ids"]:
        meta[task_id]["attempt_run_ids"] = new_ids
    base.save(plan / "task-metadata.json", meta)
    protocol = copy.deepcopy(original)
    protocol.update(
        **code,
        application=str(application),
        output=str(output),
        driver=str(application / "scripts/server_v20.py"),
        driver_sha256=base.digest(application / "scripts/server_v20.py"),
        dependencies={
            str(application / "scripts" / Path(name).name): base.digest(
                application / "scripts" / Path(name).name
            )
            for name in original["dependencies"]
        },
        task_list_sha256=base.digest(plan / "tasks.json"),
        date_audit_sha256=base.digest(plan / "date-audit.json"),
        metadata_sha256=base.digest(plan / "task-metadata.json"),
        boundary_recovery=dict(
            path=str(plan / "recovery.json"), sha256=base.digest(plan / "recovery.json")
        ),
    )
    protocol["dependencies"][str(Path(__file__).resolve())] = base.digest(Path(__file__))
    recovered_index = copy.deepcopy(index)
    for worker in protocol["workers"]:
        worker["code_version"] = original["code_version"]
        if worker["worker_id"] == TARGET:
            worker.update(
                output=evidence["corrective_output"],
                attempt_run_ids=new_ids,
                code_version=code["code_version"],
            )
            recovered_index["workers"][TARGET] = dict(worker, status="queued", launches=0)
        else:
            recovered_index["workers"][worker["worker_id"]]["code_version"] = original[
                "code_version"
            ]
    recovered_index.update(
        status="production", failed_runs=0, production_concurrency=1, degraded=True
    )
    recovered_index.pop("ended_at", None)
    base.save(plan / "protocol.json", protocol)
    verify_recovery(plan, protocol)
    base.save(plan / "parallel-index.json", recovered_index)
    print(json.dumps(dict(plan=str(plan), unchanged_members=419, corrective_members=1)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-plan", type=Path, required=True)
    parser.add_argument("--application", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    freeze(args.original_plan, args.application, args.plan, args.output)
