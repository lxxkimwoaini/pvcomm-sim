"""Post-run physical QC; consumes Oracle evidence only in this module."""

import hashlib
import json
import tempfile
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import datetime
from itertools import groupby, islice
from pathlib import Path
from typing import Any

from pvcomm.config.multisite import V03Config
from pvcomm.config.power import power_document
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.power.array import ComponentSolarModel, shaded_station_sample
from pvcomm.power.batch import MAX_BATCH, calculate_power_batch
from pvcomm.power.feeder import FeederNetwork
from pvcomm.power.runtime import weather_directory
from pvcomm.power.solar import SolarModel
from pvcomm.power.spatial_station import SpatialStationSolarModel
from pvcomm.qc.electrical import classify_feeder
from pvcomm.qc.performance import records
from pvcomm.qc.v01 import evaluate_run
from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRows
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import read_jsonl
from pvcomm.storage.power_parquet import verify_power_parquet
from pvcomm.weather import HistoricalWeather, WeatherSample, station_weather

VERSION = "v02-power-v7"
MULTISITE_VERSION = "v03-power-v5"
TOLERANCE = 1e-6


def iter_recalculated_power(
    rows: Iterable[dict[str, Any]],
    model: SolarModel,
    weather: HistoricalWeather,
    scene_start_mono_ns: int,
    *,
    vectorized: bool = True,
) -> Iterator[tuple[dict[str, Any], float, WeatherSample, dict[str, float]]]:
    """At most 512 pvlib rows; retain the original scalar path for equivalence."""
    source = iter(rows)
    while chunk := list(islice(source, MAX_BATCH)):
        times = [max(0, r["model_mono_ns"] - scene_start_mono_ns) / 1e9 for r in chunk]
        samples = [weather.sample(t) for t in times]
        values = (
            calculate_power_batch(model, samples)
            if vectorized
            else [model.calculate(sample) for sample in samples]
        )
        for row, elapsed, sample, expected in zip(chunk, times, samples, values, strict=True):
            if isinstance(model, (ComponentSolarModel, SpatialStationSolarModel)):
                sample = shaded_station_sample(sample, expected)
            yield row, elapsed, sample, expected


