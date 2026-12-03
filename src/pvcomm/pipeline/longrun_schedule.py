"""Deterministic draft schedules using a common physical candidate pool.

Nothing in this module starts a worker or freezes a production authorization.
Availability is the accepted model's full one-second forecast, never a label.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

from pvcomm.business.planning import StationStateChain
from pvcomm.config.longrun import LongRunConfig
from pvcomm.pipeline.longrun_plan_audit import FAULTS, STATIONS, overlap


@dataclass(frozen=True)
class EventRequest:
    station_id: str
    fault_type: str
    profile: str
    day: int


def allocate_requests(seed: int) -> dict[str, list[EventRequest]]:
    """Fix the 4/1/2 and B quotas before seeing physical or observed outcomes."""
    rng = random.Random(seed)
    result: dict[str, list[EventRequest]] = {f"A{i}": [] for i in range(1, 8)}
    result["B"] = []
    for station in STATIONS:
        for code in FAULTS:
            for day in rng.sample(range(1, 5), 3):
                result[f"A{day}"].append(EventRequest(station, code, "coverage", 0))
            for day in (5, 6, 7):
                result[f"A{day}"].append(EventRequest(station, code, "coverage", 0))
            for day in rng.sample(range(7), 6):
                # B has no per-day injection quota. Daylight controls use
                # its full continuous physical candidate pool before freeze.
                result["B"].append(
                    EventRequest(
                        station, code, "coverage", -1 if code in ("A02", "A05", "A06") else day
                    )
                )
        for code in ("A02", "A05"):
            for days in (range(1, 5), range(5, 6), range(6, 8)):
                result[f"A{rng.choice(days)}"].append(EventRequest(station, code, "degradation", 0))
            for _day in rng.sample(range(7), 3):
                result["B"].append(EventRequest(station, code, "degradation", -1))
    return result


class ScheduleCapacityError(ValueError):
    def __init__(self, reason: str, draft: dict[str, Any]) -> None:
        super().__init__(reason)
        self.draft = draft


class DraftScheduler:
    def __init__(
        self,
        base: LongRunConfig,
        availability: Mapping[str, Sequence[float]],
    ) -> None:
        if base.events or base.background.business_schedule or base.background.maintenance_windows:
            raise ValueError("draft scheduler requires an empty explicit base timeline")
        if base.background.simulation.device_operations:
            raise ValueError("draft scheduler owns the explicit normal operation timeline")
        self.base = base
        self.raw = base.model_dump(mode="json")
        self.rng = random.Random(base.background.simulation.protocol.seed)
        self.values = availability
        self.duration = base.background.simulation.protocol.duration_s
        self.prefix = base.background.simulation.protocol.run_id
        if set(availability) != set(STATIONS) or any(
            len(v) != self.duration for v in availability.values()
        ):
            raise ValueError("complete one-second forecast for all three stations required")
        self.events: list[dict[str, Any]] = []
        self.tasks: list[dict[str, Any]] = []
        self.maintenance: list[dict[str, Any]] = []
        self.operations: list[dict[str, Any]] = []
        self.busy: dict[str, list[tuple[int, int]]] = {s: [] for s in STATIONS}
        self.candidates: dict[int, list[int]] = {}
        for day in range(base.effective_duration_s // 86400):
            left = base.background.simulation.protocol.warmup_s + day * 86400
            # The same randomized seconds and minutes serve fault and normal tasks.
            pool = [s + self.rng.randrange(60) for s in range(left + 180, left + 86400 - 360, 60)]
            self.rng.shuffle(pool)
            self.candidates[day] = pool
        self.global_candidates = [second for pool in self.candidates.values() for second in pool]
        self.rng.shuffle(self.global_candidates)

    def fail(self, reason: str) -> NoReturn:
        self.raw["events"] = sorted(self.events, key=lambda e: e["reserved_start_s"])
        self.raw["background"].update(
            business_schedule=sorted(self.tasks, key=lambda t: t["at_s"]),
            maintenance_windows=self.maintenance,
        )
        self.raw["background"]["simulation"]["device_operations"] = self.operations
        raise ScheduleCapacityError(reason, self.raw)

    def fault_free(self, interval: tuple[int, int]) -> bool:
        return not any(
            overlap(interval, (e["reserved_start_s"], e["reserved_end_s"])) for e in self.events
        )

    def free(self, station: str, interval: tuple[int, int]) -> bool:
        return self.fault_free(interval) and not any(
            overlap(interval, w) for w in self.busy[station]
        )

    def add_task(self, station: str, second: int, identity: str, *, kind: str = "setpoint") -> None:
        task: dict[str, Any] = dict(
            kind=kind, schedule_id=identity, at_s=second, station_ids=[station]
        )
        if kind == "setpoint":
            task["targets_kw"] = {station: 0.0}  # Filled from the complete state chain below.
        self.tasks.append(task)
        self.busy[station].append((second, second + 60))

    def add_event(self, request: EventRequest, index: int) -> None:
        station, code, profile, day = (
            request.station_id,
            request.fault_type,
            request.profile,
            request.day,
        )
        if (
            station not in STATIONS
            or code not in FAULTS
            or profile not in ("coverage", "degradation")
        ):
            raise ValueError("unknown requested frozen combination")
        if profile == "degradation" and code not in ("A02", "A05"):
            raise ValueError("only A02/A05 have frozen degradation controls")
        site = next(
            s for s in self.base.background.simulation.protocol.stations if s.station_id == station
        )
        linked = code in ("A02", "A05", "A06")
        delay = self.rng.randint(5, 10)
        maintenance_s = self.rng.choice((20, 30, 60))
        duration = {
            "A01": 60,
            "A02": 30,
            "A04": 12 * site.telemetry_period_s,
            "A05": 30,
            "A06": 60,
            "A08": 75,
        }[code]
        pool = self.global_candidates if day == -1 else self.candidates[day]
        for candidate in pool:
            start = candidate - delay if linked else candidate
            reserved_start = start - maintenance_s if code == "A08" else start
            recovery_at = max(start + duration, candidate + 60 if linked else start) + 30
            reserved_end = recovery_at + 90
            if any(
                overlap(
                    (reserved_start - 600, reserved_end + 600),
                    (e["reserved_start_s"], e["reserved_end_s"]),
                )
                for e in self.events
            ):
                continue
            if linked and self.values[station][candidate] < 0.30 * site.capacity_kw:
                continue
            identity = f"{self.prefix}_f{index:03d}"
            fault = dict(
                event_id=identity,
                fault_type=code,
                start_s=start,
                duration_s=duration,
                scope=dict(kind="station", station_ids=[station]),
            )
            if code == "A02":
                fault.update(
                    additional_delay_ms=1000 if profile == "degradation" else 3000,
                    direction="rtu_to_master",
                )
            if code == "A04":
                fault["missing_cycles"] = 12
            if code == "A05":
                fault["response_delay_s"] = 2 if profile == "degradation" else 15
            if code == "A06":
                fault["feedback_duration_s"] = 60
            if code == "A08":
                fault["recovery_cycles"] = 5
            event = dict(
                fault=fault,
                profile=profile,
                reserved_start_s=reserved_start,
                reserved_end_s=reserved_end,
            )
            if linked:
                event["associated_schedule_id"] = identity + "_cmd"
                self.add_task(station, candidate, identity + "_cmd")
            if code == "A08":
                event["maintenance_id"] = identity + "_maint"
                self.maintenance.append(
                    dict(
                        maintenance_id=identity + "_maint",
                        scope="stations",
                        station_ids=[station],
                        start_s=reserved_start,
                        duration_s=maintenance_s,
                    )
                )
                self.busy[station].append((reserved_start, start + 15))
            self.add_task(station, recovery_at, identity + "_gi", kind="interrogation")
            self.events.append(event)
            return
        self.fail(f"no separated physical slot for {request}")

    def add_normal_maintenance(self, station: str, day: int, index: int) -> None:
        duration = self.rng.choice((20, 30, 60))
        for second in self.candidates[day]:
            interval = (second, second + duration + 90)
            if not self.free(station, interval):
                continue
            identity = f"{self.prefix}_m{station[-1]}_{day}_{index}"
            self.maintenance.append(
                dict(
                    maintenance_id=identity,
                    scope="stations",
                    station_ids=[station],
                    start_s=second,
                    duration_s=duration,
                )
            )
            self.busy[station].append((second, second + duration + 15))
            self.add_task(station, second + duration + 30, identity + "_gi", kind="interrogation")
            return
        self.fail(f"no normal maintenance slot for {station}/day{day}")

    def add_normal_control(
        self, station: str, day: int, index: int, *, rejection: bool = False
    ) -> None:
        site = next(
            s for s in self.base.background.simulation.protocol.stations if s.station_id == station
        )
        for second in self.candidates[day]:
            interval = (second - 5, second + 65)
            if not self.free(station, interval):
                continue
            if not rejection and self.values[station][second] < 0.30 * site.capacity_kw:
                continue
            identity = f"{self.prefix}_n{station[-1]}_{day}_{index}"
            self.add_task(station, second, identity)
            if rejection:
                self.operations.extend(
                    dict(station_id=station, at_s=at, enabled=enabled)
                    for at, enabled in ((second - 5, False), (second + 20, True))
                )
                self.busy[station].append(interval)
            return
        self.fail(f"no normal control slot for {station}/day{day}")

    def fill_targets(self) -> None:
        associated = {e.get("associated_schedule_id"): e for e in self.events}
        simulation = self.base.background.simulation
        for station, device, site in zip(
            STATIONS, simulation.devices, simulation.protocol.stations, strict=True
        ):
            chain = StationStateChain(device, site, self.values[station][0])
            tasks = {
                t["at_s"]: t
                for t in self.tasks
                if t["kind"] == "setpoint" and station in t["station_ids"]
            }
            operations = {
                o["at_s"]: o["enabled"] for o in self.operations if o["station_id"] == station
            }
            for second in range(1, self.duration):
                chain.advance(second, self.values[station][second], enabled=operations.get(second))
                task = tasks.get(second)
                if task is None:
                    continue
                event = associated.get(task["schedule_id"])
                if not chain.inverter.running:
                    task["targets_kw"][station] = 0.0
                    continue
                target = chain.propose_target(
                    a06=bool(event and event["fault"]["fault_type"] == "A06")
                )
                if target is None:
                    self.fail(
                        f"state chain has no qualifying target: {task['schedule_id']} "
                        f"at {second}; {chain.snapshot()}"
                    )
                task["targets_kw"][station] = target
                chain.submit(
                    task["schedule_id"],
                    target,
                    acceptance_delay_s=int(event["fault"].get("response_delay_s", 0))
                    if event
                    else 0,
                    feedback_suppression_s=60
                    if event and event["fault"]["fault_type"] == "A06"
                    else 0,
                )

    def build(self, requests: list[EventRequest]) -> LongRunConfig:
        ordered = list(requests)
        self.rng.shuffle(ordered)
        ordered.sort(key=lambda r: r.fault_type not in ("A02", "A05", "A06"))
        for index, request in enumerate(ordered):
            self.add_event(request, index)
        task_times = {t["schedule_id"]: t["at_s"] for t in self.tasks}
        warmup = self.base.background.simulation.protocol.warmup_s
        associated = Counter(
            (
                e["fault"]["scope"]["station_ids"][0],
                (task_times[e["associated_schedule_id"]] - warmup) // 86400,
            )
            for e in self.events
            if e.get("associated_schedule_id")
        )
        recoveries = Counter((r.station_id, r.day) for r in requests if r.fault_type == "A08")
        for day in self.candidates:
            for station in STATIONS:
                for index in range(max(1, 2 * recoveries[station, day])):
                    self.add_normal_maintenance(station, day, index)
                for index in range(2 * associated[station, day]):
                    self.add_normal_control(station, day, index)
            self.add_normal_control(STATIONS[day % 3], day, 999, rejection=True)
        self.fill_targets()
        self.raw["events"] = sorted(self.events, key=lambda e: e["reserved_start_s"])
        self.raw["background"].update(
            business_schedule=sorted(self.tasks, key=lambda t: (t["at_s"], t["schedule_id"])),
            maintenance_windows=sorted(self.maintenance, key=lambda m: m["start_s"]),
        )
        self.raw["background"]["simulation"]["device_operations"] = sorted(
            self.operations, key=lambda o: o["at_s"]
        )
        return LongRunConfig.model_validate(self.raw)
