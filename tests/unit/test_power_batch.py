"""Scalar/vector equivalence for unchanged accepted equations, not a model study."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from pvcomm.config.scenes import ScenarioConfig
from pvcomm.power.batch import MAX_BATCH, calculate_power_batch
from pvcomm.power.solar import SolarModel
from pvcomm.power.spatial_station import SpatialStationSolarModel
from pvcomm.weather import WeatherSample

pytestmark = pytest.mark.power


@pytest.mark.parametrize("spatial", [True, False])
@pytest.mark.parametrize("station", [0, 1, 2])
def test_batch_matches_scalar_to_existing_qc_tolerance_across_midnight(
    spatial: bool,
    station: int,
) -> None:
    cfg = ScenarioConfig.model_validate_json(
        Path("configs/trials/v2-lite-30m.json").read_bytes()
    ).simulation
    weather = cfg.weather.model_copy(
        update={"source_start": cfg.weather.source_start.replace(hour=23)}
    )
    assert cfg.cloud_field is not None
    site, device = cfg.protocol.stations[station], cfg.devices[station]
    model = (
        SpatialStationSolarModel(device, weather, cfg.cloud_field, site.x_m, site.y_m)
        if spatial
        else SolarModel(device, weather)
    )
    offsets = [0, 59.999, 3599.999, 3600, 3600.001, 12 * 3600, 24 * 3600, 6 * 86400]
    samples = [
        WeatherSample(
            weather.source_start + timedelta(seconds=t),
            weather.source_start,
            ghi,
            ghi * 0.8,
            ghi * 0.2,
            temp,
            wind,
            ghi,
            1,
        )
        for t in offsets
        for ghi, temp, wind in [(0, 12, 0), (300, 25, 2), (1200, 40, 10)]
    ]
    expected = [model.calculate(s) for s in samples]
    actual = calculate_power_batch(model, samples)
    assert len(actual) == len(expected)
    for got, want in zip(actual, expected, strict=True):
        assert got.keys() == want.keys()
        assert max(abs(got[k] - want[k]) for k in want) < 1e-6


def test_batch_is_bounded_handles_empty_and_preserves_scalar_state() -> None:
    cfg = ScenarioConfig.model_validate_json(
        Path("configs/trials/v2-lite-30m.json").read_bytes()
    ).simulation
    model = SolarModel(cfg.devices[0], cfg.weather)
    sample = WeatherSample(
        cfg.weather.source_start, cfg.weather.source_start, 1000, 800, 200, 25, 2
    )
    model.calculate(sample)
    previous = model.dc_available_kw
    assert calculate_power_batch(model, []) == []
    assert (
        len(calculate_power_batch(model, [replace(sample, ghi_w_m2=200)] * MAX_BATCH)) == MAX_BATCH
    )
    assert model.dc_available_kw == previous
    with pytest.raises(ValueError, match="bounded"):
        calculate_power_batch(model, [sample] * (MAX_BATCH + 1))
