"""V1.1 bounded multi-event composition, preserving the six accepted mechanisms."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import Field, model_validator

from pvcomm.config.faults import (
    FaultScenarioConfig,
    LinkDelay,
    LinkInterruption,
    TerminalFault,
)
from pvcomm.config.lab import Identifier, V01Contract
from pvcomm.config.scenes import ScenarioConfig, SetpointTask
from pvcomm.config.service import (
    MAX_LONGRUN_CONFIG_BYTES,
    MAX_LONGRUN_CONFIG_NODES,
    UniqueKeyLoader,
    check_yaml_tree,
)

Fault = Annotated[LinkInterruption | LinkDelay | TerminalFault, Field(discriminator="fault_type")]


class LongRunEvent(V01Contract):
    fault: Fault
    profile: Literal["coverage", "degradation"]
    associated_schedule_id: Identifier | None = None
    maintenance_id: Identifier | None = None
    reserved_start_s: Annotated[int, Field(strict=True, ge=1)]
    reserved_end_s: Annotated[int, Field(strict=True, ge=1)]


class LongRunCapture(V01Contract):
    rotation_size_mb: Annotated[int, Field(strict=True, ge=1, le=1000)] = 32
    statistics_interval_s: Annotated[int, Field(strict=True, ge=5, le=300)] = 60


class LongRunConfig(V01Contract):
    schema_version: Literal["1.1-longrun.1"]
    purpose: Literal["longrun_development", "longrun_production"]
    dataset: Literal["engineering", "A", "B"]
    split: Literal["development", "train", "validation", "test", "supplementary_test"]
    effective_duration_s: Annotated[int, Field(strict=True, ge=60, le=604800)]
    background: ScenarioConfig
    events: Annotated[tuple[LongRunEvent, ...], Field(max_length=126)]
    maximum_automatic_retries: Literal[1] = 1
    capture: LongRunCapture = Field(default_factory=LongRunCapture)
    socket_audit_profile: Literal["full_syscall_v1", "testfr_prefix_v1"] = "full_syscall_v1"

    def single_event(self, event: LongRunEvent) -> FaultScenarioConfig:
        """Validated adapter for the existing controllers, never a new run/identity."""
        scene = self.background.model_dump(mode="json")
        scene["maintenance_windows"] = [
            m.model_dump(mode="json")
            for m in self.background.maintenance_windows
            if m.maintenance_id == event.maintenance_id
        ]
        version = (
            "0.4-fault.1"
            if isinstance(event.fault, LinkInterruption)
            else ("0.4-fault.2" if isinstance(event.fault, LinkDelay) else "0.4-fault.3")
        )
        return FaultScenarioConfig.model_validate(
            dict(
                schema_version=version,
                purpose="single_fault_development",
                background=scene,
                fault=event.fault.model_dump(mode="json"),
            )
        )

    @model_validator(mode="after")
    def validate_timeline(self) -> Self:
        simulation = self.background.simulation
        protocol = simulation.protocol
        if self.background.schema_version != "0.4-scenario.3":
            raise ValueError("long runs require explicit scenario contract .3")
        if protocol.interruption is not None:
            raise ValueError("long runs require identified maintenance windows")
        if protocol.duration_s != self.effective_duration_s + protocol.warmup_s:
            raise ValueError("effective interval excludes warmup and must be complete")
        if len(protocol.stations) != 3 or tuple(s.station_id for s in protocol.stations) != (
            "PV01",
            "PV02",
            "PV03",
        ):
            raise ValueError("V1.1 fixes the three existing stations")
        if (
            simulation.station_spatial_pv is None
            or simulation.cloud_field is None
            or (simulation.cloud_field.model != "frozen_correlated_optical_depth_v2")
        ):
            raise ValueError("V1.1 requires the accepted V2.0 physical and cloud models")
        ids = [e.fault.event_id for e in self.events]
        if len(set(ids)) != len(ids):
            raise ValueError("fault event IDs must be unique")
        tasks = {t.schedule_id: t for t in self.background.expanded_schedule()}
        maintenance = {m.maintenance_id: m for m in self.background.maintenance_windows}
        previous_end = max(protocol.warmup_s, 60)
        associated: set[str] = set()
        for event in self.events:
            fault = event.fault
            legacy = self.single_event(event)
            targets = legacy.target_stations()
            if len(targets) != 1:
                raise ValueError("V1.1 events affect exactly one station")
            if (
                event.reserved_start_s < previous_end
                or event.reserved_start_s > fault.start_s
                or event.reserved_end_s < fault.start_s + fault.duration_s + 30
                or event.reserved_end_s + 60 > protocol.duration_s
            ):
                raise ValueError("invalid trigger/recovery reservation or missing normal tail")
            previous_end = event.reserved_end_s + 600
            if event.profile == "degradation" and fault.fault_type not in ("A02", "A05"):
                raise ValueError("only A02/A05 have registered degradation controls")
            expected = {
                "A01": ("duration_s", 60),
                "A02": ("additional_delay_ms", 3000),
                "A04": ("missing_cycles", 12),
                "A05": ("response_delay_s", 15),
                "A06": ("feedback_duration_s", 60),
                "A08": ("recovery_cycles", 5),
            }
            attribute, strength = expected[fault.fault_type]
            if event.profile == "degradation":
                strength = 1000 if fault.fault_type == "A02" else 2
            if getattr(fault, attribute) != strength:
                raise ValueError("event changes a frozen coverage/degradation parameter")
            if isinstance(fault, LinkDelay) and (
                fault.direction != "rtu_to_master" or fault.duration_s != 30
            ):
                raise ValueError("V1.1 A02 uses RTU-to-master for 30 seconds")
            if fault.fault_type == "A05" and fault.duration_s != 30:
                raise ValueError("V1.1 A05 activation window is 30 seconds")
            if fault.fault_type in ("A02", "A05", "A06"):
                task = tasks.get(event.associated_schedule_id or "")
                if (
                    not isinstance(task, SetpointTask)
                    or tuple(task.station_ids) != targets
                    or not fault.start_s + 5 <= task.at_s <= fault.start_s + 10
                    or task.schedule_id in associated
                ):
                    raise ValueError("fault requires a unique legal command inside activation")
                associated.add(task.schedule_id)
            elif event.associated_schedule_id is not None:
                raise ValueError("unexpected fault-associated command")
            if fault.fault_type == "A08":
                window = maintenance.get(event.maintenance_id or "")
                if window is None or window.start_s != event.reserved_start_s:
                    raise ValueError("A08 must reserve its identified maintenance and recovery")
            elif event.maintenance_id is not None:
                raise ValueError("only A08 can associate maintenance")
        if self.purpose == "longrun_production":
            if self.socket_audit_profile != "full_syscall_v1":
                raise ValueError("bounded socket audit is not yet certified for production")
            if (
                self.dataset == "A"
                and self.effective_duration_s != 86400
                or self.dataset == "B"
                and self.effective_duration_s != 604800
                or self.dataset == "engineering"
                or self.split == "development"
            ):
                raise ValueError("formal A/B intervals and roles must match the frozen design")
            if self.dataset == "B" and self.split != "supplementary_test":
                raise ValueError("B is supplementary test only")
            if self.dataset == "A" and self.split not in ("train", "validation", "test"):
                raise ValueError("A must use its preallocated partition")
        elif (self.dataset, self.split) != ("engineering", "development"):
            raise ValueError("development evidence cannot acquire a formal partition")
        return self


def load_longrun(path: Path) -> LongRunConfig:
    with path.open("rb") as stream:
        content = stream.read(MAX_LONGRUN_CONFIG_BYTES + 1)
    if len(content) > MAX_LONGRUN_CONFIG_BYTES:
        raise ValueError("long-run document exceeds the bounded configuration size")
    raw = yaml.load(content.decode("utf-8"), Loader=UniqueKeyLoader)
    check_yaml_tree(raw, budget=[MAX_LONGRUN_CONFIG_NODES])
    return LongRunConfig.model_validate(raw)
