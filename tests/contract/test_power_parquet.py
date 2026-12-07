"""Small synthetic Arrow contract fixtures only, never experiment results."""

import importlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.power_parquet import (
    ELECTRICAL_FIELDS,
    FLOW_FIELDS,
    VERSION,
    export_power_parquet,
    schema,
    table_rows,
    verify_power_parquet,
)

pytestmark = pytest.mark.data


def generated_source(root: Path, count: int = 1041) -> None:
    (root / "truth/weather").mkdir(parents=True)
    for name in ("weather.json", "source.json"):
        (root / "truth/weather" / name).write_text("{}")
    (root / "power_config.json").write_text("{}")
    for table, fields, source, event in (
        ("electrical_state", ELECTRICAL_FIELDS, "pvlib_pvwatts_inverter_v02", "electrical_state"),
        ("terminal_events", FLOW_FIELDS, "pandapower_three_site_v02", "terminal_powerflow_solved"),
    ):
        with (root / f"truth/{table}_test.jsonl").open("w") as stream:
            for index in range(count):
                row = {
                    key: {"float64": 1.0, "int64": index, "string": str(index), "bool": True}[kind]
                    for key, kind in fields.items()
                }
                row.update(source=source, event_type=event)
                stream.write(json.dumps(row) + "\n")


def test_missing_fixture_weather_can_resume_power_without_replacing_protocol_outputs(
    tmp_path: Path,
) -> None:
    generated_source(tmp_path, 2)
    weather_source = tmp_path / "retained-weather"
    (tmp_path / "truth/weather").rename(weather_source)
    for station in ("PV01", "PV02", "PV03"):
        (weather_source / station).mkdir()
        for name in ("weather.json", "source.json"):
            (weather_source / station / name).write_text("{}")
    parsed = tmp_path / "parsed/protocol-retained.arrow"
    parsed.parent.mkdir()
    parsed.write_bytes(b"unit fixture: retained protocol export")
    original = file_sha256(parsed)
    with pytest.raises(FileNotFoundError, match="weather.json"):
        export_power_parquet(tmp_path)
    shutil.copytree(weather_source, tmp_path / "truth/weather")
    result = export_power_parquet(tmp_path)
    assert verify_power_parquet(tmp_path)
    assert len([p for p in result["sources"] if p.startswith("truth/weather/")]) == 8
    assert file_sha256(parsed) == original


@pytest.mark.data
def test_power_arrow_roundtrip_and_source_integrity(tmp_path: Path) -> None:
    (tmp_path / "truth/weather").mkdir(parents=True)
    for name in ("weather.json", "source.json"):
        (tmp_path / "truth/weather" / name).write_text("{}")
    (tmp_path / "power_config.json").write_text("{}")
    for table, fields, source, event in (
        ("electrical_state", ELECTRICAL_FIELDS, "pvlib_pvwatts_inverter_v02", "electrical_state"),
        ("terminal_events", FLOW_FIELDS, "pandapower_three_site_v02", "terminal_powerflow_solved"),
    ):
        row = {
            key: {"float64": 1.0, "int64": 1, "string": "synthetic_test", "bool": True}[kind]
            for key, kind in fields.items()
        }
        row.update(source=source, event_type=event)
        (tmp_path / f"truth/{table}_test.jsonl").write_text(json.dumps(row) + "\n")
    result = export_power_parquet(tmp_path)
    assert result["scope"] == "Oracle"
    assert verify_power_parquet(tmp_path)
    with pytest.raises(FileExistsError):
        export_power_parquet(tmp_path)
    (tmp_path / "truth/weather/weather.json").write_text('{"changed":true}')
    assert not verify_power_parquet(tmp_path)


def test_streamed_power_arrow_matches_legacy_full_values_across_batches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")

    generated_source(tmp_path)
    original_reader = pq.read_table

    def forbidden(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("full Arrow reads are forbidden in production export/QC")

    monkeypatch.setattr(pq, "read_table", forbidden)
    manifest = export_power_parquet(tmp_path)
    assert verify_power_parquet(tmp_path)
    for name, fields in (("electrical_state", ELECTRICAL_FIELDS), ("powerflow", FLOW_FIELDS)):
        path = tmp_path / "parsed" / VERSION / f"{name}.parquet"
        parquet = pq.ParquetFile(path)
        assert parquet.metadata.num_row_groups == 3
        assert (
            max(
                parquet.metadata.row_group(i).num_rows
                for i in range(parquet.metadata.num_row_groups)
            )
            == 512
        )
        assert original_reader(path).equals(
            pa.Table.from_pylist(list(table_rows(tmp_path, name)), schema=schema(fields)),
            check_metadata=True,
        )
        assert manifest["tables"][name]["rows"] == 1041


@pytest.mark.parametrize("problem", ["tail", "value", "order", "null", "metadata", "source_list"])
def test_streamed_power_deep_verification_catches_changes_even_with_updated_table_hash(
    tmp_path: Path, problem: str
) -> None:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")

    generated_source(tmp_path)
    export_power_parquet(tmp_path)
    directory = tmp_path / "parsed" / VERSION
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    path = directory / "electrical_state.parquet"
    table = pq.read_table(path)
    if problem == "source_list":
        manifest["sources"].pop("truth/electrical_state_test.jsonl")
    else:
        rows = table.to_pylist()
        if problem == "tail":
            rows.pop()
        elif problem == "value":
            rows[-1]["p_actual_kw"] = 999.0
        elif problem == "order":
            rows[512], rows[513] = rows[513], rows[512]
        elif problem == "null":
            rows[-1]["p_actual_kw"] = None
        changed = pa.Table.from_pylist(rows, schema=table.schema)
        if problem == "metadata":
            changed = changed.replace_schema_metadata({b"scope": b"wrong"})
        if problem == "null":
            # Arrow refuses writing nulls against nonnullable fields; use an altered schema.
            changed = changed.cast(pa.schema([pa.field(f.name, f.type) for f in changed.schema]))
        pq.write_table(changed, path)
        manifest["tables"]["electrical_state"].update(
            rows=changed.num_rows, sha256=file_sha256(path)
        )
    manifest_path.write_text(json.dumps(manifest))
    assert not verify_power_parquet(tmp_path)


@pytest.mark.parametrize("missing", ["manifest", "table", "source"])
def test_missing_power_derived_evidence_returns_failure(tmp_path: Path, missing: str) -> None:
    generated_source(tmp_path, 2)
    export_power_parquet(tmp_path)
    if missing == "manifest":
        path = tmp_path / "parsed" / VERSION / "manifest.json"
    elif missing == "table":
        path = tmp_path / "parsed" / VERSION / "powerflow.parquet"
    else:
        path = tmp_path / "truth/weather/source.json"
    path.unlink()
    assert not verify_power_parquet(tmp_path)


def test_invalid_power_export_retains_partial_evidence(tmp_path: Path) -> None:
    generated_source(tmp_path, 0)
    with pytest.raises(ValueError, match="roundtrip mismatch"):
        export_power_parquet(tmp_path)
    assert not (tmp_path / "parsed" / VERSION).exists()
    stages = list((tmp_path / "parsed").glob(".power-arrow-incomplete-*"))
    assert len(stages) == 1 and (stages[0] / "error.json").is_file()
