"""Disposable disk evidence and exact multisets/FIFO statistics for protocol QC."""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.storage.evidence_index import RECORD_COLUMNS, EvidenceIndex, EvidenceRows


class ProtocolIndex:
    def __init__(self, root: Path, manifest: dict[str, Any]) -> None:
        self.index = EvidenceIndex(root)
        self.manifest = manifest
        self.root = root
        self.work = sqlite3.connect(Path(self.index.temporary.name) / "protocol.sqlite")
        self.work.execute("PRAGMA cache_size=-8192")
        self.work.execute("PRAGMA temp_store=FILE")
        self.work.execute(
            "CREATE TABLE counts(kind TEXT,key TEXT,n INTEGER,PRIMARY KEY(kind,key)) WITHOUT ROWID"
        )
        self.work.execute(
            "CREATE TABLE callbacks(ordinal INTEGER PRIMARY KEY,key TEXT,"
            "mono_ns INTEGER,utc_ns INTEGER)"
        )
        self.work.execute("CREATE TABLE timing(value REAL)")
        self.captures: dict[str, dict[str, Any]] = {}

    def __enter__(self) -> ProtocolIndex:
        try:
            self.load()
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        self.work.close()
        self.index.close()

    def load(self) -> None:
        groups = [
            sorted((self.root / "observed").glob("master_events*.jsonl")),
            sorted((self.root / "truth").glob("terminal_events*.jsonl")),
            sorted((self.root / "truth").glob("electrical_state*.jsonl")),
            [self.root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl"],
            [self.root / "parsed" / PARSER_VERSION / "iec104_apdu.jsonl"],
            sorted((self.root / "observed").glob("master_apdu_events*.jsonl")),
        ]
        groups.extend(
            sorted((self.root / "truth").glob(f"terminal_apdu_events_rtu{i}.jsonl"))
            for i in range(1, len(self.manifest["network"]["addresses"]) + 1)
        )
        for group, paths in enumerate(groups):
            ordinal = 0
            for path in paths:
                for row, location in self.index.file_records(path):
                    ordinal += 1
                    self.index.add(
                        f"source:{group}:{ordinal}",
                        path.relative_to(self.root).as_posix(),
                        group,
                        row.get("station_id"),
                        row,
                        location=location,
                    )
        for group, capture in enumerate(self.manifest.get("captures", []), 100):
            name = Path(capture["path"]).stem
            if name in self.captures:
                raise ValueError("duplicate capture identity")
            ordinal = 0

            def retain(row: dict[str, Any], group: int = group, name: str = name) -> None:
                nonlocal ordinal
                ordinal += 1
                self.index.add(f"capture:{name}:{ordinal}", name, group, None, row)

            report = read_capture_apdus(self.root, capture, record_sink=retain)
            self.captures[name] = dict(report, apdus=self.rows(group))
        self.index.freeze()

    def rows(self, group: int) -> EvidenceRows:
        return EvidenceRows(self.index, group)

    def ordered(self, rows: Sequence[dict[str, Any]], column: str) -> Iterator[dict[str, Any]]:
        if column not in ("utc_ns", "mono_ns"):
            raise ValueError("unsupported protocol evidence ordering")
        if not isinstance(rows, EvidenceRows):
            field = "available_at" if column == "utc_ns" else "ts_mono_ns"
            yield from sorted(rows, key=lambda r: r[field])
            return
        where, parameters = rows.selection()
        cursor = self.index.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE {where} ORDER BY {column},ordinal",
            parameters,
        )
        try:
            for row in cursor:
                yield self.index.decode(row)
        finally:
            cursor.close()

    def prior_physical(self, station: str, at: int) -> dict[str, Any] | None:
        cursor = self.index.connection.execute(
            f"SELECT {RECORD_COLUMNS} FROM records WHERE group_id=2 AND station_id=? "
            "AND model_mono_ns<=? ORDER BY model_mono_ns DESC,ordinal DESC",
            (station, at),
        )
        try:
            for stored in cursor:
                row = self.index.decode(stored)
                if row.get("source") in POWER_STATE_SOURCES:
                    return row
            return None
        finally:
            cursor.close()

    @staticmethod
    def key(value: tuple[Any, ...]) -> str:
        return json.dumps(value, separators=(",", ":"), allow_nan=False)

    def count(self, kind: str, value: tuple[Any, ...]) -> None:
        self.work.execute(
            "INSERT INTO counts VALUES(?,?,1) ON CONFLICT(kind,key) DO UPDATE SET n=n+1",
            (kind, self.key(value)),
        )

    def value(self, kind: str, value: tuple[Any, ...]) -> int:
        row = self.work.execute(
            "SELECT n FROM counts WHERE kind=? AND key=?", (kind, self.key(value))
        ).fetchone()
        return int(row[0]) if row else 0

    def total(self, kind: str) -> int:
        return int(
            self.work.execute(
                "SELECT coalesce(sum(n),0) FROM counts WHERE kind=?", (kind,)
            ).fetchone()[0]
        )

    def comparison(self, left: str, right: str) -> dict[str, int]:
        matched = int(
            self.work.execute(
                "SELECT coalesce(sum(min(a.n,b.n)),0) FROM counts a JOIN counts b ON a.key=b.key "
                "WHERE a.kind=? AND b.kind=?",
                (left, right),
            ).fetchone()[0]
        )
        a, b = self.total(left), self.total(right)
        return dict(left=a, right=b, matched=matched, missing=a - matched, extra=b - matched)

    def add_callback(self, key: tuple[Any, ...], row: dict[str, Any]) -> None:
        self.work.execute(
            "INSERT INTO callbacks(key,mono_ns,utc_ns) VALUES(?,?,?)",
            (self.key(key), row["ts_mono_ns"], row["ts_event_utc_ns"]),
        )

    def prepare_callbacks(self) -> None:
        self.work.execute("CREATE INDEX callback_fifo ON callbacks(key,mono_ns,ordinal)")

    def take_callback(self, key: tuple[Any, ...]) -> int | None:
        row = self.work.execute(
            "SELECT ordinal,utc_ns FROM callbacks WHERE key=? ORDER BY mono_ns,ordinal LIMIT 1",
            (self.key(key),),
        ).fetchone()
        if row is None:
            return None
        self.work.execute("DELETE FROM callbacks WHERE ordinal=?", (row[0],))
        return int(row[1])

    def callback_count(self) -> int:
        return int(self.work.execute("SELECT count(*) FROM callbacks").fetchone()[0])

    def add_timing(self, value: float) -> None:
        self.work.execute("INSERT INTO timing VALUES(?)", (value,))

    def timing_summary(self) -> dict[str, Any]:
        count, maximum = self.work.execute("SELECT count(*),max(value) FROM timing").fetchone()
        p99 = (
            self.work.execute(
                "SELECT value FROM timing ORDER BY value LIMIT 1 OFFSET ?",
                (math.ceil(count * 0.99) - 1,),
            ).fetchone()
            if count
            else None
        )
        return dict(samples=count, p99_ms=p99[0] if p99 else None, max_ms=maximum)
