"""Disk evidence filtering and stable half-open time windows."""

import tracemalloc
from pathlib import Path
from typing import Any

import pytest

from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRecords, EvidenceRows


def test_indexed_views_preserve_raw_rows_context_and_time_boundaries(tmp_path: Path) -> None:
    with EvidenceIndex(tmp_path) as index:
        rows: list[dict[str, Any]] = [
            dict(event_id="late", station_id="PV01", event_type="state", ts_mono_ns=20),
            dict(event_id="context", event_type="start", ts_mono_ns=0),
            dict(event_id="early", station_id="PV01", event_type="state", ts_mono_ns=10),
            dict(event_id="other", station_id="PV02", event_type="state", ts_mono_ns=15),
        ]
        for row in rows:
            index.add(row["event_id"], "evidence.jsonl", 0, row.get("station_id"), row)
        index.freeze()
        assert list(EvidenceRows(index, 0)) == rows
        selected = EvidenceRows(
            index,
            0,
            "PV01",
            event_types=("state",),
            order_by="mono_ns",
            start_mono_ns=10,
            end_mono_ns=20,
        )
        assert len(selected) == 1 and selected[0] == rows[2]
        assert selected[-1] == rows[2] and selected[:] == [rows[2]]
        assert list(selected.for_station("PV02")) == [rows[3]]
        assert list(EvidenceRows(index, 0).for_station("PV01").for_types("start")) == [rows[1]]
        assert EvidenceRecords(index)["late"] == ("evidence.jsonl", rows[0])
        with pytest.raises(IndexError):
            selected[1]
    assert not list(tmp_path.glob(".label-index-*"))


def test_index_duplicate_identity_fails_and_closes_after_exception(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="duplicate"), EvidenceIndex(tmp_path) as index:
        index.add("same", "one.jsonl", 0, None, {})
        index.add("same", "two.jsonl", 0, None, {})
    assert not list(tmp_path.glob(".label-index-*"))


def test_point_history_preserves_availability_order_quality_and_exclusive_end(
    tmp_path: Path,
) -> None:
    with EvidenceIndex(tmp_path) as index:
        rows: list[dict[str, Any]] = [
            dict(event_id="late", available_at=30, ts_mono_ns=10, quality_valid=True),
            dict(event_id="first_tie", available_at=20, ts_mono_ns=30, quality_valid=True),
            dict(event_id="second_tie", available_at=20, ts_mono_ns=40, quality_valid=True),
            dict(event_id="bad", available_at=10, quality_valid=False),
            dict(event_id="missing", available_at=11, quality_valid=True, value=None),
        ]
        for row in rows:
            row.update(event_type="master_observed_point", ioa=1001)
            row.setdefault("value", 0.0)
            index.add(row["event_id"], "synthetic.jsonl", 0, "PV01", row)
        index.add(
            "foreign",
            "synthetic.jsonl",
            0,
            "PV02",
            dict(rows[0], event_id="foreign", available_at=1),
        )
        index.freeze()
        view = EvidenceRows(index, 0, "PV01")
        assert [r["event_id"] for r in view.valid_points(1001, 30)] == ["first_tie", "second_tie"]
        assert [r["event_id"] for r in view.valid_points(1001, 31)][-1] == "late"
        assert not list(view.valid_points(1008, 100))
        with pytest.raises(ValueError, match="exact station"):
            list(EvidenceRows(index, 0).valid_points(1001, 31))


def test_point_iterator_does_not_materialize_full_history(tmp_path: Path) -> None:
    with EvidenceIndex(tmp_path) as index:
        for i in range(20000):
            index.add(
                str(i),
                "synthetic.jsonl",
                0,
                "PV01",
                dict(
                    event_id=str(i),
                    event_type="master_observed_point",
                    ioa=1001,
                    quality_valid=True,
                    value=float(i),
                    available_at=i,
                ),
            )
        index.freeze()
        tracemalloc.start()
        try:
            count = sum(1 for _ in EvidenceRows(index, 0, "PV01").valid_points(1001, 20000))
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert count == 20000 and peak < 2 * 1024**2
