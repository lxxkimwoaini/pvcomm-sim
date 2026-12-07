"""Synthetic stream equivalence and retained failure tests; no physical model changes."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from pvcomm.qc.power import evaluate_power, export_streamed_power, status_response_delays
from pvcomm.storage.hashing import file_sha256


@pytest.mark.parametrize("protocol_passed", [False, True])
def test_physical_index_is_closed_and_removed_before_protocol_qc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, protocol_passed: bool
) -> None:
    (tmp_path / "truth").mkdir()
    indexed = []

    def physical(_root: Path, rows: Any, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        assert list(tmp_path.glob(".label-index-*/evidence.sqlite"))
        indexed.append(rows.database)
        return dict(checks={"physical": dict(passed=True)}, passed=True)

    def protocol(_root: Path) -> dict[str, Any]:
        assert indexed[0].closed
        assert not list(tmp_path.glob(".label-index-*"))
        return dict(passed=protocol_passed)

    monkeypatch.setattr("pvcomm.qc.power._evaluate_power", physical)
    monkeypatch.setattr("pvcomm.qc.power.evaluate_run", protocol)
    report = evaluate_power(tmp_path)
    assert report["passed"] is protocol_passed
    assert report["checks"]["independent_protocol_evidence"]["evidence"] == {
        "passed": protocol_passed
    }


def test_status_delays_match_legacy_minimum_with_unordered_duplicate_and_missing_points() -> None:
    operations: list[dict[str, Any]] = [
        dict(station_id=s, ts_mono_ns=t) for s, t in [("PV01", 10), ("PV01", 100), ("PV02", 10)]
    ]
    expected = [True, False, False]
    rows: list[dict[str, Any]] = [
        dict(event_type="master_observed_point", ioa=2001, station_id=s, ts_mono_ns=t, value=v)
        for s, t, v in [
            ("PV01", 15, True),
            ("PV01", 12, True),
            ("PV01", 12, True),
            ("PV01", 99, False),
            ("PV02", 3_000_000_010, False),
        ]
    ]
    reference = []
    for op, state in zip(operations, expected, strict=True):
        matches = [
            r["ts_mono_ns"] - op["ts_mono_ns"]
            for r in rows
            if r["station_id"] == op["station_id"]
            and r["value"] == state
            and 0 <= r["ts_mono_ns"] - op["ts_mono_ns"] < 3_000_000_000
        ]
        if matches:
            reference.append(min(matches))
    assert status_response_delays(iter(rows), operations, expected) == reference == [2]


def test_status_stream_keeps_only_bounded_operation_results() -> None:
    operations = [dict(station_id="PV01", ts_mono_ns=0)]

    def source() -> Iterator[dict[str, Any]]:
        for i in range(20000):
            yield dict(
                event_type="master_observed_point",
                ioa=2001,
                station_id="PV01",
                ts_mono_ns=i,
                value=True,
            )

    assert status_response_delays(source(), operations, [True]) == [0]


@pytest.mark.parametrize("fail", [False, True])
def test_stream_export_is_complete_hashed_non_overwriting_and_keeps_failed_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: bool
) -> None:
    root = tmp_path / "original"
    root.mkdir()
    (root / "manifest.json").write_text("{}\n")
    output = tmp_path / "report"
    values = [
        dict(feeder_id="F1", solved_mono_ns=i, calculation_valid=True, electrical_violations=[])
        for i in range(3)
    ]

    def evaluate(
        path: Path,
        *,
        require_normal_business: bool,
        diagnostic_sink: Callable[[dict[str, Any]], None],
    ) -> dict[str, Any]:
        assert path == root and not require_normal_business
        for row in values:
            diagnostic_sink(row)
        if fail:
            raise ValueError("synthetic failure after streamed evidence")
        return dict(
            qc_version="v11-power-stream-v1",
            run_id="fixture",
            passed=False,
            limitations="Synthetic test fixture; no physical experiment performed.",
            checks=dict(feeder_power_balance=dict(passed=True, evidence=dict(rows={}))),
        )

    monkeypatch.setattr("pvcomm.qc.power.evaluate_power", evaluate)
    if fail:
        with pytest.raises(ValueError, match="synthetic failure"):
            export_streamed_power(root, output)
        assert not output.exists()
        partial = list(tmp_path.glob(".power-incomplete-*"))
        assert len(partial) == 1
        assert (partial[0] / "error.json").exists()
        assert [
            json.loads(r)
            for r in (partial[0] / "feeder_diagnostics.jsonl").read_text().splitlines()
        ] == values
    else:
        report = export_streamed_power(root, output)
        Draft202012Validator(
            json.loads(Path("schemas/v11-power-stream.schema.json").read_bytes())
        ).validate(report)
        artifact = report["diagnostics_artifact"]
        path = output / artifact["path"]
        assert artifact["sha256"] == file_sha256(path)
        assert artifact["rows"] == 3
        assert [json.loads(r) for r in path.read_text().splitlines()] == values
        assert not report["formal_release_eligible"] and not report["engineering_gate_complete"]
        with pytest.raises(FileExistsError):
            export_streamed_power(root, output)
