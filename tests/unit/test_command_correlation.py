"""Synthetic event fixtures only; no manufactured simulation evidence."""

import tracemalloc
from pathlib import Path
from typing import Any

import pytest

from pvcomm.qc.commands import audit_commands
from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRows


def fixture() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    master: list[dict[str, Any]] = []
    terminal: list[dict[str, Any]] = []
    objects: list[dict[str, Any]] = []
    for index, base in enumerate((0, 5_000_000_000)):
        task = str(index)
        for kind, offset, extra in (
            ("master_command_sent", 0, {"deadline_ms": 3000}),
            ("master_command_response", 4, {"positive_confirmation": True}),
            ("master_observed_point", 3, {"ioa": 1006, "value": 20.0}),
            ("master_observed_point", 5, {"ioa": 1001, "value": 20.0}),
        ):
            master.append(
                dict(
                    station_id="PV01",
                    event_id=f"{task}-{kind}-{offset}",
                    event_type=kind,
                    ts_mono_ns=base + offset,
                    ts_event_utc_ns=base + offset,
                    task_id=task,
                    target_kw=20.0,
                    **({"ioa": 3001} | extra),
                )
            )
        terminal.append(
            dict(
                station_id="PV01",
                event_id=f"a{task}",
                event_type="terminal_command_accepted",
                ts_mono_ns=base + 2,
                ts_event_utc_ns=base + 2,
                target_kw=20.0,
                ioa=3001,
                common_address=1,
            )
        )
        for cot, offset in ((6, 1), (7, 3)):
            objects.append(
                dict(
                    apdu_id=f"w{task}-{cot}",
                    ca=1,
                    ioa=3001,
                    type_id=50,
                    cot=cot,
                    src_ip="rtu" if cot == 7 else "master",
                    dst_ip="rtu" if cot == 6 else "master",
                    flow_id=index,
                    value_num=20.0,
                    available_at=base + offset,
                )
            )
    return master, terminal, objects


