"""Evidence catalogue relocation guards; explicit fixtures only."""

import runpy
from pathlib import Path
from typing import Any

import pytest


def test_relocation_reinspects_and_deduplicates_only_same_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    script = runpy.run_path("scripts/build_v10_dataset.py")
    collect = script["collect_records"]
    destination = tmp_path / "run_a"
    destination.mkdir()
    record: dict[str, Any] = dict(run_id="run_a", path="/old", eligible=True, site_count=3)
    calls = []

    def inspect(path: Path) -> dict[str, Any]:
        calls.append(path)
        return dict(record, path=str(path))

    monkeypatch.setitem(collect.__globals__, "inspect_run", inspect)
    monkeypatch.setitem(collect.__globals__, "run_directories", lambda roots: [destination])
    result = collect([record], [tmp_path], {"run_a": str(destination)})
    assert len(result) == 1
    assert len(calls) == 2
    assert result[0]["path"] == str(destination)
    with pytest.raises(ValueError, match="relocation missing"):
        collect([record], [tmp_path], {"run_other": str(destination)})
    second = tmp_path / "copy"
    monkeypatch.setitem(collect.__globals__, "run_directories", lambda roots: [second])
    with pytest.raises(ValueError, match="different evidence paths"):
        collect([record], [tmp_path], {"run_a": str(destination)})
