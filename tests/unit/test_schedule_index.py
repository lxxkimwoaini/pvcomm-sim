"""Synthetic source-index regressions; real equivalence is checked separately."""

import json
import tracemalloc
from pathlib import Path
from typing import Any

import pytest
from test_maintenance import evidence as maintenance_fixture
from test_normal_schedule import document

from pvcomm.config.scenes import ScenarioConfig
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.qc.maintenance import audit_maintenance
from pvcomm.qc.schedule import audit_schedule
from pvcomm.qc.schedule_index import ScheduleEvidence, physical_rows, prior_state, window_rows


def write_sources(root: Path, groups: list[list[dict[str, Any]]]) -> list[Path]:
    paths = [
        root / "observed/master_events_master.jsonl",
        root / "truth/terminal_events_rtu1.jsonl",
        root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl",
        root / "truth/electrical_state_rtu1.jsonl",
    ]
    for path, rows in zip(paths, groups, strict=True):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return paths


@pytest.mark.parametrize(
    "problem", ["none", "missing_protocol", "duplicate_lifecycle", "late_recovery"]
)
def test_maintenance_lists_and_disk_preserve_complete_failures(
    tmp_path: Path, problem: str
) -> None:
    scene, manifest, master, terminal, objects, states = maintenance_fixture()
    if problem == "missing_protocol":
        objects.pop()
    elif problem == "duplicate_lifecycle":
        terminal.append(dict(terminal[0]))
    elif problem == "late_recovery":
        for row in master:
            if row["event_type"] == "master_observed_point":
                row["available_at"] += 100 * 10**9
    original = audit_maintenance(scene, manifest, master, terminal, objects, states)
    write_sources(tmp_path, [master, terminal, objects, states])
    with ScheduleEvidence(tmp_path) as indexed:
        actual = audit_maintenance(scene, manifest, *(indexed.rows(g) for g in range(4)))
        assert actual == original
    assert not list(tmp_path.glob(".label-index-*"))


def test_previous_physical_ties_and_missing_coordinate_match_legacy_order(tmp_path: Path) -> None:
    rows = [
        dict(event_id="missing", station_id="PV01", ts_event_utc_ns=1),
        dict(event_id="first", station_id="PV01", ts_event_utc_ns=2, model_mono_ns=10),
        dict(event_id="second", station_id="PV01", ts_event_utc_ns=3, model_mono_ns=10),
        dict(event_id="foreign", station_id="PV02", ts_event_utc_ns=4, model_mono_ns=20),
        dict(event_id="future", station_id="PV01", ts_event_utc_ns=5, model_mono_ns=11),
    ]
    for row in rows:
        row["source"] = "pvlib_pvwatts_inverter_v02"
        row["available_at"] = 1000
    write_sources(tmp_path, [[], [], [], rows])
    with ScheduleEvidence(tmp_path) as indexed:
        for stamp in (-1, 0, 9, 10, 11, 100):
            assert prior_state(indexed.rows(3), "PV01", stamp) == prior_state(rows, "PV01", stamp)
        assert list(physical_rows(indexed.rows(3), "PV01", 2, 5)) == rows[1:3]
        assert list(indexed.rows(3))[1]["available_at"] == 1000


def test_window_preserves_source_order_half_open_boundaries_and_ties(tmp_path: Path) -> None:
    rows = [
        dict(event_type="point", event_id=str(i), available_at=t)
        for i, t in enumerate((30, 20, 20, 10))
    ]
    write_sources(tmp_path, [rows, [], [], []])
    with ScheduleEvidence(tmp_path) as indexed:
        assert list(window_rows(indexed.rows(0), 20, 30)) == rows[1:3]
        assert list(window_rows(indexed.rows(0), 20, 30)) == list(window_rows(rows, 20, 30))


def test_source_mutation_and_index_build_failure_close_resources(tmp_path: Path) -> None:
    paths = write_sources(tmp_path, [[dict(event_type="point", available_at=1)], [], [], []])
    with ScheduleEvidence(tmp_path) as indexed:
        paths[0].write_text("{}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="changed"):
            list(indexed.rows(0))
    paths[0].write_text("{bad}\n", encoding="utf-8")
    with pytest.raises(ValueError), ScheduleEvidence(tmp_path):
        pass
    assert not list(tmp_path.glob(".label-index-*"))


def test_schedule_audit_does_not_decode_unrelated_full_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = write_sources(tmp_path, [[], [], [], []])
    with paths[0].open("w", encoding="utf-8") as stream:
        for second in range(20000):
            stream.write(
                json.dumps(
                    dict(
                        event_type="master_observed_point",
                        station_id="PV01",
                        available_at=second,
                        value=1,
                        ioa=1001,
                        event_id=str(second),
                    )
                )
                + "\n"
            )
    scenario = ScenarioConfig.model_validate(document())
    tracemalloc.start()
    try:
        with ScheduleEvidence(tmp_path) as indexed:
            decodes = 0
            original_decode = indexed.index.decode

            def decode(record: Any) -> dict[str, Any]:
                nonlocal decodes
                decodes += 1
                return original_decode(record)

            monkeypatch.setattr(indexed.index, "decode", decode)
            assert audit_schedule(
                scenario, indexed.rows(0), indexed.rows(1), indexed.rows(2), {}, indexed.rows(3)
            )["passed"]
            assert decodes == 0
            assert tracemalloc.get_traced_memory()[1] < 5 * 1024**2
    finally:
        tracemalloc.stop()
