"""Read-only matching of actual c104 raw ACT_CON observations.

Only the installed single-object C_SE_NC_1 profile is recognized. This decoder
never constructs or transmits packets. A timeout quarantines the station until
a genuinely closed/reopened session, since IEC 104 carries no application ID.
"""

import math
import struct
import threading
import time
from dataclasses import dataclass

from pvcomm.domain.command import CommandOutcome


@dataclass(frozen=True)
class Confirmation:
    common_address: int
    ioa: int
    target_kw: float
    positive: bool
    data_hex: str


def confirmations(data: bytes) -> list[Confirmation]:
    result = []
    offset = 0
    while offset < len(data):
        if len(data) - offset < 6 or data[offset] != 0x68:
            raise ValueError("incomplete c104 raw APDU callback")
        size = data[offset + 1] + 2
        frame = data[offset : offset + size]
        if size < 6 or len(frame) != size:
            raise ValueError("incomplete c104 raw APDU callback")
        offset += size
        if (
            len(frame) != 20
            or frame[2] & 1
            or frame[6] != 50
            or frame[7] != 1
            or frame[8] & 0x3F != 7
            or frame[8] & 0x80
            or frame[19] & 0x80  # select is not the installed direct-execute profile
        ):
            continue
        target = struct.unpack_from("<f", frame, 15)[0]
        if math.isfinite(target):
            result.append(
                Confirmation(
                    int.from_bytes(frame[10:12], "little"),
                    int.from_bytes(frame[12:15], "little"),
                    target,
                    not bool(frame[8] & 0x40),
                    frame.hex(),
                )
            )
    return result


@dataclass
class Pending:
    task_id: str
    ca: int
    target_kw: float
    start_ns: int
    deadline_ns: int
    epoch: int
    responses: list[bool]
    submitted: bool = False
    late_responses: int = 0
    ambiguous: bool = False


