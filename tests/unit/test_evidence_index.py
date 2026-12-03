"""Disk evidence filtering and stable half-open time windows."""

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
