"""Freeze the single approved V2 route, sources, controls and finite task queue."""

from __future__ import annotations

import argparse
import copy
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import server_parallel as base

from pvcomm.config.batch import BatchConfig, FaultJob, NormalJob
from pvcomm.config.fault_scenes import a01_scenario, a02_scenario, terminal_scenario
from pvcomm.config.faults import FaultScenarioConfig, StationScope
from pvcomm.config.normal_scenes import normal_scenario
from pvcomm.config.scenes import ScenarioConfig, canonical_hash
from pvcomm.storage.retention import RetentionPolicy

FAULTS = ("A01", "A02", "A04", "A05", "A06", "A08")
NORMAL_DATES = (
    "2024-06-07",
    "2024-06-08",
    "2024-06-14",
    "2024-06-16",
    "2024-06-17",
    "2024-06-19",
    "2024-06-30",
)
DATE_ROLES = {d: "train" for d in NORMAL_DATES[:5]} | {
    "2024-06-19": "validation",
    "2024-06-21": "test",
    "2024-06-22": "test",
    "2024-06-30": "test",
}
TRAIN_POSITIVE = {c: 11 if c == "A08" else 5 for c in FAULTS}


def migrate(
    scene: dict[str, Any], template: dict[str, Any], date: str, clock: str, realization: int
) -> None:
    sim = scene["simulation"]
    sim.update(
        devices=copy.deepcopy(template["devices"]),
        feeders=copy.deepcopy(template["feeders"]),
        station_spatial_pv=copy.deepcopy(template["station_spatial_pv"]),
        spatial_cloud=None,
        weather_by_station={},
    )
    sim["weather"]["cloud_shadow"] = None
    sim["weather"].update(
        directory=template["weather"]["directory"],
        sha256=template["weather"]["sha256"],
        source_start=f"{date}T{clock}",
    )
    cloud = copy.deepcopy(template["cloud_field"])
    # Predeclared engineering ranges, no outcome/model-score selection.
    rng = random.Random(8_200_000 + realization)
    cloud.update(
        speed_m_s=rng.choice([4.0, 8.0, 12.0]),
        direction_degrees=rng.choice([25.0, 115.0, 205.0, 295.0]),
        optical_depth=rng.choice([0.1, 0.4, 1.2, 2.8]),
    )
    cloud["correlated"].update(
        seed=31_000_000 + realization, clear_threshold=rng.choice([0.15, 0.45, 0.75])
    )
    sim["cloud_field"] = cloud
    old_seed = sim["protocol"]["seed"]
    sim["protocol"].update(seed=9_000_000 + realization, run_id="frozen_attempt_identity")
    sites = {s["station_id"]: s for s in template["protocol"]["stations"]}
    for site in sim["protocol"]["stations"]:
        original = sites[site["station_id"]]
        for k in (
            "x_m",
            "y_m",
            "capacity_kw",
            "available_kw",
            "initial_setpoint_kw",
            "ramp_kw_per_s",
            "telemetry_period_s",
            "deadband_fraction",
            "telemetry_phase_s",
        ):
            site[k] = original[k]
        site["access_link"]["seed"] += sim["protocol"]["seed"] - old_seed
    for region in sim["regions"]:
        region["uplink"]["seed"] += sim["protocol"]["seed"] - old_seed
    scene["source_group_id"] = f"weather_{sim['weather']['sha256'][:12]}_{date.replace('-', '')}"
    scene["pair_id"] = None


def fault_case(
    code: str,
    date: str,
    index: int,
    template: dict[str, Any],
    realization: int,
    *,
    negative: bool = False,
) -> FaultJob:
    scope = StationScope(kind="station", station_ids=("PV01",))
    original = (
        a01_scenario(scope, 60)
        if code == "A01"
        else a02_scenario(scope, 1000 if negative else 3000, "rtu_to_master")
        if code == "A02"
        else terminal_scenario(
            code, scope, {"A04": 12, "A05": 2 if negative else 15, "A06": 60, "A08": 3}[code]
        )
    )
    raw = original.model_dump(mode="json")
    bg = raw["background"]
    # Keep >60 s of real post-warmup history before all target mechanisms.
    bg["simulation"]["protocol"]["duration_s"] += 80
    raw["fault"]["start_s"] += 80
    for task in bg["business_schedule"]:
        task["at_s"] += 80
    if bg["simulation"]["protocol"]["interruption"]:
        bg["simulation"]["protocol"]["interruption"]["start_s"] += 80
    migrate(bg, template, date, ("04:00:00Z", "06:00:00Z", "10:00:00Z")[index % 3], realization)
    bg["pair_id"] = f"v20_control_{realization}" if realization < 6 else None
    suffix = "negative" if negative else "positive"
    return FaultJob(
        kind="fault",
        task_id=f"v20_{date.replace('-', '')}_{code}_{index:02d}_{suffix}",
        max_attempts=2,
        scenario=FaultScenarioConfig.model_validate(raw),
    )