def audit(
    data: tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    return audit_commands(*data, "PV01", 1, "rtu")


def test_repeated_values_have_distinct_evidence() -> None:
    rows = audit(fixture())
    assert all(r["passed"] for r in rows)
    for key in (
        "accept_event",
        "response_event",
        "wire_apdu",
        "wire_ack_apdu",
        "setpoint_feedback_event",
        "power_feedback_event",
    ):
        assert len({r[key] for r in rows}) == 2


@pytest.mark.parametrize("kind", ["accept", "wire", "ack", "response", "setpoint", "power"])
def test_later_same_value_cannot_complete_missing_first_task(kind: str) -> None:
    master, terminal, wire = fixture()
    if kind == "accept":
        terminal.pop(0)
    elif kind in ("wire", "ack"):
        wire.pop(0 if kind == "wire" else 1)
    else:
        master.pop({"response": 1, "setpoint": 2, "power": 3}[kind])
    rows = audit((master, terminal, wire))
    assert not rows[0]["passed"]
    assert rows[1]["passed"]


@pytest.mark.parametrize("field", ["task_id", "station_id", "ioa", "target_kw"])
def test_response_must_belong_to_this_task(field: str) -> None:
    data = fixture()
    data[0][1][field] = {"task_id": "1", "station_id": "PV02", "ioa": 3002, "target_kw": 21.0}[
        field
    ]
    assert not audit(data)[0]["passed"]


@pytest.mark.parametrize("timestamp", [1, 5_000_000_000, 10_000_000_000])
def test_power_before_accept_or_at_exclusive_boundary_is_rejected(timestamp: int) -> None:
    data = fixture()
    data[0][3]["ts_mono_ns"] = timestamp
    assert not audit(data)[0]["passed"]


def test_exact_ack_deadline_duplicate_task_and_ambiguous_accept_fail() -> None:
    data = fixture()
    data[0][1]["ts_mono_ns"] = 3_000_000_000
    assert not audit(data)[0]["passed"]
    data = fixture()
    data[0][4]["task_id"] = "0"
    assert not any(r["passed"] for r in audit(data))
    data = fixture()
    data[1].append({**data[1][0], "event_id": "ambiguous"})
    assert not audit(data)[0]["passed"]


def test_ack_on_different_tcp_session_is_rejected() -> None:
    data = fixture()
    data[2][1]["flow_id"] = 999
    assert not audit(data)[0]["passed"]


def test_parallel_stations_repeated_values_are_independent() -> None:
    first = fixture()
    second = fixture()
    for rows in second:
        for row in rows:
            if "station_id" in row:
                row["station_id"] = "PV02"
            if "common_address" in row:
                row["common_address"] = 2
            if "ca" in row:
                row["ca"] = 2
                row["src_ip"] = row["src_ip"].replace("rtu", "rtu2")
                row["dst_ip"] = row["dst_ip"].replace("rtu", "rtu2")
    joined = (first[0] + second[0], first[1] + second[1], first[2] + second[2])
    assert all(r["passed"] for r in audit_commands(*joined, "PV01", 1, "rtu"))
    assert all(r["passed"] for r in audit_commands(*joined, "PV02", 2, "rtu2"))


def test_rejection_timeout_and_missing_feedback_are_distinct() -> None:
    data = fixture()
    data[0][1]["positive_confirmation"] = False
    data[1][0]["event_type"] = "terminal_command_rejected"
    data[2][1]["negative_confirm"] = True
    result = audit(data)[0]
    assert result["outcome"] == "rejected"
    assert result["transaction_evidence_valid"] and not result["passed"]
    data = fixture()
    data[0].pop(1)
    data[2].pop(1)  # A real timeout has no valid on-time wire confirmation either.
    assert audit(data)[0]["outcome"] == "confirmation_timeout"
    data = fixture()
    data[0].pop(3)
    data[0][:] = data[0][:3]  # Keep a complete execution window without a superseding task.
    data[0].append(
        {
            "event_type": "master_business_finished",
            "station_id": "PV01",
            "ts_mono_ns": 10_000_000_000,
        }
    )
    assert audit(data)[0]["outcome"] == "feedback_missing"


def test_another_run_cannot_supply_missing_transaction_evidence() -> None:
    data = fixture()
    data[0][1]["run_id"] = "other-run"
    assert not audit(data)[0]["passed"]


def test_another_run_with_overlapping_monotonic_time_cannot_supersede_task() -> None:
    master, terminal, wire = fixture()
    # Separate boots/runs can reuse the same monotonic range. Neither run owns
    # the other's execution boundary, even with the same station and IOA.
    for rows in (master[4:], terminal[1:], wire[2:]):
        for record in rows:
            record["run_id"] = "other-run"
            for key in ("ts_mono_ns", "ts_event_utc_ns", "available_at"):
                if key in record:
                    record[key] -= 5_000_000_000
                    record[key] += 1
    assert all(result["passed"] for result in audit((master, terminal, wire)))


def test_physical_shortage_uses_reachable_power_only_in_oracle_audit() -> None:
    data = fixture()
    for row in data[0]:
        if row["event_type"] == "master_observed_point" and row["ioa"] == 1001:
            row["value"] = 10.0
    assert not any(r["passed"] for r in audit(data))
    assert all(
        r["passed"]
        for r in audit_commands(
            *data, "PV01", 1, "rtu", reachable_power=lambda target, row: min(target, 10)
        )
    )


@pytest.mark.parametrize("connection_ready", [True, False])
def test_repeated_action_uses_new_application_task_id(
    monkeypatch: pytest.MonkeyPatch, connection_ready: bool
) -> None:
    import threading
    from pathlib import Path
    from types import ModuleType, SimpleNamespace

    from pvcomm.config.lab import load_v01_config
    from pvcomm.protocol.c104_runtime import C104Master
    from pvcomm.protocol.confirmation import Confirmation, ConfirmationTracker

    # Test double only for the local application ID/serialization contract.
    endpoint = C104Master.__new__(C104Master)
    endpoint._confirmations = ConfirmationTracker()
    endpoint._confirmations.state("PV01", "OPEN")
    endpoint._observations = {}
    endpoint._invalid_observations = set()
    endpoint._observation_lock = threading.Lock()

    def transmit(**_: Any) -> bool:
        import time

        assert type(point.value) is float  # c104's native setter requires float even for 10 kW.
        assert connection.state == "OPEN"
        endpoint._confirmations.observe(
            "PV01", Confirmation(1, 3001, 10, True, "unit"), time.monotonic_ns()
        )
        return True

    point = SimpleNamespace(value=10.0, transmit=transmit)
    endpoint._command_lock = threading.Lock()
    endpoint._command_sequence = 0
    endpoint._station_locks = {"PV01": threading.Lock()}
    endpoint._c104 = ModuleType("synthetic_unit_c104")
    endpoint._c104.__dict__["Cot"] = SimpleNamespace(ACTIVATION=6)
    endpoint._c104.__dict__["ConnectionState"] = SimpleNamespace(
        OPEN="OPEN", OPEN_MUTED="OPEN_MUTED"
    )
    connection = SimpleNamespace(state="OPEN_MUTED")
    startdt = []

    def unmute() -> bool:
        startdt.append("STARTDT")
        if connection_ready:
            connection.state = "OPEN"
        return True

    connection.unmute = unmute
    endpoint._connections = {"PV01": connection}
    clock = [0.0]
    monkeypatch.setattr("pvcomm.protocol.c104_runtime.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(
        "pvcomm.protocol.c104_runtime.time.sleep",
        lambda seconds: clock.__setitem__(0, clock[0] + seconds),
    )
    config = load_v01_config(Path("configs/v0.1-lab-smoke.yaml")).stations[0]
    endpoint._remote_stations = {config.station_id: SimpleNamespace(get_point=lambda **_: point)}
    records: list[dict[str, Any]] = []
    endpoint._record_event = lambda kind, data: records.append({"kind": kind, **data})
    endpoint.send_setpoint(config, 10, "limit", raise_on_failure=False)
    endpoint.send_setpoint(config, 10, "limit", raise_on_failure=False)
    sends = [r for r in records if r["kind"] == "master_command_sent"]
    responses = [r for r in records if r["kind"] == "master_command_response"]
    if not connection_ready:
        assert not sends
        assert all(r["outcome"] == "connection_unavailable" for r in responses)
        assert not endpoint._confirmations.pending
        return
    assert startdt == ["STARTDT"]
    assert sends[0]["task_id"] != sends[1]["task_id"]
    assert [r["task_id"] for r in sends] == [r["task_id"] for r in responses]


def test_on_time_wire_ack_with_missing_application_callback_is_incomplete_evidence() -> None:
    data = fixture()
    data[0].pop(1)
    first = audit(data)[0]
    assert first["outcome"] == "incomplete_or_ambiguous"
    assert not first["transaction_evidence_valid"]


def test_invalid_quality_cannot_complete_power_feedback() -> None:
    data = fixture()
    data[0][3]["quality_valid"] = False
    assert audit(data)[0]["power_feedback_event"] is None


def test_superseded_command_does_not_become_missing_feedback_violation() -> None:
    data = fixture()
    data[0].pop(3)
    data[0].append(
        dict(event_type="master_connection_state", station_id="PV01", ts_mono_ns=20_000_000_000)
    )
    first = audit(data)[0]
    assert first["execution_end_mono_ns_exclusive"] < first["execution_deadline_mono_ns"]
    assert first["outcome"] == "incomplete_or_ambiguous"


@pytest.mark.parametrize("missing", [None, "accept", "ack", "response", "power"])
def test_disk_command_windows_equal_memory_for_repeats_and_missing_evidence(
    tmp_path: Path, missing: str | None
) -> None:
    data = fixture()
    if missing == "accept":
        data[1].pop(0)
    elif missing == "ack":
        data[2].pop(1)
    elif missing in ("response", "power"):
        data[0].pop(1 if missing == "response" else 3)
    # Two independent runs reuse the same task IDs and monotonic range.
    for group in data:
        for row in group:
            row["run_id"] = "first"
        group.extend(dict(r, run_id="second") for r in list(group))
    data[0].append(dict(event_type="master_business_finished", run_id="first", ts_mono_ns=10**15))
    with EvidenceIndex(tmp_path) as index:
        for group_id, rows in enumerate(data):
            for ordinal, row in enumerate(rows):
                index.add(
                    f"{group_id}:{ordinal}", "synthetic", group_id, row.get("station_id"), row
                )
        index.freeze()
        actual = audit_commands(
            EvidenceRows(index, 0), EvidenceRows(index, 1), EvidenceRows(index, 2), "PV01", 1, "rtu"
        )
        assert actual == audit(data)


def test_disk_command_queries_do_not_materialize_station_history(tmp_path: Path) -> None:
    data = fixture()
    with EvidenceIndex(tmp_path) as index:
        for group, rows in enumerate(data):
            for ordinal, row in enumerate(rows):
                index.add(f"{group}:{ordinal}", "synthetic", group, row.get("station_id"), row)
        for i in range(20000):
            index.add(
                f"history:{i}",
                "synthetic",
                0,
                "PV01",
                dict(
                    event_type="master_observed_point",
                    station_id="PV01",
                    ts_mono_ns=-20000 + i,
                    value=0,
                    ioa=1001,
                    payload="x" * 256,
                ),
            )
        index.freeze()
        tracemalloc.start()
        try:
            actual = audit_commands(
                EvidenceRows(index, 0),
                EvidenceRows(index, 1),
                EvidenceRows(index, 2),
                "PV01",
                1,
                "rtu",
            )
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert actual == audit(data)
        assert peak < 2 * 1024**2
