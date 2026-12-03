"""Bounded source-location index for normal business and maintenance QC."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.storage.evidence_index import RECORD_COLUMNS, EvidenceIndex, EvidenceRows

Rows = Sequence[dict[str, Any]]


class ScheduleEvidence:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.index = EvidenceIndex(root)

    def __enter__(self) -> ScheduleEvidence:
        groups = (
            list((self.root / "observed").glob("master_events*.jsonl")),
            list((self.root / "truth").glob("terminal_events*.jsonl")),
            [self.root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl"],
            list((self.root / "truth").glob("electrical_state*.jsonl")),
        )
        try:
            for group, paths in enumerate(groups):
                ordinal = 0
                for path in paths:
                    for row, location in self.index.file_records(path):
                        if group == 3 and row.get("source") not in POWER_STATE_SOURCES:
                            continue
                        if group in (0, 1):
                            row["event_type"]
                        elif group == 2:
                            row["type_id"]
                        # Only the physical time lookup coordinate uses event
                        # UTC. Decoding still reads the unchanged, hashed source
                        # row, including its original available_at if present.
                        metadata = (
                            dict(row, available_at=row["ts_event_utc_ns"]) if group == 3 else row
                        )
                        ordinal += 1
                        self.index.add(
                            f"schedule:{group}:{ordinal}",
                            location.source_path,
                            group,
                            row.get("station_id"),
                            metadata,
                            location=location,
                        )
            self.index.connection.execute(
                "CREATE INDEX schedule_previous_model ON records"
                "(group_id,station_id,coalesce(model_mono_ns,0),ordinal)"
            )
            self.index.freeze()
            return self
        except BaseException:
            self.index.close()
            raise

    def __exit__(self, *_args: object) -> None:
        self.index.close()

    def rows(self, group: int) -> EvidenceRows:
        return EvidenceRows(self.index, group)


def event_rows(rows: Rows, *types: str) -> Rows:
    if isinstance(rows, EvidenceRows):
        return rows.for_types(*types)
    return [r for r in rows if r["event_type"] in types]


def station_rows(rows: Rows, station_id: str) -> Rows:
    if isinstance(rows, EvidenceRows):
        return rows.for_station(station_id, include_context=False)
    return [r for r in rows if r.get("station_id") == station_id]


def protocol_rows(rows: Rows, type_id: int) -> Iterator[dict[str, Any]]:
    if not isinstance(rows, EvidenceRows):
        yield from (r for r in rows if r["type_id"] == type_id)
        return
    where, parameters = rows.selection()
    cursor = rows.database.connection.execute(
        f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} AND type_id=? ORDER BY ordinal",
        (*parameters, type_id),
    )
    try:
        for record in cursor:
            yield rows.database.decode(record)
    finally:
        cursor.close()


def window_rows(rows: Rows, start: int, end: int) -> Iterator[dict[str, Any]]:
    """Preserve original source order, including ties; do not reorder failures."""
    if not isinstance(rows, EvidenceRows):
        yield from (r for r in rows if start <= r["available_at"] < end)
        return
    where, parameters = rows.selection()
    cursor = rows.database.connection.execute(
        f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} "
        "AND utc_ns>=? AND utc_ns<? ORDER BY ordinal",
        (*parameters, start, end),
    )
    try:
        for record in cursor:
            yield rows.database.decode(record)
    finally:
        cursor.close()


def prior_state(rows: Rows, station_id: str, timestamp: int) -> dict[str, Any] | None:
    if not isinstance(rows, EvidenceRows):
        preceding = sorted(
            (
                r
                for r in rows
                if r["station_id"] == station_id and r.get("model_mono_ns", 0) <= timestamp
            ),
            key=lambda r: r.get("model_mono_ns", 0),
        )
        return preceding[-1] if preceding else None
    own = rows.for_station(station_id, include_context=False)
    where, parameters = own.selection()
    cursor = rows.database.connection.execute(
        f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} "
        "AND coalesce(model_mono_ns,0)<=? "
        "ORDER BY coalesce(model_mono_ns,0) DESC,ordinal DESC LIMIT 1",
        (*parameters, timestamp),
    )
    try:
        record = cursor.fetchone()
        return rows.database.decode(record) if record is not None else None
    finally:
        cursor.close()


def physical_rows(rows: Rows, station_id: str, start: int, end: int) -> Iterator[dict[str, Any]]:
    if isinstance(rows, EvidenceRows):
        yield from window_rows(station_rows(rows, station_id), start, end)
        return
    yield from (
        row
        for row in rows
        if row.get("station_id") == station_id
        and row.get("source") in POWER_STATE_SOURCES
        and start <= row["ts_event_utc_ns"] < end
    )
