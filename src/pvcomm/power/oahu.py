"""Offline MIDC Oahu daily GHI archive (HST). Tilt channels 13 and 15 are excluded."""

import importlib
from datetime import date, timedelta, timezone
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from pvcomm.storage.hashing import file_sha256

HST = timezone(timedelta(hours=-10))
CACHE = Path("data/raw/oahu")
START = 5 * 3600
SAMPLES = 54001
# Zero-based MIDC raw_ghi field positions, latitude and longitude.
SENSORS = {
    "DHHL_3": (4, 21.31236, -158.08463),
    "DHHL_4": (5, 21.31303, -158.08505),
    "DHHL_5": (6, 21.31357, -158.08424),
    "DHHL_10": (7, 21.31183, -158.08554),
    "DHHL_11": (8, 21.31042, -158.08530),
    "DHHL_9": (9, 21.31268, -158.08688),
    "DHHL_2": (10, 21.31451, -158.08534),
    "DHHL_1": (11, 21.31533, -158.08700),
    "AP_6": (13, 21.30812, -158.07935),
    "AP_1": (15, 21.31276, -158.08389),
    "AP_3": (16, 21.31281, -158.08163),
    "AP_5": (17, 21.30983, -158.08249),
    "AP_4": (18, 21.31141, -158.07947),
    "AP_7": (19, 21.31478, -158.07785),
    "DHHL_6": (20, 21.31179, -158.08678),
    "DHHL_7": (21, 21.31418, -158.08685),
    "DHHL_8": (22, 21.31034, -158.08675),
}


def fill_short_gaps(values: Any) -> tuple[Any, Any]:
    np = importlib.import_module("numpy")
    missing = ~np.isfinite(values) | (values == -99999)
    valid = np.flatnonzero(~missing)
    if len(valid) * 100 < len(values) * 99:
        raise ValueError("daily completeness below 99%")
    if not len(valid) or missing[0] or missing[-1] or np.any(np.diff(valid) > 6):
        raise ValueError("unbounded gap or gap longer than 5 seconds")
    result = values.copy()
    result[missing] = np.interp(np.flatnonzero(missing), valid, values[valid])
    return result, missing


def read_day(
    day: date, sensors: tuple[str, ...], digest: str, cache: Path = CACHE
) -> dict[str, Any]:
    np = importlib.import_module("numpy")
    pd = importlib.import_module("pandas")
    archive = cache / f"{day:%Y%m}.zip"
    if file_sha256(archive) != digest:
        raise ValueError("Oahu source SHA-256 mismatch")
    with ZipFile(archive) as z, z.open(f"{day:%Y%m%d}.txt") as stream:
        raw = pd.read_csv(stream, header=None, dtype=float).to_numpy()
    if raw.shape[1] != 23 or not np.isfinite(raw[:, :4]).all():
        raise ValueError("invalid MIDC field layout")
    stamp = raw[:, :4].astype(int)
    second, year, doy, hhmm = stamp.T
    hour, minute = divmod(hhmm, 100)
    if (
        not np.array_equal(stamp, raw[:, :4])
        or np.any(year != day.year)
        or np.any(doy != day.timetuple().tm_yday)
        or np.any((second < 0) | (second > 59) | (minute < 0) | (minute > 59))
    ):
        raise ValueError("invalid Oahu HST timestamp")
    offsets = (hour * 60 + minute) * 60 + second
    if np.any(np.diff(offsets) <= 0) or offsets[0] < START or offsets[-1] >= START + SAMPLES:
        raise ValueError("duplicate, reversed or out-of-day HST timestamps")
    result = {}
    for sensor in sensors:
        values = np.full(SAMPLES, np.nan)
        values[offsets - START] = raw[:, SENSORS[sensor][0]]
        result[sensor] = fill_short_gaps(values)
    return result
