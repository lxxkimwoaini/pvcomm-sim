"""Causal auxiliary observable states from master evidence only, never fault plans."""

from __future__ import annotations

import heapq
import json
import math
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from pvcomm.config.lab import V01Contract
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

Status = Literal["true", "false", "unknown"]
RULES = (
    "connection_absence",
    "periodic_gap",
    "response_delay",
    "feedback_gap",
    "post_maintenance_gap",
)
INPUTS = (
    "master_business_started",
    "master_business_finished",
    "master_connection_state",
    "master_observed_point",
    "master_command_sent",
    "master_command_confirmation",
    "master_command_response",
    "master_maintenance_plan",
)


class ObservableRules(V01Contract):
    schema_version: Literal["1.1-observable-rules.1"]
    basis: str
    evaluation_step_s: Literal[1]
    connection_absence_s: Literal[1]
    response_delay_s: Literal[1]
    periodic_gap_cycles: Literal[3]
    minimum_gap_cycles: Literal[1]
    feedback_gap_cycles: Literal[3]
    normal_recovery_exemption_cycles: Literal[3]
    value_tolerance_kw: Annotated[float, Field(ge=0.1, le=0.1)]
    aggregation: Literal["any_true_else_any_applicable_unknown_else_false"]
    input_whitelist: tuple[str, ...]
    forbidden_inputs: tuple[str, ...]
    rules: dict[str, str]
    unknown_conditions: tuple[str, ...]
    applicability: str
    evidence: str
    limitations: str


@dataclass
class ObservableStation:
    period_s: int
    business: bool = False
    opened_once: bool = False
    connection: str | None = None
    closed_at: int | None = None
    connection_ref: str | None = None
    epoch: int | None = None
    points: dict[int, dict[str, Any]] = field(default_factory=dict)
    pending: dict[str, Any] | None = None
    accepted: dict[str, Any] | None = None
    command_ambiguous: bool = False
    command_ref: str | None = None
    maintenance: list[dict[str, Any]] = field(default_factory=list)


def state(
    value: Status, *, applicable: bool = True, reason: str, refs: Iterable[str | None] = ()
) -> dict[str, Any]:
    return dict(
        state=value,
        applicable=applicable,
        reason=reason,
        evidence_refs=sorted({ref for ref in refs if ref is not None}),
    )


