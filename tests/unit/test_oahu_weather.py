"""Generated MIDC-shaped fixtures only. No measured samples are distributed."""

from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from pvcomm.power.oahu import SAMPLES, fill_short_gaps, read_day
from pvcomm.power.trajectory import (
    PhysicalConfig,
    build_trajectory,
    load_config,
    read_frozen_drivers,
)
from pvcomm.storage.hashing import file_sha256

pytestmark = pytest.mark.power


def test_oahu_sampling_grid_and_tilt_exclusion(tmp_path: Path) -> None:
    archive = tmp_path / "201006.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as zipped, zipped.open("20100601.txt", "w") as f:
        for index in range(SAMPLES):
            if 2 <= index < 7:
                continue
            hour, seconds = divmod(index, 3600)
            minute, second = divmod(seconds, 60)
            fields = [second, 2010, 152, (5 + hour) * 100 + minute, *range(4, 23)]
            f.write((",".join(map(str, fields)) + "\n").encode())
    ids = ("AP_7", "AP_3", "DHHL_9")
    data = read_day(date(2010, 6, 1), ids, file_sha256(archive), tmp_path)
    for sensor, expected in zip(ids, (19, 16, 9), strict=True):
        raw, filled = data[sensor]
        assert len(raw) == 54001 and filled.sum() == 5
        assert raw[3] == expected and not filled[-1]
    with pytest.raises(ValueError, match="SHA"):
        read_day(date(2010, 6, 1), ids, "0" * 64, tmp_path)


def test_oahu_daily_quality() -> None:
    np = pytest.importorskip("numpy")
    a = np.arange(1000, dtype=float)
    a[5:10] = -99999
    a[20:25] = np.nan
    filled, mask = fill_short_gaps(a)
    assert mask.sum() == 10 and filled[9] == 9 and filled[0] == 0
    a[41] = np.nan
    with pytest.raises(ValueError, match="99%"):
        fill_short_gaps(a)
    b = np.zeros(1000)
    b[20:26] = np.nan
    with pytest.raises(ValueError, match="5 seconds"):
        fill_short_gaps(b)
    b[:] = 0
    b[-1] = np.nan
    with pytest.raises(ValueError, match="unbounded"):
        fill_short_gaps(b)


def test_physical_config_separates_sources() -> None:
    data = load_config(Path("configs/v2/physical-oahu.yaml")).model_dump()
    with pytest.raises(ValueError):
        PhysicalConfig.model_validate(dict(data, source="fixture"))
    with pytest.raises(ValueError):
        PhysicalConfig.model_validate(dict(data, start_hst="03:00:00"))
    with pytest.raises(ValueError):
        PhysicalConfig.model_validate(dict(data, sensors=["DHHL_1"] * 3))


@pytest.mark.data
def test_frozen_trajectory(tmp_path: Path) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    cfg = load_config(Path("configs/v2/physical-fixture.yaml"))
    a = build_trajectory(cfg, tmp_path / "a")
    b = build_trajectory(cfg, tmp_path / "b")
    assert len(read_frozen_drivers(tmp_path / "a", cfg)) == 90
    with pytest.raises(ValueError, match="mismatch"):
        read_frozen_drivers(tmp_path / "a", load_config(Path("configs/v2/physical-oahu.yaml")))
    assert a == b and a["rows"] == 90 and a["powerflow_steps"] == 6
    rows = pq.read_table(tmp_path / "a/ground_truth/physical_truth.parquet").to_pylist()
    assert sum(r["voltage_kv"] is not None for r in rows) == 18
    assert rows[0]["source_time_utc"].hour == 22
    for row in rows:
        assert 0 <= row["p_actual_kw"] <= row["p_avail_kw"] <= 100
        assert row["p_actual_kw"] ** 2 + row["q_actual_kvar"] ** 2 <= 110**2
    with pytest.raises(FileExistsError):
        build_trajectory(cfg, tmp_path / "a")


def test_identifiability_boundary() -> None:
    """Steady-state physical fixture only. Statistical calibration belongs to Phase 3."""
    from pvcomm.power.device import Inverter

    device = load_config(Path("configs/v2/physical-fixture.yaml")).device("PV01")
    differences = []
    for available in (40, 60, 64, 70, 90):
        inverter = Inverter(device, 80.0)
        inverter.advance(available, 10)
        previous = inverter.actual_kw
        assert inverter.accept(60)
        inverter.advance(available, 11)
        assert 0 <= previous - inverter.actual_kw <= device.ramp_down_kw_s
        inverter.advance(available, 20)
        differences.append(previous - inverter.actual_kw)
    assert differences == [0, 0, 4, 10, 20]
    assert [delta > 2 + 2 for delta in differences] == [False, False, False, True, True]
