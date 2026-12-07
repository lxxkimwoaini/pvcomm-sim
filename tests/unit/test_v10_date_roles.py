"""Frozen normal holdout roles; no label/model results enter assignment."""

import runpy
from typing import Any

import pytest


def test_explicit_normal_validation_and_test_roles() -> None:
    assign = runpy.run_path("scripts/build_v10_dataset.py")["fixed_assignments"]
    records: list[dict[str, Any]] = [
        dict(run_id=name, path=f"/fixture/{name}", group_keys=[f"weather:sha:{date}"])
        for name, date in (
            ("a", "2024-06-07"),
            ("b", "2024-06-18"),
            ("c", "2024-06-20"),
            ("d", "2024-06-27"),
        )
    ]
    protocol: dict[str, Any] = dict(
        development_assignment=dict(runs=[]),
        test_dates=["2024-06-27"],
        date_roles={"2024-06-07": "train", "2024-06-18": "validation", "2024-06-20": "test"},
    )
    assert {r["run_id"]: r["partition"] for r in assign(records, protocol)} == {
        "a": "train",
        "b": "validation",
        "c": "test",
        "d": "test",
    }
    records[1]["group_keys"].append("weather:sha:2024-06-07")
    with pytest.raises(ValueError, match="incompatible"):
        assign(records, protocol)
    protocol["date_roles"]["2024-06-27"] = "train"
    with pytest.raises(ValueError, match="reserved test"):
        assign([], protocol)