class ObservableTimeline:
    def __init__(self, periods: dict[str, int], rules: ObservableRules) -> None:
        if tuple(rules.input_whitelist) != INPUTS or set(rules.rules) != set(RULES):
            raise ValueError("observable whitelist or rule set differs from the frozen contract")
        if not periods or any(type(p) is not int or p <= 0 for p in periods.values()):
            raise ValueError("observable periods must be positive integer seconds")
        self.rules = rules
        self.stations = {name: ObservableStation(period) for name, period in periods.items()}
        self.last_available_at: int | None = None

    def consume(self, row: dict[str, Any]) -> None:
        timestamp = int(row["available_at"])
        if self.last_available_at is not None and timestamp < self.last_available_at:
            raise ValueError("unmapped clock step or unordered observable source")
        self.last_available_at = timestamp
        kind = row["event_type"]
        if kind not in INPUTS:
            return
        if kind in ("master_business_started", "master_business_finished"):
            for station_state in self.stations.values():
                station_state.business = kind == "master_business_started"
            return
        site = self.stations.get(row.get("station_id", ""))
        if site is None:
            return
        if kind == "master_connection_state":
            site.connection_ref = row["event_id"]
            previous = site.connection
            site.connection = row["state"]
            if site.connection in ("OPEN", "OPEN_MUTED"):
                site.opened_once = True
                site.closed_at = None
                if previous not in ("OPEN", "OPEN_MUTED"):
                    site.pending = site.accepted = None
                    site.epoch = None
                    site.command_ambiguous = False
            elif site.connection.startswith("CLOSED") and site.closed_at is None:
                site.closed_at = timestamp
        elif kind == "master_observed_point" and row.get("ioa") in (1001, 1006):
            if (
                row.get("quality_valid") is True
                and type(row.get("value")) in (int, float)
                and math.isfinite(row["value"])
            ):
                site.points[int(row["ioa"])] = row
        elif kind == "master_maintenance_plan":
            if row["window_start_utc_ns"] <= timestamp:
                raise ValueError("maintenance context was not known before its start")
            if row["window_end_utc_ns"] <= row["window_start_utc_ns"]:
                raise ValueError("maintenance window must be nonempty")
            if len(site.maintenance) >= 256:
                raise ValueError("maintenance count exceeds scenario contract")
            site.maintenance.append(row)
        elif kind == "master_command_sent":
            if not isinstance(row.get("sent_utc_ns"), int) or row["sent_utc_ns"] > timestamp:
                raise ValueError("actual send time is missing or exceeds causal availability")
            if site.pending is not None:
                site.command_ambiguous = True
            site.pending = row
            site.command_ref = row["event_id"]
            site.accepted = None
            site.epoch = row.get("connection_epoch")
            if site.epoch is None:
                site.command_ambiguous = True
        elif kind == "master_command_confirmation":
            site.command_ref = row["event_id"]
            pending = site.pending
            if pending is None:
                return
            if (
                not row["matched"]
                or row.get("task_id") != pending["task_id"]
                or row.get("connection_epoch") != pending.get("connection_epoch")
                or row.get("ioa") != pending["ioa"]
                or abs(row["target_kw"] - pending["target_kw"]) > self.rules.value_tolerance_kw
            ):
                site.command_ambiguous = True
                return
            if row["positive_confirmation"]:
                site.accepted = dict(
                    pending, confirmation_at=timestamp, confirmation_ref=row["event_id"]
                )
            site.pending = None
        elif kind == "master_command_response" and row.get("outcome") == "ambiguous_confirmation":
            site.command_ambiguous = True
            site.command_ref = row["event_id"]

    def evaluate(self, station: str, at: int, *, coverage_valid: bool = True) -> dict[str, Any]:
        site, rules = self.stations[station], self.rules
        if self.last_available_at is not None and self.last_available_at >= at:
            raise ValueError("observable evaluator received future evidence")
        if not coverage_valid or not site.business:
            return dict(
                observable_anomaly="unknown",
                rules={
                    name: state("unknown", reason="missing_coverage_or_initial_history")
                    for name in RULES
                },
            )
        period = site.period_s * 10**9
        exemption = rules.normal_recovery_exemption_cycles * period
        active = [
            m
            for m in site.maintenance
            if m["window_start_utc_ns"] <= at < m["window_end_utc_ns"] + exemption
        ]
        if active:
            return dict(
                observable_anomaly="false",
                rules={
                    name: state(
                        "false",
                        applicable=False,
                        reason="authorized_maintenance_or_recovery",
                        refs=[active[-1]["event_id"]],
                    )
                    for name in RULES
                },
            )
        result: dict[str, dict[str, Any]] = {}
        result["connection_absence"] = state(
            "unknown"
            if not site.opened_once
            else "true"
            if site.closed_at is not None
            and at - site.closed_at >= rules.connection_absence_s * 10**9
            else "false",
            reason="unplanned_connection_state",
            refs=[site.connection_ref],
        )
        point = site.points.get(1001)
        result["periodic_gap"] = state(
            "unknown"
            if point is None
            else "true"
            if at - point["available_at"]
            >= (rules.periodic_gap_cycles + rules.minimum_gap_cycles) * period
            else "false",
            reason="configured_periodic_arrival_gap",
            refs=[point["event_id"]] if point else [],
        )
        pending = site.pending
        result["response_delay"] = state(
            "unknown"
            if site.command_ambiguous
            else "true"
            if pending is not None and at - pending["sent_utc_ns"] >= rules.response_delay_s * 10**9
            else "false",
            applicable=pending is not None or site.command_ambiguous,
            reason="actual_sent_task_wait",
            refs=([pending["event_id"]] if pending else []) + [site.command_ref],
        )
        accepted = site.accepted
        feedback_ok = accepted is not None and all(
            (p := site.points.get(ioa)) is not None
            and p["available_at"] >= accepted["sent_utc_ns"]
            and (ioa != 1006 or abs(p["value"] - accepted["target_kw"]) <= rules.value_tolerance_kw)
            for ioa in (1001, 1006)
        )
        result["feedback_gap"] = state(
            "unknown"
            if site.command_ambiguous
            else "true"
            if accepted is not None
            and not feedback_ok
            and at - accepted["confirmation_at"]
            >= (rules.feedback_gap_cycles + rules.minimum_gap_cycles) * period
            else "false",
            applicable=accepted is not None or site.command_ambiguous,
            reason="positive_confirmation_followed_by_new_point_gap",
            refs=([accepted["event_id"], accepted["confirmation_ref"]] if accepted else [])
            + [p["event_id"] for p in site.points.values()],
        )
        ended = [m for m in site.maintenance if m["window_end_utc_ns"] <= at]
        maintenance = max(ended, key=lambda m: m["window_end_utc_ns"]) if ended else None
        recovery_ok = maintenance is not None and all(
            (p := site.points.get(ioa)) is not None
            and p["available_at"] >= maintenance["window_end_utc_ns"]
            for ioa in (1001, 1006)
        )
        result["post_maintenance_gap"] = state(
            "unknown"
            if maintenance is not None and site.connection not in ("OPEN", "OPEN_MUTED")
            else "true"
            if maintenance is not None
            and not recovery_ok
            and at - maintenance["window_end_utc_ns"]
            >= exemption + rules.minimum_gap_cycles * period
            else "false",
            applicable=maintenance is not None,
            reason="known_maintenance_end_followed_by_business_gap",
            refs=[maintenance["event_id"], site.connection_ref] if maintenance else [],
        )
        values = [r["state"] for r in result.values() if r["applicable"]]
        aggregate = "true" if "true" in values else "unknown" if "unknown" in values else "false"
        return dict(observable_anomaly=aggregate, rules=result)


