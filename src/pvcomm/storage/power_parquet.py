"""Additional Oracle-only Arrow tables; V0.1 six-table contract stays intact."""

import importlib
import json
import tempfile
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from typing import Any

from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

VERSION = "parquet-v02-power-v2"
ELECTRICAL_FIELDS = {
    "run_id": "string",
    "event_id": "string",
    "station_id": "string",
    "ts_event_utc_ns": "int64",
    "ts_mono_ns": "int64",
    "model_mono_ns": "int64",
    "sim_elapsed_ms": "int64",
    "source_weather_ts": "string",
    "source_interval_start": "string",
    "ghi_w_m2": "float64",
    "source_ghi_w_m2": "float64",
    "optical_transmittance": "float64",
    "dni_w_m2": "float64",
    "dhi_w_m2": "float64",
    "temp_air_c": "float64",
    "wind_speed_m_s": "float64",
    "poa_w_m2": "float64",
    "cell_temp_c": "float64",
    "p_avail_kw": "float64",
    "p_actual_kw": "float64",
    "q_actual_kvar": "float64",
    "p_set_accepted_kw": "float64",
    "running": "bool",
    "connected": "bool",
    "faulted": "bool",
    "command_count": "int64",
    "constraint_reason": "string",
    "source": "string",
}
FLOW_FIELDS = {
    "run_id": "string",
    "event_id": "string",
    "station_id": "string",
    "ts_event_utc_ns": "int64",
    "ts_mono_ns": "int64",
    "sim_elapsed_ms": "int64",
    "solved_mono_ns": "int64",
    "injection_mono_ns": "int64",
    "converged": "bool",
    "voltage_pu": "float64",
    "voltage_kv": "float64",
    "current_a": "float64",
    "p_actual_kw": "float64",
    "q_actual_kvar": "float64",
    "source": "string",
}
TABLES = {"electrical_state": ELECTRICAL_FIELDS, "powerflow": FLOW_FIELDS}
BATCH_ROWS = 512


def schema(fields: dict[str, str]) -> Any:
    pa = importlib.import_module("pyarrow")
    return pa.schema(
        [
            pa.field(name, getattr(pa, "bool_" if kind == "bool" else kind)(), nullable=False)
            for name, kind in fields.items()
        ],
        metadata={
            b"pvcomm_schema": b"0.2-power-evidence.2",
            b"scope": b"Oracle",
            b"units": b"P:kW,Q:kvar,S:kVA,voltage:line-line-kV,current:balanced-A,irradiance:W/m2",
            b"time": b"UTC-ns;monotonic-ns;source_weather_ts:ISO8601-UTC",
        },
    )


def table_rows(root: Path, name: str) -> Iterator[dict[str, Any]]:
    if name not in TABLES:
        raise ValueError("unknown power Arrow table")
    pattern = "electrical_state*.jsonl" if name == "electrical_state" else "terminal_events*.jsonl"
    for row in iter_jsonl(sorted((root / "truth").glob(pattern))):
        if (
            row.get("source") in POWER_STATE_SOURCES
            if name == "electrical_state"
            else row["event_type"] == "terminal_powerflow_solved"
        ):
            yield row


def source_paths(root: Path) -> list[Path]:
    return [
        *sorted((root / "truth").glob("electrical_state*.jsonl")),
        *sorted((root / "truth").glob("terminal_events*.jsonl")),
        root / "power_config.json",
        root / "truth/weather/weather.json",
        root / "truth/weather/source.json",
        *sorted((root / "truth/weather").glob("*/weather.json")),
        *sorted((root / "truth/weather").glob("*/source.json")),
    ]


def verify_power_table(root: Path, path: Path, name: str) -> bool:
    """Check all retained values against original logs with bounded Arrow batches."""
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    contract = schema(TABLES[name])
    parquet = pq.ParquetFile(path)
    if not parquet.metadata.num_rows or not parquet.schema_arrow.equals(
        contract, check_metadata=True
    ):
        return False
    records = table_rows(root, name)
    for batch in parquet.iter_batches(batch_size=BATCH_ROWS):
        expected = pa.Table.from_pylist(list(islice(records, batch.num_rows)), schema=contract)
        actual = pa.Table.from_batches([batch], schema=contract)
        if not actual.equals(expected, check_metadata=True) or any(
            actual[column].null_count for column in TABLES[name]
        ):
            return False
    return next(records, None) is None


def export_power_parquet(root: Path) -> dict[str, Any]:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    destination = root / "parsed" / VERSION
    if destination.exists():
        raise FileExistsError(f"power Arrow output exists: {destination}")
    sources = source_paths(root)
    manifest: dict[str, Any] = {
        "version": VERSION,
        "scope": "Oracle",
        "tables": {},
        "sources": {p.relative_to(root).as_posix(): file_sha256(p) for p in sources},
    }
    destination.parent.mkdir(exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".power-arrow-incomplete-", dir=destination.parent))
    try:
        for name, fields in TABLES.items():
            path = stage / f"{name}.parquet"
            records = table_rows(root, name)
            count = 0
            with pq.ParquetWriter(
                path, schema(fields), version="2.6", compression="zstd"
            ) as writer:
                while rows := list(islice(records, BATCH_ROWS)):
                    table = pa.Table.from_pylist(rows, schema=schema(fields))
                    if any(table[c].null_count for c in fields):
                        raise ValueError(f"incomplete {name} power table")
                    writer.write_table(table)
                    count += len(rows)
            if not verify_power_table(root, path, name):
                raise ValueError("power Arrow schema roundtrip mismatch")
            manifest["tables"][name] = {
                "rows": count,
                "sha256": file_sha256(path),
            }
        if manifest["sources"] != {
            p.relative_to(root).as_posix(): file_sha256(p) for p in source_paths(root)
        }:
            raise ValueError("power Arrow sources changed during export")
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        stage.rename(destination)
    except BaseException as exc:
        (stage / "error.json").write_text(
            json.dumps(dict(error_type=type(exc).__name__, error=str(exc))) + "\n", encoding="utf-8"
        )
        raise
    return manifest


def verify_power_parquet(root: Path) -> bool:
    pq = importlib.import_module("pyarrow.parquet")
    destination = root / "parsed" / VERSION
    manifest_path = destination / "manifest.json"
    if not manifest_path.is_file():
        return False
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        manifest.get("version") != VERSION
        or manifest.get("scope") != "Oracle"
        or set(manifest["tables"]) != set(TABLES)
        or set(manifest["sources"]) != {p.relative_to(root).as_posix() for p in source_paths(root)}
    ):
        return False
    for relative, digest in manifest["sources"].items():
        path = root / relative
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("power source escapes run directory")
        if not path.is_file() or file_sha256(path) != digest:
            return False
    for name in TABLES:
        path = destination / f"{name}.parquet"
        if not path.is_file():
            return False
        record = manifest["tables"][name]
        if (
            pq.ParquetFile(path).metadata.num_rows != record["rows"]
            or file_sha256(path) != record["sha256"]
            or not verify_power_table(root, path, name)
        ):
            return False
    return True
