"""Retained retirement maps add source exclusion without reviving old payloads."""

import json
import runpy
from pathlib import Path

import pytest

inventory = runpy.run_path("scripts/audit_longrun_sources.py")["inventory"]


def test_current_interval_and_retained_dates_are_unioned(tmp_path: Path) -> None:
    run = tmp_path / "runs/old"
    run.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps(dict(status="failed")))
    (run / "power_config.json").write_text(
        json.dumps(
            dict(
                protocol=dict(run_id="failed_original", duration_s=120),
                weather=dict(
                    source_start="2024-06-23T23:59:00+00:00", source_id="old", sha256="a" * 64
                ),
            )
        )
    )
    retained = tmp_path / "retained.json"
    retained.write_text(json.dumps({"2024-06-01": ["retired/power_config.json"]}))
    report = inventory([tmp_path / "runs"], [retained])
    assert report["errors"] == []
    assert report["occupied_dates"] == ["2024-06-01", "2024-06-23", "2024-06-24"]
    assert report["retained_date_maps"][0]["original_path_references"] == 1
    assert report["production_freeze_allowed"] is False


@pytest.mark.parametrize(
    "content",
    [
        {},
        {"2024-02-30": ["x"]},
        {"2024-6-01": ["x"]},
        {"2024-06-01": []},
        {"2024-06-01": [1]},
        ["2024-06-01"],
    ],
)
def test_malformed_retired_map_fails_instead_of_claiming_complete_inventory(
    tmp_path: Path, content: object
) -> None:
    retained = tmp_path / "retained.json"
    retained.write_text(json.dumps(content))
    result = inventory([tmp_path], [retained])
    assert len(result["errors"]) == 1
    assert not result["retained_date_maps"]
