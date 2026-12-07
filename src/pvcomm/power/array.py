"""Component PVWatts + explicit ideal current-limited series strings.

Each string has an ideal independent MPPT. No bypass diodes or I-V scanning.
Independent module MPP is an upper bound, not module actual AC output.
"""

from __future__ import annotations

import importlib
import math
from dataclasses import replace
from typing import Any

from pvcomm.config.power import DeviceConfig, WeatherConfig
from pvcomm.config.spatial import CloudField, ComponentArray
from pvcomm.domain.power import COMPONENT_SOURCE
from pvcomm.power.solar import SolarModel
from pvcomm.weather import WeatherSample, field_transmittance


def module_layout(array: ComponentArray) -> list[dict[str, float | int]]:
    """One frozen layout used by physical sampling and the diagnostic viewer."""
    mr = array.modules_per_string // array.module_columns
    block_w = array.module_columns * (array.module_width_m + array.module_gap_m)
    block_h = mr * (array.module_height_m + array.row_gap_m)
    width = array.string_columns * (block_w + array.string_gap_m) - array.string_gap_m
    height = (array.strings // array.string_columns) * (
        block_h + array.string_gap_m
    ) - array.string_gap_m
    rows = []
    for string in range(array.strings):
        bx = (string % array.string_columns) * (block_w + array.string_gap_m) - width / 2
        by = (string // array.string_columns) * (block_h + array.string_gap_m) - height / 2
        for module in range(array.modules_per_string):
            rows.append(
                {
                    "module": string * array.modules_per_string + module,
                    "string": string,
                    "inverter": string // array.strings_per_inverter,
                    "x_m": bx
                    + (module % array.module_columns) * (array.module_width_m + array.module_gap_m)
                    + array.module_width_m / 2,
                    "y_m": by
                    + (module // array.module_columns) * (array.module_height_m + array.row_gap_m)
                    + array.module_height_m / 2,
                }
            )
    return rows


def aggregate_strings(
    mpp_kw: list[float], vmp_v: list[float], array: ComponentArray
) -> tuple[list[float], list[float], list[float]]:
    """Series current is the least module MPP current; sum module voltages.

    Explicit rectangular operating-point approximation; no claim of exact
    shaded-string MPP. Conserve DC energy at module/string/inverter boundaries.
    """
    working, strings = [], []
    for start in range(0, len(mpp_kw), array.modules_per_string):
        stop = start + array.modules_per_string
        current_a = min(
            p * 1000 / v for p, v in zip(mpp_kw[start:stop], vmp_v[start:stop], strict=True)
        )
        powers = [current_a * v / 1000 for v in vmp_v[start:stop]]
        working.extend(powers)
        strings.append(sum(powers))
    inverters = [
        sum(strings[i : i + array.strings_per_inverter])
        for i in range(0, array.strings, array.strings_per_inverter)
    ]
    return working, strings, inverters


class ComponentSolarModel(SolarModel):
    evidence_source = COMPONENT_SOURCE

    def __init__(
        self,
        config: DeviceConfig,
        weather: WeatherConfig,
        field: CloudField,
        x_m: float,
        y_m: float,
    ) -> None:
        super().__init__(config, weather)
        if config.component_array is None:
            raise ValueError("missing component configuration")
        self.array = config.component_array
        self.field = field
        self.x_m, self.y_m = x_m, y_m
        self.layout = module_layout(self.array)
        self.components: dict[str, Any] = {}

    def calculate(self, sample: WeatherSample) -> dict[str, float]:
        # Unshaded background is passed once; all beam/diffuse components share
        # the same grey transmittance, matching this declared optical model.
        elapsed = (sample.source_weather_ts - self.weather.source_start).total_seconds()
        base = super().calculate(sample)
        np = importlib.import_module("numpy")
        transmission = np.array(
            [
                field_transmittance(
                    self.field, self.x_m + float(m["x_m"]), self.y_m + float(m["y_m"]), elapsed
                )
                for m in self.layout
            ]
        )
        poa = transmission * base["poa_w_m2"]
        parameters = self.pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][
            "open_rack_glass_glass"
        ]
        cell = self.pvlib.temperature.sapm_cell(
            poa, sample.temp_air_c, sample.wind_speed_m_s, **parameters
        )
        mpp = (
            self.pvlib.pvsystem.pvwatts_dc(
                poa, cell, self.array.module_stc_kw * 1000, self.config.gamma_pdc_per_c
            )
            / 1000
            * (1 - self.config.dc_loss_fraction)
        )
        mpp = np.maximum(0, mpp)
        voltage = np.maximum(
            1,
            self.array.module_vmp_v * (1 + self.array.voltage_temp_coefficient_per_c * (cell - 25)),
        )
        working, strings, dc = aggregate_strings(mpp.tolist(), voltage.tolist(), self.array)
        count = len(dc)
        rating = self.config.rated_kw / count
        ac = [
            min(
                rating,
                max(
                    0.0,
                    float(
                        self.pvlib.inverter.pvwatts(
                            p * 1000,
                            rating * 1000 / self.config.eta_inv_nom,
                            eta_inv_nom=self.config.eta_inv_nom,
                        )
                    )
                    / 1000,
                ),
            )
            for p in dc
        ]
        self.components = {
            "model": self.array.model,
            "source_weather_ts": sample.source_weather_ts.isoformat(),
            "model_elapsed_s": elapsed,
            "transmittance": transmission.tolist(),
            "ghi_w_m2": (transmission * sample.ghi_w_m2).tolist(),
            "module_mpp_kw": mpp.tolist(),
            "module_working_dc_kw": working,
            "string_working_dc_kw": strings,
            "inverter_dc_kw": dc,
            "inverter_available_ac_kw": ac,
        }
        result = {
            "poa_w_m2": float(poa.mean()),
            "cell_temp_c": float(cell.mean()),
            "p_avail_kw": sum(ac),
            "module_mpp_total_kw": float(mpp.sum()),
            "string_working_total_kw": sum(strings),
            "mismatch_loss_kw": float(mpp.sum()) - sum(strings),
            "optical_transmittance_mean": float(transmission.mean()),
        }
        if not all(math.isfinite(v) for v in result.values()):
            raise ValueError("nonfinite component physics")
        return result


def shaded_station_sample(sample: WeatherSample, solar: dict[str, float]) -> WeatherSample:
    t = solar["optical_transmittance_mean"]
    return replace(
        sample,
        ghi_w_m2=sample.ghi_w_m2 * t,
        dni_w_m2=sample.dni_w_m2 * t,
        dhi_w_m2=sample.dhi_w_m2 * t,
        optical_transmittance=t,
    )
