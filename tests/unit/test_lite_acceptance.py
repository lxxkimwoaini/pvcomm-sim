"""Synthetic alignment checks; not real-run acceptance results."""

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest


def comparison_module() -> Any:
    spec = importlib.util.spec_from_file_location("lite_compare", "scripts/compare_lite_trial.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alignment_interpolates_and_reports_normalized_energy() -> None:
    module = comparison_module()
    assert module.at([0.0, 1.0, 2.0], [0.0, 3.0, 6.0], 0.5) == 1.5
    assert module.at([0.0, 1.0, 2.0], [0.0, 3.0, 6.0], -1) == 0
    assert module.at([0.0, 1.0, 2.0], [0.0, 3.0, 6.0], 3) == 6
    m = module.metrics([1.0, 11.0, 21.0], [0.0, 10.0, 20.0], 100.0)
    assert m["capacity_normalized_mae"] == 0.01
    assert m["capacity_normalized_p95"] == 0.01
    assert m["relative_energy_bias"] == pytest.approx(0.1)


def test_duplicate_models_keep_last_and_missing_physics_fails(tmp_path: Path) -> None:
    module = comparison_module()
    (tmp_path / "truth").mkdir()
    (tmp_path / "manifest.json").write_text(
        json.dumps({"scene_clock": {"start_mono_ns": 100 * 10**9}}), encoding="utf-8"
    )
    rows = [
        dict(
            station_id="PV01",
            source="pvlib_station_spatial_v1",
            model_mono_ns=(100 + t) * 10**9,
            p_actual_kw=float(t),
        )
        for t in range(1801)
    ]
    rows.insert(2, dict(rows[1], p_actual_kw=99.0))
    path = tmp_path / "truth/electrical_state_test.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    times, data = module.physical(tmp_path, "PV01")
    assert len(times) == 1801 and times[1] == 1 and data[1]["p_actual_kw"] == 99
    path.write_text(json.dumps(rows[0]) + "\n" + json.dumps(rows[-1]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="gap"):
        module.physical(tmp_path, "PV01")


def test_weather_path_alias_requires_identical_content_and_other_parameters(tmp_path: Path) -> None:
    module = comparison_module()
    roots = [tmp_path / "lite", tmp_path / "component"]
    for idx, root in enumerate(roots):
        folder = root / "truth/weather"
        folder.mkdir(parents=True)
        for name in ("weather.json", "source.json", "raw.json"):
            (folder / name).write_text("{}", encoding="utf-8")
        cfg: dict[str, Any] = dict(
            protocol=dict(run_id=str(idx)),
            weather=dict(directory="relative/path" if idx == 0 else "/absolute/path", speed=8),
        )
        if idx == 0:
            cfg["station_spatial_pv"] = dict(model="test")
        (root / "power_config.json").write_text(json.dumps(cfg), encoding="utf-8")
    _, hashes = module.paired_background(*roots)
    assert len(hashes) == 3
    (roots[0] / "truth/weather/raw.json").write_text('{"changed":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="content differs"):
        module.paired_background(*roots)
    (roots[0] / "truth/weather/raw.json").write_text("{}", encoding="utf-8")
    path = roots[0] / "power_config.json"
    cfg = json.loads(path.read_bytes())
    cfg["weather"]["speed"] = 9
    path.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="configuration differs"):
        module.paired_background(*roots)
