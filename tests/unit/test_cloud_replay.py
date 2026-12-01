"""Synthetic cloud evidence: causal display and Oracle isolation, not production data."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pvcomm.web.app import create_app
from pvcomm.web.cloud_replay import PhysicalSample, _display_history, _samples

ORIGIN = 1_795_590_000_000_000_000


def fixture(root: Path) -> tuple[TestClient, str, Path]:
    run = root / "synthetic_cloud"
    (run / "observed").mkdir(parents=True)
    (run / "truth").mkdir()
    shutil.copyfile("configs/v0.1-acceptance-30m.yaml", run / "scenario.yaml")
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
    weather = dict(
        source_start="2024-06-10T04:00:00Z",
        cloud_shadow=dict(
            model="advected_grey_optical_layer",
            optical_depth=1.2,
            half_width_m=150.0,
            speed_m_s=10.0,
            center_s=45.0,
        ),
    )
    (run / "power_config.json").write_text(
        json.dumps(
            dict(
                weather=weather,
                weather_by_station={"PV02": {**weather, "cloud_shadow": None}},
                spatial_cloud=dict(direction_degrees=30.0, crosswind_width_m=1500.0),
                injection_secret="DO_NOT_EXPOSE",
            )
        ),
        encoding="utf-8",
    )
    (run / "observed/master_events_master.jsonl").write_text(
        "".join(
            json.dumps(
                dict(
                    event_id=f"p{t}",
                    event_type="master_observed_point",
                    station_id="PV01",
                    ioa=1001,
                    value=0.0,
                    available_at=ORIGIN + t * 10**9,
                    ts_event_utc_ns=ORIGIN + t * 10**9,
                    sim_elapsed_ms=t * 1000,
                )
            )
            + "\n"
            for t in (1, 10, 20)
        ),
        encoding="utf-8",
    )
    rows = [
        dict(
            station_id="PV01",
            source="pvlib_pvwatts_inverter_v02",
            ts_event_utc_ns=ORIGIN + t * 10**9,
            sim_elapsed_ms=t * 1000,
            ghi_w_m2=v,
            source_ghi_w_m2=700.0,
            optical_transmittance=v / 700,
            p_actual_kw=0.0,
            p_avail_kw=10.0,
            p_set_accepted_kw=0.0,
            injection_secret="DO_NOT_EXPOSE",
        )
        for t, v in ((1, 700.0), (10, 210.0), (20, 700.0))
    ]
    (run / "truth/electrical_state_PV01.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    client = TestClient(create_app(root))
    key = client.get("/api/runs").json()["runs"][0]["run_key"]
    return client, key, run


def test_cloud_cursor_whitelist_and_zero_and_missing(tmp_path: Path) -> None:
    client, key, _ = fixture(tmp_path)
    path = f"/api/diagnostics/runs/{key}/cloud"
    response = client.get(path, params={"at_ns": ORIGIN + 10 * 10**9})
    assert response.status_code == 200
    data = response.json()
    assert data["scope"] == "Oracle_cloud_diagnostic_never_M2_features"
    assert data["elapsed_s"] == 10
    first, second, third = data["stations"]
    assert first["current"]["ghi_w_m2"] == 210
    assert first["current"]["p_actual_kw"] == 0
    assert len(first["history"]) == 2
    assert second["layer"] is None and second["current"] is None
    assert third["current"] is None
    assert "DO_NOT_EXPOSE" not in response.text
    assert str(tmp_path) not in response.text
    assert len(data["evidence_sha256"]) == 2
    early = client.get(path, params={"at_ns": ORIGIN}).json()
    assert early["stations"][0]["current"] is None
    assert early["stations"][0]["history"] == []
    stale = client.get(path, params={"at_ns": ORIGIN + 15 * 10**9}).json()
    assert stale["stations"][0]["current"] is None
    assert len(stale["stations"][0]["history"]) == 2
    assert client.get("/api/diagnostics/runs/no-such/cloud").status_code == 404
    assert client.get(path, params={"at_ns": -1}).status_code == 422
    m2 = client.get(f"/api/runs/{key}/snapshot").text
    assert "optical_transmittance" not in m2 and "cloud_shadow" not in m2
    assert client.get(f"/api/runs/{key}/cloud").status_code == 404


def test_no_cloud_or_incomplete_evidence_is_explicit(tmp_path: Path) -> None:
    client, key, run = fixture(tmp_path)
    config = json.loads((run / "power_config.json").read_text(encoding="utf-8"))
    config["spatial_cloud"] = None
    (run / "power_config.json").write_text(json.dumps(config), encoding="utf-8")
    data = client.get(f"/api/diagnostics/runs/{key}/cloud").json()
    assert data["unavailable_reason"] == "该运行未配置空间云影"
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    manifest["status"] = "running"
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run / "truth/electrical_state_PV01.jsonl").write_bytes(b"not-json")
    data = client.get(f"/api/diagnostics/runs/{key}/cloud").json()
    assert data["stations"] == [] and data["unavailable_reason"]


def test_cloud_reduction_preserves_extrema_gaps_and_endpoint() -> None:
    rows = tuple(
        PhysicalSample(
            ts_event_utc_ns=i,
            sim_elapsed_ms=i * 1000 + (10000 if i > 1700 else 0),
            ghi_w_m2=0 if i == 1803 else 700,
            p_actual_kw=500 if i == 17 else 20,
        )
        for i in range(3600)
    )
    points = _display_history(rows)
    assert len(points) <= 600
    assert points[-1].ts_event_utc_ns == 3599
    assert any(p.ghi_w_m2 == 0 for p in points)
    assert any(p.p_actual_kw == 500 for p in points)
    assert any(p.gap_before for p in points)


def test_cloud_evidence_resolution_cannot_escape_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, key, run = fixture(tmp_path)
    resolve = Path.resolve

    def resolved(path: Path, *args: object, **kwargs: object) -> Path:
        # Emulate a config symlink on Windows without requiring symlink privileges.
        if path == run / "power_config.json":
            return tmp_path / "outside-config.json"
        return resolve(path)

    monkeypatch.setattr(Path, "resolve", resolved)
    response = client.get(f"/api/diagnostics/runs/{key}/cloud")
    assert response.status_code == 409
    assert "outside-config" not in response.text


def test_cloud_cache_does_not_mix_run_hashes_or_samples(tmp_path: Path) -> None:
    first, key_a, run_a = fixture(tmp_path / "a")
    second, key_b, run_b = fixture(tmp_path / "b")
    path = run_b / "truth/electrical_state_PV01.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[-1]["ghi_w_m2"] = 123
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    a = first.get(f"/api/diagnostics/runs/{key_a}/cloud").json()
    b = second.get(f"/api/diagnostics/runs/{key_b}/cloud").json()
    assert a["stations"][0]["current"]["ghi_w_m2"] == 700
    assert b["stations"][0]["current"]["ghi_w_m2"] == 123
    assert a["evidence_sha256"] != b["evidence_sha256"]
    evidence = run_a / "truth/electrical_state_PV01.jsonl"
    _, hashes = _samples(((str(evidence), evidence.stat().st_size, evidence.stat().st_mtime_ns),))
    assert "power_config.json" not in hashes


def test_offline_window_keeps_exact_samples_and_seed_without_m2_leak(tmp_path: Path) -> None:
    client, key, _ = fixture(tmp_path)
    url = f"/api/diagnostics/runs/{key}/cloud/window"
    response = client.get(url, params={"start_s": 8, "span_s": 4})
    assert response.status_code == 200
    data = response.json()
    assert data["scope"] == "Oracle_offline_cloud_window_never_M2_features"
    first = data["stations"][0]
    assert [p["sim_elapsed_ms"] for p in first["physical"]] == [1000, 10000]
    assert [int(p["available_at"]) for p in first["telemetry"]] == [
        ORIGIN + 10**9,
        ORIGIN + 10 * 10**9,
    ]
    assert all(int(p["ts_event_utc_ns"]) <= ORIGIN + 12 * 10**9 for p in first["physical"])
    assert first["telemetry"][0]["value"] == 0
    assert "DO_NOT_EXPOSE" not in response.text
    assert str(tmp_path) not in response.text
    for params in ({"start_s": -1}, {"span_s": 181}, {"start_s": "nan"}):
        assert client.get(url, params=params).status_code == 422
    assert client.get(url, params={"start_s": 100}).status_code == 409
    assert "optical_transmittance" not in client.get(f"/api/runs/{key}/snapshot").text
