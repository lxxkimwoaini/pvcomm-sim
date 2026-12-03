"""Offline V1.1 station state chain; never an online observation or actuator.

Callers supply each second's availability from the accepted physical model.
This module neither reads labels nor predicts whether an actual run will pass.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from pvcomm.config.multisite import SiteConfig
from pvcomm.config.power import DeviceConfig
from pvcomm.power.device import Inverter


@dataclass(frozen=True)
class PlannedCommand:
    schedule_id: str
    target_kw: float
    sent_s: int
    accept_s: int
    feedback_suppressed_until_s: int | None
    transaction_reserved_until_s: int


class StationStateChain:
    """One continuous expected device history, including pending acceptance.

    Communication maintenance and missing feedback do not disable the device.
    Only explicit local device operations change ``enabled``. Every command is
    retained by the caller as a snapshot; the chain itself has bounded state.
    """

    def __init__(self, device: DeviceConfig, site: SiteConfig, available_kw: float) -> None:
        if device.station_id != site.station_id or device.rated_kw != site.capacity_kw:
            raise ValueError("planning device and protocol station disagree")
        self.site = site
        self.inverter = Inverter(device, device.initial_setpoint_kw)
        self.inverter.actual_kw = min(self._availability(available_kw), device.initial_setpoint_kw)
        if not self.inverter.running:
            self.inverter.actual_kw = 0.0
        self.elapsed_s = 0
        self.available_kw = available_kw
        self.pending: PlannedCommand | None = None
        self.reserved_until_s = 0
        self.last_acceptance: dict[str, Any] | None = None

    def _availability(self, value: float) -> float:
        if not math.isfinite(value) or not 0 <= value <= self.inverter.config.rated_kw:
            raise ValueError("invalid physical availability for planning")
        return value

    def advance(self, elapsed_s: int, available_kw: float, *, enabled: bool | None = None) -> None:
        if type(elapsed_s) is not int or elapsed_s != self.elapsed_s + 1:
            raise ValueError("state chain requires consecutive one-second physical samples")
        self._availability(available_kw)
        if enabled is not None:
            self.inverter.config = self.inverter.config.model_copy(update={"enabled": enabled})
        # Match PhysicalStationState.accept: first account for the old target.
        self.inverter.advance(available_kw, elapsed_s)
        self.elapsed_s, self.available_kw = elapsed_s, available_kw
        if self.pending is not None and self.pending.accept_s == elapsed_s:
            command = self.pending
            accepted = self.inverter.accept(command.target_kw)
            self.last_acceptance = dict(
                schedule_id=command.schedule_id, at_s=elapsed_s, accepted=accepted
            )
            self.pending = None

    def snapshot(self) -> dict[str, Any]:
        inverter = self.inverter
        executable = (
            min(self.available_kw, inverter.accepted_setpoint_kw) if inverter.running else 0
        )
        delta = executable - inverter.actual_kw
        rate = inverter.config.ramp_up_kw_s if delta >= 0 else inverter.config.ramp_down_kw_s
        return dict(
            station_id=self.site.station_id,
            at_s=self.elapsed_s,
            accepted_target_kw=inverter.accepted_setpoint_kw,
            expected_actual_kw=inverter.actual_kw,
            available_kw=self.available_kw,
            executable_target_kw=executable,
            ramp_remaining_kw=delta,
            ramp_remaining_s=abs(delta) / rate,
            enabled=inverter.config.enabled,
            connected=inverter.config.connected,
            faulted=inverter.config.faulted,
            device_available=inverter.running,
            pending_command=asdict(self.pending) if self.pending is not None else None,
            transaction_reserved_until_s=self.reserved_until_s,
            last_acceptance=self.last_acceptance,
        )

    def assess(self, target_kw: float, *, a06: bool = False) -> dict[str, Any]:
        if not math.isfinite(target_kw):
            raise ValueError("planning target must be finite")
        site, inverter = self.site, self.inverter
        executable = min(target_kw, self.available_kw, site.capacity_kw)
        change = abs(inverter.actual_kw - executable)

        # Preserve the actual master's formula, and disclose its stale-observation
        # fallback separately. A forecast cannot guarantee fresh P0 observations.
        def deadline(distance: float) -> int:
            return math.ceil(
                max(
                    10.0, min(60.0, distance / site.ramp_kw_per_s + 2 * site.telemetry_period_s + 1)
                )
                * 1000
            )

        expected_ms = deadline(abs(target_kw - inverter.actual_kw))
        fallback_ms = deadline(max(target_kw, abs(site.capacity_kw - target_kw)))
        checks = dict(
            available_power=self.available_kw >= 0.30 * site.capacity_kw,
            power_change=change >= 0.20 * site.capacity_kw,
            target_bounds=0 <= target_kw <= site.capacity_kw,
            device_available=inverter.running,
            no_pending_command=self.pending is None and self.elapsed_s >= self.reserved_until_s,
            feedback_deadline=not a06 or max(expected_ms, fallback_ms) <= 50000,
        )
        return dict(
            passed=all(checks.values()),
            checks=checks,
            target_kw=target_kw,
            executable_target_kw=executable,
            expected_change_kw=change,
            expected_execution_deadline_ms=expected_ms,
            fallback_execution_deadline_ms=fallback_ms,
            before=self.snapshot(),
            scope="offline_forecast_not_runtime_evidence",
        )

    def propose_target(self, *, a06: bool = False) -> float | None:
        """Common candidate pool for normal and associated legal controls.

        Selection of time and random candidate belongs to the frozen planner.
        This deterministic helper only finds the largest feasible power change.
        """
        candidates = (0.0, self.available_kw)
        ordered = sorted(candidates, key=lambda t: abs(t - self.inverter.actual_kw), reverse=True)
        return next((target for target in ordered if self.assess(target, a06=a06)["passed"]), None)

    def submit(
        self,
        schedule_id: str,
        target_kw: float,
        *,
        acceptance_delay_s: int = 0,
        feedback_suppression_s: int = 0,
        reservation_s: int = 60,
    ) -> PlannedCommand:
        """Apply a planned legal command, including normal release commands.

        ``assess`` is a separate physical eligibility check. A legitimate
        release or repeated target still advances this chain even if its power
        change does not qualify for the required normal-control quota.
        """
        if not schedule_id or any(
            type(value) is not int or value < 0
            for value in (acceptance_delay_s, feedback_suppression_s, reservation_s)
        ):
            raise ValueError("invalid planned command identity or timing")
        if not math.isfinite(target_kw) or not 0 <= target_kw <= self.site.capacity_kw:
            raise ValueError("planned target is outside station capacity")
        if self.pending is not None or self.elapsed_s < self.reserved_until_s:
            raise ValueError("planned command overlaps an unresolved transaction")
        if not self.inverter.running:
            raise ValueError("legal command requires an available device")
        minimum = max(
            acceptance_delay_s + 3,
            acceptance_delay_s + feedback_suppression_s,
            acceptance_delay_s
            + math.ceil(self.assess(target_kw)["expected_execution_deadline_ms"] / 1000),
        )
        if reservation_s < minimum:
            raise ValueError("planned command lacks response, ramp or feedback reservation")
        acceptance = self.elapsed_s + acceptance_delay_s
        command = PlannedCommand(
            schedule_id,
            target_kw,
            self.elapsed_s,
            acceptance,
            acceptance + feedback_suppression_s if feedback_suppression_s else None,
            self.elapsed_s + reservation_s,
        )
        self.reserved_until_s = command.transaction_reserved_until_s
        if acceptance_delay_s:
            self.pending = command
        else:
            accepted = self.inverter.accept(target_kw)
            self.last_acceptance = dict(
                schedule_id=schedule_id, at_s=self.elapsed_s, accepted=accepted
            )
        return command
