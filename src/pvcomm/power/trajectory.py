"""Freeze external drivers separately from the no-command reference response."""

import importlib
import json
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import Field, model_validator

from pvcomm.config.lab import V01Contract
from pvcomm.config.power import DeviceConfig, FeederConfig
from pvcomm.config.service import MAX_CONFIG_BYTES, UniqueKeyLoader, check_yaml_tree
from pvcomm.power.device import Inverter
from pvcomm.power.feeder import RadialFeeder
from pvcomm.power.oahu import HST, SAMPLES, SENSORS, START, read_day
from pvcomm.storage.hashing import file_sha256

STATIONS = ("PV01", "PV02", "PV03")


class PhysicalConfig(V01Contract):
    schema_version: Literal["2.0-physical.1"]
    source: Literal["oahu", "fixture"]
    archive_sha256: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    sensors: tuple[str, ...] = ()
    day: date
    start_hst: time
    duration_s: int = Field(gt=0, le=SAMPLES, strict=True)
    temperature_model: Literal["open_rack_glass_glass"]
    temp_air_c: float
    wind_speed_m_s: float = Field(ge=0)
    array: dict[str, float]
    feeder: FeederConfig

    @property
    def offset(self) -> int:
        t = self.start_hst
        return (t.hour * 60 + t.minute) * 60 + t.second - START

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        if self.source == "fixture":
            if self.sensors or self.archive_sha256:
                raise ValueError("fixture cannot reference measured sensors")
        elif (
            not self.archive_sha256
            or len(self.sensors) != 3
            or len(set(self.sensors)) != 3
            or not set(self.sensors) <= SENSORS.keys()
        ):
            raise ValueError("three distinct Oahu GHI channels and archive digest required")
        if (
            self.start_hst.tzinfo
            or self.start_hst.microsecond
            or self.offset < 0
            or (self.offset + self.duration_s > SAMPLES)
        ):
            raise ValueError("outside HST acquisition grid")
        self.device(STATIONS[0])
        return self

    def device(self, station: str) -> DeviceConfig:
        return DeviceConfig.model_validate(dict(self.array, station_id=station))


def load_config(path: Path) -> PhysicalConfig:
    if path.stat().st_size > MAX_CONFIG_BYTES:
        raise ValueError("physical configuration too large")
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    check_yaml_tree(data)
    return PhysicalConfig.model_validate(data)


def drivers(cfg: PhysicalConfig) -> Any:
    pd = importlib.import_module("pandas")
    np = importlib.import_module("numpy")
    pv = importlib.import_module("pvlib")
    start = datetime.combine(cfg.day, cfg.start_hst, HST).astimezone(UTC)
    index = pd.date_range(start, periods=cfg.duration_s, freq="s")
    measured = read_day(cfg.day, cfg.sensors, cfg.archive_sha256) if cfg.archive_sha256 else {}
    frames = []
    for i, station in enumerate(STATIONS):
        device = cfg.device(station)
        if cfg.source == "oahu":
            sensor = cfg.sensors[i]
            _, lat, lon = SENSORS[sensor]
            raw, mask = measured[sensor]
            span = slice(cfg.offset, cfg.offset + cfg.duration_s)
            values, interpolated = raw[span], mask[span]
        else:
            lat, lon = 21.31034, -158.08675
            t = np.arange(cfg.duration_s) - 3 * i
            values = 850 - 500 * np.exp(-(((t - 12) / 4) ** 2))
            interpolated = np.zeros(cfg.duration_s, dtype=bool)
        ghi = pd.Series(np.maximum(values, 0), index=index)
        position = pv.solarposition.get_solarposition(index, lat, lon, altitude=11)
        parts = pv.irradiance.erbs(ghi, position.zenith, index)
        poa = (
            pv.irradiance.get_total_irradiance(
                device.tilt_degrees,
                device.azimuth_degrees,
                position.apparent_zenith,
                position.azimuth,
                parts.dni,
                ghi,
                parts.dhi,
                model="isotropic",
            )
            .poa_global.clip(lower=0)
            .where(position.apparent_zenith < 90, 0)
        )
        temp = pv.temperature.sapm_cell(
            poa,
            cfg.temp_air_c,
            cfg.wind_speed_m_s,
            **pv.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][cfg.temperature_model],
        )
        dc = pv.pvsystem.pvwatts_dc(
            poa, temp, device.rated_kw * 1000 * device.dc_ac_ratio, device.gamma_pdc_per_c
        ) * (1 - device.dc_loss_fraction)
        ac = pv.inverter.pvwatts(
            dc.clip(lower=0),
            device.rated_kw * 1000 / device.eta_inv_nom,
            eta_inv_nom=device.eta_inv_nom,
        )
        frame = pd.DataFrame(
            dict(
                ghi_w_m2=ghi,
                dni_w_m2=parts.dni,
                dhi_w_m2=parts.dhi,
                poa_w_m2=poa,
                cell_temp_c=temp,
                p_avail_kw=(ac / 1000).clip(0, device.rated_kw),
            )
        )
        if not np.isfinite(frame.values).all():
            raise ValueError("nonfinite physical trajectory")
        frame["station_id"] = station
        frame["source_time_utc"] = index
        frame["interpolated"] = interpolated
        frames.append(frame)
    return pd.concat(frames).sort_index(kind="stable").reset_index(drop=True)


