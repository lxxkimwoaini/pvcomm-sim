"""Event-scoped mechanism diagnostics; never infer business labels from a schedule."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pvcomm.config.faults import LinkDelay, LinkInterruption
from pvcomm.config.longrun import LongRunEvent
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.dataset import code_record
from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.qc.commands import audit_commands
from pvcomm.qc.delay import audit_delay_operations, measure_delays
from pvcomm.qc.fault import audit_operations, communication_effects
from pvcomm.qc.feedback import sampled_power_state
from pvcomm.qc.maintenance import audit_maintenance
from pvcomm.qc.terminal import audit_terminal_effects
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

VERSION = "v11-event-mechanism-v1"


def journal_integrity(rows: list[dict[str, Any]], manifest: dict[str, Any], event_id: str) -> bool:
    origin, scene = manifest["clock_origin"], manifest["scene_clock"]
    return (
        bool(rows)
        and len({r["event_id"] for r in rows}) == len(rows)
        and all(
            r.get("run_id") == manifest["run_id"]
            and r.get("fault_event_id") == event_id
            and r["ts_event_utc_ns"] == origin["ts_utc_ns"] + r["ts_mono_ns"] - origin["ts_mono_ns"]
            and r["sim_elapsed_ms"] == max(0, r["ts_mono_ns"] - scene["start_mono_ns"]) // 10**6
            for r in rows
        )
        and all(a["ts_mono_ns"] <= b["ts_mono_ns"] for a, b in zip(rows, rows[1:], strict=False))
    )


def physical_before(
    evidence: LongRunEvidence, station_id: str, timestamp: int
) -> dict[str, Any] | None:
    rows = evidence.rows(2).for_station(station_id, include_context=False)
    return next(
        (
            row
            for row in rows.time_window(
                evidence.run_id, "model_mono_ns", 0, timestamp + 1, reverse=True
            )
            if row.get("source") in POWER_STATE_SOURCES
        ),
        None,
    )


def physical_preconditions(
    command: dict[str, Any], state: dict[str, Any] | None, capacity: float, fault_type: str
) -> dict[str, Any]:
    if state is None:
        return dict(passed=False, reason="no_prior_physical_state")
    available, actual = state["p_avail_kw"], state["p_actual_kw"]
    executable = min(command["target_kw"], available, capacity)
    checks = dict(
        available_power=available >= 0.30 * capacity,
        power_change=abs(actual - executable) >= 0.20 * capacity,
        target_bounds=0 <= command["target_kw"] <= capacity,
        device_available=state["enabled"] and state["connected"] and not state["faulted"],
        feedback_deadline=fault_type != "A06" or command["execution_deadline_ms"] <= 50000,
        prior_state=state["model_mono_ns"] <= command["sent_mono_ns"],
    )
    return dict(
        passed=all(checks.values()),
        checks=checks,
        state_event=state["event_id"],
        p_actual_kw=actual,
        p_avail_kw=available,
        target_kw=command["target_kw"],
        executable_target_kw=executable,
        execution_deadline_ms=command["execution_deadline_ms"],
    )


def audit_event(
    evidence: LongRunEvidence, event: LongRunEvent, assessments: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    config = evidence.plan.single_event(event)
    station_id = config.target_stations()[0]
    directory = evidence.root / "truth/longrun/events" / event.fault.event_id
    admission_path, journal_path = directory / "admission.json", directory / "events.jsonl"
    origin = evidence.manifest["scene_clock"]["start_utc_ns"]
    start = origin + max(0, event.reserved_start_s - 60) * 10**9
    end = origin + event.reserved_end_s * 10**9
    result: dict[str, Any] = dict(
        fault_event_id=event.fault.event_id,
        station_id=station_id,
        fault_type=event.fault.fault_type,
        profile=event.profile,
        event_qc_status="invalid",
        fault_applied=None,
        mechanism_passed=False,
        audited_window_utc_ns=[start, end],
        service_label_status="not_evaluated",
        source_hashes={},
    )
    if not admission_path.is_file():
        return dict(result, reason="admission_evidence_missing")
    admission = json.loads(admission_path.read_bytes())
    result["source_hashes"][admission_path.relative_to(evidence.root).as_posix()] = file_sha256(
        admission_path
    )
    result["admission"] = admission
    if admission.get("fault_event_id") != event.fault.event_id:
        return dict(result, reason="cross_event_admission")
    if evidence.execution.get("events", {}).get(event.fault.event_id) != admission:
        return dict(result, reason="admission_execution_mismatch")
    mapping = evidence.manifest["clock_origin"]
    if admission["ts_event_utc_ns"] != (
        mapping["ts_utc_ns"] + admission["ts_mono_ns"] - mapping["ts_mono_ns"]
    ):
        return dict(result, reason="admission_clock_mismatch")
    if not isinstance(admission.get("admitted"), bool):
        return dict(result, reason="admission_decision_invalid")
    if admission["admitted"] is False:
        if journal_path.exists():
            result["source_hashes"][journal_path.relative_to(evidence.root).as_posix()] = (
                file_sha256(journal_path)
            )
            return dict(result, reason="denied_admission_has_journal")
        return dict(
            result,
            reason=admission.get("reason", "not_admitted"),
            event_qc_status="not_executed",
            fault_applied=False,
        )
    if not journal_path.is_file():
        return dict(result, reason="event_journal_missing")
    journal = list(iter_jsonl([journal_path]))
    result["source_hashes"][journal_path.relative_to(evidence.root).as_posix()] = file_sha256(
        journal_path
    )
    if not journal_integrity(journal, evidence.manifest, event.fault.event_id):
        return dict(result, reason="event_journal_identity_or_clock_invalid")
    # These are original measured phases, never planned event timestamps.
    result["actual_phases"] = [
        {key: r[key] for key in ("event_id", "event_type", "ts_mono_ns", "ts_event_utc_ns")}
        for r in journal
        if r["event_type"]
        in ("apply_verified", "fault_active", "restore_verified", "fault_finished")
    ]
    applied = [r for r in journal if r["event_type"] == "apply_verified"]
    result["fault_applied"] = bool(applied)
    master, terminal, states = (evidence.window(i, start, end) for i in range(3))
    captures = evidence.capture_window(start, end)
    if isinstance(event.fault, LinkInterruption):
        operations = audit_operations(config, evidence.manifest, journal)
        effects = (
            communication_effects(config, journal, master, states, captures)
            if operations["passed"]
            else {}
        )
    elif isinstance(event.fault, LinkDelay):
        operations = audit_delay_operations(config, evidence.manifest, journal)
        effects = (
            measure_delays(
                config, evidence.manifest, journal, captures, evidence_window_utc_ns=(start, end)
            )
            if operations["passed"]
            else {}
        )
        for row in effects.get("directions", []):
            row.pop("matched", None)
    else:
        own = [r for r in terminal if r.get("fault_event_id") == event.fault.event_id]
        identity_ok = all(
            r.get("run_id") == evidence.run_id and r.get("station_id") == station_id for r in own
        ) and len({r["event_id"] for r in own}) == len(own)
        effects = audit_terminal_effects(config, terminal, master, captures)
        operations = dict(
            passed=identity_ok
            and all(
                sum(r["event_type"] == kind for r in journal) == 1
                for kind in ("apply_verified", "restore_verified", "fault_active", "fault_finished")
            )
            and all(
                sum(r["event_type"] == kind for r in own) == 1
                for kind in ("terminal_fault_applied", "terminal_fault_restored")
            ),
        )
        phases = {
            kind: [r for r in journal if r["event_type"] == kind]
            for kind in ("apply_verified", "fault_active", "restore_verified", "fault_finished")
        }
        if operations["passed"]:
            applied_at, active_at, restored_at, finished_at = (
                phases[kind][0]["ts_mono_ns"] for kind in phases
            )
            operations["passed"] &= applied_at <= active_at <= restored_at <= finished_at
            finished = phases["fault_finished"][0]
            operations["passed"] &= (
                finished.get("reason") == "scheduled_end"
                and finished.get("was_applied") is True
                and not finished.get("recovery_censored", False)
            )
        if event.maintenance_id is not None:
            # Maintenance authorization is logged before its planned window.
            plans = (
                evidence.rows(0)
                .for_station(station_id, include_context=False)
                .for_types("master_maintenance_plan")
            )
            maintenance_master = [r for r in master if r["event_type"] != "master_maintenance_plan"]
            maintenance_master.extend(
                r for r in plans if r.get("maintenance_id") == event.maintenance_id
            )
            maintenance = audit_maintenance(
                config.background,
                evidence.manifest,
                maintenance_master,
                terminal,
                evidence.window(3, start, end),
                states,
            )
            operations["maintenance"] = maintenance
            operations["passed"] &= maintenance["passed"]
    result.update(operations=operations, communication_effects=effects)
    passed = bool(operations["passed"])
    if not isinstance(event.fault, LinkInterruption):
        passed &= bool(effects.get("passed"))
    else:
        # Mechanism effects are diagnostic facts, independent of service SLA labels.
        passed &= all(
            r["delivery_gap_observed"] and r["recovery_event"] is not None
            if r["targeted"]
            else r["p0_measurement_apdus_inside"] > 0
            for r in effects.get("stations", {}).values()
        ) and bool(effects.get("stations"))
    if event.associated_schedule_id is not None:
        commands = [
            r
            for r in master
            if r["event_type"] == "master_command_sent"
            and r.get("dispatch_id") == event.associated_schedule_id
            and r.get("station_id") == station_id
        ]
        active = [r for r in journal if r["event_type"] == "fault_active"]
        association_ok = len(commands) == len(active) == 1
        inside_activation = False
        physics: dict[str, Any] = dict(
            passed=False, reason="associated_command_missing_or_ambiguous"
        )
        if association_ok:
            command = commands[0]
            result["actual_command"] = {
                key: command[key]
                for key in ("event_id", "task_id", "station_id", "sent_mono_ns", "sent_utc_ns")
            }
            site = next(
                s
                for s in config.background.simulation.protocol.stations
                if s.station_id == station_id
            )
            actual_end = [
                r["ts_mono_ns"] for r in journal if r["event_type"] == "restore_requested"
            ]
            if not actual_end:
                actual_end = [
                    r["ts_mono_ns"] for r in journal if r["event_type"] == "fault_finished"
                ]
            if event.fault.fault_type in ("A05", "A06"):
                actual_end = [
                    r["ts_mono_ns"]
                    for r in terminal
                    if r.get("fault_event_id") == event.fault.event_id
                    and r.get("station_id") == station_id
                    and r["event_type"] == "terminal_fault_restored"
                ]
            inside_activation = (
                len(actual_end) == 1
                and active[0]["ts_mono_ns"] <= command["sent_mono_ns"] < actual_end[0]
            )
            association_ok &= inside_activation
            physics = physical_preconditions(
                command,
                physical_before(evidence, station_id, command["sent_mono_ns"]),
                site.capacity_kw,
                event.fault.fault_type,
            )
            result["command_assessment"] = assessments.get(command["event_id"])
            association_ok &= bool(
                assessments.get(command["event_id"], {}).get("transaction_evidence_valid")
            )
            if event.fault.fault_type == "A06":
                holds = [
                    r
                    for r in terminal
                    if r.get("fault_event_id") == event.fault.event_id
                    and r.get("station_id") == station_id
                    and r["event_type"] == "terminal_fault_feedback_hold"
                ]
                assessment = assessments.get(command["event_id"])
                # The hold is emitted inside actual acceptance before its log callback.
                association_ok &= len(holds) == 1 and bool(assessment)
                if len(holds) == len(actual_end) == 1 and assessment:
                    association_ok &= command["sent_mono_ns"] <= holds[0][
                        "ts_mono_ns"
                    ] < actual_end[0] and assessment.get("accept_event") in effects.get(
                        "stations", {}
                    ).get(station_id, {}).get("accepted_events", [])
        result.update(
            command_inside_actual_activation=inside_activation,
            command_association_passed=association_ok,
            physical_preconditions=physics,
        )
        passed &= association_ok and physics["passed"]
    result.update(
        mechanism_passed=passed,
        event_qc_status="valid" if passed else "invalid",
        reason="mechanism_verified" if passed else "mechanism_or_preconditions_failed",
    )
    return result


def assess_longrun_commands(evidence: LongRunEvidence) -> dict[str, dict[str, Any]]:
    assessments = {}
    for site in evidence.plan.background.simulation.protocol.stations:

        def reachable(
            target: float,
            row: dict[str, Any],
            station: str = site.station_id,
            ca: int = site.common_address,
            address: str = site.address,
        ) -> float | None:
            state = sampled_power_state(
                evidence.rows(2),
                row,
                station,
                evidence.run_id,
                row["feedback_not_before_mono_ns"],
                target,
                objects=evidence.rows(3),
                sends=evidence.rows(4),
                common_address=ca,
                address=address,
            )
            return min(target, state["p_avail_kw"]) if state else None

        for assessment in audit_commands(
            evidence.rows(0),
            evidence.rows(1),
            evidence.rows(3),
            site.station_id,
            site.common_address,
            site.address,
            reachable,
        ):
            assessments[assessment["command_event"]] = assessment
    return assessments


def collect_event_reviews(
    evidence: LongRunEvidence, assessments: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    events = []
    for event in evidence.plan.events:
        try:
            events.append(audit_event(evidence, event, assessments))
        except (ValueError, KeyError, StopIteration) as exc:
            events.append(
                dict(
                    fault_event_id=event.fault.event_id,
                    station_id=evidence.plan.single_event(event).target_stations()[0],
                    fault_type=event.fault.fault_type,
                    mechanism_passed=False,
                    event_qc_status="invalid",
                    reason="event_evidence_inconsistent",
                    error=f"{type(exc).__name__}: {exc}",
                    service_label_status="not_evaluated",
                )
            )
    return events


def evaluate_longrun_events(root: Path) -> dict[str, Any]:
    with LongRunEvidence(root) as evidence:
        assessments = assess_longrun_commands(evidence)
        events = collect_event_reviews(evidence, assessments)
        return dict(
            qc_version=VERSION,
            run_id=evidence.run_id,
            events=events,
            all_mechanisms_passed=bool(events) and all(r["mechanism_passed"] for r in events),
            captures={
                name: {k: v for k, v in c.items() if k != "apdus"}
                for name, c in evidence.captures.items()
            },
            source_hashes=evidence.hashes,
            command_assessments=list(assessments.values()),
            manifest_sha256=file_sha256(root / "manifest.json"),
            protocol_quality_status="not_evaluated",
            service_labels_status="not_evaluated",
            formal_release_eligible=False,
            engineering_gate_complete=False,
            **code_record(),
        )
