"""Oracle cloud display from retained records; never used by the M2 projection."""

from __future__ import annotations

import hashlib
import json
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field

from pvcomm.config.models import Contract
from pvcomm.config.power import CloudShadow
from pvcomm.config.spatial import CloudField, ComponentArray
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.power.array import module_layout
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl
from pvcomm.web.observation_index import ObservationIndex
from pvcomm.web.runs import Nanoseconds, RunSnapshot


class CloudLayer(Contract):
    direction_degrees: float
    crosswind_width_m: float = Field(gt=0)
    shadow: CloudShadow


class PhysicalSample(Contract):
    ts_event_utc_ns: Nanoseconds
    sim_elapsed_ms: int
    ghi_w_m2: float | None = None
    source_ghi_w_m2: float | None = None
    optical_transmittance: float | None = None
    p_actual_kw: float | None = None
    p_avail_kw: float | None = None
    p_set_accepted_kw: float | None = None
    source_interval_start: str | None = None
    source_weather_ts: str | None = None
    gap_before: bool = False
    module_mpp_total_kw: float | None = None
    string_working_total_kw: float | None = None
    mismatch_loss_kw: float | None = None


class CloudStation(Contract):
    station_id: str
    source_start: str | None = None
    layer: CloudLayer | None = None
    current: PhysicalSample | None = None
    history: list[PhysicalSample] = Field(default_factory=list)


class CloudReplay(Contract):
    scope: Literal["Oracle_cloud_diagnostic_never_M2_features"] = (
        "Oracle_cloud_diagnostic_never_M2_features"
    )
    run_key: str
    cursor_utc_ns: Nanoseconds
    scene_start_utc_ns: Nanoseconds | None = None
    elapsed_s: float | None = None
    stations: list[CloudStation] = Field(default_factory=list)
    evidence_sha256: dict[str, str] = Field(default_factory=dict)
    unavailable_reason: str | None = None
    limitations: str = (
        "背景气象为NASA POWER历史小时数据，局部云影为既有模型生成的空间扰动。"
        "电气记录属于Oracle诊断，主站遥测独立展示；不代表卫星云图、秒级实测或独立M3来源。"
    )


class CloudObservation(Contract):
    available_at: Nanoseconds
    event_type: str
    ioa: int | None = None
    value: float | None = None
    state: str | None = None
    quality_valid: bool | None = None


class CloudWindowStation(Contract):
    station_id: str
    layer: CloudLayer | None = None
    source_start: str | None = None
    physical: list[PhysicalSample] = Field(default_factory=list)
    telemetry: list[CloudObservation] = Field(default_factory=list)
    array: ComponentArray | None = None


class CloudWindow(Contract):
    scope: Literal["Oracle_offline_cloud_window_never_M2_features"] = (
        "Oracle_offline_cloud_window_never_M2_features"
    )
    run_key: str
    scene_start_utc_ns: Nanoseconds | None = None
    start_s: float
    end_s: float
    duration_s: float = 0
    stations: list[CloudWindowStation] = Field(default_factory=list)
    unavailable_reason: str | None = None
    field: CloudField | None = None


