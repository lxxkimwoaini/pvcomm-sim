"""Draft-only source/seed allocation; no authorization to run a simulation."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from pvcomm.config.lab import V01Contract

Seed = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]


class DraftRunSource(V01Contract):
    name: Literal["A1", "A2", "A3", "A4", "A5", "A6", "A7", "B"]
    effective_start_utc: datetime
    event_seed: Seed
    cloud_seed: Seed

    @model_validator(mode="after")
    def utc_boundary(self) -> Self:
        stamp = self.effective_start_utc
        if (
            stamp.tzinfo is None
            or stamp.utcoffset() != UTC.utcoffset(None)
            or (stamp.hour, stamp.minute, stamp.second, stamp.microsecond) != (0, 0, 0, 0)
        ):
            raise ValueError("draft effective day boundary must be explicit midnight UTC")
        return self


class DraftPlanSpecification(V01Contract):
    schema_version: Literal["1.1-plan-request.1"]
    status: Literal["draft"]
    weather_directory: str
    source_inventory_path: str
    source_inventory_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    allocation_seed: Seed
    runs: Annotated[tuple[DraftRunSource, ...], Field(min_length=8, max_length=8)]

    @model_validator(mode="after")
    def exact_members(self) -> Self:
        if {r.name for r in self.runs} != {*(f"A{i}" for i in range(1, 8)), "B"}:
            raise ValueError("draft requires exactly A1-A7 and B")
        for name in ("event_seed", "cloud_seed", "effective_start_utc"):
            if len({getattr(r, name) for r in self.runs}) != 8:
                raise ValueError(f"draft members must have independent {name}")
        return self
