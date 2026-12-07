"""Synthetic causal business histories, excluded from the production catalogue."""

import random
from pathlib import Path
from typing import Any

from pvcomm.pipeline.features import Observations


def reference(
    rows: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    commands = [r for r in rows if r["event_type"] == "master_command_sent"]
    if not commands:
        return None, None
    command = commands[-1]
    matched = [
        r
        for r in rows
        if r["event_type"] == "master_command_confirmation"
        and r.get("matched") is True
        and r.get("task_id") == command["task_id"]
        and r.get("connection_epoch") == command.get("connection_epoch")
    ]
    if matched:
        return command, matched[-1]
    same = [
        r
        for r in commands
        if r.get("connection_epoch") == command.get("connection_epoch")
        and r.get("ioa") == command.get("ioa")
        and abs(r["target_kw"] - command["target_kw"]) <= 0.1
    ]
    late = [
        r
        for r in rows
        if r["event_type"] == "master_command_confirmation"
        and r.get("matched") is False
        and r.get("connection_epoch") == command.get("connection_epoch")
        and r.get("ioa") == command.get("ioa")
        and abs(r["target_kw"] - command["target_kw"]) <= 0.1
        and r["available_at"] >= command["sent_utc_ns"]
    ]
    return command, late[0] if len(same) == len(late) == 1 else None


def test_context_matches_full_history_at_arbitrary_cursors(tmp_path: Path) -> None:
    rng = random.Random(1817)
    db = Observations(tmp_path / "synthetic.sqlite")
    try:
        for i in range(300):
            sent = i * 100
            command: dict[str, Any] = dict(
                event_type="master_command_sent",
                task_id=f"synthetic-{i}",
                ioa=3001,
                connection_epoch=i // 50,
                sent_utc_ns=sent,
                target_kw=rng.choice((0.0, 0.1, 10.0, 10.1, 20.0)),
                available_at=sent,
            )
            db.insert("master", "PV01", sent, command)
            for delay in rng.choices((0, 50, 99, 100, 201), k=rng.randrange(3)):
                reply = dict(
                    command,
                    event_type="master_command_confirmation",
                    available_at=sent + delay,
                    matched=rng.choice((True, False)),
                    positive_confirmation=rng.choice((True, False)),
                    connection_epoch=rng.choice((command["connection_epoch"], -1)),
                )
                db.insert("master", "PV01", reply["available_at"], reply)
            plan = dict(
                event_type="master_maintenance_plan",
                available_at=sent,
                window_start_utc_ns=sent + rng.choice((-1, 10)),
                window_end_utc_ns=sent + 80,
                recovery_deadline_s=0.000000015,
            )
            db.insert("master", "PV01", sent, plan)
            db.insert("master", "PV02", sent, dict(command, target_kw=999.0))
        db.create_indexes()
        # Unsorted and repeated queries must have identical causal state.
        cursors = [0, 1, 50, 100, 101, 30000] + rng.choices(range(30500), k=500)
        for end in cursors:
            history = db.master("PV01", end)
            assert db.command_context("PV01", end) == reference(history)
            plans = [
                r
                for r in history
                if r["event_type"] == "master_maintenance_plan"
                and r["available_at"] <= r["window_start_utc_ns"]
            ]
            for grace in (False, True):
                expected = next(
                    (
                        r
                        for r in reversed(plans)
                        if r["window_start_utc_ns"]
                        <= end - 1
                        < r["window_end_utc_ns"]
                        + (int(r["recovery_deadline_s"] * 1e9) if grace else 0)
                    ),
                    None,
                )
                assert db.maintenance("PV01", end, grace=grace) == expected
    finally:
        db.close()


def test_command_lookup_cost_does_not_grow_with_unrelated_history(tmp_path: Path) -> None:
    db = Observations(tmp_path / "synthetic.sqlite")
    try:
        for i in range(15000):
            command: dict[str, Any] = dict(
                event_type="master_command_sent",
                task_id=f"synthetic-{i}",
                ioa=3001,
                connection_epoch=1,
                sent_utc_ns=i,
                target_kw=float(i),
                available_at=i,
            )
            db.insert("master", "PV01", i, command)
        db.create_indexes()
        ticks = 0

        def budget() -> int:
            nonlocal ticks
            ticks += 1
            return int(ticks > 20)  # Abort above 2,000 SQLite VM instructions.

        db.connection.set_progress_handler(budget, 100)
        current, reply = db.command_context("PV01", 15000)
        assert current is not None and current["task_id"] == "synthetic-14999"
        assert reply is None
        db.connection.set_progress_handler(None, 0)
    finally:
        db.close()
