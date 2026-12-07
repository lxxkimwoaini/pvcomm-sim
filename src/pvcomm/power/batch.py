"""Bounded offline vectorization of the accepted scalar PVWatts equations.

The running physical model and its state remain unchanged. Each output is
checked against the scalar path before this helper may serve production QC.
"""

import importlib
from collections.abc import Sequence
from dataclasses import replace
from math import fsum

from pvcomm.power.solar import SolarModel
from pvcomm.power.spatial_station import SpatialStationSolarModel
from pvcomm.weather import WeatherSample, field_transmittance

MAX_BATCH = 512


def calculate_power_batch(
    model: SolarModel,
    samples: Sequence[WeatherSample],
) -> list[dict[str, float]]:
    if len(samples) > MAX_BATCH:
        raise ValueError("offline PV batch exceeds the bounded chunk size")
    if not samples:
        return []
    if type(model) not in (SolarModel, SpatialStationSolarModel):
        # Preserve legacy component/other model implementations verbatim.
        return [model.calculate(sample) for sample in samples]
    np = importlib.import_module("numpy")
    effective = list(samples)
    transmissions = []
    if isinstance(model, SpatialStationSolarModel):
        for index, sample in enumerate(samples):
            elapsed = (sample.source_weather_ts - model.weather.source_start).total_seconds()
            transmission = fsum(
                w * field_transmittance(model.field, model.x_m + x, model.y_m + y, elapsed)
                for x, y, w in model.samples
            )
            transmissions.append(transmission)
            effective[index] = replace(
                sample,
                ghi_w_m2=sample.ghi_w_m2 * transmission,
                dni_w_m2=sample.dni_w_m2 * transmission,
                dhi_w_m2=sample.dhi_w_m2 * transmission,
                optical_transmittance=transmission,
            )
    cfg = model.config
    position = model.pvlib.solarposition.get_solarposition(
        model.pandas.DatetimeIndex([s.source_weather_ts for s in effective]),
        model.weather.latitude,
        model.weather.longitude,
        altitude=model.weather.altitude_m,
    )
    zenith = position.apparent_zenith.to_numpy()
    poa = model.pvlib.irradiance.get_total_irradiance(
        cfg.tilt_degrees,
        cfg.azimuth_degrees,
        zenith,
        position.azimuth.to_numpy(),
        np.array([s.dni_w_m2 for s in effective]),
        np.array([s.ghi_w_m2 for s in effective]),
        np.array([s.dhi_w_m2 for s in effective]),
        model="isotropic",
    )
    irradiance = np.where(zenith < 90, np.maximum(0.0, poa["poa_global"]), 0.0)
    parameters = model.pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][
        "open_rack_glass_glass"
    ]
    cell = model.pvlib.temperature.sapm_cell(
        irradiance,
        np.array([s.temp_air_c for s in effective]),
        np.array([s.wind_speed_m_s for s in effective]),
        **parameters,
    )
    dc = model.pvlib.pvsystem.pvwatts_dc(
        irradiance,
        cell,
        cfg.rated_kw * 1000 * cfg.dc_ac_ratio,
        cfg.gamma_pdc_per_c,
    ) * (1 - cfg.dc_loss_fraction)
    with np.errstate(divide="ignore", invalid="ignore"):
        ac = (
            model.pvlib.inverter.pvwatts(
                np.maximum(0.0, dc),
                cfg.rated_kw * 1000 / cfg.eta_inv_nom,
                eta_inv_nom=cfg.eta_inv_nom,
            )
            / 1000
        )
    if not all(np.isfinite(values).all() for values in (irradiance, cell, ac)):
        raise ValueError("batched pvlib produced nonfinite electrical output")
    results = []
    for index in range(len(samples)):
        result = dict(
            poa_w_m2=float(irradiance[index]),
            cell_temp_c=float(cell[index]),
            p_avail_kw=min(cfg.rated_kw, max(0.0, float(ac[index]))),
        )
        if isinstance(model, SpatialStationSolarModel):
            result.update(
                optical_transmittance_mean=transmissions[index],
                p_dc_available_kw=max(0.0, float(dc[index])) / 1000,
            )
        results.append(result)
    return results
