"""V2 point-local reporting. All decision rows belong to the terminal Oracle."""

import math
import struct
import time
from collections.abc import Callable
from typing import Any

from pydantic import Field

from pvcomm.config.lab import V01Contract


class ReportingPolicy(V01Contract):
    deadbands: dict[int, float] = Field(min_length=1)
    baseline_update_on_periodic: bool = False
    baseline_update_on_gi: bool = False


class PointReports:
    def __init__(
        self,
        station: str,
        policy: ReportingPolicy,
        evidence: Callable[[dict[str, Any]], None],
        *,
        discard_after_enqueue: Callable[[int], bool] | None = None,
    ) -> None:
        if any(v < 0 or k <= 0 for k, v in policy.deadbands.items()):
            raise ValueError("invalid point deadband")
        self.station = station
        self.policy = policy
        self.evidence = evidence
        self.discard_after_enqueue = discard_after_enqueue
        self.pending: dict[int, tuple[int, float]] = {}
        self.baselines: dict[int, float] = {}

    def sample(
        self,
        ioa: int,
        value: float,
        available_kw: float,
        round_id: int | None,
        transmit: Callable[[int], bool] | None,
    ) -> None:
        if not math.isfinite(value) or not math.isfinite(available_kw):
            raise ValueError("invalid terminal sample")
        before = self.baselines.setdefault(ioa, value)
        triggered = abs(value - before) > self.policy.deadbands[ioa]
        # Both decisions use the same pre-sample baseline, including in ablations.
        if round_id is not None:
            self._send(ioa, value, available_kw, 1, round_id, transmit)
        if triggered:
            self._send(ioa, value, available_kw, 3, None, transmit)
        elif round_id is None:
            self._record(ioa, value, available_kw, None, None, None, "not_triggered")

    def _send(
        self,
        ioa: int,
        value: float,
        available_kw: float,
        cot: int,
        round_id: int | None,
        transmit: Callable[[int], bool] | None,
    ) -> None:
        if transmit is None:
            self._record(ioa, value, available_kw, cot, round_id, None, "suppressed")
            return
        generated = time.monotonic_ns()
        # Explicit RTU application send buffer, upstream of c104. A committed
        # submission advances the local baseline even if the queue drops it.
        if cot == 3 and self.discard_after_enqueue and self.discard_after_enqueue(ioa):
            self.pending[ioa] = (generated, value)
            self._record(ioa, value, available_kw, cot, round_id, generated, "rtu_buffer_discard")
            self.pending.pop(ioa)
            return
        try:
            success = transmit(cot)
        except Exception:
            self._record(ioa, value, available_kw, cot, round_id, generated, "local_failed")
            raise
        self._record(
            ioa,
            value,
            available_kw,
            cot,
            round_id,
            generated,
            "sent_attempt" if success else "local_failed",
        )

    def gi_submitted(
        self, ioa: int, value: float, available_kw: float, generated_ns: int | None
    ) -> None:
        # Stack-managed GI is evidenced only by the actual server raw send callback.
        self._record(ioa, value, available_kw, 20, None, generated_ns, "sent_attempt")

    def _record(
        self,
        ioa: int,
        value: float,
        available_kw: float,
        cot: int | None,
        round_id: int | None,
        generated_ns: int | None,
        status: str,
    ) -> None:
        previous = self.baselines.get(ioa, value)
        update = (
            cot == 3
            or (cot == 1 and self.policy.baseline_update_on_periodic)
            or (cot == 20 and self.policy.baseline_update_on_gi)
        )
        if status in ("sent_attempt", "rtu_buffer_discard") and update:
            self.baselines[ioa] = value
        self.evidence(
            dict(
                station_id=self.station,
                ioa=ioa,
                cot=cot,
                baseline_before=previous,
                baseline_after=self.baselines[ioa],
                sample=value,
                g_k_mono_ns=generated_ns,
                true_round_id=round_id,
                send_status=status,
                p_avail_kw=available_kw,
                recorded_mono_ns=time.monotonic_ns(),
            )
        )


def measurement_objects(frame: bytes) -> list[tuple[int, float, int]]:
    # Pinned M_SP_NA_1 and M_ME_NC_1 profile, including SQ addressing.
    if frame[6] not in (1, 13):
        return []
    sequential = bool(frame[7] & 128)
    count = frame[7] & 127
    size = 5 if frame[6] == 13 else 1
    if not count or len(frame) != 12 + count * size + (3 if sequential else 3 * count):
        raise ValueError("invalid measurement object count")
    offset = 12
    objects = []
    ioa = 0
    for index in range(frame[7] & 127):
        if not index or not sequential:
            ioa = int.from_bytes(frame[offset : offset + 3], "little")
            offset += 3
        else:
            ioa += 1
        if frame[6] == 13:
            value = struct.unpack_from("<f", frame, offset)[0]
            offset += 4
            quality = frame[offset]
        else:
            value = float(frame[offset] & 1)
            quality = frame[offset] & 0xF0
        objects.append((ioa, value, quality))
        offset += 1
    if offset != len(frame):
        raise ValueError("invalid measurement object length")
    return objects
