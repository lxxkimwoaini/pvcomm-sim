"""Diagnostic normal schedule acceptance; not an anomaly label generator."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from pvcomm.business.dispatch import allocate
from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.scenes import (
    AllocationTask,
    InterrogationTask,
    ScenarioConfig,
    SetpointTask,
    canonical_hash,
    instantiate_scenario,
    load_scenario,
)
from pvcomm.qc.experiment import evaluate_experiment
from pvcomm.qc.maintenance import audit_maintenance
from pvcomm.qc.schedule_index import (
    Rows,
    ScheduleEvidence,
    event_rows,
    prior_state,
    protocol_rows,
    window_rows,
)
from pvcomm.storage.hashing import file_sha256

VERSION = "v04-normal-schedule-v2"
GROUP_VERSION = "v04-normal-schedule-v3"
LONGRUN_VERSION = "v11-normal-schedule-v1"


def version_for(scenario: ScenarioConfig) -> str:
    if scenario.schema_version == "0.4-scenario.3":
        return LONGRUN_VERSION
    return GROUP_VERSION if scenario.maintenance_windows else VERSION


def normal_transport_quality(experiment: dict[str, Any]) -> dict[str, Any]:
    """Normal cases retain the original strict P0/P1 correspondence gate."""
    endpoints = experiment["transport_observations"]
    return {
        "passed": bool(endpoints) and all(r["same_bytes"] for r in endpoints.values()),
        "evidence": endpoints,
    }


def audit_schedule(
    scenario: ScenarioConfig,
    master: Rows,
    terminal: Rows,
    objects: Rows,
    assessments: dict[str, list[dict[str, Any]]],
    states: Rows,
) -> dict[str, Any]:
    """Compare intent to independent protocol/terminal evidence, fail on omissions."""
    tasks = scenario.expanded_schedule()
    started = list(event_rows(master, "master_schedule_started"))
    finished = list(event_rows(master, "master_schedule_finished"))
    commands = list(event_rows(master, "master_command_sent"))
    not_sent = list(event_rows(master, "master_command_not_sent"))
    expected_commands = {
        (task.schedule_id, station)
        for task in tasks
        if not isinstance(task, InterrogationTask)
        for station in task.station_ids
    }
    actual_commands = [(r.get("dispatch_id"), r["station_id"]) for r in commands]
    wire_commands = [r for r in protocol_rows(objects, 50) if r["cot"] == 6]
    plan_valid = (
        len(actual_commands) == len(expected_commands)
        and set(actual_commands) == expected_commands
        and not not_sent
        and len(started) == len(finished) == len(tasks)
        and len(wire_commands) == len(commands)
    )
    task_evidence = []
    all_assessed = {r["command_event"]: r for rows in assessments.values() for r in rows}
    stations = {s.station_id: s for s in scenario.simulation.protocol.stations}
    for task in tasks:
        begin = [r for r in started if r["dispatch_id"] == task.schedule_id]
        end = [r for r in finished if r["dispatch_id"] == task.schedule_id]
        ok = len(begin) == len(end) == 1
        ok &= bool(
            begin
            and end
            and begin[0]["sim_elapsed_ms"] >= task.at_s * 1000
            and begin[0]["ts_mono_ns"] <= end[0]["ts_mono_ns"]
            and begin[0]["station_ids"] == list(task.station_ids)
            and begin[0]["kind"] == task.kind
        )
        evidence: dict[str, Any] = {
            "schedule_id": task.schedule_id,
            "started_event": begin[0]["event_id"] if len(begin) == 1 else None,
            "finished_event": end[0]["event_id"] if len(end) == 1 else None,
            "start_lateness_ms": begin[0]["sim_elapsed_ms"] - task.at_s * 1000
            if len(begin) == 1
            else None,
        }
        if isinstance(task, InterrogationTask):
            gi_evidence = []
            for station_id in task.station_ids:
                requests = [
                    r
                    for r in event_rows(master, "master_interrogation_requested")
                    if r["station_id"] == station_id and r["dispatch_id"] == task.schedule_id
                ]
                results = [
                    r
                    for r in event_rows(master, "master_interrogation_result")
                    if r["station_id"] == station_id and r["dispatch_id"] == task.schedule_id
                ]
                address = stations[station_id].address
                own = (
                    [
                        r
                        for r in window_rows(
                            objects, requests[0]["available_at"], results[0]["available_at"]
                        )
                        if r["ca"] == stations[station_id].common_address
                    ]
                    if requests and results
                    else []
                )
                wire = [
                    r
                    for r in own
                    if r["type_id"] == 100 and r["cot"] == 6 and r["dst_ip"] == address
                ]
                responses = [
                    r
                    for r in own
                    if wire
                    and r["flow_id"] == wire[0]["flow_id"]
                    and r["src_ip"] == address
                    and not r.get("negative_confirm")
                    and not r.get("test_flag")
                    and r["available_at"] >= wire[0]["available_at"]
                ]
                cots = {r["cot"] for r in responses if r["type_id"] == 100}
                measurements = {r["ioa"] for r in responses if r["cot"] == 20}
                gi_ok = (
                    len(requests) == len(results) == len(wire) == 1
                    and results[0]["success"]
                    and {7, 10}.issubset(cots)
                    and {1001, 1006}.issubset(measurements)
                )
                ok &= gi_ok
                gi_evidence.append(
                    {
                        "station_id": station_id,
                        "passed": bool(gi_ok),
                        "request_event": requests[0]["event_id"] if len(requests) == 1 else None,
                        "response_apdus": sorted({r["apdu_id"] for r in responses}),
                    }
                )
            evidence["interrogations"] = gi_evidence
        else:
            selected = [r for r in commands if r.get("dispatch_id") == task.schedule_id]
            command_evidence = []
            for command in selected:
                assessment = all_assessed.get(command["event_id"])
                command_ok = bool(
                    assessment
                    and assessment["transaction_evidence_valid"]
                    and assessment["outcome"] in ("accepted_complete", "rejected")
                    and begin
                    and end
                    and begin[0]["ts_mono_ns"] <= command["ts_mono_ns"] <= end[0]["ts_mono_ns"]
                )
                if isinstance(task, SetpointTask):
                    command_ok &= (
                        command["station_id"] in task.targets_kw
                        and abs(command["target_kw"] - task.targets_kw[command["station_id"]])
                        <= 0.0001
                    )
                if assessment and assessment["outcome"] == "rejected":
                    rejection = [
                        r for r in terminal if r["event_id"] == assessment["rejection_event"]
                    ]
                    previous = prior_state(states, command["station_id"], command["ts_mono_ns"])
                    command_ok &= bool(
                        previous
                        and rejection
                        and (not previous["enabled"] or not previous["connected"])
                        and not previous["faulted"]
                        and rejection[0]["accepted_setpoint_kw"] == previous["p_set_accepted_kw"]
                    )
                ok &= command_ok
                command_evidence.append({"passed": command_ok, "assessment": assessment})
            if isinstance(task, AllocationTask):
                allocations = [
                    r
                    for r in event_rows(master, "master_dispatch_allocated")
                    if r["dispatch_id"] == task.schedule_id
                ]
                ok &= bool(
                    len(allocations) == 1
                    and not allocations[0]["excluded_observations"]
                    and set(allocations[0]["targets_kw"]) == set(task.station_ids)
                    and abs(
                        allocations[0]["allocated_kw"]
                        + allocations[0]["unallocated_kw"]
                        - task.total_kw
                    )
                    < 0.0001
                )
                if len(allocations) == 1:
                    allocation = allocations[0]
                    inputs = allocation.get("observed_available_kw")
                    if task.allocation == "observed_available":
                        ok &= isinstance(inputs, dict) and set(inputs) == set(task.station_ids)
                        if isinstance(inputs, dict):
                            for station_id, value in inputs.items():
                                observations = [
                                    r
                                    for r in window_rows(
                                        event_rows(master, "master_observed_point"),
                                        allocation["available_at"]
                                        - (stations[station_id].telemetry_period_s * 2 + 1) * 10**9
                                        + 1,
                                        allocation["available_at"] + 1,
                                    )
                                    if r["event_type"] == "master_observed_point"
                                    and r.get("station_id") == station_id
                                    and r.get("ioa") == 1008
                                    and r.get("quality_valid") is not False
                                    and r.get("value") == value
                                    and 0
                                    <= allocation["available_at"] - r["available_at"]
                                    < (stations[station_id].telemetry_period_s * 2 + 1)
                                    * 1_000_000_000
                                ]
                                ok &= bool(observations)
                    else:
                        ok &= inputs is None
                    if inputs is None or (
                        isinstance(inputs, dict) and set(inputs) == set(task.station_ids)
                    ):
                        expected_targets, remainder = allocate(
                            task.total_kw,
                            {s: stations[s].capacity_kw for s in task.station_ids},
                            inputs,
                        )
                        ok &= allocation["targets_kw"] == expected_targets
                        ok &= abs(allocation["unallocated_kw"] - remainder) < 0.0001
                        ok &= all(
                            abs(r["target_kw"] - expected_targets.get(r["station_id"], -1)) < 0.0001
                            for r in selected
                        )
                evidence["allocation_events"] = [r["event_id"] for r in allocations]
            evidence["commands"] = command_evidence
        evidence["passed"] = bool(ok)
        task_evidence.append(evidence)
    return {
        "passed": plan_valid and all(t["passed"] for t in task_evidence),
        "plan_membership_valid": plan_valid,
        "expected_commands": len(expected_commands),
        "actual_commands": len(commands),
        "wire_commands": len(wire_commands),
        "commands_not_sent": [r["event_id"] for r in not_sent],
        "tasks": task_evidence,
    }


def audit_normal_evidence(
    scenario: ScenarioConfig,
    manifest: dict[str, Any],
    assessments: dict[str, list[dict[str, Any]]],
    master: Rows,
    terminal: Rows,
    objects: Rows,
    states: Rows,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    business = audit_schedule(scenario, master, terminal, objects, assessments, states)
    maintenance: dict[str, Any] = (
        audit_maintenance(scenario, manifest, master, terminal, objects, states)
        if scenario.maintenance_windows
        else {"passed": True, "stations": {}}
    )
    stations = scenario.simulation.protocol.stations
    seen: dict[str, set[int]] = {s.station_id: set() for s in stations}
    cots: dict[int, set[int]] = {s.common_address: set() for s in stations}
    for row in event_rows(master, "master_observed_point"):
        station = row.get("station_id")
        if (
            station in seen
            and row.get("quality_valid") is not False
            and row["value"] is not None
            and row["sim_elapsed_ms"] >= 0
        ):
            seen[station].add(row["ioa"])
    for row in protocol_rows(objects, 100):
        if row["ca"] in cots:
            cots[row["ca"]].add(row["cot"])
    telemetry = {
        s.station_id: dict(
            passed={1001, 1002, 1003, 1006, 2001}.issubset(seen[s.station_id])
            and {6, 7, 10}.issubset(cots[s.common_address]),
            seen_ioas=sorted(seen[s.station_id]),
            gi_cots=sorted(cots[s.common_address]),
        )
        for s in stations
    }
    return business, maintenance, telemetry


def normal_control_summary(
    plan: LongRunConfig,
    master: Rows,
    assessments: dict[str, list[dict[str, Any]]],
    business: dict[str, Any],
) -> dict[str, Any]:
    """Regular controls only; retain linked faults and local negative tests separately."""
    associated = {e.associated_schedule_id for e in plan.events if e.associated_schedule_id}
    outcomes = {r["command_event"]: r for rows in assessments.values() for r in rows}
    task_audits = {t["schedule_id"]: t for t in business["tasks"]}
    sent = list(event_rows(master, "master_command_sent"))
    not_sent = list(event_rows(master, "master_command_not_sent"))
    stations: dict[str, Any] = {}
    negative = []
    for station in plan.background.simulation.protocol.stations:
        sid = station.station_id
        tasks = []
        for task in plan.background.expanded_schedule():
            if isinstance(task, InterrogationTask) or sid not in task.station_ids:
                continue
            if task.schedule_id in associated:
                continue
            enabled = True
            for operation in sorted(
                plan.background.simulation.device_operations, key=lambda o: o.at_s
            ):
                if operation.station_id == sid and operation.at_s <= task.at_s:
                    enabled = operation.enabled
            if not enabled:
                audit = task_audits[task.schedule_id]
                negative.append(
                    dict(
                        schedule_id=task.schedule_id,
                        station_id=sid,
                        passed=audit["passed"]
                        and bool(audit.get("commands"))
                        and all(
                            c["assessment"] and c["assessment"]["outcome"] == "rejected"
                            for c in audit["commands"]
                        ),
                    )
                )
            else:
                tasks.append(task)
        details = []
        for task in tasks:
            own = [
                r
                for r in sent
                if r.get("dispatch_id") == task.schedule_id and r["station_id"] == sid
            ]
            rejected = [
                r
                for r in not_sent
                if r.get("dispatch_id") == task.schedule_id and r["station_id"] == sid
            ]
            assessment = outcomes.get(own[0]["event_id"]) if len(own) == 1 else None
            passed = bool(
                len(own) == 1
                and not rejected
                and assessment
                and assessment["transaction_evidence_valid"]
                and assessment["outcome"] == "accepted_complete"
                and task_audits[task.schedule_id]["passed"]
            )
            details.append(
                dict(
                    schedule_id=task.schedule_id,
                    sent=len(own),
                    passed=passed,
                    outcome=assessment["outcome"] if assessment else "not_sent",
                    not_sent_events=[r["event_id"] for r in rejected],
                )
            )
        stations[sid] = dict(
            planned=len(tasks),
            sent=sum(t["sent"] for t in details),
            success=sum(t["passed"] for t in details),
            failed=sum(bool(t["sent"]) and not t["passed"] for t in details),
            unsent=sum(not t["sent"] for t in details),
            tasks=details,
        )
    return dict(
        passed=all(r["success"] == r["planned"] for r in stations.values()),
        stations=stations,
        excluded_fault_schedule_ids=sorted(associated),
        local_negative_confirmations=dict(
            passed=all(r["passed"] for r in negative), tasks=negative
        ),
    )


def qc_schedule(
    root: Path, *, destination: Path | None = None, experiment: dict[str, Any] | None = None
) -> dict[str, Any]:
    folder = root / "truth/scenario"
    scenario = ScenarioConfig.model_validate_json((folder / "effective.json").read_bytes())
    version = version_for(scenario)
    destination = destination or root / "qc" / version
    if destination.exists():
        raise FileExistsError(f"schedule QC exists: {destination}")
    manifest = json.loads((root / "manifest.json").read_bytes())
    metadata = manifest["scenario_contract"]
    plan = json.loads((folder / "expanded-plan.json").read_bytes())
    integrity = (
        instantiate_scenario(load_scenario(folder / "source.yaml"), manifest["run_id"]) == scenario
        and canonical_hash(scenario.model_dump(mode="json")) == metadata["effective_sha256"]
        and file_sha256(folder / "source.yaml") == metadata["source_sha256"]
        and plan == [t.model_dump(mode="json") for t in scenario.expanded_schedule()]
        and canonical_hash(plan) == metadata["plan_sha256"]
        and scenario.simulation.model_dump(mode="json")
        == json.loads((root / "power_config.json").read_bytes())
    )
    experiment = evaluate_experiment(root) if experiment is None else experiment
    transport = normal_transport_quality(experiment)
    repository = Path(__file__).resolve().parents[3]
    evaluator = subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()
    evaluator_dirty = bool(
        subprocess.check_output(["git", "-C", str(repository), "status", "--porcelain"], text=True)
    )
    with ScheduleEvidence(root) as evidence:
        business, maintenance, telemetry = audit_normal_evidence(
            scenario,
            manifest,
            experiment["command_assessments"],
            evidence.rows(0),
            evidence.rows(1),
            evidence.rows(2),
            evidence.rows(3),
        )
        normal_controls = None
        if (root / "truth/longrun/effective.json").exists():
            longrun = LongRunConfig.model_validate_json(
                (root / "truth/longrun/effective.json").read_bytes()
            )
            normal_controls = normal_control_summary(
                longrun, evidence.rows(0), experiment["command_assessments"], business
            )
    # Retain independent normal grid/status/maintenance checks, even when the
    # legacy fixed command counts intentionally do not apply to an explicit plan.
    normal = experiment["normal_regression"]["checks"]
    context = {k: v for k, v in normal.items() if k != "three_station_business_loop"}
    report = {
        "qc_version": version,
        "run_id": manifest["run_id"],
        "run_code_version": manifest["code_version"],
        "evaluation_code_version": evaluator,
        "evaluation_code_dirty": evaluator_dirty,
        "scope": "Oracle_normal_schedule_acceptance_not_anomaly_labels",
        "configuration_integrity": integrity,
        "experiment_quality": experiment,
        "scheduled_business": business,
        "normal_controls": normal_controls,
        "authorized_maintenance": maintenance,
        "telemetry_and_initial_interrogation": telemetry,
        "normal_context": context,
        "normal_transport": transport,
        "passed": integrity
        and not evaluator_dirty
        and experiment["passed"]
        and transport["passed"]
        and business["passed"]
        and maintenance["passed"]
        and all(r["business_recovered_within_deadline"] for r in maintenance["stations"].values())
        and all(v["passed"] for v in telemetry.values())
        and all(v["passed"] for v in context.values()),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".schedule-qc-", dir=destination.parent) as temp:
        stage = Path(temp) / "report"
        stage.mkdir()
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return report
