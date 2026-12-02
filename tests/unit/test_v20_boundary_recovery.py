"""Synthetic correction-manifest tampering regressions; not production evidence."""

import copy
from pathlib import Path
from typing import Any

import pytest
from test_v20_production import helper


@pytest.mark.parametrize("mutation", [None, "member", "version", "source", "original", "evidence"])
def test_only_the_frozen_failed_member_can_be_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str | None
) -> None:
    m = helper("v20_boundary_recovery")
    base = m.base
    original_app = tmp_path / "old"
    new_app = tmp_path / "new"
    hashes = {}
    for name in (m.RUNTIME, "src/pvcomm/weather.py"):
        for app in (original_app, new_app):
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture", encoding="utf-8")
        if name == m.RUNTIME:
            (new_app / name).write_text("reviewed interval lifecycle correction")
        hashes[name] = [base.digest(original_app / name), base.digest(new_app / name)]
    old_workers = [dict(worker_id=f"item_{i:03d}", output=f"original/{i}") for i in range(420)]
    old: dict[str, Any] = dict(
        application=str(original_app), code_version="old", workers=old_workers
    )
    monkeypatch.setattr(base, "verify", lambda _: old)
    retained = tmp_path / "original-index.json"
    retained.write_text("original production failure retained")
    evidence = dict(
        original_plan=str(tmp_path / "original-plan"),
        original_files={str(retained): base.digest(retained)},
        corrective_output="corrective/419",
        corrective_attempt_run_ids=["new1", "new2"],
        source_files=hashes,
    )
    path = tmp_path / "recovery.json"
    base.save(path, evidence)
    workers: list[dict[str, Any]] = [
        dict(w, code_version="old") for w in copy.deepcopy(old_workers)
    ]
    workers[-1].update(
        output="corrective/419", attempt_run_ids=["new1", "new2"], code_version="new"
    )
    protocol = dict(
        application=str(new_app),
        code_version="new",
        workers=workers,
        boundary_recovery=dict(path=str(path), sha256=base.digest(path)),
    )
    if mutation == "member":
        workers[0]["output"] = "unapproved"
    elif mutation == "version":
        workers[0]["code_version"] = "new"
    elif mutation == "source":
        (new_app / "src/pvcomm/weather.py").write_text("unapproved model change")
    elif mutation == "original":
        retained.write_text("overwritten")
    elif mutation == "evidence":
        path.write_text("changed")
    if mutation is None:
        m.verify_recovery(tmp_path, protocol)
    else:
        with pytest.raises(ValueError):
            m.verify_recovery(tmp_path, protocol)
