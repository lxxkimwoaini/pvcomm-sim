"""Opt-in synthetic research models; never inferred for legacy V1.0 runs."""

import math
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from pvcomm.config.lab import V01Contract


class CloudWave(V01Contract):
    wavelength_m: Annotated[float, Field(ge=20, le=30000)]
    direction_degrees: Annotated[float, Field(ge=0, lt=360)]
    amplitude: Annotated[float, Field(gt=0, le=3)]
    phase_radians: Annotated[float, Field(ge=0, le=2 * math.pi)]


class CorrelatedCloud(V01Contract):
    seed: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
    main_scale_m: Annotated[float, Field(ge=800, le=2500)]
    detail_scale_m: Annotated[float, Field(ge=150, le=500)]
    detail_weight: Annotated[float, Field(ge=0, le=0.15)] = 0.1
    clear_threshold: Annotated[float, Field(ge=-1, le=1)] = 0.15
    edge_width: Annotated[float, Field(ge=0.5, le=2)] = 1.0


class CloudField(V01Contract):
    model: Literal["frozen_multiscale_optical_depth_v1", "frozen_correlated_optical_depth_v2"]
    parameter_basis: Literal["synthetic_research_assumption_not_observation"]
    x_min_m: float = -5000.0
    y_min_m: float = -5000.0
    extent_m: Literal[10000] = 10000
    speed_m_s: Annotated[float, Field(gt=0, le=50)]
    direction_degrees: Annotated[float, Field(ge=0, lt=360)]
    optical_depth: Annotated[float, Field(gt=0, le=5)]
    contrast: Annotated[float, Field(gt=0, le=5)] = 1.5
    bias: Annotated[float, Field(ge=-3, le=3)] = 0.0
    waves: Annotated[tuple[CloudWave, ...], Field(max_length=24)] = Field(
        default=(), exclude_if=lambda value: not value
    )
    correlated: CorrelatedCloud | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def two_dimensional(self) -> Self:
        if self.model == "frozen_correlated_optical_depth_v2":
            if self.correlated is None or self.waves:
                raise ValueError(
                    "correlated cloud requires its frozen parameters and no Fourier waves"
                )
            return self
        if self.correlated is not None or len(self.waves) < 6:
            raise ValueError(
                "legacy Fourier cloud requires six or more waves and no correlated field"
            )
        angles = [math.radians(w.direction_degrees) for w in self.waves]
        if not any(abs(math.sin(a - b)) > 0.2 for a in angles for b in angles):
            raise ValueError("cloud waves must span two spatial dimensions")
        if max(w.wavelength_m for w in self.waves) < 5 * min(w.wavelength_m for w in self.waves):
            raise ValueError("cloud field requires multiple spatial scales")
        return self


class ComponentArray(V01Contract):
    model: Literal["pvwatts_module_current_limited_strings_v1"]
    parameter_basis: Literal["synthetic_layout_not_surveyed_inventory"]
    module_stc_kw: Annotated[float, Field(gt=0, le=1)] = 0.5
    module_vmp_v: Annotated[float, Field(gt=10, le=100)] = 40.0
    voltage_temp_coefficient_per_c: Annotated[float, Field(ge=-0.01, le=0)] = -0.003
    modules_per_string: Annotated[int, Field(strict=True, ge=4, le=30)] = 12
    strings: Annotated[int, Field(strict=True, ge=1, le=100)]
    strings_per_inverter: Annotated[int, Field(strict=True, ge=1, le=100)]
    string_columns: Annotated[int, Field(strict=True, ge=1, le=12)]
    module_columns: Annotated[int, Field(strict=True, ge=1, le=30)] = 6
    module_width_m: Annotated[float, Field(gt=0, le=5)] = 1.15
    module_height_m: Annotated[float, Field(gt=0, le=5)] = 2.2
    module_gap_m: Annotated[float, Field(ge=0, le=2)] = 0.15
    row_gap_m: Annotated[float, Field(ge=0, le=10)] = 1.2
    string_gap_m: Annotated[float, Field(ge=0, le=10)] = 2.0

    @model_validator(mode="after")
    def grouping(self) -> Self:
        if self.modules_per_string % self.module_columns:
            raise ValueError("module rows must be complete inside every string")
        if self.strings % self.string_columns or self.strings % self.strings_per_inverter:
            raise ValueError("string layout and inverter groups must be complete")
        if self.module_count > 2400:
            raise ValueError("research array exceeds 2400 modules")
        return self

    @property
    def module_count(self) -> int:
        return self.strings * self.modules_per_string


class StationSpatialPV(V01Contract):
    """Opt-in fixed quadrature; static module layout is not electrical truth."""

    model: Literal["pvlib_station_spatial_v1"]
    sampling: Literal["footprint_midpoint_3x3_v1"] = "footprint_midpoint_3x3_v1"
    parameter_basis: Literal["engineering_spatial_approximation_not_component_physics"] = (
        "engineering_spatial_approximation_not_component_physics"
    )