class ConfirmationTracker:
    def __init__(self, *, resolve_late: bool = False, max_inflight: int = 1) -> None:
        if max_inflight not in (1, 2) or (max_inflight > 1 and resolve_late):
            raise ValueError("overlap supports two commands without late quarantine resolution")
        self.max_inflight = max_inflight
        self.condition = threading.Condition()
        self.epochs: dict[str, int] = {}
        self.connected: dict[str, bool] = {}
        self.quarantined: set[str] = set()
        self.pending: dict[str, dict[str, Pending]] = {}
        self.expired: dict[str, Pending] = {}
        self.resolve_late = resolve_late
        self.consumed: dict[str, set[str]] = {}

    def state(self, station: str, state: str) -> None:
        with self.condition:
            if state.startswith("CLOSED"):
                self.connected[station] = False
            elif state in ("OPEN", "OPEN_MUTED") and not self.connected.get(station, False):
                self.epochs[station] = self.epochs.get(station, 0) + 1
                self.connected[station] = True
                self.quarantined.discard(station)
                self.expired.pop(station, None)
                self.consumed.pop(station, None)
            self.condition.notify_all()

    def begin(
        self, station: str, task: str, ca: int, target: float, start_ns: int, deadline_ns: int
    ) -> CommandOutcome | None:
        with self.condition:
            if not self.connected.get(station, False):
                return "connection_unavailable"
            if station in self.quarantined:
                return "session_quarantined"
            tasks = self.pending.setdefault(station, {})
            if len(tasks) >= self.max_inflight or task in tasks:
                raise RuntimeError("same-station command limit exceeded")
            tasks[task] = Pending(task, ca, target, start_ns, deadline_ns, self.epochs[station], [])
            return None

    def wait_for_submission(self, station: str) -> None:
        # A c104 point is mutable until the stack has copied it to the wire.
        with self.condition:
            if not self.condition.wait_for(
                lambda: all(p.submitted for p in self.pending.get(station, {}).values()),
                timeout=3,
            ):
                raise TimeoutError("previous command has no raw send evidence")

    def sent(self, station: str, data: bytes) -> None:
        if len(data) != 20 or data[6] != 50 or data[8] & 0x3F != 6:
            return
        if int.from_bytes(data[12:15], "little") != 3001:
            return
        with self.condition:
            for p in self.pending.get(station, {}).values():
                if (
                    not p.submitted
                    and p.epoch == self.epochs[station]
                    and p.ca == int.from_bytes(data[10:12], "little")
                    and struct.pack("<f", p.target_kw) == data[15:19]
                ):
                    p.submitted = True
                    self.condition.notify_all()
                    break

    def cancel(self, station: str, task: str) -> None:
        with self.condition:
            pending = self.pending[station].pop(task)
            if pending.epoch == self.epochs[station]:
                self.quarantined.add(station)
            if not self.pending[station]:
                del self.pending[station]
            self.condition.notify_all()

    def observe(self, station: str, item: Confirmation, now_ns: int) -> str | None:
        with self.condition:
            if not self.connected.get(station) or item.ioa != 3001:
                return None
            candidates = list(self.pending.get(station, {}).values())
            if not candidates and self.resolve_late and station in self.expired:
                candidates.append(self.expired[station])
            matching = [
                p
                for p in candidates
                if p.epoch == self.epochs[station]
                and item.common_address == p.ca
                and abs(item.target_kw - p.target_kw) <= 0.1
                and now_ns >= p.start_ns
            ]
            if not matching:
                return None
            if len(matching) > 1:
                for candidate in matching:
                    candidate.ambiguous = True
                self.quarantined.add(station)
                self.condition.notify_all()
                return None
            pending = matching[0]
            if self.resolve_late:
                consumed = self.consumed.setdefault(station, set())
                if item.data_hex in consumed or len(consumed) >= 4096:
                    # A repeated byte-identical response cannot establish a new
                    # command's identity, including APCI sequence reuse after wrap.
                    pending.ambiguous = True
                    self.quarantined.add(station)
                    self.condition.notify_all()
                    return None
                consumed.add(item.data_hex)
            if now_ns >= pending.deadline_ns:
                if (
                    not self.resolve_late
                    or pending.responses
                    or pending.late_responses
                    or pending.ambiguous
                ):
                    return None
                # Only the sole outstanding old transaction can own this reply.
                # It stays a timeout; receipt merely resolves session quarantine.
                pending.late_responses += 1
                self.expired.pop(station, None)
                self.quarantined.discard(station)
                return pending.task_id
            pending.responses.append(item.positive)
            self.condition.notify_all()
            return pending.task_id

    def finish(self, station: str, task: str | None = None) -> tuple[CommandOutcome, bool | None]:
        with self.condition:
            tasks = self.pending[station]
            if task is None:
                if len(tasks) != 1:
                    raise ValueError("task ID required for overlapping commands")
                task = next(iter(tasks))
            pending = tasks[task]
            remaining = max(0.0, (pending.deadline_ns - time.monotonic_ns()) / 1e9)
            self.condition.wait_for(
                lambda: (
                    bool(pending.responses)
                    or pending.ambiguous
                    or not self.connected.get(station)
                    or self.epochs[station] != pending.epoch
                ),
                timeout=remaining,
            )
            del tasks[task]
            if not tasks:
                del self.pending[station]
            self.condition.notify_all()
            # A completion belongs to the session in which the command began.
            # Reconnection has already cleared the new session's quarantine.
            if self.epochs[station] != pending.epoch:
                return "connection_lost", None
            if len(pending.responses) == 1 and not pending.ambiguous:
                positive = pending.responses[0]
                return ("accepted" if positive else "negative_confirmation"), positive
            self.quarantined.add(station)
            if pending.responses or pending.ambiguous:
                return "ambiguous_confirmation", None
            if not self.connected.get(station) or self.epochs[station] != pending.epoch:
                return "connection_lost", None
            if self.resolve_late:
                if pending.late_responses == 1:
                    self.quarantined.discard(station)
                else:
                    self.expired[station] = pending
            # A close after send does not establish delivery/rejection. The
            # sent transaction remains without an effective confirmation.
            return "confirmation_timeout", None
