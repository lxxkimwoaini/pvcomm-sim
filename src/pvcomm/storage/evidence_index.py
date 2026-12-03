"""Temporary disk index for Oracle evidence; never a source of online observations."""

import json
import sqlite3
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal, overload


class EvidenceIndex:
    """One serialized copy per record with an explicit, idempotent lifecycle."""

    def __init__(self, root: Path) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix=".label-index-", dir=root)
        self.connection = sqlite3.connect(Path(self.temporary.name) / "evidence.sqlite")
        self.closed = False
        self.connection.execute("PRAGMA cache_size=-8192")
        self.connection.execute("PRAGMA temp_store=FILE")
        self.connection.execute(
            "CREATE TABLE records (ordinal INTEGER PRIMARY KEY, identity TEXT UNIQUE NOT NULL, "
            "source_path TEXT NOT NULL, group_id INTEGER NOT NULL, station_id TEXT, "
            "event_type TEXT, mono_ns INTEGER, utc_ns INTEGER, payload TEXT NOT NULL)"
        )

    def __enter__(self) -> "EvidenceIndex":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def add(
        self, identity: str, path: str, group: int, station: str | None, row: dict[str, Any]
    ) -> None:
        try:
            self.connection.execute(
                "INSERT INTO records(identity,source_path,group_id,station_id,"
                "event_type,mono_ns,utc_ns,payload) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (
                    identity,
                    path,
                    group,
                    station,
                    row.get("event_type"),
                    row.get("solved_mono_ns", row.get("model_mono_ns", row.get("ts_mono_ns"))),
                    row.get(
                        "available_at", row.get("ts_event_utc_ns", row.get("ts_capture_utc_ns"))
                    ),
                    json.dumps(row, allow_nan=False),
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
            "CREATE INDEX point_time_rows ON records"
            "(group_id,station_id,json_extract(payload,'$.ioa'),utc_ns,ordinal) "
            "WHERE event_type='master_observed_point' "
            "AND json_type(payload,'$.quality_valid')='true' "
            "AND json_extract(payload,'$.value') IS NOT NULL"
        )
        self.connection.commit()
        self.connection.execute("PRAGMA query_only=ON")

    def close(self) -> None:
        if not self.closed:
            self.connection.close()
            self.temporary.cleanup()
            self.closed = True


class EvidenceRecords(Mapping[str, tuple[str, dict[str, Any]]]):
    def __init__(self, index: EvidenceIndex) -> None:
        self.index = index

    def __getitem__(self, key: str) -> tuple[str, dict[str, Any]]:
        record = self.index.connection.execute(
            "SELECT source_path,payload FROM records WHERE identity=?", (key,)
        ).fetchone()
        if record is None:
            raise KeyError(key)
        return record[0], json.loads(record[1])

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
    ) -> None:
        if order_by not in ("ordinal", "mono_ns"):
            raise ValueError("unsupported evidence order")
        self.database, self.group, self.station = index, group, station
        self.event_types, self.order_by = event_types, order_by
        self.start_mono_ns, self.end_mono_ns = start_mono_ns, end_mono_ns

    def for_station(self, station: str) -> "EvidenceRows":
        return EvidenceRows(
            self.database,
            self.group,
            station,
            event_types=self.event_types,
            order_by=self.order_by,
            start_mono_ns=self.start_mono_ns,
            end_mono_ns=self.end_mono_ns,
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
        )

    def selection(self) -> tuple[str, tuple[object, ...]]:
        conditions = ["group_id=?"]
        parameters: list[object] = [self.group]
        # Lifecycle/coverage records have no station and apply to every view.
        if self.station is not None:
            conditions.append("(station_id=? OR station_id IS NULL)")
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

    def valid_points(self, ioa: int, before_utc_ns: int) -> Iterator[dict[str, Any]]:
        """Stable availability order, exact station, and one decoded point at a time."""
        if self.station is None:
            raise ValueError("point history requires an exact station")
        cursor = self.database.connection.execute(
            "SELECT payload FROM records WHERE group_id=? AND station_id=? "
            "AND event_type='master_observed_point' "
            "AND json_type(payload,'$.quality_valid')='true' "
            "AND json_extract(payload,'$.value') IS NOT NULL "
            "AND json_extract(payload,'$.ioa')=? AND utc_ns<? ORDER BY utc_ns,ordinal",
            (self.group, self.station, ioa, before_utc_ns),
        )
        try:
            for row in cursor:
                yield json.loads(row[0])
        finally:
            cursor.close()

    def __iter__(self) -> Iterator[dict[str, Any]]:
        where, parameters = self.selection()
        cursor = self.database.connection.execute(
            f"SELECT payload FROM records WHERE {where} ORDER BY {self.ordering()}", parameters
        )
        try:
            for row in cursor:
                yield json.loads(row[0])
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
            f"SELECT payload FROM records WHERE {where} "
            f"ORDER BY {self.ordering()} LIMIT 1 OFFSET ?",
            (*parameters, position),
        ).fetchone()
        if record is None:
            raise IndexError(key)
        result: dict[str, Any] = json.loads(record[0])
        return result
