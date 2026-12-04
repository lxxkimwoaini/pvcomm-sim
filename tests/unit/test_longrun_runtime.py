"""Synthetic lifecycle fixtures; real protocol gates remain separate."""

import json
import threading
from pathlib import Path
from typing import Any

import pytest

from pvcomm.clock import ClockOrigin
from pvcomm.config.faults import StationScope
from pvcomm.config.longrun import LongRunConfig
from pvcomm.network.regional import RegionalNetwork
from pvcomm.protocol.terminal_fault_sequence import TerminalFaultSequence
from pvcomm.scenario.longrun_faults import LongRunFaultController, maintenance_admitted


@pytest.mark.parametrize("admitted", [None, False, True])
def test_associated_maintenance_requires_same_event_admission(
    tmp_path: Path, admitted: bool | None
) -> None:
    folder = tmp_path / "truth/longrun/events/f018"
    folder.mkdir(parents=True)
    (folder.parent.parent / "effective.json").write_text(
        json.dumps(dict(events=[dict(fault=dict(event_id="f018"), maintenance_id="f018_maint")]))
    )
    if admitted is not None:
        (folder / "admission.json").write_text(
            json.dumps(dict(fault_event_id="f018", admitted=admitted))
        )
    assert maintenance_admitted(tmp_path, "f018_maint") is (admitted is True)
    assert maintenance_admitted(tmp_path, "ordinary_maintenance")


def plan(code: str) -> LongRunConfig:
    scene = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())
    scene.update(schema_version="0.4-scenario.3", business_schedule=[], maintenance_windows=[])
    scene["simulation"]["protocol"].update(duration_s=10002, warmup_s=2, interruption=None)
    events = []
    for index, start in enumerate((100, 900)):
        fault = dict(
            event_id=f"repeat{index}",
            fault_type=code,
            start_s=start,
            duration_s=60 if code == "A01" else 24,
            scope=dict(kind="station", station_ids=["PV01"]),
        )
        if code == "A04":
            fault["missing_cycles"] = 12
        events.append(
            dict(
                fault=fault, profile="coverage", reserved_start_s=start, reserved_end_s=start + 100
            )
        )
    return LongRunConfig.model_validate(
        dict(
            schema_version="1.1-longrun.1",
            purpose="longrun_development",
            dataset="engineering",
            split="development",
            effective_duration_s=10000,
            background=scene,
            events=events,
        )
    )


def test_all_station_delay_segments_are_internal_and_independently_addressed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = plan("A01").background.simulation
    network = RegionalNetwork(config, prebuild_station_delays=True)
    commands = []

    def run(*args: str) -> str:
        commands.append(args)
        return "[]"

    monkeypatch.setattr(network, "_run", run)
    for index, station in enumerate(config.protocol.stations):
        network._connect(
            (network.regions[station.region_id], f"access{index + 1}"),
            (network.rtus[index], "p1"),
            station.access_link,
            "station",
            station.station_id,
        )
    assert len(network.delay_segments) == 3
    assert len(network.shaped) == 6
    for segment, station in zip(network.delay_segments, config.protocol.stations, strict=True):
        scope = StationScope(kind="station", station_ids=(station.station_id,))
        assert network.delay_ports(scope, "rtu_to_master") == ((segment["namespace"], "left"),)
        assert network.delay_ports(scope, "master_to_rtu") == ((segment["namespace"], "right"),)
    missing = StationScope(kind="station", station_ids=("PV99",))
    with pytest.raises(RuntimeError, match="no owned interior"):
        network.delay_ports(missing, "rtu_to_master")