def iter_observable_intervals(
    rows: Iterable[dict[str, Any]],
    periods: dict[str, int],
    rules: ObservableRules,
    start: int,
    end: int,
) -> Iterator[dict[str, Any]]:
    if start < 0 or end <= start:
        raise ValueError("observable interval must be nonempty and nonnegative")
    engine = ObservableTimeline(periods, rules)
    source = iter(rows)
    next_row = next(source, None)
    intervals: dict[str, dict[str, Any]] = {}
    signatures: dict[str, object] = {}
    for at in range(start, end, rules.evaluation_step_s * 10**9):
        while next_row is not None and next_row["available_at"] < at:
            engine.consume(next_row)
            next_row = next(source, None)
        for station in periods:
            result = engine.evaluate(station, at)
            signature = (
                result["observable_anomaly"],
                tuple(
                    (name, r["state"], r["applicable"], r["reason"])
                    for name, r in result["rules"].items()
                ),
            )
            if signature != signatures.get(station):
                if station in intervals:
                    yield dict(intervals[station], end_utc_ns=at)
                signatures[station] = signature
                intervals[station] = dict(
                    station_id=station,
                    start_utc_ns=at,
                    evaluated_at_utc_ns=at,
                    latest_input_available_at=engine.last_available_at,
                    **result,
                )
    for interval in intervals.values():
        yield dict(interval, end_utc_ns=end)


def master_observable_rows(root: Path, run_id: str) -> Iterator[dict[str, Any]]:
    """Merge source order without sorting away wall-clock regressions in a log."""

    def source(path: Path) -> Iterator[dict[str, Any]]:
        previous = None
        for row in iter_jsonl([path]):
            if row.get("run_id") != run_id:
                raise ValueError("observable source belongs to another run")
            timestamp = row["available_at"]
            if previous is not None and timestamp < previous:
                raise ValueError("observable source has an unmapped clock regression")
            previous = timestamp
            yield row

    paths = sorted((root / "observed").glob("master_events*.jsonl"))
    yield from heapq.merge(*(source(path) for path in paths), key=lambda r: r["available_at"])


def export_observable(root: Path, rules_path: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_bytes())
    if manifest["status"] != "completed":
        raise ValueError("observable export requires finalized evidence")
    rules = ObservableRules.model_validate_json(rules_path.read_bytes())
    config = json.loads((root / "effective_config.json").read_bytes())
    periods = {s["station_id"]: s["telemetry_period_s"] for s in config["stations"]}
    source_paths = sorted((root / "observed").glob("master_events*.jsonl"))
    rows = master_observable_rows(root, manifest["run_id"])
    origin = manifest["scene_clock"]["start_utc_ns"]
    start = origin + config["warmup_s"] * 10**9
    end = origin + config["duration_s"] * 10**9
    final = root / "labels/v11-observable-v1"
    if final.exists():
        raise FileExistsError(f"observable output exists: {final}")
    final.parent.mkdir(parents=True, exist_ok=True)
    # Leave incomplete evidence on failure; only completed exports get the
    # final name. No label files or retained source records are overwritten.
    destination = Path(tempfile.mkdtemp(prefix=".observable-incomplete-", dir=final.parent))
    counts = {value: 0 for value in ("true", "false", "unknown")}
    intervals = 0
    with (destination / "intervals.jsonl").open("x", encoding="utf-8") as output:
        for interval in iter_observable_intervals(rows, periods, rules, start, end):
            output.write(json.dumps(interval, allow_nan=False) + "\n")
            counts[interval["observable_anomaly"]] += (
                interval["end_utc_ns"] - interval["start_utc_ns"]
            )
            intervals += 1
    report = dict(
        rules_sha256=file_sha256(rules_path),
        rules_version=rules.schema_version,
        input_sha256={p.relative_to(root).as_posix(): file_sha256(p) for p in source_paths},
        intervals_sha256=file_sha256(destination / "intervals.jsonl"),
        intervals=intervals,
        station_nanoseconds=counts,
        full_timeline=True,
        injection_identity_used=False,
        evidence_scope="master_only; auxiliary_observable_state_not_service_labels",
        input_coverage="provisional_until_independent_event_QC_and_clock_mapping_are_validated",
        formal_release_eligible=False,
    )
    (destination / "rules.json").write_bytes(rules_path.read_bytes())
    (destination / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    destination.rename(final)
    return report
