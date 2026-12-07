"""Explicit test doubles for lifecycle ordering, never protocol experiment evidence."""

import threading
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from pvcomm.config.lab import load_v01_config
from pvcomm.protocol.c104_runtime import C104Master


def test_explicit_initialization_keeps_gi_and_clock_waits_on_caller() -> None:
    endpoint = C104Master.__new__(C104Master)
    endpoint._managed_lifecycle = True
    endpoint._stations = load_v01_config(Path("configs/v0.1-lab-smoke.yaml")).stations[:1]
    endpoint._c104 = ModuleType("unit_test_double")
    endpoint._c104.__dict__["Cot"] = SimpleNamespace(ACTIVATION=6)
    calls: list[str] = []

    def interrogation(**kwargs: Any) -> bool:
        calls.append("GI")
        return True

    def clock_sync(**kwargs: Any) -> bool:
        calls.append("clock")
        return True

    endpoint._connections = {
        "PV01": SimpleNamespace(
            interrogation=interrogation,
            clock_sync=clock_sync,
        )
    }
    endpoint._record_event = lambda kind, payload: calls.append(kind)
    endpoint.interrogate_all()
    assert calls == ["GI", "master_interrogation", "clock", "master_clock_synchronization"]


def test_stop_waits_for_stopdt_and_closed_callbacks_before_client_stop() -> None:
    endpoint = C104Master.__new__(C104Master)
    endpoint._managed_lifecycle = True
    endpoint._lifecycle_condition = threading.Condition()
    endpoint._callback_states = {"PV01": "OPEN"}
    calls: list[str] = []
    connection: Any = SimpleNamespace(state=SimpleNamespace(name="OPEN"))

    def mute() -> bool:
        calls.append("STOPDT confirmation callback")
        endpoint._callback_states["PV01"] = "OPEN_MUTED"
        return True

    def disconnect() -> None:
        assert endpoint._callback_states["PV01"] == "OPEN_MUTED"
        calls.append("CLOSED callback")
        endpoint._callback_states["PV01"] = "CLOSED"

    connection.mute, connection.disconnect = mute, disconnect
    endpoint._connections = {"PV01": connection}
    endpoint.client = SimpleNamespace(stop=lambda: calls.append("client stop"))
    endpoint._record_event = lambda kind, payload: calls.append(kind)
    endpoint.stop()
    assert calls == [
        "master_quiescing",
        "STOPDT confirmation callback",
        "CLOSED callback",
        "master_quiesced",
        "client stop",
        "master_stopped",
    ]


def test_failed_quiescence_still_stops_client_without_claiming_success() -> None:
    endpoint = C104Master.__new__(C104Master)
    endpoint._managed_lifecycle = True
    calls: list[str] = []
    endpoint.client = SimpleNamespace(stop=lambda: calls.append("client stop"))
    endpoint._record_event = lambda kind, payload: calls.append(kind)

    def failed() -> None:
        raise TimeoutError("missing actual protocol confirmation")

    endpoint._quiesce_connections = failed  # type: ignore[method-assign]
    with pytest.raises(TimeoutError, match="missing actual"):
        endpoint.stop()
    assert calls == ["client stop"]


def test_planned_maintenance_requires_real_stopdt_and_closed_before_resume_request() -> None:
    endpoint = C104Master.__new__(C104Master)
    endpoint._lifecycle_condition = threading.Condition()
    endpoint._callback_states = {"PV01": "OPEN"}
    calls: list[str] = []

    def mute() -> bool:
        calls.append("STOPDT")
        endpoint._callback_states["PV01"] = "OPEN_MUTED"
        return True

    def disconnect() -> None:
        assert endpoint._callback_states["PV01"] == "OPEN_MUTED"
        calls.append("disconnect")
        endpoint._callback_states["PV01"] = "CLOSED"

    endpoint._connections = {
        "PV01": SimpleNamespace(
            mute=mute, disconnect=disconnect, connect=lambda: calls.append("connect")
        )
    }
    endpoint._record_event = lambda kind, _: calls.append(kind)
    endpoint.suspend_for_maintenance("PV01")
    endpoint.resume_connection("PV01")
    assert calls == [
        "STOPDT",
        "disconnect",
        "master_maintenance_connection_closed",
        "connect",
        "master_maintenance_connection_requested",
    ]


