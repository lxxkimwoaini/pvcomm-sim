"""Small synthetic rows test the audit, never stand in for protocol evidence."""

import json
from pathlib import Path

import pytest
from test_v20_production import helper


@pytest.mark.parametrize("defect", [None, "missing", "future", "quality", "nonfinite"])
def test_actual_observation_completeness_and_quality_semantics(
    tmp_path: Path, defect: str | None
) -> None:
    m = helper("audit_v20_observations")
    (tmp_path / "observed").mkdir()
    (tmp_path / "power_config.json").write_text(
        json.dumps(dict(protocol=dict(stations=[dict(station_id="PV01", capacity_kw=30)])))
    )
    rows = [
        dict(
            event_type="master_observed_point",
            station_id="PV01",
            ioa=ioa,
            value=0,
            quality_valid=False,
            cot="PERIODIC",
            ts_event_utc_ns=100,
            available_at=100,
        )
        for ioa in m.REQUIRED_IOAS
    ]
    if defect == "missing":
        rows.pop()
    elif defect == "future":
        rows[0]["available_at"] = 99
    elif defect == "quality":
        rows[0].pop("quality_valid")
    elif defect == "nonfinite":
        rows[0]["value"] = float("nan")
    (tmp_path / "observed/master_events_master.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows)
    )
    report = m.audit_run(tmp_path)
    assert report["passed"] is (defect is None)
    if defect is None:
        assert report["received_bad_quality_counts"] == {
            f"PV01/{ioa}": 1 for ioa in m.REQUIRED_IOAS
        }