def test_repeated_terminal_faults_have_independent_control_and_restore_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = plan("A04")
    now = [1]
    (tmp_path / "scene.json").write_text(json.dumps(dict(start_mono_ns=1)))
    monkeypatch.setattr("pvcomm.protocol.terminal_faults.time.monotonic_ns", lambda: now[0])
    records: list[tuple[str, dict[str, object]]] = []
    masks = []

    def mask(value: frozenset[int]) -> list[int]:
        masks.append(value)
        return sorted({1001, 1002, 1006, 3001} - value)

    runtime = TerminalFaultSequence(
        tmp_path,
        "PV01",
        config,
        2,
        lambda kind, row: records.append((kind, row)),
        threading.Event(),
    )
    runtime.bind(mask)
    for event in config.events:
        directory = tmp_path / "truth/longrun/events" / event.fault.event_id
        directory.mkdir(parents=True)
        (directory / "admission.json").write_text(
            json.dumps(
                dict(
                    fault_event_id=event.fault.event_id,
                    admitted=True,
                )
            )
        )
        now[0] = 1 + event.fault.start_s * 10**9
        runtime.step()
        assert runtime.current is not None
        assert runtime.current.suppressed == {1001, 1002}
        now[0] += 25 * 10**9
        runtime.step()
        state = json.loads((directory / "PV01.state.json").read_bytes())
        assert state["phase"] == "restored"
        assert state["fault_event_id"] == event.fault.event_id
        # An old restore request remains in the first event directory only.
        (directory / "control.json").write_text(
            json.dumps(
                dict(
                    restore=True,
                    fault_event_id=event.fault.event_id,
                )
            )
        )
    applied = [row["fault_event_id"] for kind, row in records if kind == "terminal_fault_applied"]
    assert applied == ["repeat0", "repeat1"]
    assert masks[-1] == frozenset()
    assert not (tmp_path / "truth/fault").exists()


@pytest.mark.parametrize("recovered", [True, False])
@pytest.mark.parametrize("old_setpoint_feedback", [True, False])
@pytest.mark.parametrize("unresolved_command", [True, False])
def test_next_fault_is_skipped_without_actual_business_recovery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    recovered: bool,
    old_setpoint_feedback: bool,
    unresolved_command: bool,
) -> None:
    config = plan("A01")
    now = [99 * 10**9 + 1]
    (tmp_path / "scene.json").write_text(json.dumps(dict(start_mono_ns=1)))
    monkeypatch.setattr("pvcomm.scenario.longrun_faults.time.monotonic_ns", lambda: now[0])

    class Controller:
        def __init__(self, root: Path, config: Any, *args: Any, **kwargs: Any) -> None:
            self.config = config
            self.finished = False
            self.finished_mono_ns: int | None = None

        def step(self) -> None:
            if now[0] > 200 * 10**9:
                self.finished = True
                self.finished_mono_ns = 200 * 10**9

        def close(self) -> None:
            pass

    monkeypatch.setattr("pvcomm.scenario.longrun_faults.LinkFaultController", Controller)
    supervisor = LongRunFaultController(
        tmp_path,
        config,
        RegionalNetwork(config.background.simulation),
        ClockOrigin(10**12, 1, 0),
    )
    supervisor.step()
    assert supervisor.results["repeat0"]["admitted"]
    evidence = tmp_path / "observed/master_events_master.jsonl"
    evidence.parent.mkdir()
    rows: list[dict[str, Any]] = [
        dict(event_type="master_connection_state", station_id="PV01", state="OPEN")
    ]
    if recovered:
        rows.extend(
            dict(
                event_type="master_observed_point",
                station_id="PV01",
                ioa=ioa,
                quality_valid=True,
                ts_mono_ns=(210 if old_setpoint_feedback and ioa == 1006 else 898) * 10**9,
            )
            for ioa in (1001, 1006)
        )
    if unresolved_command:
        rows.append(dict(event_type="master_command_sent", station_id="PV01", task_id="pending"))
    evidence.write_text("".join(json.dumps(row) + "\n" for row in rows))
    now[0] = 899 * 10**9 + 1
    supervisor.step()
    allowed = recovered and not unresolved_command
    assert supervisor.results["repeat1"]["admitted"] is allowed
    assert len(supervisor.controllers) == (2 if allowed else 1)
    supervisor.close()
    assert (tmp_path / "truth/longrun/execution.json").exists()
