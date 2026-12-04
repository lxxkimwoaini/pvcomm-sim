"""Synthetic plan, provenance and admission tests; not real production evidence."""

import importlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest


def helper(name: str) -> Any:
    scripts = str(Path("scripts").resolve())
    sys.path.insert(0, scripts)
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(scripts)


def test_frozen_model_migration_and_source_roles() -> None:
    m = helper("create_v20_plan")
    template = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())["simulation"]
    # Only plan construction uses this synthetic hourly map; no simulated output.
    weather = dict(
        properties=dict(
            parameter=dict(
                ALLSKY_SFC_SW_DWN={
                    d.replace("-", "") + f"{h:02d}": 0 if h > 12 else 800
                    for d in m.NORMAL_DATES
                    for h in range(24)
                }
            )
        )
    )
    jobs, meta = m.build(template, weather)
    assert len(jobs) == len(meta) == 420
    assert Counter(v["phase"] for v in meta.values()) == {
        "compatibility": 12,
        "eight_worker": 8,
        "production": 400,
    }
    assert sum(v["effective_seconds"] for v in meta.values() if v["normal_target"]) == 604800
    counts = Counter(
        (meta[j.task_id]["partition"], j.scenario.fault.fault_type)
        for j in jobs
        if j.kind == "fault" and meta[j.task_id]["expected_service_violation"]
    )
    for code in m.FAULTS:
        assert counts["test", code] == counts["validation", code] == 3
        assert counts["train", code] == (11 if code == "A08" else 5)
    keys: dict[str, set[str]] = defaultdict(set)
    attempt_ids = []
    for job in jobs:
        scene = job.scenario.background if job.kind == "fault" else job.scenario
        sim = scene.simulation
        own = meta[job.task_id]
        assert len(sim.protocol.stations) == 3
        assert [(s.x_m, s.y_m) for s in sim.protocol.stations] == [
            (-3000, -1800),
            (200, -400),
            (2800, 2400),
        ]
        assert sim.station_spatial_pv.model == "pvlib_station_spatial_v1"
        assert (
            sim.weather.cloud_shadow is None
            and sim.spatial_cloud is None
            and not sim.weather_by_station
        )
        assert sim.cloud_field.model == "frozen_correlated_optical_depth_v2"
        assert sim.cloud_field.correlated.main_scale_m == 1600
        assert sim.cloud_field.correlated.detail_scale_m == 350
        assert sim.cloud_field.correlated.detail_weight == 0.08
        assert (
            sim.weather.source_start + timedelta(seconds=sim.protocol.duration_s, microseconds=-1)
        ).date() == sim.weather.source_start.date()
        keys[f"cloud:{own['cloud_seed']}"].add(own["partition"])
        keys[f"date:{own['date']}"].add(own["partition"])
        if scene.pair_id:
            keys[scene.pair_id].add(own["partition"])
        attempt_ids += own["attempt_run_ids"]
    assert len(attempt_ids) == len(set(attempt_ids)) == 840
    assert all(len(v) == 1 for v in keys.values())
    for i in range(0, 12, 2):
        assert jobs[i].scenario.background == jobs[i + 1].scenario
    assert (
        len(
            {
                (
                    j.scenario.simulation.cloud_field.direction_degrees,
                    j.scenario.simulation.cloud_field.speed_m_s,
                )
                for j in jobs
                if j.kind == "normal"
            }
        )
        > 8
    )


def test_transitive_cloud_source_crossing_rejected() -> None:
    m = helper("export_v20_dataset")
    rows: list[dict[str, Any]] = [
        dict(run_id=f"r{i}", path=f"/fixture/{i}", group_keys=[f"weather:sha:2024-06-{i + 1:02d}"])
        for i in range(4)
    ]
    roles = {f"2024-06-{i + 1:02d}": ("train", "validation", "test", "train")[i] for i in range(4)}
    assert len(m.assignments(rows, roles)) == 4
    rows[0]["group_keys"].append("cloud:shared")
    rows[1]["group_keys"].append("cloud:shared")
    with pytest.raises(ValueError, match="partition conflict"):
        m.assignments(rows, roles)


def test_admission_gate_never_promotes_negative_to_positive() -> None:
    m = helper("server_v20")
    workers = [
        dict(
            status="completed",
            expected_service_violation=True,
            audit=dict(runs=[dict(positive=False)]),
        )
    ]
    assert not m.gate_ready(workers, require_positive=True)
    assert m.gate_ready(workers, require_positive=False)
    workers[0]["status"] = "running"
    assert not m.gate_ready(workers, require_positive=False)


