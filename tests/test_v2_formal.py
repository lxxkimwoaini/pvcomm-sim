"""Phase 3 deterministic contract tests. No networking or production data."""

import importlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from pvcomm.clock import ClockOrigin, SceneClock, in_interval
from pvcomm.experiments.formal import boundary_rows, check_parent
from pvcomm.pipeline.formal import CONTROL, MASTER, A, B, persistent, research_view, table
from pvcomm.pipeline.master_records import ONLINE, online_batches
from pvcomm.pipeline.phase2 import NS, REAL, Row, buckets, write
from pvcomm.protocol.reporting import PointReports, ReportingPolicy
from pvcomm.scenario.formal import matrix, plan_for, policy
from pvcomm.scenario.phase2 import publish


def test_midnight_cutoff(tmp_path: Path) -> None:
    midnight = int(datetime(2027, 1, 3, tzinfo=UTC).timestamp()) * NS
    origin = ClockOrigin(midnight - NS, 50, 0)
    path = tmp_path / "scene.json"
    publish(path, dict(start_mono_ns=50, start_utc_ns=midnight - NS))
    clock = SceneClock(path)
    rows = []
    for d in (-1, 0, 1):
        now = 50 + NS + d
        at = origin.utc_ns(now)
        assert at == midnight + d
        assert clock.elapsed(now) == (NS + d) / NS
        assert in_interval(at, midnight, midnight + NS) == (d >= 0)
        row: Row = dict.fromkeys(ONLINE)
        row.update(record_id=str(d), ioa=1001, available_at=at)
        rows.append(row)
    assert [t for t, _ in online_batches(rows, midnight)] == [midnight - 1]


def test_plan_source_disjoint_and_duration() -> None:
    cfg = policy()
    waves = matrix(cfg)
    assert [len(w) for w in waves] == [6, 1, 6, 6, 6, 6, 6]
    assert sum(t.duration for w in waves[1:] for t in w) == 32 * 3600
    assert len({t.day for i in (2, 3, 5) for t in waves[i]}) == 18
    for i in (2, 3, 5):
        assert {t.regime for t in waves[i]} == {"broken", "low", "clear"}
        assert all(not plan_for(t, cfg)["discard_seconds"] for t in waves[i])
    assert sum(v <= 100 for t in waves[2] for _, _, v in plan_for(t, cfg)["commands"]) >= 250
    for i in (4, 6):
        for t in waves[i]:
            assert any((n.day, n.start) == (t.day, t.start) for n in waves[i - 1])
            assert bool(plan_for(t, cfg)["discard_seconds"]) == (t.branch == "drift")
    for bad in (waves[2][0], waves[4][0], waves[5][0]):
        with pytest.raises(ValueError, match="within-split"):
            check_parent(bad, Path("absent"), "val")


def test_discard_persistent_independent_seconds() -> None:
    rows: list[Row] = []
    reports = PointReports(
        "PV03",
        ReportingPolicy(deadbands={1001: 5}),
        rows.append,
        discard_after_enqueue=lambda _: True,
    )
    for i, value in enumerate((100, 108, 110, 109, 110)):
        reports.sample(1001, value, 120, None, lambda _: pytest.fail("must not reach c104"))
        rows[-1]["driver_second"] = i
    g = rows[1]["g_k_mono_ns"]
    for i, row in enumerate(rows):
        row["recorded_mono_ns"] = g + (i - 1) * NS
    scene = dict(start_mono_ns=0, start_utc_ns=0)
    prior = dict(
        station_id="PV03",
        ioa=1001,
        record_id="1",
        available_at=g - 1,
        quality_valid=True,
        value=100,
    )
    assert persistent(rows, [prior], [], scene, 5)[0]["silent_seconds"] == [2, 3, 4]
    assert not persistent(rows[:-1] + [rows[3]], [prior], [], scene, 5)
    assert not persistent(rows, [prior, dict(prior, available_at=g + 1, cot=20)], [], scene, 5)
    with pytest.raises(ValueError, match="buffer"):
        persistent(rows, [prior], [rows[1]], scene, 5)


def test_checkpoint_and_jitter(tmp_path: Path) -> None:
    script = importlib.import_module("scripts.v2_formal")
    pending = tmp_path / "staged"
    pending.mkdir()
    publish(pending / "joint.json", dict(passed=True))
    dest = tmp_path / "final"
    digest = script.commit_folder(pending, dest, readonly=False)
    assert script.verify(dest) == digest and not pending.exists()
    with pytest.raises(FileExistsError):
        script.commit_folder(pending, dest, readonly=False)
    (dest / "extra").touch()
    with pytest.raises(ValueError, match="changed"):
        script.verify(dest)
    clean = dict(passed=True, drops=0, timing_ms={"a": dict(p99=20)})
    assert script.tune(6, [clean], 50, 24) == 6
    assert script.tune(6, [dict(clean, drops=1)], 50, 24) == 4
    assert script.tune(4, [dict(clean, timing_ms={"a": dict(p99=101)})], 50, 24) == 3
    assert list(buckets(dict(seq=2**32 - 2, size=8))) == [2**22 - 1, 0]


def test_loader_masks_and_rejects_wrong_track(tmp_path: Path) -> None:
    path = tmp_path / A / "val" / "run" / "records"
    path.mkdir(parents=True)
    (path.parent / "SHA256SUMS").touch()
    publish(path / "g0.json", dict(stations=[]))
    publish(path / "context.json", [])
    row: Row = dict.fromkeys(ONLINE)
    row.update(
        station_id="PV01",
        record_id="a",
        available_at=1,
        value=60.0,
        direction="send",
        type_id=50,
        ioa=3001,
        cot=6,
        evidence_track=REAL,
        baseline_before=7,
    )
    write(path / MASTER, [row, dict(row, record_id="b", available_at=2, value=80.0)])
    write(
        path / CONTROL,
        [dict(row, stage="sent", ack_deadline=4, execution_deadline=10, status="linked")],
    )
    assert research_view(tmp_path, "val", "run", 2)["U"][0]["target_kw"] == 60
    out = research_view(tmp_path, "val", "run", 2, masked=frozenset({"a"}))
    assert not out["U"] and not out["control_transactions"]
    assert len(out["master_records"]) == 1
    visible = out["master_records"][0][1][0]
    assert visible["value"] is None and set(visible) == set(ONLINE)
    with pytest.raises(ValueError, match="mixed"):
        table(path / MASTER, "record_supplement")
    for split, track in (("test", A), ("train", B), ("val", "ground_truth")):
        with pytest.raises(ValueError):
            research_view(tmp_path, cast(Any, split), "run", 99, track=track)


def test_paired_boundary_uses_observed_power() -> None:
    cfg = policy()
    rows = boundary_rows(matrix(cfg)[3][0], [40, 64, 87], cfg)
    assert {r["separation_kw"] for r in rows if r["basis"] == "analytic"} == {0, 4, 10, 20}
    assert all(r["p_avail_kw"] in (40, 64, 87) for r in rows if r["basis"] == "nearest_actual")
    assert {r["branch"] for r in rows} == {"tracked", "held"}
