"""Disk evidence filtering and stable half-open time windows."""

import json
import os
import tracemalloc
from pathlib import Path
from typing import Any

import pytest

from pvcomm.storage.evidence_index import (
    MAX_RECORD_BYTES,
    EvidenceIndex,
    EvidenceRecords,
    EvidenceRows,
)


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


def test_file_offsets_preserve_exact_rows_and_do_not_duplicate_payload(tmp_path: Path) -> None:
    source = tmp_path / "source.jsonl"
    rows = [
        dict(
            event_id=str(i),
            station_id="PV01",
            event_type="master_observed_point",
            ioa=1001,
            quality_valid=True,
            value=0.0,
            available_at=2000 - i,
            extra="原始证据" * 300,
        )
        for i in range(2000)
    ]
    # CRLF, blank lines and Unicode must retain byte rather than character coordinates.
    raw = b"\r\n" + b"\r\n".join(json.dumps(r, ensure_ascii=False).encode() for r in rows)
    source.write_bytes(raw)
    with EvidenceIndex(tmp_path) as index:
        for row, location in index.file_records(source):
            index.add(row["event_id"], source.name, 0, row["station_id"], row, location=location)
        index.freeze()
        view = EvidenceRows(index, 0, "PV01")
        assert list(view) == rows
        assert view[5] == rows[5] and view[-1] == rows[-1]
        assert list(view.valid_points(1001, 100))[0] == rows[-1]
        assert EvidenceRecords(index)["5"] == (source.name, rows[5])
        assert index.connection.execute("SELECT count(payload) FROM records").fetchone()[0] == 0
        size = (Path(index.temporary.name) / "evidence.sqlite").stat().st_size
        assert size < source.stat().st_size // 2
    assert source.read_bytes() == raw
    assert not list(tmp_path.glob(".label-index-*"))


@pytest.mark.parametrize("change", ["truncate", "replace", "same_size_same_mtime"])
def test_file_index_rejects_changed_evidence_even_with_unchanged_identity(
    tmp_path: Path, change: str
) -> None:
    source = tmp_path / "source.jsonl"
    source.write_bytes(b'{"event_id":"one","value":1}\n')
    with EvidenceIndex(tmp_path) as index:
        for row, location in index.file_records(source):
            index.add("one", source.name, 0, None, row, location=location)
        index.freeze()
        if change != "replace":
            assert EvidenceRows(index, 0)[0]["value"] == 1  # Also open a cached reader.
        if change == "truncate":
            source.write_bytes(b"")
        elif change == "replace":
            replacement = tmp_path / "replacement"
            replacement.write_bytes(source.read_bytes())
            replacement.replace(source)
        else:
            stat = source.stat()
            source.write_bytes(b'{"event_id":"one","value":2}\n')
            os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        with pytest.raises(ValueError, match="changed|digest mismatch"):
            EvidenceRecords(index)["one"]


@pytest.mark.parametrize("raw", [b"[]\n", b'{"a":NaN}\n', b'{"a":Infinity}\n'])
def test_file_index_rejects_nonobject_and_nonfinite_rows(tmp_path: Path, raw: bytes) -> None:
    source = tmp_path / "source.jsonl"
    source.write_bytes(raw)
    with EvidenceIndex(tmp_path) as index, pytest.raises(ValueError):
        list(index.file_records(source))


def test_offset_reader_cache_is_bounded_and_does_not_confuse_sources(tmp_path: Path) -> None:
    with EvidenceIndex(tmp_path) as index:
        for i in range(20):
            path = tmp_path / f"source-{i}.jsonl"
            path.write_text(json.dumps(dict(event_id=str(i))) + "\n")
            for row, location in index.file_records(path):
                index.add(str(i), path.name, 0, None, row, location=location)
        index.freeze()
        for _ in range(2):
            assert [r["event_id"] for r in EvidenceRows(index, 0)] == [str(i) for i in range(20)]
            assert len(index._readers) <= 16


def test_file_index_rejects_foreign_locations_and_oversized_lines(tmp_path: Path) -> None:
    path = tmp_path / "one.jsonl"
    path.write_text('{"event_id":"one"}\n')
    with EvidenceIndex(tmp_path) as index:
        row, location = next(index.file_records(path))
        with pytest.raises(ValueError, match="another source"):
            index.add("one", "other.jsonl", 0, None, row, location=location)
    path.write_bytes(b" " * (MAX_RECORD_BYTES + 1) + b"\n")
    with EvidenceIndex(tmp_path) as index, pytest.raises(ValueError, match="bounded size"):
        list(index.file_records(path))


def test_apdu_objects_and_protocol_windows_preserve_object_identity(tmp_path: Path) -> None:
    with EvidenceIndex(tmp_path) as index:
        rows = [
            dict(run_id="r", apdu_id="a", type_id=50, object_index=0, available_at=10),
            dict(run_id="r", apdu_id="a", type_id=50, object_index=1, available_at=10),
            dict(run_id="r", apdu_id="b", type_id=13, object_index=0, available_at=11),
            dict(run_id="r", apdu_id="c", type_id=50, object_index=0, available_at=20),
            dict(run_id="other", apdu_id="d", type_id=50, object_index=0, available_at=10),
        ]
        for row in rows:
            index.add(f"{row['apdu_id']}:{row['object_index']}", "synthetic", 3, "PV01", row)
        index.freeze()
        view = EvidenceRows(index, 3)
        assert list(view.apdu_objects("a")) == rows[:2]
        assert list(view.protocol_window("r", 50, 10, 20)) == rows[:2]
        assert not list(view.apdu_objects(None))
        assert not list(view.for_station("PV02").apdu_objects("a"))


def test_model_time_does_not_use_later_solver_or_logger_time(tmp_path: Path) -> None:
    with EvidenceIndex(tmp_path) as index:
        row = dict(run_id="r", model_mono_ns=10, solved_mono_ns=50, ts_mono_ns=100)
        index.add("state", "synthetic", 2, "PV01", row)
        index.freeze()
        view = EvidenceRows(index, 2, "PV01")
        assert list(view.time_window("r", "model_mono_ns", 0, 11, reverse=True)) == [row]
        assert not list(view.time_window("r", "ts_mono_ns", 0, 11))