def test_incomplete_queue_cannot_create_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    m = helper("export_v20_dataset")
    monkeypatch.setattr(m, "verify", lambda _: {})
    monkeypatch.setattr(m, "code_record", lambda: dict(code_dirty=False))
    (tmp_path / "parallel-index.json").write_text(
        json.dumps(dict(status="production")), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="incomplete"):
        m.export(tmp_path, tmp_path / "release")
    assert not (tmp_path / "release").exists()


def test_dirty_processing_source_cannot_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = helper("export_v20_dataset")
    monkeypatch.setattr(module, "code_record", lambda: dict(code_dirty=True))
    with pytest.raises(ValueError, match="frozen and clean"):
        module.export(tmp_path, tmp_path / "release")
    assert not (tmp_path / "release").exists()


def test_storage_statistics_count_hardlinks_once_for_allocation(tmp_path: Path) -> None:
    module = helper("export_v20_dataset")
    first = tmp_path / "one.parquet"
    first.write_bytes(b"synthetic storage fixture")
    os.link(first, tmp_path / "two.parquet")
    (tmp_path / "capture.pcap").write_bytes(b"not real protocol evidence")
    report = module.storage_sizes([tmp_path])
    assert report["logical_bytes"]["parquet"] == 2 * first.stat().st_size
    assert report["files"] == 3
    assert report["unique_payload_allocated_bytes"] == sum(
        getattr(path.stat(), "st_blocks", 0) * 512 for path in (first, tmp_path / "capture.pcap")
    )


def test_production_cost_uses_actual_joint_time_and_phase_ledgers(tmp_path: Path) -> None:
    module = helper("export_v20_dataset")
    plan = tmp_path / "queue"
    plan.mkdir()
    (plan / "protocol.json").write_text(json.dumps(dict(output=str(tmp_path / "runs"))))
    workers = []
    for i, phase in enumerate(("eight_worker", "production")):
        output = tmp_path / "runs" / str(i)
        output.mkdir(parents=True)
        (output / "phase-ledger.jsonl").write_text(
            json.dumps(
                dict(phase="parse", wall_s=5, cpu_self_s=2, self_cumulative_peak_rss_bytes=1024)
            )
            + "\n"
        )
        workers.append(
            dict(
                phase=phase,
                started_at="2026-12-01T00:00:00+00:00",
                ended_at="2026-12-01T00:30:30+00:00",
                output=str(output),
                audit=dict(runs=[dict(effective_seconds=1800, elapsed_s=1830)]),
            )
        )
    report = module.production_cost(plan, workers)
    for cohort in report["cohorts"].values():
        assert cohort["effective_joint_sim_seconds"] == 1800
        assert cohort["throughput_joint_sim_hours_per_wall_hour"] == pytest.approx(1800 / 1830)
        assert cohort["host_cpu_mean_percent"] is None
        assert cohort["phase_command_totals"]["parse"]["wall_s"] == 5


def test_preallocated_run_identity_reaches_real_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pvcomm.config.batch import BatchConfig, NormalJob
    from pvcomm.config.normal_scenes import normal_scenario
    from pvcomm.scenario import batch, isolated_runner

    job = NormalJob(kind="normal", task_id="fixture", scenario=normal_scenario("N01"))
    identity = "run_0123456789abcdef0123456789abcdef"

    def boundary(protocol: Any, source: Path, directory: Path, **kwargs: Any) -> Any:
        assert protocol.run_id == identity
        assert json.loads(source.read_bytes())["simulation"]["protocol"]["run_id"] == identity
        raise RuntimeError("synthetic runner boundary, no lab executed")

    monkeypatch.setattr(isolated_runner, "run_isolated", boundary)
    with pytest.raises(RuntimeError, match="synthetic runner boundary"):
        batch.execute_job(
            job, tmp_path, BatchConfig(matrix_id="fixture", tasks=(job,)), run_id=identity
        )


def test_missing_lab_authorization_stops_before_any_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    m = helper("server_v20")
    monkeypatch.setattr(m.sys, "platform", "linux")
    monkeypatch.delenv("PVCOMM_ALLOW_LAB", raising=False)
    with pytest.raises(RuntimeError, match="PVCOMM_ALLOW_LAB"):
        m.require_lab_authorization()
    monkeypatch.setenv("PVCOMM_ALLOW_LAB", "1")
    m.require_lab_authorization()
