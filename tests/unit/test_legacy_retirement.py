"""Synthetic destructive-boundary tests; never retire real project data here."""

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest


def helper() -> Any:
    spec = importlib.util.spec_from_file_location("retire", "scripts/retire_legacy_data.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_generated_payloads_are_selected(tmp_path: Path) -> None:
    root = tmp_path / "legacy"
    run = root / "run_fixture"
    for part in ("raw", "parsed", "observed", "truth/weather", "source"):
        (run / part).mkdir(parents=True)
        (run / part / "keep.json").write_text("{}", encoding="utf-8")
    (run / "manifest.json").write_text(
        json.dumps(dict(run_id="fixture", captures=[])), encoding="utf-8"
    )
    (run / "truth/electrical_state.jsonl").write_text("{}\n", encoding="utf-8")
    module = helper()
    d = module.discover([root], [])
    targets = {Path(r["path"]).relative_to(run).as_posix() for r in d["targets"]}
    assert targets == {"raw", "parsed", "observed", "truth/electrical_state.jsonl"}
    assert (run / "source/keep.json").exists() and (run / "truth/weather/keep.json").exists()
    with pytest.raises(ValueError, match="inspection root"):
        module.discover([root], [run])


def test_target_root_or_changed_inventory_cannot_be_executed(tmp_path: Path) -> None:
    module = helper()
    root = tmp_path / "legacy"
    root.mkdir()
    d = dict(roots=[str(root)], protected=[], targets=[module.inventory(root)], runs=[])
    with pytest.raises(ValueError, match="outside"):
        module.execute(d, tmp_path / "report")
    file = root / "payload.jsonl"
    file.write_text("{}", encoding="utf-8")
    d["targets"] = [module.inventory(file)]
    file.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        module.execute(d, tmp_path / "report")
    assert file.exists() and not (tmp_path / "report").exists()
