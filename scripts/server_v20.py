"""V2 phased coordinator; real execution stays in the existing serial batch runner."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import server_parallel as base
from resume_server_parallel import install_sampler
from server_week import budget, parser_slot


def require_lab_authorization() -> None:
    if sys.platform != "linux" or os.environ.get("PVCOMM_ALLOW_LAB") != "1":
        raise RuntimeError("set PVCOMM_ALLOW_LAB=1 in the authorized isolated Linux environment")


def verify(plan: Path) -> dict[str, Any]:
    p = base.verify(plan)
    if (
        p["version"] != "2.0-production.1"
        or base.digest(plan / "task-metadata.json") != p["metadata_sha256"]
    ):
        raise ValueError("V2 protocol/metadata changed")
    if any(base.digest(Path(f)) != h for f, h in p["dependencies"].items()):
        raise ValueError("frozen helper changed")
    if "boundary_recovery" in p:
        from v20_boundary_recovery import verify_recovery

        verify_recovery(plan, p)
    return p


def audit_run(root: Path) -> dict[str, Any]:
    from pvcomm.pipeline.coverage import profile_records, run_bounds
    from pvcomm.pipeline.dataset import inspect_run

    manifest = base.read(root / "manifest.json")
    reports = [base.read(p) for p in (root / "qc").glob("*/report.json")]
    quality = next(r for r in reports if "experiment_quality" in r)
    labels = next(r for r in reports if "invalid_labels" in r)
    apdu = quality["experiment_quality"]["data_quality"]["checks"]["complete_apdu_parse_rate"][
        "evidence"
    ]
    cfg = base.read(root / "power_config.json")
    meta = base.read(root / "truth/spatial_pv.json")
    record = inspect_run(root.resolve())
    captures = manifest["captures"]
    capture_hashes = all(base.digest(root / c["path"]) == c["sha256"] for c in captures)
    field_valid = (
        cfg.get("station_spatial_pv", {}).get("model") == "pvlib_station_spatial_v1"
        and cfg["cloud_field"]["model"] == "frozen_correlated_optical_depth_v2"
        and cfg["weather"]["cloud_shadow"] is None
        and cfg["spatial_cloud"] is None
        and meta["cloud_field"] == cfg["cloud_field"]
        and meta["model"] == cfg["station_spatial_pv"]
        and not list((root / "truth").glob("component_state*.jsonl"))
    )
    passed = (
        quality["passed"]
        and labels["passed"]
        and not labels["invalid_labels"]
        and not labels["uncertain_labels"]
        and record["eligible"]
        and manifest["status"] == "completed"
        and not manifest["cleanup_errors"]
        and not manifest["code_dirty"]
        and apdu["rate"] == 1
        and apdu["matched"] == apdu["confirmed_complete_apdus"] > 0
        and not apdu["incomplete_bytes"]
        and len(captures) == 4
        and all(
            c["exit_code"] == 0
            and c["statistics"]["packets_dropped_by_kernel"] == 0
            and c["statistics"]["drain_complete"] == 1
            for c in captures
        )
        and capture_hashes
        and field_valid
    )
    bounds = run_bounds(record) if record["eligible"] else None
    profile = profile_records([record]) if record["eligible"] else None
    return dict(
        passed=bool(passed),
        run_id=manifest["run_id"],
        root=str(root),
        apdu=apdu,
        capture_hashes_passed=capture_hashes,
        spatial_lite_valid=field_valid,
        invalid_labels=labels["invalid_labels"],
        uncertain_labels=labels["uncertain_labels"],
        service_violation_stations=labels["service_violation_stations"],
        positive=bool(labels["service_violation_stations"]),
        effective_seconds=(bounds[2] - bounds[1]) / 1e9 if bounds else 0,
        event_coverage=profile,
    )


def audit_output(output: Path) -> dict[str, Any]:
    from pvcomm.config.batch import BatchConfig
    from pvcomm.scenario.batch import validate_resume

    state = base.read(output / "manifest.json")
    validate_resume(BatchConfig.model_validate(base.read(output / "matrix.json")), output, state)
    runs: list[dict[str, Any]] = []
    for task in state["tasks"]:
        good = [a for a in task["attempts"] if a.get("result", {}).get("accepted")]
        if task["status"] != "completed" or len(good) != 1:
            return dict(passed=False, error="no unique completed attempt", runs=runs)
        a = good[0]
        check = audit_run(output / a["directory"] / a["result"]["root"])
        runs.append(
            dict(
                **check,
                artifact_hashes_verified=len(a["artifacts"]),
                retained_bytes=a["retained_bytes"],
                elapsed_s=a["elapsed_s"],
            )
        )
    return dict(passed=state["status"] == "completed" and all(r["passed"] for r in runs), runs=runs)


def worker(plan: Path, name: str) -> None:
    if sys.platform == "win32":
        raise RuntimeError("real workers require Linux")
    import resource

    require_lab_authorization()
    from pvcomm.config.batch import BatchConfig
    from pvcomm.scenario import batch

    protocol = verify(plan)
    spec = next(w for w in protocol["workers"] if w["worker_id"] == name)
    output = Path(spec["output"])
    original = batch.execute_job
    patches = []
    for module_name, function, phase in [
        ("pvcomm.pipeline.iec104_parser", "parse_run", "parse"),
        ("pvcomm.storage.parquet", "export_parquet", "protocol_parquet"),
        ("pvcomm.storage.power_parquet", "export_power_parquet", "power_parquet"),
        ("pvcomm.qc.fault", "qc_fault", "fault_qc"),
        ("pvcomm.qc.schedule", "qc_schedule", "normal_qc"),
        ("pvcomm.pipeline.labels", "label_run", "label"),
        ("pvcomm.qc.labels", "qc_labels", "label_qc"),
    ]:
        module = importlib.import_module(module_name)
        fn = getattr(module, function)

        def measured(*args: Any, _fn: Any = fn, _phase: str = phase, **kwargs: Any) -> Any:
            start = time.monotonic()
            cpu = time.process_time()
            code = 0
            try:
                if _phase == "parse":
                    with parser_slot(plan, protocol["parser_slots"]):
                        return _fn(*args, **kwargs)
                return _fn(*args, **kwargs)
            except BaseException:
                code = 1
                raise
            finally:
                with (output / "phase-ledger.jsonl").open("a") as stream:
                    stream.write(
                        json.dumps(
                            dict(
                                phase=_phase,
                                utc_s=time.time(),
                                wall_s=time.monotonic() - start,
                                cpu_self_s=time.process_time() - cpu,
                                exit_code=code,
                                self_cumulative_peak_rss_bytes=resource.getrusage(
                                    resource.RUSAGE_SELF
                                ).ru_maxrss
                                * 1024,
                            )
                        )
                        + "\n"
                    )

        patches.append((module, function, fn))
        setattr(module, function, measured)

    def admitted(
        task: Any, directory: Path, config: Any, *, run_id: str | None = None
    ) -> dict[str, Any]:
        while True:
            with base.locked(plan / ".admission.lock", blocking=True):
                check = budget(
                    protocol, base.read(plan / "parallel-index.json")["production_concurrency"]
                )
                base.save(plan / f"{name}-admission.json", check)
                if check["allowed"]:
                    break
            time.sleep(10)
        attempt = int(directory.name.rsplit("_", 1)[1])
        result = original(task, directory, config, run_id=spec["attempt_run_ids"][attempt - 1])
        check = audit_run(directory / result["root"])
        base.save(directory / "v20-production-audit.json", check)
        result.update(strict_v20_gate=check, accepted=bool(result["accepted"] and check["passed"]))
        return result

    with base.locked(plan / f".{name}.driver.lock"):
        base.save(
            plan / f"{name}-identity.json",
            dict(pid=os.getpid(), namespaces=base.namespaces(os.getpid()), started_at=base.now()),
        )
        batch.execute_job = admitted
        try:
            result = batch.run_batch(
                BatchConfig.model_validate(base.read(Path(spec["config"]))),
                output,
                resume=(output / "manifest.json").exists(),
            )
        finally:
            batch.execute_job = original
            for module, function, fn in patches:
                setattr(module, function, fn)
        if result["status"] != "completed":
            raise RuntimeError(f"worker ended {result['status']}")


def gate_ready(workers: list[dict[str, Any]], *, require_positive: bool) -> bool:
    if not workers or not all(w["status"] == "completed" for w in workers):
        return False
    return not require_positive or all(
        w["audit"]["runs"][0]["positive"] == w["expected_service_violation"] for w in workers
    )


def control(plan: Path, *, resume: bool) -> None:
    if sys.platform == "win32":
        raise RuntimeError("real coordinator requires Linux")
    require_lab_authorization()
    from pvcomm.clock import ClockOrigin
    from pvcomm.scenario.batch_resources import descendants

    p = verify(plan)
    index_path = plan / "parallel-index.json"
    with base.locked(plan / ".coordinator.lock"):
        index = (
            base.read(index_path)
            if index_path.exists()
            else dict(
                version=p["version"],
                started_at=base.now(),
                status="compatibility_gate",
                production_concurrency=6,
                compatibility_passed=False,
                stage_gate_passed=False,
                degraded=False,
                workers={w["worker_id"]: dict(**w, status="queued") for w in p["workers"]},
            )
        )
        if index_path.exists() and not resume:
            raise ValueError("existing production requires --resume")
        base.save(index_path, index)
        base.save(
            plan / "coordinator-identity.json",
            dict(
                pid=os.getpid(),
                start_ticks=Path(f"/proc/{os.getpid()}/stat")
                .read_text()
                .rsplit(")", 1)[1]
                .split()[19],
                code_version=p["code_version"],
                started_at=base.now(),
            ),
        )
        if resume:
            for w in index["workers"].values():
                if w["status"] == "running" and not base.identity_alive(w):
                    for k in ("exit_code", "ended_at", "error"):
                        w.pop(k, None)
                    w["status"] = "queued"
        install_sampler(plan, dict(identity_alive=base.identity_alive))
        resource_module = importlib.import_module("pvcomm.scenario.resources")
        measure = plan / f"coordinator-resources-{time.time_ns()}"
        measure.mkdir()
        sampler = resource_module.ResourceSampler(
            measure, ClockOrigin.capture(), scope="v20_controller_and_workers"
        )
        while True:
            workers = list(index["workers"].values())
            for w in workers:
                if w["status"] != "running":
                    continue
                with contextlib.suppress(ChildProcessError):
                    pid, status = os.waitpid(w["pid"], os.WNOHANG)
                    if pid:
                        w["exit_code"] = os.waitstatus_to_exitcode(status)
                if "exit_code" not in w and base.identity_alive(w):
                    continue
                w["ended_at"] = base.now()
                try:
                    audit = audit_output(Path(w["output"]))
                    base.save(plan / f"{w['worker_id']}-audit.json", audit)
                    w.update(status="completed" if audit["passed"] else "failed", audit=audit)
                except Exception as exc:
                    w.update(status="failed", error=f"{type(exc).__name__}: {exc}")
                if w["status"] == "failed":
                    index.update(
                        degraded=True,
                        production_concurrency=max(4, index["production_concurrency"] // 2),
                    )
            compat = [w for w in workers if w["phase"] == "compatibility"]
            first = [w for w in workers if w["phase"] == "eight_worker"]
            if not index["compatibility_passed"] and gate_ready(compat, require_positive=True):
                index.update(
                    compatibility_passed=True,
                    compatibility_passed_at=base.now(),
                    status="eight_worker_validation",
                    production_concurrency=8,
                )
                base.save(
                    plan / "six-fault-acceptance.json",
                    dict(passed=True, at=base.now(), workers=compat),
                )
            if not index["stage_gate_passed"] and gate_ready(first, require_positive=True):
                if not base.isolated(plan, [w["worker_id"] for w in first]):
                    raise RuntimeError("eight-worker namespace isolation failed")
                index.update(
                    stage_gate_passed=True,
                    stage_gate_passed_at=base.now(),
                    status="production",
                    production_concurrency=12,
                )
                base.save(
                    plan / "eight-worker-acceptance.json",
                    dict(passed=True, at=base.now(), workers=first, namespace_isolation=True),
                )
            allowed = (
                workers
                if index["stage_gate_passed"]
                else first
                if index["compatibility_passed"]
                else compat
            )
            running = sum(w["status"] == "running" for w in workers)
            gate_failed = (
                all(w["status"] in ("completed", "failed") for w in allowed)
                and not index["stage_gate_passed"]
            )
            if gate_failed:
                index["status"] = (
                    "blocked_eight_worker"
                    if index["compatibility_passed"]
                    else "blocked_compatibility"
                )
            check = budget(p, index["production_concurrency"])
            for w in allowed:
                if (
                    gate_failed
                    or running >= index["production_concurrency"]
                    or not check["allowed"]
                ):
                    break
                if w["status"] == "queued":
                    base.save(index_path, index)
                    w.update(base.launch(p, plan, w), status="running")
                    running += 1
                    check = budget(p, index["production_concurrency"])
            completed = [w for w in workers if w["status"] == "completed"]
            core = [w for w in completed if w["normal_target"]]
            normal = [
                w
                for w in completed
                if w["normal_target"] or w["task_ids"][0].startswith("v20_control_")
            ]
            index.update(
                updated_at=base.now(),
                coordinator_pid=os.getpid(),
                valid_runs=len(completed),
                failed_runs=sum(w["status"] == "failed" for w in workers),
                core_normal_seconds=sum(w["audit"]["runs"][0]["effective_seconds"] for w in core),
                valid_normal_seconds=sum(
                    w["audit"]["runs"][0]["effective_seconds"] for w in normal
                ),
                resource_admission=check,
                phase_counts=dict(Counter(w["status"] for w in workers)),
            )
            done = all(w["status"] in ("completed", "failed") for w in workers)
            if done:
                index.update(
                    status="completed_with_failures" if index["failed_runs"] else "completed",
                    ended_at=base.now(),
                )
            base.save(index_path, index)
            sampler.sample(descendants(os.getpid()))
            with (measure / "admission.jsonl").open("a") as stream:
                stream.write(
                    json.dumps(
                        dict(
                            **check,
                            stage=index["status"],
                            active_workers=running,
                            temp_bytes=sum(
                                f.stat().st_size
                                for w in workers
                                if w["status"] == "running"
                                for f in (Path(p["output"]) / (w["worker_id"] + "-tmp")).rglob("*")
                                if f.is_file()
                            ),
                        )
                    )
                    + "\n"
                )
            if done or gate_failed:
                return
            time.sleep(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("control", "worker", "status"))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--worker")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.action == "worker":
        worker(args.plan, args.worker)
    elif args.action == "control":
        control(args.plan, resume=args.resume)
    else:
        print(json.dumps(base.read(args.plan / "parallel-index.json")))
