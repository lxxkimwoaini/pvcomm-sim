"""Frozen multi-date production using the existing serial batches and strict audits.

Deploy beside server_parallel.py, resume_server_parallel.py and create_v10_plan.py,
outside the frozen application checkout. Each work item is an independent batch.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import os
import random
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import server_parallel as base
from create_v10_plan import normal_job
from resume_server_parallel import install_sampler

DATES = {
    "2024-06-07": "train",
    "2024-06-08": "train",
    "2024-06-16": "train",
    "2024-06-17": "train",
    "2024-06-18": "validation",
    "2024-06-20": "test",
}
RESERVED_TEST = {"2024-06-27", "2024-06-28", "2024-06-29"}
GIB = base.GIB


def build_jobs(existing_seconds: int) -> list[Any]:
    from pvcomm.config.batch import NormalJob

    remaining = 168 * 3600 - existing_seconds
    if not 5 * 86400 < remaining <= 6 * 86400:
        raise ValueError("inventory no longer fits the frozen six-date production scope")
    jobs = []
    # Five complete new dates and one partial date. No reused historical source.
    for d, date in enumerate(DATES):
        day_seconds = remaining - 5 * 86400 if date == "2024-06-17" else 86400
        for slot in range((day_seconds + 1799) // 1800):
            effective = min(1800, day_seconds - slot * 1800)
            raw = normal_job((slot + d) % 6).model_dump(mode="json")
            scene = raw["scenario"]
            sim = scene["simulation"]
            protocol = sim["protocol"]
            seed = 6_000_000 + d * 1000 + slot
            rng = random.Random(seed)
            old_seed = protocol["seed"]
            protocol.update(seed=seed, duration_s=effective + 2)
            for station in protocol["stations"]:
                station["access_link"]["seed"] += seed - old_seed
            for region in sim["regions"]:
                region["uplink"]["seed"] += seed - old_seed
            start = datetime.fromisoformat(date).replace(tzinfo=UTC) + timedelta(
                seconds=slot * 1800
            )
            # Prewarm the last segment inside its own date. Never join split roles
            # by accidentally using two seconds of the following weather date.
            if slot == 47:
                start -= timedelta(seconds=2)
            sim["weather"]["source_start"] = start.isoformat()
            scene["source_group_id"] = (
                f"weather_{sim['weather']['sha256'][:12]}_{date.replace('-', '')}"
            )
            ids = [s["station_id"] for s in protocol["stations"]]
            station_id = ids[(slot + d) % len(ids)]
            capacity = next(
                s["capacity_kw"] for s in protocol["stations"] if s["station_id"] == station_id
            )
            gi, limit, release = (
                (90, 200, 480)
                if effective < 1200
                else (rng.randint(90, 240), rng.randint(300, 420), rng.randint(850, 1000))
            )
            tasks = scene["business_schedule"]
            tasks[0].update(at_s=gi, station_ids=ids[: 1 + (slot + d) % 3])
            for task, at, kw in (
                (tasks[1], limit, capacity * rng.choice((0.25, 0.4, 0.6))),
                (tasks[2], release, capacity),
            ):
                task.update(at_s=at, station_ids=[station_id], targets_kw={station_id: kw})
            if scene["normal_scene"] == "N01" and (slot + d) % 2 == 0:
                scene["business_schedule"] = tasks[:1]
            if scene["normal_scene"] == "N09":
                sim["device_operations"] = [
                    dict(station_id=station_id, at_s=limit - 10, enabled=False),
                    dict(station_id=station_id, at_s=limit + 30, enabled=True),
                ]
            if scene["normal_scene"] == "N10":
                protocol["interruption"].update(
                    station_id=ids[(ids.index(station_id) + 1) % 3],
                    start_s=600 if effective < 1200 else rng.randint(1200, 1350),
                )
            if scene["normal_scene"] == "N03":
                sim["weather"]["cloud_shadow"]["center_s"] = (
                    350.0 if effective < 1200 else float(rng.randint(500, 750))
                )
            raw["task_id"] = f"week_{date.replace('-', '')}_{slot:02d}"
            jobs.append(NormalJob.model_validate(raw))
    # Spread the first eight real production tasks across dates, times and business.
    first = [(0, 8), (1, 32), (2, 4), (3, 24), (4, 16), (5, 40), (0, 10), (1, 28)]
    names = [f"week_{list(DATES)[d].replace('-', '')}_{s:02d}" for d, s in first]
    lookup = {j.task_id: j for j in jobs}
    return [lookup[n] for n in names] + [j for j in jobs if j.task_id not in names]


def freeze(args: argparse.Namespace) -> None:
    from pvcomm.config.batch import BatchConfig
    from pvcomm.storage.retention import RetentionPolicy

    inventories = [base.read(p) for p in args.inventory]
    if any(i["errors"] for i in inventories):
        raise ValueError("provenance inventory has errors")
    occupied = set().union(*(set(i["dates"]) for i in inventories))
    if occupied.intersection(DATES) or RESERVED_TEST.intersection(DATES):
        raise ValueError("new weather date already occupied or reserved")
    records = [
        r for i in inventories for r in i["records"] if r.get("eligible") and r["site_count"] == 3
    ]
    if len({r["run_id"] for r in records}) != len(records):
        raise ValueError("cross-host eligible run identity collision")
    seconds = sum(
        r["postwarmup_hours"] * 3600
        for r in records
        if not r["fault_types"] and not r["violation_stations"]
    )
    if abs(seconds - round(seconds)) > 0.001:
        raise ValueError("unexpected fractional inventory duration")
    jobs = build_jobs(round(seconds))
    code = base.source_record(args.application)
    if code["code_dirty"]:
        raise ValueError("application must be clean")
    args.plan.mkdir(parents=True, exist_ok=False)
    args.output.mkdir(parents=True, exist_ok=False)
    base.save(args.plan / "date-audit.json", dict(inventories=inventories, dates=sorted(occupied)))
    workers = []
    for index, job in enumerate(jobs):
        name = f"segment_{index:03d}"
        config = BatchConfig(
            matrix_id=job.task_id,
            tasks=(job,),
            maximum_output_bytes=2 * GIB,
            retention=RetentionPolicy(
                schema_version="0.4-retention.1",
                level="full_evidence",
                formal_hours=168,
                retained_bytes_per_hour=146_500_000,
                capacity_margin=1.5,
                measured_parse_temporary_bytes=2 * GIB,
            ),
        )
        path = args.plan / f"{name}.json"
        base.save(path, config.model_dump(mode="json"))
        workers.append(
            dict(
                worker_id=name,
                config=str(path),
                config_sha256=base.digest(path),
                output=str(args.output / name),
                task_ids=[job.task_id],
                date=job.scenario.simulation.weather.source_start.date().isoformat(),
                effective_seconds=job.scenario.simulation.protocol.duration_s - 2,
            )
        )
    base.save(args.plan / "tasks.json", [j.model_dump(mode="json") for j in jobs])
    dependencies = [
        Path(__file__),
        Path(base.__file__),
        Path(__file__).with_name("create_v10_plan.py"),
        Path(__file__).with_name("resume_server_parallel.py"),
    ]
    wrapper = Path.home() / "pvcomm-tools/run_userns_lab.sh"
    base.save(
        args.plan / "protocol.json",
        dict(
            version="server-week-v1",
            created_at=base.now(),
            **code,
            application=str(args.application),
            output=str(args.output),
            driver=str(Path(__file__).resolve()),
            driver_sha256=base.digest(Path(__file__)),
            dependencies={str(p.resolve()): base.digest(p) for p in dependencies},
            task_list_sha256=base.digest(args.plan / "tasks.json"),
            date_audit_sha256=base.digest(args.plan / "date-audit.json"),
            namespace_wrapper=str(wrapper),
            namespace_wrapper_sha256=base.digest(wrapper),
            workers=workers,
            date_roles=DATES,
            reserved_test_dates=sorted(RESERVED_TEST),
            existing_normal_seconds=round(seconds),
            new_normal_seconds=sum(w["effective_seconds"] for w in workers),
            safety_bytes=20 * GIB,
            minimum_available_memory_bytes=16 * GIB,
            parser_slots=4,
            maximum_workers=12,
            initial_workers=8,
            retained_bytes_per_hour=146_500_000,
            temporary_peak_measured=False,
            continuity="independent initialized segments; cumulative time, not continuous week",
            no_model_training=True,
        ),
    )


def verify(plan: Path) -> dict[str, Any]:
    protocol = base.verify(plan)
    if any(base.digest(Path(p)) != sha for p, sha in protocol["dependencies"].items()):
        raise ValueError("frozen production helper changed")
    return protocol


def budget(protocol: dict[str, Any], concurrency: int) -> dict[str, Any]:
    # Only four parsers can hold transient PDML at once. Retained attempts still
    # include every pending job and allowed retry across the whole filesystem.
    check = base.budget(protocol, min(concurrency, protocol["parser_slots"]))
    check["worker_concurrency"] = concurrency
    check["parser_concurrency"] = min(concurrency, protocol["parser_slots"])
    return check


@contextlib.contextmanager
def parser_slot(plan: Path, count: int) -> Any:
    if sys.platform == "win32":
        raise RuntimeError("parser coordination requires Linux")
    import fcntl

    while True:
        for i in range(count):
            stream = (plan / f".parser-{i}.lock").open("a")
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                stream.close()
                continue
            try:
                yield
            finally:
                stream.close()
            return
        time.sleep(1)


def worker(plan: Path, name: str) -> None:
    from pvcomm.config.batch import BatchConfig
    from pvcomm.scenario import batch

    protocol = verify(plan)
    spec = next(w for w in protocol["workers"] if w["worker_id"] == name)
    output = Path(spec["output"])
    original = batch.execute_job
    parser: Any = importlib.import_module("pvcomm.pipeline.iec104_parser")
    parse = parser.parse_run

    def limited_parse(*args: Any, **kwargs: Any) -> Any:
        with parser_slot(plan, protocol["parser_slots"]):
            return parse(*args, **kwargs)

    def admitted(*args: Any, **kwargs: Any) -> dict[str, Any]:
        while True:
            with base.locked(plan / ".admission.lock", blocking=True):
                check = budget(
                    protocol, base.read(plan / "parallel-index.json")["production_concurrency"]
                )
                base.save(plan / f"{name}-admission.json", check)
                if check["allowed"]:
                    break
            time.sleep(10)
        result = original(*args, **kwargs)
        check = base.audit_run(Path(args[1]) / result["root"])
        result["strict_parallel_gate"] = check
        result["accepted"] = bool(result["accepted"] and check["passed"])
        return result

    with base.locked(plan / f".{name}.driver.lock"):
        base.save(
            plan / f"{name}-identity.json",
            dict(pid=os.getpid(), namespaces=base.namespaces(os.getpid()), started_at=base.now()),
        )
        batch.execute_job, parser.parse_run = admitted, limited_parse
        try:
            result = batch.run_batch(
                BatchConfig.model_validate(base.read(Path(spec["config"]))),
                output,
                resume=(output / "manifest.json").exists(),
            )
        finally:
            batch.execute_job, parser.parse_run = original, parse
        if result["status"] != "completed":
            raise RuntimeError(f"worker ended with {result['status']}")


def control(plan: Path, *, resume: bool) -> None:
    if sys.platform == "win32":
        raise RuntimeError("laboratory production requires Linux")
    from pvcomm.clock import ClockOrigin
    from pvcomm.scenario.batch_resources import descendants

    protocol = verify(plan)
    index_path = plan / "parallel-index.json"
    index = (
        base.read(index_path)
        if index_path.exists()
        else dict(
            version=protocol["version"],
            started_at=base.now(),
            status="eight_worker_validation",
            production_concurrency=8,
            stage_gate_passed=False,
            degraded=False,
            code_version=protocol["code_version"],
            original_task_list_sha256=protocol["task_list_sha256"],
            workers={w["worker_id"]: dict(**w, status="queued") for w in protocol["workers"]},
        )
    )
    base.save(index_path, index)
    install_sampler(plan, dict(identity_alive=base.identity_alive))
    resource_module = importlib.import_module("pvcomm.scenario.resources")
    resources = plan / f"coordinator-resources-{time.time_ns()}"
    resources.mkdir()
    sampler = resource_module.ResourceSampler(
        resources, ClockOrigin.capture(), scope="week_controller_and_workers"
    )
    with base.locked(plan / ".coordinator.lock"):
        if resume:
            # Never reset a failed/exhausted batch; its finite retry ledger is final.
            for w in index["workers"].values():
                if w["status"] == "running" and not base.identity_alive(w):
                    for key in ("exit_code", "error", "ended_at"):
                        w.pop(key, None)
                    w["status"] = "queued"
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
                    audit = base.audit_output(Path(w["output"]))
                    audit["effective_hours"] = (
                        w["effective_seconds"] / 3600 if audit["passed"] else 0
                    )
                    base.save(plan / f"{w['worker_id']}-audit.json", audit)
                    w.update(status="completed" if audit["passed"] else "failed", audit=audit)
                except Exception as exc:
                    w.update(status="failed", error=f"{type(exc).__name__}: {exc}")
                if w["status"] == "failed":
                    index.update(
                        degraded=True,
                        production_concurrency=max(4, index["production_concurrency"] // 2),
                    )
            first = workers[:8]
            if not index["stage_gate_passed"] and all(w["status"] == "completed" for w in first):
                if not base.isolated(plan, [w["worker_id"] for w in first]):
                    raise RuntimeError("eight-worker namespace isolation failed")
                index.update(
                    stage_gate_passed=True,
                    stage_gate_passed_at=base.now(),
                    status="production",
                    production_concurrency=8 if index["degraded"] else 12,
                )
                base.save(
                    plan / "eight-worker-acceptance.json",
                    dict(at=base.now(), passed=True, workers=first, namespace_isolation=True),
                )
            if any(w["status"] == "failed" for w in first):
                # Keep processing at reduced concurrency; never call failed validation passed.
                index["status"] = "degraded_production"
            check = budget(protocol, index["production_concurrency"])
            running = sum(w["status"] == "running" for w in workers)
            allowed = workers if index["stage_gate_passed"] or index["degraded"] else first
            for w in allowed:
                if running >= index["production_concurrency"] or not check["allowed"]:
                    break
                if w["status"] == "queued":
                    base.save(index_path, index)
                    w.update(base.launch(protocol, plan, w), status="running")
                    running += 1
                    check = budget(protocol, index["production_concurrency"])
            completed = [w for w in workers if w["status"] == "completed"]
            index.update(
                updated_at=base.now(),
                coordinator_pid=os.getpid(),
                valid_runs=len(completed),
                failed_runs=sum(w["status"] == "failed" for w in workers),
                new_normal_hours=sum(w["effective_seconds"] for w in completed) / 3600,
                cumulative_normal_hours=(
                    protocol["existing_normal_seconds"]
                    + sum(w["effective_seconds"] for w in completed)
                )
                / 3600,
                resource_admission=check,
            )
            for date in DATES:
                day = [w for w in workers if w["date"] == date]
                target = plan / f"date-{date}-acceptance.json"
                if all(w["status"] in ("completed", "failed") for w in day) and not target.exists():
                    base.save(
                        target,
                        dict(
                            at=base.now(),
                            date=date,
                            partition=DATES[date],
                            passed=all(w["status"] == "completed" for w in day),
                            effective_hours=sum(
                                w["effective_seconds"] for w in day if w["status"] == "completed"
                            )
                            / 3600,
                            workers=day,
                        ),
                    )
            done = all(w["status"] in ("completed", "failed") for w in workers)
            if done:
                index.update(
                    status="completed_with_failures" if index["failed_runs"] else "completed",
                    ended_at=base.now(),
                )
            base.save(index_path, index)
            sampler.sample(descendants(os.getpid()))
            with (resources / "admission.jsonl").open("a") as stream:
                stream.write(json.dumps(check) + "\n")
            if done:
                return
            time.sleep(10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "control", "worker"))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--application", type=Path)
    parser.add_argument("--inventory", type=Path, nargs="+")
    parser.add_argument("--worker")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.action == "freeze":
        freeze(args)
    elif args.action == "worker":
        worker(args.plan, args.worker)
    else:
        control(args.plan, resume=args.resume)


if __name__ == "__main__":
    main()
