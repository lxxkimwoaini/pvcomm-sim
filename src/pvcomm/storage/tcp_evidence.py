"""Disposable disk-backed TCP byte evidence; no eviction of historical conflicts."""

import sqlite3
from collections import OrderedDict
from collections.abc import Iterator, MutableMapping
from pathlib import Path


class TCPByteEvidence:
    """Fixed-size history cache plus exact SQLite backing for every seen byte."""

    block_size = 4096
    cache_blocks = 8

    def __init__(self, path: Path) -> None:
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA cache_size=-2048")
        self.connection.execute(
            "CREATE TABLE history(block INTEGER PRIMARY KEY, mask BLOB, data BLOB)"
        )
        self.connection.execute(
            "CREATE TABLE pending(offset INTEGER PRIMARY KEY,"
            " value INTEGER, frame INTEGER, ts INTEGER)"
        )
        self.cache: OrderedDict[int, tuple[bytearray, bytearray]] = OrderedDict()
        self.flushes = 0
        self.closed = False
        self.pending = PendingBytes(self.connection)

    def _flush(self, block: int, value: tuple[bytearray, bytearray]) -> None:
        self.connection.execute("INSERT OR REPLACE INTO history VALUES(?,?,?)", (block, *value))
        self.flushes += 1
        if self.flushes % 256 == 0:
            self.connection.commit()

    def _block(self, offset: int) -> tuple[bytearray, bytearray]:
        block = offset // self.block_size
        if block in self.cache:
            self.cache.move_to_end(block)
            return self.cache[block]
        found = self.connection.execute(
            "SELECT mask,data FROM history WHERE block=?", (block,)
        ).fetchone()
        value = (
            (bytearray(found[0]), bytearray(found[1]))
            if found
            else (bytearray(self.block_size // 8), bytearray(self.block_size))
        )
        if len(self.cache) >= self.cache_blocks:
            self._flush(*self.cache.popitem(last=False))
        self.cache[block] = value
        return value

    def get(self, offset: int) -> int | None:
        mask, data = self._block(offset)
        index = offset % self.block_size
        return data[index] if mask[index // 8] & (1 << (index % 8)) else None

    def __setitem__(self, offset: int, value: int) -> None:
        mask, data = self._block(offset)
        index = offset % self.block_size
        mask[index // 8] |= 1 << (index % 8)
        data[index] = value

    def close(self) -> None:
        if self.closed:
            return
        try:
            for item in self.cache.items():
                self._flush(*item)
            self.connection.commit()
        finally:
            self.connection.close()
            self.cache.clear()
            self.pending.memory = {}
            self.pending.count = 0
            self.closed = True


class PendingBytes(MutableMapping[int, tuple[int, int, int]]):
    """Fast bounded gap buffer; large out-of-order gaps spill without losing bytes."""

    memory_limit = 4096

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.memory: dict[int, tuple[int, int, int]] | None = {}
        self.count = 0

    def __len__(self) -> int:
        return len(self.memory) if self.memory is not None else self.count

    def __iter__(self) -> Iterator[int]:
        if self.memory is not None:
            yield from self.memory
        else:
            for row in self.connection.execute("SELECT offset FROM pending ORDER BY offset"):
                yield row[0]

    def __getitem__(self, key: int) -> tuple[int, int, int]:
        if self.memory is not None:
            return self.memory[key]
        row = self.connection.execute(
            "SELECT value,frame,ts FROM pending WHERE offset=?", (key,)
        ).fetchone()
        if row is None:
            raise KeyError(key)
        return row[0], row[1], row[2]

    def __setitem__(self, key: int, value: tuple[int, int, int]) -> None:
        if self.memory is not None:
            self.memory[key] = value
            if len(self.memory) <= self.memory_limit:
                return
            self.connection.executemany(
                "INSERT INTO pending VALUES(?,?,?,?)", ((k, *v) for k, v in self.memory.items())
            )
            self.count = len(self.memory)
            self.memory = None
        else:
            found = self.connection.execute(
                "SELECT 1 FROM pending WHERE offset=?", (key,)
            ).fetchone()
            self.connection.execute("INSERT OR REPLACE INTO pending VALUES(?,?,?,?)", (key, *value))
            self.count += int(found is None)

    def __delitem__(self, key: int) -> None:
        if self.memory is not None:
            del self.memory[key]
            return
        result = self.connection.execute("DELETE FROM pending WHERE offset=?", (key,))
        if result.rowcount != 1:
            raise KeyError(key)
        self.count -= 1
        if self.count == 0:
            self.memory = {}