def evaluate_power(
    root: Path,
    *,
    require_normal_business: bool = True,
    indexed: bool = True,
    vectorized: bool = True,
    diagnostic_sink: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    if indexed:
        with EvidenceIndex(root) as evidence:
            for group, pattern in enumerate(("electrical_state*.jsonl", "terminal_events*.jsonl")):
                for path in sorted((root / "truth").glob(pattern)):
                    for row, location in evidence.file_records(path):
                        if group == 0 and row.get("source") not in POWER_STATE_SOURCES:
                            continue
                        evidence.add(
                            row["event_id"],
                            path.relative_to(root).as_posix(),
                            group,
                            row.get("station_id"),
                            row,
                            location=location,
                        )
            evidence.freeze()
            report = _evaluate_power(
                root,
                EvidenceRows(evidence, 0),
                EvidenceRows(evidence, 1, order_by="mono_ns"),
                require_normal_business=require_normal_business,
                vectorized=vectorized,
                diagnostic_sink=diagnostic_sink,
            )
    else:
        rows = [
            r
            for r in read_jsonl(list((root / "truth").glob("electrical_state*.jsonl")))
            if r.get("source") in POWER_STATE_SOURCES
        ]
        terminal = read_jsonl(list((root / "truth").glob("terminal_events*.jsonl")))
        report = _evaluate_power(
            root,
            rows,
            terminal,
            require_normal_business=require_normal_business,
            vectorized=vectorized,
            diagnostic_sink=diagnostic_sink,
        )
    # Physical rows are no longer needed. Its context has closed the database
    # and removed the disposable index before protocol QC creates its own.
    protocol = evaluate_run(root)
    report["checks"]["independent_protocol_evidence"] = dict(
        passed=protocol["passed"], evidence=protocol
    )
    report["passed"] = all(check["passed"] for check in report["checks"].values())
    return report


def _terminal_rows(rows: Sequence[dict[str, Any]], *types: str) -> Iterable[dict[str, Any]]:
    return (
        rows.for_types(*types)
        if isinstance(rows, EvidenceRows)
        else (r for r in rows if r["event_type"] in types)
    )


def _flow_groups(flow: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for _timestamp, records_at_time in groupby(flow, key=lambda r: r["solved_mono_ns"]):
        group = {}
        for record in records_at_time:
            if record["station_id"] in group:
                raise ValueError("duplicate station in one physical solve")
            group[record["station_id"]] = record
        yield group


def status_response_delays(
    observations: Iterable[dict[str, Any]],
    operations: list[dict[str, Any]],
    expected_running: list[bool],
) -> list[int]:
    """Exact earliest response per bounded operation; no full IOA2001 history."""
    if len(operations) != len(expected_running):
        raise ValueError("status operation expectations must align")
    if not operations:
        return []
    first: list[int | None] = [None] * len(operations)
    for event in observations:
        if event["event_type"] != "master_observed_point" or event.get("ioa") != 2001:
            continue
        for index, (operation, expected) in enumerate(
            zip(operations, expected_running, strict=True)
        ):
            elapsed = event["ts_mono_ns"] - operation["ts_mono_ns"]
            if (
                event["station_id"] == operation["station_id"]
                and event["value"] == expected
                and 0 <= elapsed < 3_000_000_000
                and (first[index] is None or elapsed < first[index])
            ):
                first[index] = elapsed
    return [value for value in first if value is not None]


def _evaluate_power(
    root: Path,
    rows: Sequence[dict[str, Any]],
    terminal: Sequence[dict[str, Any]],
    *,
    require_normal_business: bool,
    vectorized: bool,
    diagnostic_sink: Callable[[dict[str, Any]], None] | None,
) -> dict[str, Any]:
    config = power_document(root / "power_config.json")
    manifest = json.loads((root / "manifest.json").read_text())
    flow = (
        terminal.for_types("terminal_powerflow_solved")
        if isinstance(terminal, EvidenceRows)
        else [r for r in terminal if r["event_type"] == "terminal_powerflow_solved"]
    )
    checks: dict[str, Any] = {}

    def check(name: str, passed: bool, evidence: Any) -> None:
        checks[name] = {"passed": bool(passed), "evidence": evidence}

    check(
        "configuration",
        power_document(root / "scenario.yaml") == config
        and manifest["power_config_sha256"]
        == hashlib.sha256(config.model_dump_json().encode()).hexdigest(),
        {"weather_sha256": config.weather.sha256, "basis": config.parameter_basis},
    )
    if isinstance(config, V03Config):
        expected_links = 2 * (
            sum(r.uplink is not None for r in config.regions)
            + sum(s.access_link is not None for s in config.protocol.stations)
        )
        initial = manifest["network"].get("netem_initial", [])
        final = manifest["network"].get("netem_final", [])
        check(
            "normal_network_parameters",
            len(initial) == len(final) == expected_links
            and all(r["actual"]["drops"] == 0 for r in final),
            {
                "bidirectional_qdiscs": expected_links,
                "readback_verified_by_runner": True,
                "qdisc_drops": sum(r["actual"]["drops"] for r in final),
                "basis": "synthetic normal link delay/jitter; no configured packet loss",
            },
        )
    source = json.loads((root / "truth/weather/source.json").read_text())
    source_valid = all(
        file_sha256(root / "truth/weather" / name) == record["sha256"]
        for name, record in source["files"].items()
    )
    check(
        "weather_provenance",
        source_valid and source["canonical_sha256"] == config.weather.sha256,
        {
            "header": source["header"],
            "usage_basis": source["usage_basis"],
            "source_kind": source["source_kind"],
            "sampling": config.weather.sampling,
        },
    )
    bounds, ramps, models, causal, timing = True, True, True, True, True
    maximum_model_error = None
    q_ramps = True
    device_status_valid = True
    for device in config.devices:
        own = (
            EvidenceRows(rows.database, rows.group, device.station_id, order_by="mono_ns")
            if isinstance(rows, EvidenceRows)
            else sorted(
                (r for r in rows if r["station_id"] == device.station_id),
                key=lambda r: r["model_mono_ns"],
            )
        )
        weather_config = station_weather(config, device.station_id)
        weather_root = weather_directory(root, config, device.station_id)
        weather = HistoricalWeather(weather_root / "weather.json", weather_config)
        station_source = json.loads((weather_root / "source.json").read_text())
        if station_source["canonical_sha256"] != weather_config.sha256 or not all(
            file_sha256(weather_root / name) == record["sha256"]
            for name, record in station_source["files"].items()
        ):
            raise ValueError("station weather provenance mismatch")
        model = SolarModel(device, weather_config)
        if isinstance(config, V03Config) and config.cloud_field is not None:
            site = next(s for s in config.protocol.stations if s.station_id == device.station_id)
            spatial_model = (
                SpatialStationSolarModel
                if config.station_spatial_pv is not None
                else ComponentSolarModel
            )
            model = spatial_model(device, weather_config, config.cloud_field, site.x_m, site.y_m)
        local_operations = sorted(
            (
                e
                for e in _terminal_rows(terminal, "terminal_local_device_operation")
                if e["station_id"] == device.station_id
            ),
            key=lambda e: e["ts_mono_ns"],
        )
        previous = None
        if not own:
            bounds = ramps = models = causal = False
        scene_start = manifest.get(
            "scene_clock", {"start_mono_ns": manifest["clock_origin"]["ts_mono_ns"]}
        )["start_mono_ns"]
        for row, mapped_elapsed, expected_weather, expected in iter_recalculated_power(
            own,
            model,
            weather,
            scene_start,
            vectorized=vectorized,
        ):
            p, q, avail = row["p_actual_kw"], row["q_actual_kvar"], row["p_avail_kw"]
            bounds &= (
                0 <= p <= min(avail, device.rated_kw) + TOLERANCE
                and p * p + q * q <= device.rated_kva**2 + TOLERANCE
                and 0 <= row["p_set_accepted_kw"] <= device.rated_kw
            )
            if not row["running"]:
                bounds &= abs(p) + abs(q) <= TOLERANCE
            if previous is not None:
                dt = (row["model_mono_ns"] - previous["model_mono_ns"]) / 1e9
                ramps &= p - previous["p_actual_kw"] <= device.ramp_up_kw_s * dt + TOLERANCE
                # Only physical shortage/disconnection permits a faster drop.
                drop = previous["p_actual_kw"] - p
                ramps &= (
                    drop <= device.ramp_down_kw_s * dt + TOLERANCE
                    or row["constraint_reason"] == "availability_or_disconnect"
                    and (not row["running"] or abs(p - avail) <= TOLERANCE)
                )
                q_change = abs(q - previous["q_actual_kvar"])
                q_cap = max(0, device.rated_kva**2 - p**2) ** 0.5
                q_ramps &= (
                    q_change <= device.q_ramp_kvar_s * dt + TOLERANCE
                    or not row["running"]
                    or abs(abs(q) - q_cap) <= TOLERANCE
                    and abs(previous["q_actual_kvar"]) > q_cap
                )
                if row["p_set_accepted_kw"] != previous["p_set_accepted_kw"]:
                    accepts = [
                        e
                        for e in _terminal_rows(terminal, "terminal_model_target_accepted")
                        if e["station_id"] == device.station_id
                        and abs(e["target_kw"] - row["p_set_accepted_kw"]) <= 0.1
                        and previous["ts_mono_ns"] <= e["ts_mono_ns"] <= row["ts_mono_ns"]
                    ]
                    causal &= len(accepts) == 1
            elapsed = (
                datetime.fromisoformat(row["source_weather_ts"]) - weather_config.source_start
            ).total_seconds()
            timing &= abs(mapped_elapsed - elapsed) <= 1e-6
            if isinstance(config, V03Config):
                enabled = device.enabled
                for event in local_operations:
                    if event["ts_mono_ns"] <= row["ts_mono_ns"]:
                        enabled = event["enabled"]
                device_status_valid &= row.get("enabled", device.enabled) == enabled
                device_status_valid &= row["running"] == (
                    enabled and device.connected and not device.faulted
                )
            models &= all(
                abs(row[field] - getattr(expected_weather, field)) <= TOLERANCE
                for field in (
                    "ghi_w_m2",
                    "dni_w_m2",
                    "dhi_w_m2",
                    "temp_air_c",
                    "wind_speed_m_s",
                    "source_ghi_w_m2",
                    "optical_transmittance",
                )
            )
            error = max(abs(row[field] - expected[field]) for field in expected)
            maximum_model_error = (
                error if maximum_model_error is None else max(maximum_model_error, error)
            )
            models &= error < TOLERANCE
            previous = row
    check(
        "electrical_bounds",
        bounds and bool(rows),
        {"samples": len(rows), "absolute_tolerance": TOLERANCE},
    )
    check("ramp_and_physical_override", ramps, "up/down ramp; resource/disconnect override only")
    check(
        "reactive_ramp_and_capability_override",
        q_ramps,
        "Q slew; disconnect or enforced P-priority capability circle only",
    )
    check(
        "historical_pvlib_recalculation",
        models and bool(rows),
        {"max_absolute_error": maximum_model_error},
    )
    accepted = list(_terminal_rows(terminal, "terminal_command_accepted"))
    model_accepts = list(_terminal_rows(terminal, "terminal_model_target_accepted"))
    causal &= len(accepted) == len(model_accepts)
    if require_normal_business:
        causal &= len(accepted) == (
            sum(
                sum(s.region_id in t.region_ids for s in config.protocol.stations)
                for t in config.dispatch_tasks
            )
            if isinstance(config, V03Config) and config.dispatch_tasks
            else len(config.devices) * (2 + int(config.repeat_command_after_s is not None))
        )
    used_model_accepts: set[str] = set()
    for acceptance in accepted:
        matches = [
            e
            for e in model_accepts
            if e["station_id"] == acceptance["station_id"]
            and e["target_kw"] == acceptance["target_kw"]
            and 0 <= acceptance["ts_mono_ns"] - e["ts_mono_ns"] < 100_000_000
        ]
        causal &= len(matches) == 1 and matches[0]["event_id"] not in used_model_accepts
        if len(matches) == 1:
            used_model_accepts.add(matches[0]["event_id"])
    check(
        "accepted_commands_only",
        causal,
        "model acceptance must pair with actual c104 terminal acceptance",
    )
    check(
        "weather_monotonic_mapping",
        timing,
        {"source_time_tolerance_s": 1e-6, "weather_value_tolerance": TOLERANCE},
    )
    if isinstance(config, V03Config):
        operations = sorted(
            _terminal_rows(terminal, "terminal_local_device_operation"),
            key=lambda e: (e["station_id"], e["at_s"]),
        )
        expected_ops = sorted(config.device_operations, key=lambda e: (e.station_id, e.at_s))
        device_status_valid &= len(operations) == len(expected_ops)
        for event, expected_op in zip(operations, expected_ops, strict=False):
            device_status_valid &= (
                all(event[k] == v for k, v in expected_op.model_dump().items())
                and 0 <= event["applied_scene_s"] - expected_op.at_s < 1.5
            )
        check(
            "normal_device_operations",
            device_status_valid,
            {"operations": len(operations), "independent_of_communication_and_faults": True},
        )
        expected_running = []
        for operation in operations:
            device = next(d for d in config.devices if d.station_id == operation["station_id"])
            expected_running.append(
                operation["enabled"] and device.connected and not device.faulted
            )
        status_delays = status_response_delays(
            records((root / "observed").glob("master_events*.jsonl")), operations, expected_running
        )
        check(
            "normal_device_status_received",
            len(status_delays) == len(operations),
            {
                "operations": len(operations),
                "received": len(status_delays),
                "delay_ms": [d / 1e6 for d in status_delays],
                "evidence": "actual master IOA2001; independent raw protocol QC checks PCAP",
            },
        )
    feeder = FeederNetwork(config)
    flow_ok, maximum_flow_error = bool(flow), None
    solves = 0
    diagnostics = []
    diagnostic_count = 0
    balance_valid = True
    operating_limits_valid = True
    temporal_ok = True
    for group in _flow_groups(flow):
        solves += 1
        calculated = feeder.solve(group)
        for feeder_id, values in feeder.diagnostic_rows.items():
            diagnostic = {
                "feeder_id": feeder_id,
                "solved_mono_ns": next(iter(group.values()))["solved_mono_ns"],
                **values,
                **classify_feeder(values),
            }
            diagnostic_count += 1
            balance_valid &= diagnostic["calculation_valid"]
            operating_limits_valid &= not diagnostic["electrical_violations"]
            if diagnostic_sink is None:
                diagnostics.append(diagnostic)
            else:
                diagnostic_sink(diagnostic)
        stamps = [r["injection_mono_ns"] for r in group.values()]
        temporal_ok &= max(stamps) - min(stamps) <= 1_500_000_000
        for station, row in group.items():
            error = max(abs(row[k] - calculated[station][k]) for k in calculated[station])
            maximum_flow_error = (
                error if maximum_flow_error is None else max(maximum_flow_error, error)
            )
            flow_ok &= row["converged"] and error <= TOLERANCE
            flow_ok &= row["injection_mono_ns"] <= row["solved_mono_ns"]
            temporal_ok &= 0 <= row["solved_mono_ns"] - row["injection_mono_ns"] <= 3_000_000_000
    flow_ok &= not any(_terminal_rows(terminal, "terminal_powerflow_failed"))
    check(
        "all_powerflows_converged_recalculated",
        flow_ok,
        {
            "solves": solves,
            "rows": len(flow),
            "max_absolute_error": maximum_flow_error,
        },
    )
    check(
        "power_arrow", verify_power_parquet(root), "0.2-power-evidence.2; Oracle-only typed tables"
    )
    check(
        "electrical_snapshot_consistency",
        temporal_ok and bool(flow),
        {"maximum_age_ms": 3000, "maximum_span_ms": 1500},
    )
    check(
        "feeder_power_balance",
        diagnostic_count > 0 and balance_valid,
        {
            "balance_tolerance_kw_kvar": 0.001,
            "rows": diagnostics
            if diagnostic_sink is None
            else dict(
                storage="external_diagnostic_sink",
                count=diagnostic_count,
            ),
        },
    )
    check(
        "electrical_operating_limits",
        diagnostic_count > 0 and operating_limits_valid,
        "Voltage [0.9,1.1]pu, thermal <=100%; engineering development limits. "
        "Failures are electrical, never communication labels; reverse flow is operating context.",
    )
    return {
        "qc_version": (
            "v11-power-stream-v1"
            if diagnostic_sink is not None
            else MULTISITE_VERSION
            if isinstance(config, V03Config)
            else VERSION
        ),
        "run_id": config.protocol.run_id,
        "checks": checks,
        "passed": all(c["passed"] for c in checks.values()),
        "limitations": (
            "Historical hourly background; optional modeled optical layer; "
            "no measured sub-hour cloud truth."
        ),
    }


def qc_power(root: Path) -> dict[str, Any]:
    config = power_document(root / "power_config.json")
    destination = root / "qc" / (MULTISITE_VERSION if isinstance(config, V03Config) else VERSION)
    if destination.exists():
        raise FileExistsError(f"power QC output exists: {destination}")
    report = evaluate_power(root)
    destination.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".power-qc-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "report"
        stage.mkdir()
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return report


def export_streamed_power(root: Path, destination: Path) -> dict[str, Any]:
    """Development profile with complete external diagnostics, no publication authority."""
    if destination.exists():
        raise FileExistsError(f"streamed power QC output exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".power-incomplete-", dir=destination.parent))
    path = stage / "feeder_diagnostics.jsonl"
    count = 0
    try:
        with path.open("x", encoding="utf-8") as stream:

            def retain(row: dict[str, Any]) -> None:
                nonlocal count
                stream.write(json.dumps(row, allow_nan=False) + "\n")
                count += 1

            report = evaluate_power(root, require_normal_business=False, diagnostic_sink=retain)
        if report["qc_version"] != "v11-power-stream-v1":
            raise ValueError("streamed physical report has an incompatible contract")
        artifact = dict(path=path.name, sha256=file_sha256(path), rows=count, scope="Oracle")
        report["checks"]["feeder_power_balance"]["evidence"]["rows"] = artifact
        report.update(
            diagnostics_artifact=artifact,
            manifest_sha256=file_sha256(root / "manifest.json"),
            formal_release_eligible=False,
            engineering_gate_complete=False,
            scope="physical_qc_development_with_complete_streamed_diagnostics",
        )
        (stage / "report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        stage.rename(destination)
        return report
    except BaseException as exc:
        # Derived failed evidence remains inspectable; original evidence is untouched.
        (stage / "error.json").write_text(
            json.dumps(dict(error_type=type(exc).__name__, error=str(exc))) + "\n",
            encoding="utf-8",
        )
        raise
