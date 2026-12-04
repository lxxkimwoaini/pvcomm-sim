"""Nine fixed footprint samples feeding the existing aggregate PVWatts model."""

from __future__ import annotations

from dataclasses import replace
from math import fsum

from pvcomm.config.power import DeviceConfig, WeatherConfig
from pvcomm.config.spatial import CloudField
from pvcomm.domain.power import SPATIAL_STATION_SOURCE
from pvcomm.power.array import module_layout
from pvcomm.power.solar import SolarModel
from pvcomm.weather import WeatherSample, field_transmittance


def footprint_samples(device: DeviceConfig) -> tuple[tuple[float, float, float], ...]:
    """Midpoints of equal-area cells of the static full-module bounding box.

    The envelope includes row/string gaps. This is a site-area approximation,
    not module-weighted irradiance, string mismatch or an electrical inventory.
    """
    array = device.component_array
    if array is None:
        raise ValueError("spatial station sampling requires a static array footprint")
    layout = module_layout(array)
    left = min(float(m["x_m"]) for m in layout) - array.module_width_m / 2
    right = max(float(m["x_m"]) for m in layout) + array.module_width_m / 2
    bottom = min(float(m["y_m"]) for m in layout) - array.module_height_m / 2
    top = max(float(m["y_m"]) for m in layout) + array.module_height_m / 2
    return tuple(
        (left + (x + 0.5) * (right - left) / 3, bottom + (y + 0.5) * (top - bottom) / 3, 1 / 9)
        for y in range(3)
        for x in range(3)
    )


class SpatialStationSolarModel(SolarModel):
    evidence_source = SPATIAL_STATION_SOURCE

    def __init__(
        self,
        device: DeviceConfig,
        weather: WeatherConfig,
        field: CloudField,
        x_m: float,
        y_m: float,
    ) -> None:
        super().__init__(device, weather)
        self.field, self.x_m, self.y_m = field, x_m, y_m
        self.samples = footprint_samples(device)

    def calculate(self, sample: WeatherSample) -> dict[str, float]:
        elapsed = (sample.source_weather_ts - self.weather.source_start).total_seconds()
        transmission = fsum(
            w * field_transmittance(self.field, self.x_m + x, self.y_m + y, elapsed)
            for x, y, w in self.samples
        )
        effective = replace(
            sample,
            ghi_w_m2=sample.ghi_w_m2 * transmission,
            dni_w_m2=sample.dni_w_m2 * transmission,
            dhi_w_m2=sample.dhi_w_m2 * transmission,
            optical_transmittance=transmission,
        )
        result = super().calculate(effective)
        return dict(
            result, optical_transmittance_mean=transmission, p_dc_available_kw=self.dc_available_kw
        )