def cloud_window(
    root: Path, snapshot: RunSnapshot, index: ObservationIndex, start_s: float, span_s: float
) -> CloudWindow:
    """Explicit offline Oracle cache; future records must be cursor-gated by the viewer.

    Exact observations in a bounded window plus one preceding record per series;
    no interpolation, display reduction or new database. M2 snapshot is unchanged.
    """
    diagnostic = cloud_replay(root, snapshot)
    config = (
        json.loads((root / "power_config.json").read_bytes())
        if (root / "power_config.json").is_file()
        else {}
    )
    origin = diagnostic.scene_start_utc_ns
    duration = max(0, (snapshot.last_available_at - origin) / 1e9) if origin else 0
    end_s = min(start_s + span_s, duration)
    result = CloudWindow(
        run_key=snapshot.run_key,
        scene_start_utc_ns=origin,
        start_s=start_s,
        end_s=end_s,
        duration_s=duration,
        unavailable_reason=diagnostic.unavailable_reason,
        field=config.get("cloud_field"),
    )
    if origin is None or diagnostic.unavailable_reason:
        return result
    if start_s > duration:
        raise ValueError("cloud window outside run")
    start = origin + round(start_s * 1e9)
    end = origin + round(end_s * 1e9)
    # cloud_replay already checked every evidence path before this lookup.
    files = sorted((root / "truth").glob("electrical_state*.jsonl"))
    grouped, _ = _samples(tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files))
    for site in diagnostic.stations:
        rows = grouped.get(site.station_id, ())
        stamps = [row.ts_event_utc_ns for row in rows]
        begin = max(0, bisect_right(stamps, start) - 1)
        finish = bisect_right(stamps, end)
        physical = list(rows[begin:finish])
        if len(physical) > 20000:
            raise ValueError("cloud physical window exceeds display limit")
        telemetry: list[CloudObservation] = []
        for kind, ioa in [("master_observed_point", i) for i in (1001, 1005, 1006, 1008)] + [
            ("master_connection_state", None)
        ]:
            observed = index.rows(end, station=site.station_id, kind=kind, ioa=ioa, limit=20001)
            if len(observed) > 20000 and observed[0]["available_at"] >= start:
                raise ValueError("cloud telemetry window exceeds display limit")
            stamps = [row["available_at"] for row in observed]
            begin = max(0, bisect_right(stamps, start) - 1)
            fields = set(CloudObservation.model_fields)
            telemetry.extend(
                CloudObservation.model_validate({k: row[k] for k in fields if k in row})
                for row in observed[begin:]
            )
        result.stations.append(
            CloudWindowStation(
                station_id=site.station_id,
                layer=site.layer,
                source_start=site.source_start,
                physical=physical,
                telemetry=sorted(telemetry, key=lambda r: r.available_at),
                array=next(
                    (
                        d.get("component_array")
                        for d in config.get("devices", [])
                        if d["station_id"] == site.station_id
                    ),
                    None,
                ),
            )
        )
    return result


