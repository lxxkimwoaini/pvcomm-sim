"""Declared cloud-field morphology and physical consistency, not observed weather."""

import math
from pathlib import Path

import pytest

from pvcomm.config.multisite import V03Config
from pvcomm.weather import correlated_cloud_value, field_transmittance


def config() -> V03Config:
    return V03Config.model_validate_json(
        Path("configs/trials/correlated-cloud-30m.json").read_bytes()
    )


def test_nonperiodic_frozen_field_and_smooth_knot_boundaries() -> None:
    field = config().cloud_field
    assert field is not None
    a = math.radians(field.direction_degrees)
    for x, y, t in [(-3000, -1800, 260), (200, -400, 690), (2800, 2400, 1530)]:
        v = field_transmittance(field, x, y, t)
        assert 0 < v <= 1
        assert v == pytest.approx(
            field_transmittance(field, x - 8 * t * math.cos(a), y - 8 * t * math.sin(a), 0),
            abs=1e-12,
        )
    p = field.correlated
    assert p is not None
    for x in [-3200, -1600, 0, 1600]:
        assert (
            abs(
                correlated_cloud_value(p.seed, p.main_scale_m, x - 1e-5, 123)
                - correlated_cloud_value(p.seed, p.main_scale_m, x + 1e-5, 123)
            )
            < 1e-6
        )
    assert field_transmittance(field, 0, 0, 0) != pytest.approx(
        field_transmittance(field, 10000, 10000, 0)
    )


@pytest.mark.power
def test_declared_main_clouds_clear_sky_and_suppressed_fine_spectrum() -> None:
    np = pytest.importorskip("numpy")

    field = config().cloud_field
    assert field is not None
    axis = np.linspace(-5000, 5000, 101)
    for t in [0, 450, 900, 1350, 1790]:
        grid = np.array(
            [[field_transmittance(field, float(x), float(y), t) for x in axis] for y in axis]
        )
        # Four-neighbour connected areas on the 100 m diagnostic grid.
        remaining = set(zip(*np.where(grid < 0.45), strict=True))
        major = []
        while remaining:
            pending = [remaining.pop()]
            size = 0
            while pending:
                row, col = pending.pop()
                size += 1
                for neighbour in [(row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)]:
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        pending.append(neighbour)
            if size >= 40:
                major.append(size * 0.01)
        assert 2 <= len(major) <= 5
        assert 0.3 < float((grid > 0.95).mean()) < 0.85
        assert grid.min() < 0.3
        window = np.outer(np.hanning(101), np.hanning(101))
        spectrum = np.abs(np.fft.fft2((grid - grid.mean()) * window)) ** 2
        k = np.fft.fftfreq(101, 100)
        radial = np.hypot(k[:, None], k[None, :])
        assert spectrum[radial > 1 / 500].sum() / spectrum.sum() < 0.02


@pytest.mark.power
def test_three_station_shadow_passages_and_component_same_field() -> None:
    from datetime import timedelta

    from pvcomm.power.array import ComponentSolarModel
    from pvcomm.weather import WeatherSample

    cfg = config()
    field = cfg.cloud_field
    assert field is not None
    times = []
    for site, device in zip(cfg.protocol.stations, cfg.devices, strict=True):
        trace = [field_transmittance(field, site.x_m, site.y_m, t) for t in range(0, 1800, 10)]
        t = trace.index(min(trace)) * 10
        times.append(t)
        assert min(trace) < 0.4 and max(trace) > 0.95
        source = WeatherSample(
            cfg.weather.source_start + timedelta(seconds=t),
            cfg.weather.source_start,
            1000,
            800,
            200,
            25,
            2,
            1000,
            1,
        )
        model = ComponentSolarModel(device, cfg.weather, field, site.x_m, site.y_m)
        result = model.calculate(source)
        rows = model.components
        assert max(rows["transmittance"]) - min(rows["transmittance"]) > 1e-5
        for m, value in zip(model.layout, rows["transmittance"], strict=True):
            assert value == field_transmittance(
                field, site.x_m + float(m["x_m"]), site.y_m + float(m["y_m"]), t
            )
        assert result["p_avail_kw"] == sum(rows["inverter_available_ac_kw"])
    assert times[0] + 200 < times[1] and times[1] + 200 < times[2]


def test_rejects_high_frequency_and_mixed_model_parameters() -> None:
    raw = config().model_dump(mode="json")
    raw["cloud_field"]["correlated"]["detail_weight"] = 0.5
    with pytest.raises(ValueError):
        V03Config.model_validate(raw)
    raw = config().model_dump(mode="json")
    raw["cloud_field"]["correlated"]["main_scale_m"] = 100
    with pytest.raises(ValueError):
        V03Config.model_validate(raw)
    raw = config().model_dump(mode="json")
    raw["cloud_field"]["waves"] = [
        dict(wavelength_m=100, direction_degrees=0, amplitude=0.1, phase_radians=0)
    ]
    with pytest.raises(ValueError, match="no Fourier waves"):
        V03Config.model_validate(raw)