def build(template: dict[str, Any], weather: dict[str, Any]) -> tuple[list[Any], dict[str, Any]]:
    jobs: list[Any] = []
    meta: dict[str, Any] = {}

    def add(job: Any, phase: str, positive: bool | None, normal_target: bool = False) -> None:
        scene = job.scenario.background if isinstance(job, FaultJob) else job.scenario
        field = scene.simulation.cloud_field
        assert field is not None and field.correlated is not None
        date = scene.simulation.weather.source_start.date().isoformat()
        meta[job.task_id] = dict(
            phase=phase,
            partition=DATE_ROLES[date],
            date=date,
            expected_service_violation=positive,
            normal_target=normal_target,
            effective_seconds=scene.simulation.protocol.duration_s
            - scene.simulation.protocol.warmup_s,
            attempt_run_ids=["run_" + canonical_hash(["v20", job.task_id, a])[:32] for a in (1, 2)],
            cloud_seed=field.correlated.seed,
        )
        jobs.append(job)

    # Six real paired compatibility cases; accepted members are formal train data.
    for i, code in enumerate(FAULTS):
        job = fault_case(code, NORMAL_DATES[0], 0, template, i)
        add(job, "compatibility", True)
        control = NormalJob(
            kind="normal",
            task_id=f"v20_control_{code}",
            max_attempts=2,
            scenario=job.scenario.background,
        )
        add(control, "compatibility", False)
    for role, dates in [
        ("train", NORMAL_DATES[:5]),
        ("validation", ("2024-06-19",)),
        ("test", ("2024-06-21", "2024-06-22", "2024-06-30")),
    ]:
        for c, code in enumerate(FAULTS):
            count = TRAIN_POSITIVE[code] if role == "train" else 3
            for i in range(1 if role == "train" else 0, count):
                job = fault_case(
                    code,
                    dates[i % len(dates)],
                    i + (20 if role == "validation" else 40 if role == "test" else 0),
                    template,
                    1000 + list(("train", "validation", "test")).index(role) * 1000 + c * 30 + i,
                )
                add(job, "production", True)
    for j, (code, date) in enumerate(
        [
            ("A02", "2024-06-08"),
            ("A02", "2024-06-14"),
            ("A02", "2024-06-19"),
            ("A02", "2024-06-22"),
            ("A05", "2024-06-08"),
            ("A05", "2024-06-19"),
        ]
    ):
        add(fault_case(code, date, 70 + j, template, 5000 + j, negative=True), "production", False)
    normals = []
    ghi = weather["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    for d, date in enumerate(NORMAL_DATES):
        for slot in range(48):
            code = ("N01", "N03", "N06", "N07", "N09", "N10")[slot % 6]
            if code in ("N01", "N03") and ghi[date.replace("-", "") + f"{slot // 2:02d}"] <= 1:
                code = "N02"
            raw = normal_scenario(code).model_dump(mode="json")
            sim = raw["simulation"]
            sim["protocol"].update(duration_s=1802, interruption=None)
            sim["device_operations"] = []
            start = datetime.fromisoformat(date).replace(tzinfo=UTC) + timedelta(
                seconds=slot * 1800 - (2 if slot == 47 else 0)
            )
            migrate(raw, template, date, start.strftime("%H:%M:%SZ"), 10000 + d * 100 + slot)
            sid = ("PV01", "PV02", "PV03")[(slot + d) % 3]
            cap = next(
                s["capacity_kw"] for s in sim["protocol"]["stations"] if s["station_id"] == sid
            )
            raw["business_schedule"] = [
                dict(
                    kind="interrogation",
                    schedule_id="daily_gi",
                    at_s=180,
                    station_ids=["PV01", "PV02", "PV03"],
                )
            ]
            if code not in ("N01", "N02"):
                raw["business_schedule"] += [
                    dict(
                        kind="setpoint",
                        schedule_id="limit",
                        at_s=360,
                        station_ids=[sid],
                        targets_kw={
                            sid: cap * (1.0 if code == "N07" else [0.25, 0.4, 0.6][slot % 3])
                        },
                    ),
                    dict(
                        kind="setpoint",
                        schedule_id="release",
                        at_s=900,
                        station_ids=[sid],
                        targets_kw={sid: cap},
                    ),
                ]
            if code == "N09":
                sim["device_operations"] = [
                    dict(station_id=sid, at_s=350, enabled=False),
                    dict(station_id=sid, at_s=390, enabled=True),
                ]
            if code == "N10":
                sim["protocol"]["interruption"] = dict(
                    station_id=("PV01", "PV02", "PV03")[(slot + d + 1) % 3],
                    start_s=1200,
                    duration_s=20,
                    planned=True,
                )
            normal = NormalJob(
                kind="normal",
                task_id=f"v20_normal_{date.replace('-', '')}_{slot:02d}",
                max_attempts=2,
                scenario=ScenarioConfig.model_validate(raw),
            )
            normals.append(normal)
    first_indices = [8, 35, 2 * 48 + 4, 3 * 48 + 24, 4 * 48 + 15, 5 * 48 + 40, 6 * 48 + 10, 48 + 28]
    for i in first_indices:
        add(normals[i], "eight_worker", False, True)
    # All remaining tasks were declared before the compatibility gate.
    remaining = [j for i, j in enumerate(normals) if i not in first_indices]
    for normal in remaining:
        add(normal, "production", False, True)
    jobs.sort(
        key=lambda j: {"compatibility": 0, "eight_worker": 1, "production": 2}[
            meta[j.task_id]["phase"]
        ]
    )
    return jobs, meta


def freeze(args: argparse.Namespace) -> None:
    template = json.loads((args.application / "configs/trials/v2-lite-30m.json").read_bytes())[
        "simulation"
    ]
    template["weather"]["directory"] = str(args.weather)
    weather = json.loads((args.weather / "weather.json").read_bytes())
    if base.digest(args.weather / "weather.json") != template["weather"]["sha256"]:
        raise ValueError("weather hash mismatch")
    used = set()
    for audit in args.used_dates:
        used.update(base.read(audit))
    if used.intersection(d for d, r in DATE_ROLES.items() if r == "test"):
        raise ValueError("held-out date previously used")
    jobs, meta = build(template, weather)
    code = base.source_record(args.application)
    if code["code_dirty"]:
        raise ValueError("source must be clean before freezing")
    args.plan.mkdir(parents=True, exist_ok=False)
    args.output.mkdir(parents=True, exist_ok=True)
    base.save(
        args.plan / "date-audit.json",
        dict(
            used_dates=sorted(used),
            date_roles=DATE_ROLES,
            baseline_positive_counts=base.read(args.baseline),
        ),
    )
    base.save(args.plan / "tasks.json", [j.model_dump(mode="json") for j in jobs])
    base.save(args.plan / "task-metadata.json", meta)
    workers = []
    for i, job in enumerate(jobs):
        name = f"item_{i:03d}"
        config = BatchConfig(
            matrix_id=job.task_id,
            tasks=(job,),
            maximum_output_bytes=2 * base.GIB,
            retention=RetentionPolicy(
                schema_version="0.4-retention.1",
                level="full_evidence",
                formal_hours=168,
                retained_bytes_per_hour=164_960_000,
                capacity_margin=1.5,
                measured_parse_temporary_bytes=2 * base.GIB,
            ),
        )
        path = args.plan / (name + ".json")
        base.save(path, config.model_dump(mode="json"))
        workers.append(
            dict(
                worker_id=name,
                config=str(path),
                config_sha256=base.digest(path),
                output=str(args.output / name),
                task_ids=[job.task_id],
                **meta[job.task_id],
            )
        )
    driver = args.application / "scripts/server_v20.py"
    deps = [
        args.application / "scripts" / n
        for n in [
            "create_v20_plan.py",
            "server_parallel.py",
            "server_week.py",
            "resume_server_parallel.py",
            "export_v20_dataset.py",
        ]
    ]
    wrapper = Path.home() / "pvcomm-tools/run_userns_lab.sh"
    base.save(
        args.plan / "protocol.json",
        dict(
            version="2.0-production.1",
            **code,
            created_at=base.now(),
            application=str(args.application),
            output=str(args.output),
            driver=str(driver),
            driver_sha256=base.digest(driver),
            dependencies={str(p): base.digest(p) for p in deps},
            namespace_wrapper=str(wrapper),
            namespace_wrapper_sha256=base.digest(wrapper),
            task_list_sha256=base.digest(args.plan / "tasks.json"),
            date_audit_sha256=base.digest(args.plan / "date-audit.json"),
            metadata_sha256=base.digest(args.plan / "task-metadata.json"),
            workers=workers,
            date_roles=DATE_ROLES,
            normal_target_seconds=604800,
            normal_core_segments=336,
            initial_workers=8,
            maximum_workers=12,
            compatibility_workers=6,
            parser_slots=4,
            safety_bytes=20 * base.GIB,
            minimum_available_memory_bytes=16 * base.GIB,
            minimum_initial_free_bytes=100 * base.GIB,
            no_model_training=True,
            continuity="independent initialized segments",
            feature_contract="0.5.1-features.1",
            test_sealed=True,
        ),
    )
    print(
        json.dumps(
            dict(
                workers=len(workers),
                normal_core=336,
                normal_configured_effective_seconds=sum(
                    m["effective_seconds"] for m in meta.values() if m["normal_target"]
                ),
                date_roles=DATE_ROLES,
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--application", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--weather", type=Path, required=True)
    parser.add_argument("--used-dates", type=Path, nargs="+", required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    freeze(parser.parse_args())
