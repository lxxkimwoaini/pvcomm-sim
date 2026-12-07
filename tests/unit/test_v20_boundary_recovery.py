"""Synthetic correction-manifest tampering regressions; not production evidence."""

import copy
import json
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


def test_corrective_cost_excludes_idle_gap_and_keeps_original_storage(tmp_path: Path) -> None:
    module = helper("export_v20_dataset")
    base = module.base
    old, new = tmp_path / "old-plan", tmp_path / "new-plan"
    old.mkdir()
    new.mkdir()
    old_runs, new_runs = tmp_path / "old-runs", tmp_path / "new-runs"
    old_runs.mkdir()
    new_runs.mkdir()
    (old_runs / "failed.txt").write_text("failure retained")
    (new_runs / "corrective.txt").write_text("corrective retained")
    base.save(old / "protocol.json", dict(output=str(old_runs)))
    base.save(
        old / "parallel-index.json",
        dict(workers={"item_419": dict(worker_id="item_419", status="failed")}),
    )
    base.save(new / "recovery.json", dict(original_plan=str(old)))
    base.save(
        new / "protocol.json",
        dict(output=str(new_runs), boundary_recovery=dict(path=str(new / "recovery.json"))),
    )
    workers = []
    for i, phase in enumerate(("eight_worker", "production", "production")):
        output = (new_runs if i == 2 else old_runs) / str(i)
        output.mkdir()
        (output / "phase-ledger.jsonl").write_text(
            json.dumps(
                dict(phase="parse", wall_s=5, cpu_self_s=2, self_cumulative_peak_rss_bytes=1024)
            )
            + "\n"
        )
        date = "2026-12-02" if i == 2 else "2026-12-01"
        workers.append(
            dict(
                worker_id="item_419" if i == 2 else f"item_{i:03d}",
                phase=phase,
                output=str(output),
                started_at=f"{date}T00:00:00+00:00",
                ended_at=f"{date}T00:30:30+00:00",
                audit=dict(runs=[dict(effective_seconds=1800, elapsed_s=1830)]),
            )
        )
    for folder, peak, date in ((old, 100, "2026-12-01"), (new, 200, "2026-12-02")):
        directory = folder / "coordinator-resources-1"
        directory.mkdir()
        stamp = module.datetime.fromisoformat(f"{date}T00:10:00+00:00").timestamp()
        (directory / "resources.jsonl").write_text(
            json.dumps(dict(ts_utc_ns=int(stamp * 1e9), rss_bytes=peak, process_io_complete=True))
            + "\n"
        )
    report = module.production_cost(new, workers)
    assert set(report["cohorts"]) == {"8", "12", "corrective_1"}
    for cohort in report["cohorts"].values():
        assert cohort["wall_span_s"] == 1830
        assert cohort["valid_tasks"] == 1
    assert report["cohorts"]["12"]["sampled_process_tree_rss_peak_bytes"] == 100
    assert report["cohorts"]["corrective_1"]["sampled_process_tree_rss_peak_bytes"] == 200
    assert len(report["retained_failed_members"]) == 1
    assert report["production_tree"]["files"] == 5
