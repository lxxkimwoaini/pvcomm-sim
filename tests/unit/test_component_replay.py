"""Small explicitly synthetic record fixtures, never an executed experiment."""

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pvcomm.config.multisite import V03Config
from pvcomm.web.app import create_app

ORIGIN = 1_795_590_000_000_000_000


def fixture(root: Path) -> tuple[TestClient, str, Path]:
    run = root / "synthetic_component_fixture"
    (run / "truth").mkdir(parents=True)
    (run / "observed").mkdir()
    cfg = V03Config.model_validate_json(
        Path("configs/trials/dual-scale-cloud-30m.json").read_bytes()
    )
    (run / "scenario.yaml").write_text(cfg.model_dump_json(), encoding="utf-8")
    (run / "power_config.json").write_text(cfg.model_dump_json(), encoding="utf-8")
    (run / "manifest.json").write_text(
        json.dumps(
            dict(
                status="completed",
                capture_topology="isolated_master_P0_and_RTU_P1",
                scene_clock={"start_utc_ns": ORIGIN},
            )
        ),
        encoding="utf-8",
    )
    observations = [
        dict(
            event_type="master_observed_point",
            event_id=f"e{t}",
            station_id="PV01",
            ioa=1001,
            value=0.0,
            available_at=ORIGIN + t * 10**9,
            ts_event_utc_ns=ORIGIN + t * 10**9,
            sim_elapsed_ms=t * 1000,
        )
        for t in (1, 5, 10, 20)
    ]
    (run / "observed/master_events_master.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in observations), encoding="utf-8"
    )
    a = cfg.devices[0].component_array
    assert a is not None
    row = dict(
        model_elapsed_s=1.0,
        source_weather_ts="2024-06-23T04:00:01Z",
        station_id="PV01",
        secret="NOT_VISIBLE",
        transmittance=[0.8] * a.module_count,
        ghi_w_m2=[800.0] * a.module_count,
        module_mpp_kw=[0.4] * a.module_count,
        module_working_dc_kw=[0.39] * a.module_count,
        string_working_dc_kw=[4.68] * a.strings,
        inverter_dc_kw=[14.04] * 2,
        inverter_available_ac_kw=[13.4] * 2,
    )
    (run / "truth/component_state_rtu1.jsonl").write_text(
        "".join(
            json.dumps({**row, "ts_event_utc_ns": ORIGIN + t * 10**9, "model_elapsed_s": float(t)})
            + "\n"
            for t in (1, 5, 10, 20)
        ),
        encoding="utf-8",
    )
    return TestClient(create_app(root)), hashlib.sha256(run.name.encode()).hexdigest()[:16], run


def test_component_window_seed_bounds_and_oracle_isolation(tmp_path: Path) -> None:
    client, key, _ = fixture(tmp_path)
    url = f"/api/diagnostics/runs/{key}/cloud/components"
    response = client.get(url, params={"station": "PV01", "start_s": 6, "span_s": 5})
    assert response.status_code == 200
    data = response.json()
    assert data["scope"] == "Oracle_component_physics_never_M2"
    assert [r["model_elapsed_s"] for r in data["samples"]] == [5, 10]
    assert len(data["layout"]) == 72
    assert len(data["samples"][0]["module_mpp_kw"]) == 72
    assert "NOT_VISIBLE" not in response.text and str(tmp_path) not in response.text
    invalid: list[dict[str, str | int]] = [
        {"station": "../outside"},
        {"station": "PV01", "span_s": 61},
        {"station": "PV01", "start_s": "nan"},
    ]
    for params in invalid:
        assert client.get(url, params=params).status_code == 422
    assert client.get(url, params={"station": "PV99"}).status_code == 404
    assert "module_mpp" not in client.get(f"/api/runs/{key}/snapshot").text
    overview = client.get(f"/api/diagnostics/runs/{key}/cloud/overview")
    assert overview.status_code == 200 and overview.json()["field"]


def test_component_replay_rejects_incomplete_or_wrong_inventory(tmp_path: Path) -> None:
    client, key, run = fixture(tmp_path)
    url = f"/api/diagnostics/runs/{key}/cloud/components?station=PV01"
    path = run / "truth/component_state_rtu1.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["module_mpp_kw"] = []
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert client.get(url).status_code == 409

    manifest = json.loads((run / "manifest.json").read_bytes())
    manifest["status"] = "running"
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert client.get(url).status_code == 409


def test_lightweight_replay_does_not_expose_component_electrical_truth(tmp_path: Path) -> None:
    client, key, run = fixture(tmp_path)
    cfg = json.loads((run / "power_config.json").read_bytes())
    cfg["station_spatial_pv"] = {"model": "pvlib_station_spatial_v1"}
    (run / "power_config.json").write_text(json.dumps(cfg), encoding="utf-8")
    data = client.get(f"/api/diagnostics/runs/{key}/cloud/components?station=PV01").json()
    assert len(data["layout"]) == 72 and data["samples"] == []
    assert "没有实际逐组件" in data["limitations"]


def test_separate_trial_root_never_adds_to_main_dataset(tmp_path: Path) -> None:
    from pvcomm.web.runs import RunRepository

    _, key, run = fixture(tmp_path / "trials")
    repo = RunRepository(tmp_path / "formal", trial_root=tmp_path / "trials")
    assert repo.list_runs().runs == []
    assert repo.list_runs(include_trials=True).runs[0].run_key == key
    assert not (tmp_path / "formal").exists()
    assert repo.snapshot(key, None).mode == "M2"
    manifest = json.loads((run / "manifest.json").read_bytes())
    manifest["status"] = "running"
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert repo.list_runs().runs == []


def test_nested_batch_lookup_prunes_payload_and_rejects_duplicate_identity(tmp_path: Path) -> None:
    from pvcomm.web.runs import RunRepository

    run = tmp_path / "formal/item_000/task/attempt_1/run_nested"
    run.mkdir(parents=True)
    manifest = dict(status="completed", capture_topology="isolated_master_P0_and_RTU_P1")
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    payload = run / "raw/run_payload"
    payload.mkdir(parents=True)
    (payload / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    repository = RunRepository(tmp_path / "formal")
    assert len(repository.list_runs().runs) == 1
    duplicate = tmp_path / "formal/item_001/task/attempt_1/run_nested"
    duplicate.mkdir(parents=True)
    (duplicate / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        repository.list_runs()


def test_retired_capture_copies_are_not_readable_runs(tmp_path: Path) -> None:
    from pvcomm.web.runs import RunRepository

    manifest = dict(
        status="completed",
        capture_topology="isolated_master_P0_and_RTU_P1",
        captures=[dict(path="raw/pcap/primary.pcap")],
    )
    for name in ("copy_one", "copy_two"):
        run = tmp_path / name / "same_old_run"
        run.mkdir(parents=True)
        (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert RunRepository(tmp_path).list_runs().runs == []


def test_nested_trial_root_stays_opt_in(tmp_path: Path) -> None:
    from pvcomm.web.runs import RunRepository

    run = tmp_path / "trial/item/task/attempt/run_one"
    run.mkdir(parents=True)
    manifest = dict(status="completed", capture_topology="isolated_master_P0_and_RTU_P1")
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    repository = RunRepository(tmp_path / "formal", trial_root=tmp_path / "trial")
    assert repository.list_runs().runs == []
    assert len(repository.list_runs(include_trials=True).runs) == 1
