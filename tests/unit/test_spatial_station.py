"""Synthetic unit fixtures, never a substitute for the real 1800s trial."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from pvcomm.config.multisite import V03Config
from pvcomm.config.scenes import ScenarioConfig
from pvcomm.config.spatial import CloudField
from pvcomm.power.spatial_station import footprint_samples


def trial() -> V03Config:
    return ScenarioConfig.model_validate_json(
        Path("configs/trials/v2-lite-30m.json").read_bytes()
    ).simulation


def test_fixed_sampling_and_legacy_mode_identity() -> None:
    cfg = trial()
    component = V03Config.model_validate_json(
        Path("configs/trials/correlated-cloud-30m.json").read_bytes()
    )
    assert "station_spatial_pv" not in component.model_dump()
    assert cfg.cloud_field == component.cloud_field
    assert cfg.devices == component.devices
    assert cfg.protocol.stations == component.protocol.stations
    for d in cfg.devices:
        points = footprint_samples(d)
        assert len(points) == 9 and len({(x, y) for x, y, _ in points}) == 9
        assert sum(w for _, _, w in points) == pytest.approx(1)
        assert points == footprint_samples(d)
    raw = cfg.model_dump(mode="json")
    raw["cloud_field"] = None
    with pytest.raises(ValueError, match="explicit cloud"):
        V03Config.model_validate(raw)
    raw = cfg.model_dump(mode="json")
    raw["station_spatial_pv"]["sampling"] = "random_points"
    with pytest.raises(ValueError):
        V03Config.model_validate(raw)


@pytest.mark.power
def test_station_physics_uses_effective_weather_without_components(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pvcomm.power.array import ComponentSolarModel
    from pvcomm.power.solar import SolarModel
    from pvcomm.power.spatial_station import SpatialStationSolarModel
    from pvcomm.weather import WeatherSample

    cfg = trial()
    d, s = cfg.devices[0], cfg.protocol.stations[0]
    assert cfg.cloud_field is not None
    sample = WeatherSample(
        cfg.weather.source_start + timedelta(seconds=260),
        cfg.weather.source_start,
        1000,
        800,
        200,
        25,
        2,
        1000,
        1,
    )
    monkeypatch.setattr("pvcomm.power.spatial_station.field_transmittance", lambda *args: 0.5)
    model = SpatialStationSolarModel(d, cfg.weather, cfg.cloud_field, s.x_m, s.y_m)
    result = model.calculate(sample)
    reference = SolarModel(d, cfg.weather)
    expected = reference.calculate(replace(sample, ghi_w_m2=500, dni_w_m2=400, dhi_w_m2=100))
    assert result["p_avail_kw"] == pytest.approx(expected["p_avail_kw"])
    assert result["poa_w_m2"] == pytest.approx(expected["poa_w_m2"])
    assert result["p_dc_available_kw"] == reference.dc_available_kw
    assert result["optical_transmittance_mean"] == 0.5
    assert not isinstance(model, ComponentSolarModel) and not hasattr(model, "components")


@pytest.mark.power
def test_spatial_model_changes_power_and_sample_count_is_bounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pvcomm.power.spatial_station import SpatialStationSolarModel
    from pvcomm.weather import WeatherSample, field_transmittance

    cfg = trial()
    assert cfg.cloud_field is not None
    d, s = cfg.devices[0], cfg.protocol.stations[0]
    calls = []

    def field(cloud: CloudField, x: float, y: float, t: float) -> float:
        calls.append((cloud, x, y, t))
        return field_transmittance(cloud, x, y, t)

    monkeypatch.setattr("pvcomm.power.spatial_station.field_transmittance", field)
    model = SpatialStationSolarModel(d, cfg.weather, cfg.cloud_field, s.x_m, s.y_m)
    sample = WeatherSample(
        cfg.weather.source_start, cfg.weather.source_start, 1000, 800, 200, 25, 2, 1000, 1
    )
    clear = model.calculate(sample)
    shaded = model.calculate(
        replace(sample, source_weather_ts=sample.source_weather_ts + timedelta(seconds=260))
    )
    assert len(calls) == 18
    assert shaded["optical_transmittance_mean"] < clear["optical_transmittance_mean"]
    assert 0 < shaded["p_avail_kw"] < clear["p_avail_kw"] <= d.rated_kw
