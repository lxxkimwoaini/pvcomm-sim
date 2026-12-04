"""Finalization plan guards using explicit metadata fixtures only."""

import hashlib
import json
import runpy
from pathlib import Path
from typing import Any

import pytest


def test_finalization_freezes_relocated_evidence_and_normal_holdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(Path("scripts").resolve()))
    script = runpy.run_path("scripts/finalize_server_week.py")
    freeze = script["freeze_release_plan"]
    monkeypatch.setitem(
        freeze.__globals__, "code_record", lambda: dict(code_dirty=False, code_version="fixture")
    )
    imported, week = tmp_path / "import", tmp_path / "week"
    (imported / "original_plan").mkdir(parents=True)
    week.mkdir()
    batch = b'{"fixture":"not a simulation"}'
    (imported / "original_plan/normal.json").write_bytes(batch)
    original: dict[str, Any] = dict(
        batch_sha256={"normal": hashlib.sha256(batch).hexdigest()},
        test_dates=["2024-06-27"],
        code_version="old_fixture",
    )
    (imported / "original_plan/protocol.json").write_text(json.dumps(original))
    (imported / "transfer-manifest.json").write_text(
        json.dumps(dict(run_relocations={"run_a": "runs/run_a"}))
    )
    (imported / "transfer-verification.json").write_text('{"passed":true}')
    (week / "protocol.json").write_text(
        json.dumps(
            dict(
                date_roles={"2024-06-18": "validation", "2024-06-20": "test"},
                output="/fixture/new",
                code_version="new_fixture",
            )
        )
    )
    destination = tmp_path / "release_plan"
    freeze(week, imported, destination, [Path("/fixture/legacy")])
    protocol = json.loads((destination / "protocol.json").read_bytes())
    assert protocol["test_dates"] == ["2024-06-20", "2024-06-27"]
    assert protocol["date_roles"]["2024-06-18"] == "validation"
    assert protocol["code_version"] == "new_fixture"
    assert protocol["run_relocations"] == {"run_a": str(imported / "runs/run_a")}
    assert (destination / "normal.json").read_bytes() == batch
    with pytest.raises(FileExistsError):
        freeze(week, imported, destination, [])
    finalize = script["finalize"]
    monkeypatch.setitem(finalize.__globals__, "code_record", lambda: protocol["processing_code"])
    (week / "parallel-index.json").write_text('{"status":"production"}')
    with pytest.raises(RuntimeError, match="not yet complete"):
        finalize(week, destination, tmp_path / "dataset", wait=False)
    assert not (tmp_path / "dataset").exists()
