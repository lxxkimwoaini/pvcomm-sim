"""Only synthetic dictionaries are used here. Real loopback evidence is kept in outputs."""

import json
from pathlib import Path
from typing import Any

from pvcomm.pipeline.master_records import MASTER_FIELDS, ONLINE, known_context, online_batches


def example(at: int, value: float, record_id: str) -> dict[str, Any]:
    return dict.fromkeys(ONLINE) | dict(
        station_id="PV01",
        ioa=1001,
        cot=1,
        type_id=13,
        available_at=at,
        value=value,
        value_status="present",
        record_id=record_id,
        quality_raw=0,
        quality_valid=True,
        session_id="PV01.1",
    )


def test_no_oracle_columns() -> None:
    forbidden = {
        "p_avail_kw",
        "true_round_id",
        "sample",
        "send_status",
        "g_k_mono_ns",
        "baseline_before",
        "baseline_after",
        "interpolated",
        "fault_applied",
        "service_violation",
        "future_response",
        "record_id",
        "session_id",
        "packet_id",
        "task_id",
        "value_squared",
    }
    assert not (forbidden - {"record_id", "session_id", "packet_id"}) & MASTER_FIELDS.keys()
    record = example(1, 0.0, "zero") | dict.fromkeys(forbidden, 42)
    result = list(online_batches([record, dict(record, ioa=1008)], before=2))
    assert len(result[0][1]) == 1
    assert not result[0][1][0].keys() & forbidden
    assert result[0][1][0]["value"] == 0.0
    schema = json.loads(Path("schemas/v2-records.contract.json").read_text())
    assert schema["master_records.parquet"] == MASTER_FIELDS


def test_online_visibility_causality() -> None:
    past = example(5, 42, "a")
    target = example(6, 52, "b")
    simultaneous = example(6, 50, "c")
    future = example(7, 123, "d")
    rows = [target, past, future, simultaneous, dict(target, available_at=None)]
    assert [at for at, _ in online_batches(rows, before=6)] == [5]
    masked = frozenset({"b"})
    first = list(online_batches(rows, before=7, masked=masked))
    assert [len(batch) for _, batch in first] == [1, 2]
    assert first[1][1][0]["value"] is None
    target.update(value=700, value_squared=490000, interpolated=True)
    future.update(value=999)
    assert list(online_batches(rows, before=7, masked=masked)) == first
    assert list(online_batches([past], before=5)) == []


def test_context_uses_published_commands_only() -> None:
    a = dict(station_id="PV01", available_at=1, event_type="master_connection_state", state="OPEN")
    b = dict(
        a, event_type="master_maintenance_plan", window_start_utc_ns=100, window_end_utc_ns=200
    )
    cmd = dict(example(2, 60, "x"), ioa=3001, type_id=50, cot=6, direction="send")
    events = [a, b, cmd, dict(a, event_type="master_command_attempt"), dict(cmd, available_at=5)]
    known = known_context(events, 5)
    assert [r["event_type"] for r in known] == [
        "master_connection_state",
        "master_maintenance_plan",
        "command",
    ]
    assert known[-1]["target_kw"] == 60


def test_p0_projection_respects_sessions_and_legacy_nulls(tmp_path: Path) -> None:
    from pvcomm.config.lab import load_v01_config
    from pvcomm.pipeline.master_records import project

    station = load_v01_config(Path("configs/v0.1-lab-smoke.yaml")).stations[0]
    (tmp_path / "observed").mkdir()
    events: list[dict[str, Any]] = [
        dict(event_type="master_connection_state", state="OPEN"),
        dict(event_type="master_observed_point", ioa=1001, cot="PERIODIC", value=0, available_at=9),
        dict(event_type="master_connection_state", state="CLOSED"),
        dict(event_type="master_connection_state", state="OPEN"),
        dict(
            event_type="master_observed_point", ioa=1001, cot="PERIODIC", value=0, available_at=35
        ),
    ]
    (tmp_path / "observed/master_events.jsonl").write_text(
        "".join(
            json.dumps(dict(r, run_id="unit", station_id=station.station_id, ts_mono_ns=i)) + "\n"
            for i, r in enumerate(events)
        )
    )
    # Synthetic object parser fixture with a true zero and an invalid quality bit.
    frame = dict(
        src_port=station.port,
        dst_port=40000,
        src_ip="127.0.0.1",
        dst_ip="127.0.0.1",
        frame_type="I",
        type_id=13,
        cot=1,
        ca=1,
        packet_index=3,
        source_frame_refs=[2, 3],
        connection_generation=1,
        available_at=10,
        data_hex="6812000000000d0101000100e903000000000080",
    )
    second = dict(
        frame, connection_generation=2, packet_index=5, source_frame_refs=[5], available_at=30
    )
    rows = project(tmp_path, "unit", (station,), [frame, second])
    assert [r["available_at"] for r in rows] == [10, 35]
    assert rows[0]["session_id"] != rows[1]["session_id"]
    assert rows[0]["quality_raw"] == 128 and not rows[0]["quality_valid"]
    assert rows[0]["value"] == 0 and rows[0]["value_status"] == "present"
    assert rows[0]["packet_refs"] == [2, 3]