@lru_cache(maxsize=4)
def _samples(
    signatures: tuple[tuple[str, int, int], ...],
) -> tuple[dict[str, tuple[PhysicalSample, ...]], dict[str, str]]:
    grouped: dict[str, list[PhysicalSample]] = {}
    hashes = {}
    fields = set(PhysicalSample.model_fields) - {"gap_before"}
    for filename, _size, _mtime in signatures:
        path = Path(filename)
        with path.open("rb") as stream:
            hashes[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
        for row in iter_jsonl([path]):
            if row.get("source") not in POWER_STATE_SOURCES:
                continue
            sample = PhysicalSample.model_validate({k: row[k] for k in fields if k in row})
            grouped.setdefault(row["station_id"], []).append(sample)
    return {
        key: tuple(sorted(rows, key=lambda p: p.ts_event_utc_ns)) for key, rows in grouped.items()
    }, hashes


def _display_history(rows: tuple[PhysicalSample, ...]) -> list[PhysicalSample]:
    # UI only: retain all five metric extrema, endpoints and explicit time gaps.
    if len(rows) <= 600:
        indices = set(range(len(rows)))
    else:
        indices = {0, len(rows) - 1}
        width = max(1, (len(rows) + 48) // 49)
        for start in range(0, len(rows), width):
            block = range(start, min(start + width, len(rows)))
            for field in (
                "ghi_w_m2",
                "p_actual_kw",
                "p_avail_kw",
                "source_ghi_w_m2",
                "optical_transmittance",
                "p_set_accepted_kw",
            ):
                valid = [i for i in block if getattr(rows[i], field) is not None]
                if valid:
                    indices.update(
                        (
                            min(valid, key=lambda i: getattr(rows[i], field)),
                            max(valid, key=lambda i: getattr(rows[i], field)),
                        )
                    )
    result = []
    previous = 0
    for i in sorted(indices):
        gap = any(
            rows[j].sim_elapsed_ms - rows[j - 1].sim_elapsed_ms > 2500
            for j in range(previous + 1, i + 1)
        )
        result.append(rows[i].model_copy(update={"gap_before": gap}))
        previous = i
    return result


def cloud_replay(root: Path, snapshot: RunSnapshot) -> CloudReplay:
    """Root is resolved by RunRepository, never supplied by an HTTP client."""

    def safe(relative: str) -> Path:
        path = root / relative
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("cloud evidence escapes its run")
        return path

    manifest = json.loads(safe("manifest.json").read_bytes())
    if manifest.get("status") != "completed":
        return CloudReplay(
            run_key=snapshot.run_key,
            cursor_utc_ns=snapshot.cursor_utc_ns,
            unavailable_reason="仅支持已完成运行的只读云影诊断",
        )
    clock = manifest.get("scene_clock", {})
    if not safe("power_config.json").exists() or "start_utc_ns" not in clock:
        return CloudReplay(
            run_key=snapshot.run_key,
            cursor_utc_ns=snapshot.cursor_utc_ns,
            unavailable_reason="该运行没有电气配置或场景时钟证据",
        )
    origin = int(clock["start_utc_ns"])
    config = json.loads(safe("power_config.json").read_bytes())
    spatial = config.get("spatial_cloud")
    files = [
        safe(p.relative_to(root).as_posix())
        for p in sorted((root / "truth").glob("electrical_state*.jsonl"))
    ]
    signatures = tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files)
    grouped, cached_hashes = _samples(signatures)
    hashes = dict(cached_hashes)
    stations = []
    for site in snapshot.stations:
        weather = config.get("weather_by_station", {}).get(
            site.station_id, config.get("weather", {})
        )
        shadow = weather.get("cloud_shadow")
        layer = CloudLayer(**spatial, shadow=shadow) if spatial and shadow else None
        rows = grouped.get(site.station_id, ())
        end = bisect_right([p.ts_event_utc_ns for p in rows], snapshot.cursor_utc_ns)
        visible = rows[:end]
        current = visible[-1] if visible else None
        # Do not present stale physical records as current or fill with modeled samples.
        if current and snapshot.cursor_utc_ns - current.ts_event_utc_ns > 2_500_000_000:
            current = None
        stations.append(
            CloudStation(
                station_id=site.station_id,
                source_start=weather.get("source_start"),
                layer=layer,
                current=current,
                history=_display_history(visible),
            )
        )
    hashes["power_config.json"] = file_sha256(safe("power_config.json"))
    return CloudReplay(
        run_key=snapshot.run_key,
        cursor_utc_ns=snapshot.cursor_utc_ns,
        scene_start_utc_ns=origin,
        elapsed_s=max(0, (snapshot.cursor_utc_ns - origin) / 1e9),
        stations=stations,
        evidence_sha256=hashes,
        unavailable_reason=None
        if config.get("cloud_field") or any(s.layer for s in stations)
        else "该运行未配置空间云影",
    )


class ModulePosition(Contract):
    module: int
    string: int
    inverter: int
    x_m: float
    y_m: float


class ComponentSample(Contract):
    ts_event_utc_ns: Nanoseconds
    model_elapsed_s: float
    source_weather_ts: str
    transmittance: list[float]
    ghi_w_m2: list[float]
    module_mpp_kw: list[float]
    module_working_dc_kw: list[float]
    string_working_dc_kw: list[float]
    inverter_dc_kw: list[float]
    inverter_available_ac_kw: list[float]


class ComponentWindow(Contract):
    scope: Literal["Oracle_component_physics_never_M2"] = "Oracle_component_physics_never_M2"
    station_id: str
    start_s: float
    end_s: float
    array: ComponentArray
    layout: list[ModulePosition]
    samples: list[ComponentSample]
    limitations: str = (
        "组件PVWatts独立MPP；串联最小电流近似、每串理想独立MPPT，无旁路二极管/I-V扫描。"
        "组件工作DC不是实际AC；逆变器可用AC经过协议设定值和动态约束后才成为站点实际AC。"
    )


@lru_cache(maxsize=4)
def _component_offsets(filename: str, size: int, mtime_ns: int) -> tuple[tuple[int, int], ...]:
    # Store byte offsets only, not an unbounded cache of all module time series.
    entries = []
    with Path(filename).open("rb") as stream:
        while True:
            offset = stream.tell()
            line = stream.readline()
            if not line:
                break
            row = json.loads(line)
            entries.append((int(row["ts_event_utc_ns"]), offset))
    return tuple(sorted(entries))


def component_window(
    root: Path, snapshot: RunSnapshot, station_id: str, start_s: float, span_s: float
) -> ComponentWindow:
    if not any(s.station_id == station_id for s in snapshot.stations):
        raise FileNotFoundError("unknown component station")

    def safe(relative: str) -> Path:
        path = root / relative
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("component evidence escapes run")
        return path

    manifest = json.loads(safe("manifest.json").read_bytes())
    if manifest.get("status") != "completed":
        raise ValueError("component replay requires a completed trial")
    config = json.loads(safe("power_config.json").read_bytes())
    array = next(
        (d.get("component_array") for d in config["devices"] if d["station_id"] == station_id), None
    )
    if not config.get("cloud_field") or not array:
        raise ValueError("no component physics in this run")
    cfg = ComponentArray.model_validate(array)
    origin = int(manifest["scene_clock"]["start_utc_ns"])
    end_s = min(start_s + span_s, (snapshot.last_available_at - origin) / 1e9)
    if start_s > end_s:
        raise ValueError("component window outside run")
    if config.get("station_spatial_pv"):
        return ComponentWindow(
            station_id=station_id,
            start_s=start_s,
            end_s=end_s,
            array=cfg,
            layout=[ModulePosition.model_validate(m) for m in module_layout(cfg)],
            samples=[],
            limitations=(
                "轻量化站级空间PV：阵列仅为冻结静态布局，场站使用9点平均透射率及聚合pvlib计算。"
                "本运行没有实际逐组件MPP、组件/组串工作DC或逆变器分区电气记录，相关数值不可用；"
                "局部云场可确定性重构，但不是组件电气真值或独立气象观测。"
            ),
        )
    samples = []
    for file in sorted((root / "truth").glob("component_state*.jsonl")):
        path = safe(file.relative_to(root).as_posix())
        # Endpoint filenames are retained runtime output; row station ID remains authoritative.
        stat = path.stat()
        entries = _component_offsets(str(path), stat.st_size, stat.st_mtime_ns)
        stamps = [p[0] for p in entries]
        begin = max(0, bisect_right(stamps, origin + round(start_s * 1e9)) - 1)
        stop = bisect_right(stamps, origin + round(end_s * 1e9))
        if stop - begin > 256:
            raise ValueError("too many component records in window")
        with path.open("rb") as stream:
            for _, offset in entries[begin:stop]:
                stream.seek(offset)
                row = json.loads(stream.readline())
                if row.get("station_id") != station_id:
                    continue
                record = ComponentSample.model_validate(
                    {k: row[k] for k in ComponentSample.model_fields}
                )
                if any(
                    len(getattr(record, k)) != cfg.module_count
                    for k in ("transmittance", "ghi_w_m2", "module_mpp_kw", "module_working_dc_kw")
                ):
                    raise ValueError("component inventory and evidence disagree")
                samples.append(record)
    return ComponentWindow(
        station_id=station_id,
        start_s=start_s,
        end_s=end_s,
        array=cfg,
        layout=[ModulePosition.model_validate(m) for m in module_layout(cfg)],
        samples=sorted(samples, key=lambda r: r.ts_event_utc_ns),
    )