def reference(cfg: PhysicalConfig, data: Any) -> Any:
    pd = importlib.import_module("pandas")
    feeder = RadialFeeder(cfg.feeder, STATIONS)
    devices = {s: cfg.device(s) for s in STATIONS}
    inverters = {s: Inverter(d, d.initial_setpoint_kw) for s, d in devices.items()}
    rows: list[dict[str, float]] = []
    for second in range(cfg.duration_s):
        states = {}
        for i, station in enumerate(STATIONS):
            inv = inverters[station]
            available = float(data.p_avail_kw.iat[second * 3 + i])
            if second == 0:
                inv.actual_kw = min(available, inv.accepted_setpoint_kw)
            inv.advance(available, second)
            states[station] = dict(p_actual_kw=inv.actual_kw, q_actual_kvar=inv.reactive_kvar)
        if second % 5 == 0:
            for station, solve in feeder.solve(states).items():
                states[station].update(solve)
        rows.extend(states.values())
    return pd.concat([data, pd.DataFrame(rows)], axis=1)


def build_trajectory(cfg: PhysicalConfig, dest: Path) -> dict[str, Any]:
    if dest.exists():
        raise FileExistsError(dest)
    data = drivers(cfg)
    response = reference(cfg, data)
    dest.mkdir(parents=True, exist_ok=False)
    truth = dest / "ground_truth"
    truth.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, frame in (("external_drivers", data), ("physical_truth", response)):
        path = truth / f"{name}.parquet"
        frame.to_parquet(path, index=False, engine="pyarrow", compression="zstd")
        hashes[name] = file_sha256(path)
    result = dict(
        config=cfg.model_dump(mode="json"),
        rows=len(data),
        sha256=hashes,
        reference="initial_setpoint_only",
        interpolated=int(data.interpolated.sum()),
        powerflow_steps=(cfg.duration_s + 4) // 5,
    )
    (dest / "manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def read_frozen_drivers(root: Path, cfg: PhysicalConfig) -> Any:
    """Read only the driver table matching the requested source, grid and device parameters."""
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if cfg != PhysicalConfig.model_validate(manifest["config"]):
        raise ValueError("frozen trajectory configuration mismatch")
    path = root / "ground_truth" / "external_drivers.parquet"
    if file_sha256(path) != manifest["sha256"]["external_drivers"]:
        raise ValueError("frozen driver SHA-256 mismatch")
    pd = importlib.import_module("pandas")
    data = pd.read_parquet(path, engine="pyarrow")
    start = datetime.combine(cfg.day, cfg.start_hst, HST).astimezone(UTC)
    expected = pd.date_range(start, periods=cfg.duration_s, freq="s").repeat(3)
    if list(data.station_id) != list(STATIONS) * cfg.duration_s or not expected.equals(
        pd.DatetimeIndex(data.source_time_utc)
    ):
        raise ValueError("unexpected frozen station or time grid")
    return data
