"""Temporary disk index for Oracle evidence; never a source of online observations."""

import hashlib
import json
import sqlite3
import tempfile
from collections import OrderedDict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Literal, NoReturn, overload

MAX_RECORD_BYTES = 8 * 1024 * 1024
RECORD_COLUMNS = "payload,source_path,byte_offset,byte_count,row_sha256"


def _reject_nonfinite(value: str) -> NoReturn:
    raise ValueError(f"nonfinite evidence JSON number: {value}")


@dataclass(frozen=True)
class RecordLocation:
    source_path: str
    byte_offset: int
    byte_count: int
    sha256: bytes


class EvidenceIndex:
    """Index immutable JSONL offsets; inline records remain available for fixtures."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self._sources: dict[str, tuple[int, int, int, int]] = {}
        self._readers: OrderedDict[str, BinaryIO] = OrderedDict()
        self.temporary = tempfile.TemporaryDirectory(prefix=".label-index-", dir=root)
        self.connection = sqlite3.connect(Path(self.temporary.name) / "evidence.sqlite")
        self.closed = False
        self.connection.execute("PRAGMA cache_size=-8192")
        self.connection.execute("PRAGMA temp_store=FILE")
        self.connection.execute(
            "CREATE TABLE records (ordinal INTEGER PRIMARY KEY, identity TEXT UNIQUE NOT NULL, "
            "source_path TEXT NOT NULL, group_id INTEGER NOT NULL, station_id TEXT, run_id TEXT, "
            "event_type TEXT, mono_ns INTEGER, utc_ns INTEGER, ioa, valid_point INTEGER, "
            "payload TEXT, byte_offset INTEGER, byte_count INTEGER, row_sha256 BLOB, "
            "apdu_id TEXT,model_mono_ns INTEGER,type_id INTEGER)"
        )

    def file_records(self, path: Path) -> Iterator[tuple[dict[str, Any], RecordLocation]]:
        """Keep exact byte coordinates, bounded lines and a digest for every retained row."""
        path = path.resolve()
        relative = path.relative_to(self.root).as_posix()
        signature = self._signature(path)
        if self._sources.setdefault(relative, signature) != signature:
            raise ValueError("source changed during evidence indexing")
        with path.open("rb") as stream:
            while True:
                offset = stream.tell()
                raw = stream.readline(MAX_RECORD_BYTES + 1)
                if not raw:
                    break
                if len(raw) > MAX_RECORD_BYTES:
                    raise ValueError("evidence JSONL record exceeds bounded size")
                if not raw.strip():
                    continue
                row = json.loads(raw, parse_constant=_reject_nonfinite)
                if not isinstance(row, dict):
                    raise ValueError("evidence JSONL record must be an object")
                yield row, RecordLocation(relative, offset, len(raw), hashlib.sha256(raw).digest())
        if self._signature(path) != signature:
            raise ValueError("source changed during evidence indexing")

    @staticmethod
    def _signature(path: Path) -> tuple[int, int, int, int]:
        value = path.stat()
        return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns

    def decode(self, record: Sequence[Any]) -> dict[str, Any]:
        payload, source, offset, count, digest = record
        if payload is not None:
            result: dict[str, Any] = json.loads(payload)
            return result
        path = self.root / source
        if self._signature(path) != self._sources[source]:
            raise ValueError("indexed source evidence changed")
        stream = self._readers.pop(source, None)
        if stream is None:
            stream = path.open("rb", buffering=0)
        self._readers[source] = stream
        if len(self._readers) > 16:
            self._readers.popitem(last=False)[1].close()
        stream.seek(offset)
        raw = stream.read(count)
        if len(raw) != count or hashlib.sha256(raw).digest() != digest:
            raise ValueError("indexed source record digest mismatch")
        result = json.loads(raw, parse_constant=_reject_nonfinite)
        if not isinstance(result, dict):
            raise ValueError("indexed source record must be an object")
        return result

    def __enter__(self) -> "EvidenceIndex":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def add(
        self,
        identity: str,
        path: str,
        group: int,
        station: str | None,
        row: dict[str, Any],
        *,
        location: RecordLocation | None = None,
    ) -> None:
        if location is not None and (location.source_path != path or path not in self._sources):
            raise ValueError("record location belongs to another source")
        try:
            self.connection.execute(
                "INSERT INTO records(identity,source_path,group_id,station_id,run_id,"
                "event_type,mono_ns,utc_ns,ioa,valid_point,payload,"
                "byte_offset,byte_count,row_sha256,apdu_id,model_mono_ns,type_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    identity,
                    path,
                    group,
                    station,
                    row.get("run_id"),
                    row.get("event_type"),
                    row.get("solved_mono_ns", row.get("model_mono_ns", row.get("ts_mono_ns"))),
                    row.get(
                        "available_at", row.get("ts_event_utc_ns", row.get("ts_capture_utc_ns"))
                    ),
                    row.get("ioa"),
                    row.get("quality_valid") is True and row.get("value") is not None,
                    json.dumps(row, allow_nan=False) if location is None else None,
                    location.byte_offset if location else None,
                    location.byte_count if location else None,
                    location.sha256 if location else None,
                    row.get("apdu_id"),
                    row.get("model_mono_ns"),
                    row.get("type_id"),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("duplicate source record identity") from exc

    def freeze(self) -> None:
        self.connection.execute("CREATE INDEX station_rows ON records(group_id,station_id,ordinal)")
        self.connection.execute(
            "CREATE INDEX event_time_rows ON records"
            "(group_id,event_type,station_id,mono_ns,ordinal)"
        )
        self.connection.execute(
            "CREATE INDEX time_rows ON records(group_id,station_id,mono_ns,ordinal)"
        )
        self.connection.execute(
            "CREATE INDEX availability_rows ON records(group_id,utc_ns,ordinal)"
        )
        self.connection.execute(
            "CREATE INDEX point_time_rows ON records"
            "(group_id,station_id,ioa,utc_ns,ordinal) "
            "WHERE event_type='master_observed_point' AND valid_point=1"
        )
        self.connection.execute("CREATE INDEX apdu_rows ON records(group_id,apdu_id,ordinal)")
        self.connection.execute(
            "CREATE INDEX protocol_time_rows ON records(group_id,type_id,utc_ns,ordinal)"
        )
        self.connection.execute(
            "CREATE INDEX model_time_rows ON records(group_id,station_id,model_mono_ns,ordinal) "
            "WHERE model_mono_ns IS NOT NULL"
        )
        self.connection.commit()
        self.connection.execute("PRAGMA query_only=ON")

    def close(self) -> None:
        if not self.closed:
            self.connection.close()
            for reader in self._readers.values():
                reader.close()
            self._readers.clear()
            self.temporary.cleanup()
            self.closed = True


class EvidenceRecords(Mapping[str, tuple[str, dict[str, Any]]]):
    def __init__(self, index: EvidenceIndex) -> None:
        self.index = index

    def __getitem__(self, key: str) -> tuple[str, dict[str, Any]]:
        record = self.index.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE identity=?", (key,)
        ).fetchone()
        if record is None:
            raise KeyError(key)
        return record[1], self.index.decode(record)

    def __iter__(self) -> Iterator[str]:
        cursor = self.index.connection.execute("SELECT identity FROM records ORDER BY ordinal")
        try:
            for row in cursor:
                yield row[0]
        finally:
            cursor.close()

    def __len__(self) -> int:
        return int(self.index.connection.execute("SELECT count(*) FROM records").fetchone()[0])


class EvidenceRows(Sequence[dict[str, Any]]):
    def __init__(
        self,
        index: EvidenceIndex,
        group: int,
        station: str | None = None,
        *,
        event_types: tuple[str, ...] = (),
        order_by: Literal["ordinal", "mono_ns"] = "ordinal",
        start_mono_ns: int | None = None,
        end_mono_ns: int | None = None,
        include_context: bool = True,
    ) -> None:
        if order_by not in ("ordinal", "mono_ns"):
            raise ValueError("unsupported evidence order")
        self.database, self.group, self.station = index, group, station
        self.event_types, self.order_by = event_types, order_by
        self.start_mono_ns, self.end_mono_ns = start_mono_ns, end_mono_ns
        self.include_context = include_context

    def for_station(self, station: str, *, include_context: bool | None = None) -> "EvidenceRows":
        return EvidenceRows(
            self.database,
            self.group,
            station,
            event_types=self.event_types,
            order_by=self.order_by,
            start_mono_ns=self.start_mono_ns,
            end_mono_ns=self.end_mono_ns,
            include_context=self.include_context if include_context is None else include_context,
        )

    def for_types(self, *event_types: str) -> "EvidenceRows":
        return EvidenceRows(
            self.database,
            self.group,
            self.station,
            event_types=event_types,
            order_by=self.order_by,
            start_mono_ns=self.start_mono_ns,
            end_mono_ns=self.end_mono_ns,
            include_context=self.include_context,
        )

    def selection(self) -> tuple[str, tuple[object, ...]]:
        conditions = ["group_id=?"]
        parameters: list[object] = [self.group]
        # Lifecycle/coverage records have no station and apply to every view.
        if self.station is not None:
            conditions.append(
                "(station_id=? OR station_id IS NULL)" if self.include_context else "station_id=?"
            )
            parameters.append(self.station)
        if self.event_types:
            conditions.append(f"event_type IN ({','.join('?' for _ in self.event_types)})")
            parameters.extend(self.event_types)
        if self.start_mono_ns is not None:
            conditions.append("mono_ns>=?")
            parameters.append(self.start_mono_ns)
        if self.end_mono_ns is not None:
            conditions.append("mono_ns<?")
            parameters.append(self.end_mono_ns)
        return " AND ".join(conditions), tuple(parameters)

    def ordering(self) -> str:
        return "ordinal" if self.order_by == "ordinal" else "mono_ns,ordinal"

    @staticmethod
    def _time_column(time_key: str) -> str:
        if time_key not in ("ts_mono_ns", "available_at", "model_mono_ns"):
            raise ValueError("unsupported evidence time coordinate")
        if time_key == "model_mono_ns":
            return time_key
        return "mono_ns" if time_key == "ts_mono_ns" else "utc_ns"

    def time_window(
        self, run_id: str | None, time_key: str, start: int, end: int, *, reverse: bool = False
    ) -> Iterator[dict[str, Any]]:
        column = self._time_column(time_key)
        where, parameters = self.selection()
        cursor = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} "
            f"AND run_id IS ? AND {column}>=? AND {column}<? "
            f"ORDER BY {column} {'DESC' if reverse else 'ASC'},ordinal",
            (*parameters, run_id, start, end),
        )
        try:
            for row in cursor:
                yield self.database.decode(row)
        finally:
            cursor.close()

    def time_cutoff(self, run_id: str | None, time_key: str, default: int) -> int:
        column = self._time_column(time_key)
        where, parameters = self.selection()
        value = self.database.connection.execute(
            f"SELECT max({column}) FROM records WHERE {where} AND run_id IS ?",
            (*parameters, run_id),
        ).fetchone()[0]
        return int(value) if value is not None else default

    def apdu_objects(self, apdu_id: str | None) -> Iterator[dict[str, Any]]:
        if apdu_id is None:
            return
        where, parameters = self.selection()
        cursor = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} AND apdu_id=? ORDER BY ordinal",
            (*parameters, apdu_id),
        )
        try:
            for row in cursor:
                yield self.database.decode(row)
        finally:
            cursor.close()

    def protocol_window(
        self, run_id: str, type_id: int, start: int, end: int
    ) -> Iterator[dict[str, Any]]:
        where, parameters = self.selection()
        cursor = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} "
            "AND run_id=? AND type_id=? AND utc_ns>=? AND utc_ns<? ORDER BY utc_ns,ordinal",
            (*parameters, run_id, type_id, start, end),
        )
        try:
            for row in cursor:
                yield self.database.decode(row)
        finally:
            cursor.close()

    def valid_points(
        self, ioa: int, before_utc_ns: int, *, after_mono_ns: int | None = None
    ) -> Iterator[dict[str, Any]]:
        """Stable availability order, exact station, and one decoded point at a time."""
        if self.station is None:
            raise ValueError("point history requires an exact station")
        condition = " AND mono_ns>=?" if after_mono_ns is not None else ""
        parameters = (self.group, self.station, ioa, before_utc_ns)
        cursor = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE group_id=? AND station_id=? "
            "AND event_type='master_observed_point' AND valid_point=1 "
            f"AND ioa=? AND utc_ns<?{condition} ORDER BY utc_ns,ordinal",
            (*parameters, after_mono_ns) if after_mono_ns is not None else parameters,
        )
        try:
            for row in cursor:
                yield self.database.decode(row)
        finally:
            cursor.close()

    def __iter__(self) -> Iterator[dict[str, Any]]:
        where, parameters = self.selection()
        cursor = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} ORDER BY {self.ordering()}",
            parameters,
        )
        try:
            for row in cursor:
                yield self.database.decode(row)
        finally:
            cursor.close()

    def __len__(self) -> int:
        where, parameters = self.selection()
        return int(
            self.database.connection.execute(
                f"SELECT count(*) FROM records WHERE {where}", parameters
            ).fetchone()[0]
        )

    @overload
    def __getitem__(self, key: int) -> dict[str, Any]: ...

    @overload
    def __getitem__(self, key: slice) -> list[dict[str, Any]]: ...

    def __getitem__(self, key: int | slice) -> dict[str, Any] | list[dict[str, Any]]:
        if isinstance(key, slice):
            return [self[i] for i in range(*key.indices(len(self)))]
        position = key if key >= 0 else len(self) + key
        if position < 0:
            raise IndexError(key)
        where, parameters = self.selection()
        record = self.database.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} "
            f"ORDER BY {self.ordering()} LIMIT 1 OFFSET ?",
            (*parameters, position),
        ).fetchone()
        if record is None:
            raise IndexError(key)
        return self.database.decode(record)
