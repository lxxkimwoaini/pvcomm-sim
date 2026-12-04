"""Sequential event admission with independent evidence and recovery interlocks."""

import json
import time
from pathlib import Path
from typing import Any

from pvcomm.clock import ClockOrigin, SceneClock
from pvcomm.config.faults import LinkDelay, TerminalFault
from pvcomm.config.longrun import LongRunConfig, LongRunEvent
from pvcomm.network.regional import RegionalNetwork
from pvcomm.scenario.delay_fault import DelayFaultController
from pvcomm.scenario.link_fault import LinkFaultController
from pvcomm.scenario.terminal_fault import TerminalFaultController


def maintenance_admitted(root: Path, maintenance_id: str) -> bool:
    """Associated A08 maintenance shares admission; ordinary maintenance stays independent."""
    path = root / "truth/longrun/effective.json"
    if not path.exists():
        return True
    plan = json.loads(path.read_bytes())
    associated = [e for e in plan["events"] if e.get("maintenance_id") == maintenance_id]
    if not associated:
        return True
    for event in associated:
        admission = root / "truth/longrun/events" / event["fault"]["event_id"] / "admission.json"
        if not admission.exists():
            return False
        row = json.loads(admission.read_bytes())
        if (
            row.get("fault_event_id") != event["fault"]["event_id"]
            or row.get("admitted") is not True
        ):
            return False
    return True


class LongRunFaultController:
    def __init__(
        self,
        root: Path,
        plan: LongRunConfig,
        network: RegionalNetwork,
        origin: ClockOrigin,
    ) -> None:
        self.root, self.plan, self.network, self.origin = root, plan, network, origin
        self.clock = SceneClock(root / "scene.json")
        self.index = 0
        self.controllers: list[LinkFaultController] = []
        self.active: LinkFaultController | None = None
        self.previous: LinkFaultController | None = None
        self.offset = 0
        self.latest: dict[tuple[str, int], int] = {}
        self.connections: dict[str, str] = {}
        self.pending_commands: dict[str, str] = {}
        self.ambiguous_commands: set[str] = set()
        self.results: dict[str, dict[str, Any]] = {}

    def _read_recovery(self) -> None:
        path = self.root / "observed/master_events_master.jsonl"
        if not path.exists():
            return
        with path.open("rb") as stream:
            stream.seek(self.offset)
            while True:
                before = stream.tell()
                line = stream.readline(1024 * 1024 + 1)
                if len(line) > 1024 * 1024:
                    raise ValueError("oversized master recovery evidence record")
                if not line or not line.endswith(b"\n"):
                    self.offset = before
                    break
                row = json.loads(line)
                station = row.get("station_id")
                if row["event_type"] == "master_connection_state":
                    self.connections[station] = row["state"]
                    if row["state"] not in ("OPEN", "OPEN_MUTED"):
                        self.latest = {
                            key: stamp for key, stamp in self.latest.items() if key[0] != station
                        }
                        self.pending_commands.pop(station, None)
                        self.ambiguous_commands.discard(station)
                elif row["event_type"] == "master_observed_point":
                    key = (station, int(row["ioa"]))
                    if row.get("quality_valid"):
                        self.latest[key] = int(row["ts_mono_ns"])
                    else:
                        self.latest.pop(key, None)
                elif row["event_type"] == "master_command_sent":
                    if station in self.pending_commands:
                        self.ambiguous_commands.add(station)
                    self.pending_commands[station] = row["task_id"]
                elif row["event_type"] == "master_command_confirmation":
                    if row.get("matched") is True and self.pending_commands.get(station) == row.get(
                        "task_id"
                    ):
                        self.pending_commands.pop(station, None)
                    elif station in self.pending_commands:
                        self.ambiguous_commands.add(station)
                elif (
                    row["event_type"] == "master_command_response"
                    and row.get("outcome") == "ambiguous_confirmation"
                ):
                    self.ambiguous_commands.add(station)

    def _recovered(self) -> bool:
        previous = self.previous
        if previous is None:
            return True
        if not previous.finished or previous.finished_mono_ns is None:
            return False
        for station in previous.config.target_stations():
            if self.connections.get(station) not in ("OPEN", "OPEN_MUTED"):
                return False
            if station in self.pending_commands or station in self.ambiguous_commands:
                return False
            for ioa in (1001, 1006):
                stamp = self.latest.get((station, ioa), 0)
                period = next(
                    s.telemetry_period_s
                    for s in self.plan.background.simulation.protocol.stations
                    if s.station_id == station
                )
                if (
                    stamp <= previous.finished_mono_ns
                    # IOA1006 is spontaneous/GI feedback, not periodic. Once
                    # post-restore feedback arrived, elapsed quiet time does
                    # not undo recovery. IOA1001 still needs fresh telemetry.
                    or ioa == 1001
                    and time.monotonic_ns() - stamp > (2 * period + 1) * 10**9
                ):
                    return False
        return True

    def _admit(self, event: LongRunEvent, now: int, elapsed: float) -> None:
        admitted = self.active is None and self._recovered()
        reason = "previous_business_not_recovered" if not admitted else "admitted"
        if elapsed >= event.fault.start_s:
            admitted, reason = False, "scheduler_missed_activation"
        directory = self.root / "truth/longrun/events" / event.fault.event_id
        directory.mkdir(parents=True, exist_ok=False)
        result = dict(
            fault_event_id=event.fault.event_id,
            admitted=admitted,
            reason=reason,
            ts_mono_ns=now,
            ts_event_utc_ns=self.origin.utc_ns(now),
        )
        self.results[event.fault.event_id] = result
        if admitted:
            config = self.plan.single_event(event)
            kind = (
                DelayFaultController
                if isinstance(event.fault, LinkDelay)
                else TerminalFaultController
                if isinstance(event.fault, TerminalFault)
                else LinkFaultController
            )
            controller = kind(
                self.root,
                config,
                self.network,
                self.origin,
                evidence_directory=directory,
            )
            self.controllers.append(controller)
            self.active = self.previous = controller
        stage = directory / "admission.tmp"
        stage.write_text(json.dumps(result) + "\n", encoding="utf-8")
        stage.replace(directory / "admission.json")

    def step(self) -> None:
        if not self.clock.path.exists():
            return
        now = time.monotonic_ns()
        elapsed = self.clock.elapsed(now)
        self._read_recovery()
        if self.active is not None:
            self.active.step()
            if self.active.finished:
                self.active = None
        while self.index < len(self.plan.events):
            event = self.plan.events[self.index]
            # Decide before a matching A08 maintenance begins. Admission never
            # moves the frozen activation time or initializes another system.
            if elapsed < event.reserved_start_s - 1:
                break
            self._admit(event, now, elapsed)
            self.index += 1

    def close(self) -> None:
        failures = []
        for controller in reversed(self.controllers):
            try:
                controller.close()
            except Exception as exc:
                failures.append(f"{controller.config.fault.event_id}: {exc}")
        remaining = [e.fault.event_id for e in self.plan.events[self.index :]]
        (self.root / "truth/longrun/execution.json").write_text(
            json.dumps(
                dict(events=self.results, not_reached=remaining, cleanup_errors=failures), indent=2
            )
            + "\n",
            encoding="utf-8",
        )
        if failures:
            raise RuntimeError("; ".join(failures))
