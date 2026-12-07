"""Synthetic physics fixtures, separate from real 30-minute protocol acceptance."""

import math
from pathlib import Path

import pytest

from pvcomm.config.multisite import V03Config
from pvcomm.config.power import load_power_config
from pvcomm.power.array import aggregate_strings, module_layout
from pvcomm.weather import field_transmittance


def trial() -> V03Config:
    return V03Config.model_validate_json(
        Path("configs/trials/dual-scale-cloud-30m.json").read_bytes()
    )


def test_frozen_field_translation_two_dimensions_and_range() -> None:
    field = trial().cloud_field
    assert field is not None
    angle = math.radians(field.direction_degrees)
    values = []
    for x, y in [(-3100, -1800), (0, 0), (2800, 2400), (200, -50)]:
        a = field_transmittance(field, x, y, 0)
        b = field_transmittance(
            field,
            x + field.speed_m_s * 31 * math.cos(angle),
            y + field.speed_m_s * 31 * math.sin(angle),
            31,
        )
        assert b == pytest.approx(a, abs=1e-12)
        assert 0 < a < 1
        values.append(a)
    assert max(values) - min(values) > 0.2
    assert field_transmittance(field, 0, 100, 0) != pytest.approx(
        field_transmittance(field, 0, 0, 0)
    )


def test_series_shading_conserves_dc_and_reduces_working_power() -> None:
    array = trial().devices[0].component_array
    assert array is not None
    mpp = [0.5] * array.module_count
    volts = [40.0] * array.module_count
    working, strings, inverters = aggregate_strings(mpp, volts, array)
    assert sum(working) == sum(mpp) == sum(strings) == sum(inverters)
    mpp[0] = 0.1
    working, strings, inverters = aggregate_strings(mpp, volts, array)
    assert strings[0] == pytest.approx(1.2)
    assert sum(working) == pytest.approx(sum(strings)) == pytest.approx(sum(inverters))
    assert sum(working) < sum(mpp)
    assert all(0 <= a <= b for a, b in zip(working, mpp, strict=True))
    mpp[0] = 0
    assert aggregate_strings(mpp, volts, array)[1][0] == 0


def test_layout_capacity_and_legacy_serialization_unchanged() -> None:
    cfg = trial()
    for d in cfg.devices:
        array = d.component_array
        assert array is not None
        layout = module_layout(array)
        assert len(layout) == array.module_count
        assert len({(m["x_m"], m["y_m"]) for m in layout}) == len(layout)
        assert len(layout) * array.module_stc_kw == d.rated_kw * d.dc_ac_ratio
    old = load_power_config(Path("configs/v0.2-clear.yaml"))
    assert "component_array" not in old.devices[0].model_dump()
    with pytest.raises(ValueError, match="collinear"):
        raw = cfg.model_dump(mode="json")
        for site in raw["protocol"]["stations"]:
            site["y_m"] = 0
        V03Config.model_validate(raw)


@pytest.mark.power
def test_component_physics_drives_inverter_and_records_spatial_difference() -> None:
    from datetime import timedelta

    from pvcomm.power.array import ComponentSolarModel
    from pvcomm.weather import WeatherSample

    cfg = trial()
    device, site = cfg.devices[0], cfg.protocol.stations[0]
    assert cfg.cloud_field is not None
    sample = WeatherSample(
        cfg.weather.source_start + timedelta(seconds=123),
        cfg.weather.source_start,
        1000,
        800,
        200,
        25,
        2,
        1000,
        1,
    )
    model = ComponentSolarModel(device, cfg.weather, cfg.cloud_field, site.x_m, site.y_m)
    result = model.calculate(sample)
    rows = model.components
    assert max(rows["transmittance"]) - min(rows["transmittance"]) > 0.01
    assert result["p_avail_kw"] == sum(rows["inverter_available_ac_kw"])
    assert 0 < result["p_avail_kw"] <= device.rated_kw
    assert sum(rows["module_mpp_kw"]) >= sum(rows["string_working_dc_kw"])
    assert sum(rows["string_working_dc_kw"]) == pytest.approx(sum(rows["inverter_dc_kw"]))
    for row, value in zip(model.layout, rows["transmittance"], strict=True):
        assert value == field_transmittance(
            cfg.cloud_field, site.x_m + float(row["x_m"]), site.y_m + float(row["y_m"]), 123
        )
