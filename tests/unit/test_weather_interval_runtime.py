"""Synthetic source-boundary regressions; no laboratory results are fabricated."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pvcomm.config.power import load_power_config
from pvcomm.power.runtime import PhysicalStationState, prepare_weather
from pvcomm.weather import PARAMETERS, HistoricalWeather


def source(tmp_path: Path) -> Any:
    raw = {
        "header": {"time_standard": "UTC", "api": {"version": "v2.10.5"}},
        "geometry": {"coordinates": [113.8, 35.4, 330.63]},
        "parameters": {key: {"units": value[1]} for key, value in PARAMETERS.items()},
        "properties": {"parameter": {key: {"2024063023": 1.0} for key in PARAMETERS}},
    }
    encoded = json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    for name in ("raw.json", "weather.json"):
        (tmp_path / name).write_bytes(encoded)
    (tmp_path / "source.json").write_text(
        json.dumps({"canonical_sha256": digest, "files": {"raw.json": {"sha256": digest}}})
    )
    for name in ("api.html", "referencing.html", "policy.html"):
        (tmp_path / name).write_text("Synthetic unit fixture, not NASA evidence.")
    return load_power_config(Path("configs/v0.2-clear.yaml")).weather.model_copy(
        update={
            "directory": str(tmp_path),
            "sha256": digest,
            "source_start": datetime(2024, 6, 30, 23, 29, 58, tzinfo=UTC),
        }
    )


def test_exact_exclusive_boundary_is_covered_without_future_weather(tmp_path: Path) -> None:
    cfg = source(tmp_path)
    prepare_weather(tmp_path / "retained", cfg, 1802)
    assert (tmp_path / "retained/weather.json").read_bytes() == (
        tmp_path / "weather.json"
    ).read_bytes()
    with pytest.raises(ValueError, match="cover"):
        HistoricalWeather(tmp_path / "weather.json", cfg).sample(1802)


@pytest.mark.parametrize("defect", ["end", "start", "duration", "provenance"])
def test_actual_missing_coverage_and_corruption_still_rejected(tmp_path: Path, defect: str) -> None:
    cfg = source(tmp_path)
    duration = 1803 if defect == "end" else 1802
    if defect == "start":
        cfg = cfg.model_copy(update={"source_start": datetime(2024, 6, 30, 22, tzinfo=UTC)})
    elif defect == "duration":
        duration = 0
    elif defect == "provenance":
        (tmp_path / "raw.json").write_text("corrupt")
    with pytest.raises(ValueError):
        prepare_weather(tmp_path / "retained", cfg, duration)
    assert not (tmp_path / "retained").exists()


def test_rtu_teardown_keeps_last_valid_state_without_extrapolation(tmp_path: Path) -> None:
    cfg = source(tmp_path)
    state: Any = object.__new__(PhysicalStationState)
    state.config = load_power_config(Path("configs/v0.2-clear.yaml"))
    state.config = state.config.model_copy(
        update={"protocol": state.config.protocol.model_copy(update={"duration_s": 1802})}
    )
    state.elapsed = lambda _: 1802.1
    state.sample = {"p_actual_kw": 1.0, "model_mono_ns": 1799000000000}
    state.advance(1802.1)
    assert state.sample == {"p_actual_kw": 1.0, "model_mono_ns": 1799000000000}
    # There must already be a valid state: a late startup cannot fabricate one.
    state.sample = {}
    state._operations = []
    state._applied_operations = 0
    state.weather = HistoricalWeather(tmp_path / "weather.json", cfg)
    with pytest.raises(ValueError, match="cover"):
        state.advance(1802.1)
    # Samples inside the interval must still be calculated, including its tail.
    state.elapsed = lambda _: 1801.999

    def calculate(sample: Any) -> None:
        raise RuntimeError("inside interval reached physical model")

    state.solar = SimpleNamespace(calculate=calculate)
    with pytest.raises(RuntimeError, match="inside interval"):
        state.advance(1801.999)
