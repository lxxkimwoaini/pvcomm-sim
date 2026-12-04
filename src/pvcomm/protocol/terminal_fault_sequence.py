"""RTU-only sequence of admitted, isolated instances of existing fault mechanisms."""

import json
import threading
from collections.abc import Callable
from pathlib import Path

from pvcomm.config.faults import TerminalFault
from pvcomm.config.longrun import LongRunConfig
from pvcomm.protocol.terminal_faults import TerminalFaultRuntime


class TerminalFaultSequence:
    def __init__(
        self,
        root: Path,
        station_id: str,
        plan: LongRunConfig,
        period_s: int,
        record: Callable[[str, dict[str, object]], None],
        stop: threading.Event,
    ) -> None:
        self.root, self.station_id, self.period_s = root, station_id, period_s
        self.record, self.stop = record, stop
        self.events = [
            event
            for event in plan.events
            if isinstance(event.fault, TerminalFault)
            and station_id in plan.single_event(event).target_stations()
        ]
        self.index = 0
        self.current: TerminalFaultRuntime | None = None
        self.mask: Callable[[frozenset[int]], list[int]] | None = None
        self.closed = False

    def bind(self, mask: Callable[[frozenset[int]], list[int]]) -> None:
        if self.mask is not None:
            raise RuntimeError("fault sequence callbacks already bound")
        self.mask = mask

    def step(self) -> None:
        if self.closed:
            return
        if self.current is not None:
            self.current.step()
            if not self.current.settled:
                return
            self.current = None
            self.index += 1
        while self.index < len(self.events):
            event = self.events[self.index]
            directory = self.root / "truth/longrun/events" / event.fault.event_id
            admission = directory / "admission.json"
            if not admission.exists():
                return
            state = json.loads(admission.read_bytes())
            if state["fault_event_id"] != event.fault.event_id:
                raise ValueError("cross-event terminal admission")
            if not state["admitted"]:
                self.index += 1
                continue
            assert isinstance(event.fault, TerminalFault) and self.mask is not None
            self.current = TerminalFaultRuntime(
                self.root,
                self.station_id,
                event.fault,
                self.period_s,
                self.record,
                self.stop,
                evidence_directory=directory,
            )
            self.current.bind(self.mask)
            self.current.step()
            return

    def accepted(self) -> None:
        if self.current is not None:
            self.current.accepted()

    def defer_response(self, complete: Callable[[], None]) -> bool:
        return self.current.defer_response(complete) if self.current is not None else False

    def restore(self, reason: str) -> None:
        self.closed = True
        if self.current is not None:
            self.current.restore(reason)
