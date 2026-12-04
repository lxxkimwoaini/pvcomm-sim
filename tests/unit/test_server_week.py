"""Production configuration/coordination regressions, not simulated lab evidence."""

import importlib.util
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest


def driver() -> Any:
    scripts = str(Path("scripts").resolve())
    sys.path.insert(0, scripts)
    try:
        spec = importlib.util.spec_from_file_location("server_week", "scripts/server_week.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(scripts)


def test_remaining_duration_unique_seeds_and_frozen_roles() -> None:
    module = driver()
    jobs = module.build_jobs(103620)
    assert len(jobs) == len({j.task_id for j in jobs}) == 279
    assert len({j.scenario.simulation.protocol.seed for j in jobs}) == 279
    assert sum(j.scenario.simulation.protocol.duration_s - 2 for j in jobs) == 501180
    assert {j.scenario.normal_scene for j in jobs} == {"N01", "N02", "N03", "N07", "N09", "N10"}
    assert module.DATES["2024-06-18"] == "validation"
    assert module.DATES["2024-06-20"] == "test"
    assert not set(module.DATES).intersection(module.RESERVED_TEST)
    assert sorted(Counter(j.scenario.source_group_id for j in jobs).values()) == [
        39,
        48,
        48,
        48,
        48,
        48,
    ]
    for job in jobs:
        sim = job.scenario.simulation
        last = sim.weather.source_start + timedelta(
            seconds=sim.protocol.duration_s, microseconds=-1
        )
        assert last.date() == sim.weather.source_start.date()
        assert len(sim.protocol.stations) == 3
        if job.scenario.normal_scene == "N09":
            command = job.scenario.business_schedule[1]
            before, after = sim.device_operations
            assert before.at_s < command.at_s < after.at_s
            assert before.station_id == after.station_id == command.station_ids[0]
    assert len({str(j.scenario.business_schedule) for j in jobs}) > 200


@pytest.mark.parametrize("existing", [0, 168 * 3600, 7 * 86400 + 1])
def test_out_of_scope_inventory_cannot_silently_overproduce(existing: int) -> None:
    with pytest.raises(ValueError, match="inventory"):
        driver().build_jobs(existing)


def test_budget_caps_only_parser_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    module = driver()
    calls = []

    def original(protocol: Any, concurrency: int) -> dict[str, Any]:
        calls.append(concurrency)
        return {"remaining_retained_budget_bytes": 123}

    monkeypatch.setattr(module.base, "budget", original)
    check = module.budget({"parser_slots": 4}, 12)
    assert calls == [4]
    assert check["worker_concurrency"] == 12
    assert check["remaining_retained_budget_bytes"] == 123