@pytest.mark.parametrize("recover", [False, True])
@pytest.mark.parametrize("problem", ["transient", "persistent", "never_open"])
def test_runtime_and_recovery_gi_wait_for_open_and_retry_finitely(
    monkeypatch: pytest.MonkeyPatch,
    recover: bool,
    problem: str,
) -> None:
    endpoint = C104Master.__new__(C104Master)
    station = load_v01_config(Path("configs/v0.1-lab-smoke.yaml")).stations[0]
    endpoint._stations = (station,)
    endpoint._station_locks = {"PV01": threading.Lock()}
    endpoint._c104 = SimpleNamespace(
        Cot=SimpleNamespace(ACTIVATION=6),
        ConnectionState=SimpleNamespace(OPEN="OPEN", OPEN_MUTED="OPEN_MUTED"),
    )  # type: ignore[assignment]
    connection = SimpleNamespace(state="OPEN_MUTED")
    clock = [0.0]
    attempts = []
    records = []
    startdt = []

    def unmute() -> bool:
        startdt.append(clock[0])
        if problem != "never_open":
            connection.state = "OPEN"
        return True

    def advance(seconds: float) -> None:
        clock[0] += seconds
        if connection.state == "CLOSED":
            connection.state = "OPEN_MUTED"

    def gi(**_: Any) -> bool:
        assert connection.state == "OPEN"
        attempts.append(clock[0])
        if len(attempts) == 1:
            connection.state = "CLOSED"
            raise RuntimeError("transient reconnect")
        return problem == "transient"

    connection.interrogation = gi
    connection.unmute = unmute
    endpoint._connections = {"PV01": connection}
    endpoint._record_event = lambda kind, payload: records.append((kind, payload))
    monkeypatch.setattr("pvcomm.protocol.c104_runtime.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("pvcomm.protocol.c104_runtime.time.sleep", advance)
    result = (
        endpoint.recover("PV01", raise_on_failure=False)
        if recover
        else endpoint.interrogate(station, dispatch_id="recovery_gi", raise_on_failure=False)
    )
    assert result is (problem == "transient")
    assert len(attempts) == {"transient": 2, "persistent": 3, "never_open": 0}[problem]
    assert clock[0] <= 15.1
    assert len(startdt) == (3 if problem == "never_open" else 2)


@pytest.mark.parametrize("failure", ["missing_confirmation", "unmute_exception"])
def test_startdt_requires_actual_open_even_when_api_returns_true(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    endpoint = C104Master.__new__(C104Master)
    endpoint._c104 = SimpleNamespace(
        ConnectionState=SimpleNamespace(OPEN="OPEN", OPEN_MUTED="OPEN_MUTED")
    )  # type: ignore[assignment]
    clock = [0.0]
    calls = []

    def unmute() -> bool:
        calls.append("STARTDT")
        if failure == "unmute_exception":
            raise RuntimeError("transient connection loss")
        return True

    endpoint._connections = {"PV01": SimpleNamespace(state="OPEN_MUTED", unmute=unmute)}
    records = []
    endpoint._record_event = lambda kind, payload: records.append((kind, payload))
    monkeypatch.setattr("pvcomm.protocol.c104_runtime.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(
        "pvcomm.protocol.c104_runtime.time.sleep",
        lambda seconds: clock.__setitem__(0, clock[0] + seconds),
    )
    assert not endpoint._ensure_open("PV01", 1.0)
    assert calls == ["STARTDT"] * 3
    assert records[-1][1]["outcome"] == "connection_timeout"
