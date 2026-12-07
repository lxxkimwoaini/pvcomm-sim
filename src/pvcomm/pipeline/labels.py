"""Offline Oracle labeling from retained evidence; never an M2 input path."""

from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import chain
from pathlib import Path
from typing import Any, Literal

from pvcomm.capture.artifacts import capture_members
from pvcomm.config.faults import FaultScenarioConfig
from pvcomm.config.power import power_document
from pvcomm.domain.labels import EventLabel, EvidenceRef, ServiceFinding
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.qc.feedback import sampled_power_state
from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRecords, EvidenceRows
from pvcomm.storage.parquet import iter_jsonl, read_jsonl

VERSION = "v04-label-v3"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def record_identity(row: dict[str, Any]) -> str:
    return str(row["event_id"]) if "event_id" in row else f"{row['apdu_id']}:{row['object_index']}"


@dataclass
class LabelInputs:
    root: Path
    manifest: dict[str, Any]
    master: Sequence[dict[str, Any]]
    terminal: Sequence[dict[str, Any]]
    states: Sequence[dict[str, Any]]
    objects: Sequence[dict[str, Any]]
    report: dict[str, Any]
    report_path: Path
    hashes: dict[str, str]
    records: Mapping[str, tuple[str, dict[str, Any]]]
    index: EvidenceIndex | None = None
    sends: Sequence[dict[str, Any]] | None = None

    def sampled_power(
        self, row: dict[str, Any], station: str, after: int, target: float
    ) -> dict[str, Any] | None:
        sites = list(power_document(self.root / "power_config.json").protocol.stations)
        site = next(site for site in sites if site.station_id == station)
        return sampled_power_state(
            self.states,
            row,
            station,
            self.manifest["run_id"],
            after,
            target,
            objects=self.objects,
            sends=self.sends,
            common_address=site.common_address,
            address=self.manifest["network"]["addresses"][sites.index(site)],
        )

    def __enter__(self) -> LabelInputs:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        if self.index is not None:
            self.index.close()

    def for_station(self, station: str) -> LabelInputs:
        if self.index is None:
            return self  # Mutable synthetic fixtures retain the legacy list behavior.
        return replace(
            self,
            master=EvidenceRows(self.index, 0, station),
            terminal=EvidenceRows(self.index, 1, station),
            states=EvidenceRows(self.index, 2, station),
            objects=EvidenceRows(self.index, 3, station),
        )

    def ref(self, row: dict[str, Any], *, online: bool = False) -> EvidenceRef:
        identity = record_identity(row)
        path, actual = self.records[identity]
        if actual != row:
            raise ValueError("record identity collision")
        tier: Literal["M1", "M2", "Oracle"] = (
            "M2"
            if path.startswith("observed/")
            else "M1"
            if path.startswith("parsed/")
            else "Oracle"
        )
        return EvidenceRef(
            path=path,
            sha256=self.hashes[path],
            record_id=identity,
            tier=tier,
            available_at=row.get("available_at"),
            role="online" if online else "retrospective",
        )

    def file_ref(self, path: Path) -> EvidenceRef:
        relative = path.relative_to(self.root).as_posix()
        return EvidenceRef(
            path=relative, sha256=self.hashes[relative], tier="Oracle", role="retrospective"
        )


def load_label_inputs(root: Path, *, indexed: bool = True) -> LabelInputs:
    """Caller owns the temporary index; use a with block or explicit close()."""
    manifest = json.loads((root / "manifest.json").read_bytes())
    if "longrun_contract" in manifest:
        raise ValueError(
            "long-run evidence requires event-scoped QC and labels; legacy path refused"
        )
    fault = root / "truth/fault/effective.json"
    if fault.exists():
        config = FaultScenarioConfig.model_validate_json(fault.read_bytes())
        if config.fault.fault_type == "A01":
            from pvcomm.qc.fault import VERSION as qc_version

            if not (root / "qc" / qc_version / "report.json").exists():
                qc_version = "v04-a01-mechanism-v4"  # Existing frozen evidence remains readable.
        elif config.fault.fault_type == "A02":
            from pvcomm.qc.delay import VERSION as qc_version
        else:
            from pvcomm.qc.terminal import version_for

            qc_version = version_for(config)
    else:
        from pvcomm.qc.schedule import VERSION as qc_version

        scenario_path = root / "truth/scenario/effective.json"
        if scenario_path.is_file():
            from pvcomm.config.scenes import ScenarioConfig
            from pvcomm.qc.schedule import version_for as schedule_version_for

            qc_version = schedule_version_for(
                ScenarioConfig.model_validate_json(scenario_path.read_bytes())
            )
    report_path = root / "qc" / qc_version / "report.json"
    report = json.loads(report_path.read_bytes())
    if report["run_id"] != manifest["run_id"]:
        raise ValueError("QC belongs to another run")
    groups = (
        list((root / "observed").glob("master_events*.jsonl")),
        list((root / "truth").glob("terminal_events*.jsonl")),
        list((root / "truth").glob("electrical_state*.jsonl")),
        [root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl"],
    )
    hashes: dict[str, str] = {}
    records: dict[str, tuple[str, dict[str, Any]]] = {}
    rows: list[Sequence[dict[str, Any]]] = []
    index = EvidenceIndex(root) if indexed else None
    try:
        addresses = {
            s.common_address: (s.station_id, address)
            for s, address in zip(
                power_document(root / "power_config.json").protocol.stations,
                manifest["network"]["addresses"],
                strict=True,
            )
        }
        for number, paths in enumerate(groups):
            group = []
            for path in sorted(paths):
                relative = path.relative_to(root).as_posix()
                hashes[relative] = file_sha256(path)
                located = (
                    index.file_records(path) if index else ((r, None) for r in iter_jsonl([path]))
                )
                for row, location in located:
                    if row.get("run_id") != manifest["run_id"]:
                        raise ValueError("cross-run source evidence")
                    identity = record_identity(row)
                    if index is None:
                        if identity in records:
                            raise ValueError("duplicate source record identity")
                        records[identity] = relative, row
                        group.append(row)
                    else:
                        station = row.get("station_id")
                        if number == 3:
                            endpoint = addresses.get(row.get("ca", -1))
                            station = (
                                endpoint[0]
                                if endpoint
                                and endpoint[1] in (row.get("src_ip"), row.get("dst_ip"))
                                else None
                            )
                        index.add(identity, relative, number, station, row, location=location)
            rows.append(EvidenceRows(index, number) if index else group)
        if index:
            index.freeze()
    except BaseException:
        if index:
            index.close()
        raise
    try:
        files = [root / "manifest.json", root / "power_config.json", report_path]
        files += [path for c in manifest["captures"] for path, _ in capture_members(root, c)]
        files += list((root / "truth/scenario").glob("*.json"))
        files += list((root / "truth/fault").glob("*.json*"))
        files += list((root / "truth/fault").glob("*.yaml"))
        for path in files:
            hashes[path.relative_to(root).as_posix()] = file_sha256(path)
    except BaseException:
        if index:
            index.close()
        raise
    return LabelInputs(
        root,
        manifest,
        rows[0],
        rows[1],
        rows[2],
        rows[3],
        report,
        report_path,
        hashes,
        EvidenceRecords(index) if index else records,
        index,
    )


def reception_findings(
    inputs: LabelInputs, station_id: str, period_s: float
) -> list[ServiceFinding]:
    """Reception freshness, not an unsupported claim about device sample age."""
    master = inputs.master
    context = (
        master.for_types(
            "master_business_started", "master_business_finished", "master_maintenance_plan"
        )
        if isinstance(master, EvidenceRows)
        else master
    )
    began = [r for r in context if r["event_type"] == "master_business_started"]
    ended = [r for r in context if r["event_type"] == "master_business_finished"]
    if len(began) != 1 or len(ended) != 1:
        raise ValueError("labeling needs an unambiguous business observation interval")
    start, end = began[0]["available_at"], ended[0]["available_at"]
    # Existing master observation policy, not a newly relaxed experiment gate.
    budget = int((2 * period_s + 1) * 1e9)
    plans = [
        r
        for r in context
        if r["event_type"] == "master_maintenance_plan"
        and r.get("station_id") == station_id
        and r["available_at"] <= r["window_start_utc_ns"]
    ]
    exemptions = [
        (r["window_start_utc_ns"], r["window_end_utc_ns"] + int(r["recovery_deadline_s"] * 1e9), r)
        for r in plans
    ]
    findings: list[ServiceFinding] = []
    for ioa in (1001, 1002, 1003, 1008, 2001):
        samples = (
            master.for_station(station_id).valid_points(ioa, end)
            if isinstance(master, EvidenceRows)
            else iter(
                sorted(
                    (
                        r
                        for r in master
                        if r["event_type"] == "master_observed_point"
                        and r.get("station_id") == station_id
                        and r.get("ioa") == ioa
                        and r.get("quality_valid") is True
                        and r.get("value") is not None
                        and r["available_at"] < end
                    ),
                    key=lambda r: r["available_at"],
                )
            )
        )
        previous = None
        for following in chain(samples, [None]):
            if following is not None and following["available_at"] <= start:
                previous = following
                continue
            expires = (previous["available_at"] if previous else start) + budget
            gap_end = following["available_at"] if following else end
            pieces: list[tuple[int, int, list[dict[str, Any]]]] = [
                (max(start, expires), gap_end, [])
            ]
            for left, right, plan in exemptions:
                revised = []
                for a, b, prior_plans in pieces:
                    if a < right and left < b:
                        if a < left:
                            revised.append((a, left, prior_plans + [plan]))
                        if right < b:
                            revised.append((right, b, prior_plans + [plan]))
                    else:
                        revised.append((a, b, prior_plans))
                pieces = revised
            for a, b, plan_refs in pieces:
                if a >= b:
                    continue
                refs = (
                    [inputs.ref(previous, online=True)]
                    if previous
                    else [inputs.ref(began[0], online=True)]
                )
                refs.extend(inputs.ref(r, online=True) for r in plan_refs)
                refs.append(inputs.ref(following if following else ended[0]))
                findings.append(
                    ServiceFinding(
                        finding_id=f"f_{station_id}_{ioa}_{len(findings):06d}",
                        kind="reception_freshness",
                        station_id=station_id,
                        ioa=ioa,
                        outcome="reception_freshness_expired",
                        service_violation=True,
                        label_status="valid",
                        start_utc_ns=a,
                        end_utc_ns=b,
                        observable_at_utc_ns=a,
                        recovery_utc_ns=b if following and b == gap_end else None,
                        recovery_censored=not (following and b == gap_end),
                        evidence=tuple(refs),
                    )
                )
            previous = following
    return findings


def command_findings(inputs: LabelInputs, station_id: str) -> list[ServiceFinding]:
    quality = inputs.report.get("experiment_quality", inputs.report.get("experiment", {}))
    assessments = quality.get("command_assessments", {}).get(station_id, [])
    commands = {
        r["event_id"]: r
        for r in (
            inputs.master.for_types("master_command_sent")
            if isinstance(inputs.master, EvidenceRows)
            else inputs.master
        )
        if r["event_type"] == "master_command_sent" and r.get("station_id") == station_id
    }
    if {r["command_event"] for r in assessments} != set(commands):
        raise ValueError("command assessment coverage is incomplete")
    station = next(
        s
        for s in power_document(inputs.root / "power_config.json").protocol.stations
        if s.station_id == station_id
    )
    findings: list[ServiceFinding] = []
    run_id = inputs.manifest["run_id"]

    def apdu_rows(identity: str | None) -> list[dict[str, Any]]:
        return (
            list(inputs.objects.apdu_objects(identity))
            if isinstance(inputs.objects, EvidenceRows)
            else [r for r in inputs.objects if r["apdu_id"] == identity]
        )

    def prior_state(timestamp: int, *, last_tie: bool = False) -> dict[str, Any] | None:
        if isinstance(inputs.states, EvidenceRows):
            candidates = inputs.states.for_station(station_id, include_context=False).time_window(
                run_id, "model_mono_ns", 0, timestamp + 1, reverse=True
            )
            result = None
            for candidate in candidates:
                if candidate.get("source") not in POWER_STATE_SOURCES:
                    continue
                if result is not None and candidate["model_mono_ns"] != result["model_mono_ns"]:
                    break
                result = candidate
                if not last_tie:
                    break
            return result
        states = [
            r
            for r in inputs.states
            if r["station_id"] == station_id
            and r.get("source") in POWER_STATE_SOURCES
            and r.get("model_mono_ns", 0) <= timestamp
        ]
        if last_tie:
            states.sort(key=lambda r: r.get("model_mono_ns", 0))
            return states[-1] if states else None
        return max(states, key=lambda r: r["model_mono_ns"]) if states else None

    def valid_points(ioa: int, before: int, after_mono: int) -> Iterable[dict[str, Any]]:
        if isinstance(inputs.master, EvidenceRows):
            return inputs.master.for_station(station_id, include_context=False).valid_points(
                ioa, before, after_mono_ns=after_mono
            )
        return sorted(
            (
                r
                for r in inputs.master
                if r["event_type"] == "master_observed_point"
                and r.get("station_id") == station_id
                and r.get("ioa") == ioa
                and r.get("quality_valid") is True
                and r.get("value") is not None
                and r["ts_mono_ns"] >= after_mono
                and r["available_at"] < before
            ),
            key=lambda r: r["available_at"],
        )

    coverage = (
        (
            next(inputs.master.time_window(run_id, "available_at", 0, 2**63 - 1, reverse=True))
            if isinstance(inputs.master, EvidenceRows)
            else max(inputs.master, key=lambda r: r["available_at"])
        )
        if assessments
        else None
    )
    for assessment in assessments:
        command = commands[assessment["command_event"]]
        start = command["sent_utc_ns"]
        outcome = assessment["outcome"]
        violation = outcome in ("confirmation_timeout", "feedback_missing")
        known = assessment["transaction_evidence_valid"]
        if outcome == "feedback_missing" and assessment.get("setpoint_feedback_event"):
            acceptance = inputs.records.get(assessment.get("accept_event", ""))
            available_power = (
                inputs.master.time_window(
                    run_id,
                    "ts_mono_ns",
                    acceptance[1]["ts_mono_ns"],
                    assessment["execution_end_mono_ns_exclusive"],
                )
                if isinstance(inputs.master, EvidenceRows) and acceptance
                else inputs.master
            )
            delivered_power = any(
                True
                for r in available_power
                if acceptance is not None
                and r["event_type"] == "master_observed_point"
                and r.get("station_id") == station_id
                and r.get("ioa") == 1001
                and r.get("quality_valid") is True
                and r.get("value") is not None
                and acceptance[1]["ts_mono_ns"]
                <= r["ts_mono_ns"]
                < assessment["execution_end_mono_ns_exclusive"]
            )
            if delivered_power:
                # Delivery occurred. An execution mismatch needs physical diagnosis;
                # it is not evidence of a missing communication feedback message.
                outcome, known, violation = "execution_result_uncertain", False, False
        refs = [inputs.ref(command, online=True)]
        for key in (
            "accept_event",
            "response_event",
            "setpoint_feedback_event",
            "power_feedback_event",
            "negative_response_event",
            "rejection_event",
        ):
            identity = assessment.get(key)
            if identity:
                refs.append(inputs.ref(inputs.records[identity][1]))
        status: Literal["valid", "uncertain", "invalid"] = "valid" if known else "uncertain"
        if outcome == "rejected":
            state = prior_state(command["sent_mono_ns"], last_tie=True)
            if not state or state["faulted"] or (state["enabled"] and state["connected"]):
                known, status = False, "uncertain"
            elif state:
                refs.append(inputs.ref(state))
        deadline = (
            start
            + int(
                command["deadline_ms"]
                if outcome == "confirmation_timeout"
                else command["execution_deadline_ms"]
            )
            * 1_000_000
        )
        wire = next(iter(apdu_rows(assessment.get("wire_apdu"))), None)
        following = min(
            (
                r["sent_utc_ns"]
                for r in commands.values()
                if r["sent_utc_ns"] > start and r["ioa"] == command["ioa"]
            ),
            default=2**63 - 1,
        )
        # Business observation records establish that the deadline was observed.
        for key in ("wire_apdu", "wire_ack_apdu", "negative_ack_apdu"):
            matching = apdu_rows(assessment.get(key))
            if len(matching) == 1:
                refs.append(inputs.ref(matching[0], online=matching[0]["available_at"] <= deadline))
        assert coverage is not None
        refs.append(inputs.ref(coverage))
        recovery = None
        recovery_kind: (
            Literal["late_positive_confirmation", "late_negative_confirmation", "feedback"] | None
        ) = None
        execution_recovery = None
        if violation:
            if outcome == "confirmation_timeout":
                objects = (
                    inputs.objects.protocol_window(run_id, 50, deadline, following)
                    if isinstance(inputs.objects, EvidenceRows)
                    else inputs.objects
                )
                later = sorted(
                    (
                        r
                        for r in objects
                        if r.get("type_id") == 50
                        and r.get("cot") == 7
                        and not r.get("test_flag")
                        and r.get("ca") == station.common_address
                        and wire is not None
                        and r.get("flow_id") == wire.get("flow_id")
                        and r.get("src_ip") == wire.get("dst_ip")
                        and r.get("negative_confirm") in (True, False)
                        and r["available_at"] < following
                        and r.get("ioa") == command["ioa"]
                        and abs((r.get("value_num") or 0) - command["target_kw"]) <= 0.1
                        and r["available_at"] >= deadline
                    ),
                    key=lambda r: r["available_at"],
                )
                if len(later) == 1:
                    recovery = later[0]["available_at"]
                    recovery_kind = (
                        "late_negative_confirmation"
                        if later[0]["negative_confirm"]
                        else "late_positive_confirmation"
                    )
                    refs.append(inputs.ref(later[0]))
            else:
                feedback = {}
                acceptance = inputs.records.get(assessment.get("accept_event", ""))
                for ioa in (1006, 1001):
                    candidate = (
                        next(
                            (
                                r
                                for r in valid_points(ioa, following, acceptance[1]["ts_mono_ns"])
                                if ioa != 1006 or abs(r["value"] - command["target_kw"]) <= 0.1
                            ),
                            None,
                        )
                        if acceptance
                        else None
                    )
                    if candidate is not None:
                        feedback[ioa] = candidate
                if set(feedback) == {1001, 1006}:
                    recovery = max(r["available_at"] for r in feedback.values())
                    recovery_kind = "feedback"
                    refs.extend(inputs.ref(r) for r in feedback.values())
                    # Delivered measurements restore feedback service, not necessarily execution.
                    power = feedback[1001]
                    state = (
                        inputs.sampled_power(
                            power, station_id, command["sent_mono_ns"], command["target_kw"]
                        )
                        if "longrun_contract" in inputs.manifest
                        else prior_state(power["ts_mono_ns"])
                    )
                    if state and state["model_mono_ns"] < command["sent_mono_ns"]:
                        state = None
                    if (
                        state
                        and state.get("p_actual_kw") is not None
                        and (
                            abs(state.get("p_set_accepted_kw", -1) - command["target_kw"]) <= 0.1
                            and abs(
                                state["p_actual_kw"]
                                - min(command["target_kw"], state["p_avail_kw"])
                            )
                            <= 0.1
                            and abs(power["value"] - state["p_actual_kw"]) <= 0.1
                        )
                    ):
                        execution_recovery = recovery
                        refs.append(inputs.ref(state))
        else:
            completion = (
                assessment.get("negative_response_event")
                if outcome == "rejected"
                else assessment.get("power_feedback_event")
            )
            if known and completion:
                recovery = max(
                    inputs.records[identity][1]["available_at"]
                    for identity in (
                        completion,
                        assessment.get("setpoint_feedback_event") or completion,
                        assessment.get("response_event") or completion,
                    )
                )
        superseded = following if violation and recovery is None and following < 2**63 - 1 else None
        if outcome == "execution_result_uncertain":
            acceptance = inputs.records.get(assessment.get("accept_event", ""))
            if acceptance:
                after = acceptance[1]["ts_mono_ns"]
                setpoint = next(
                    (
                        row
                        for row in valid_points(1006, following, after)
                        if abs(row["value"] - command["target_kw"]) <= 0.1
                    ),
                    None,
                )
                if setpoint:
                    for power in valid_points(1001, following, after):
                        state = (
                            inputs.sampled_power(power, station_id, after, command["target_kw"])
                            if "longrun_contract" in inputs.manifest
                            else prior_state(power["ts_mono_ns"])
                        )
                        if not (
                            state
                            and abs(state.get("p_set_accepted_kw", -1) - command["target_kw"])
                            <= 0.1
                            and state.get("p_actual_kw") is not None
                            and abs(power["value"] - state["p_actual_kw"]) <= 0.1
                            and abs(power["value"] - min(command["target_kw"], state["p_avail_kw"]))
                            <= 0.1
                        ):
                            continue
                        recovery = max(
                            power["available_at"],
                            setpoint["available_at"],
                            inputs.records[assessment["response_event"]][1]["available_at"],
                        )
                        recovery_kind = "feedback"
                        execution_recovery = recovery
                        refs.extend(inputs.ref(row) for row in (power, setpoint, state))
                        break

        # 不确定的旧执行结果只能由后续已核实完成的同站同 IOA 事务关闭，
        # 不能用后续发送动作冒充执行成功，也不把旧事务改成成功。
        if outcome == "execution_result_uncertain" and recovery is None:
            for later in sorted(
                assessments, key=lambda row: commands[row["command_event"]]["sent_utc_ns"]
            ):
                next_command = commands[later["command_event"]]
                if not (
                    next_command["sent_utc_ns"] > start
                    and next_command["ioa"] == command["ioa"]
                    and later["outcome"] == "accepted_complete"
                    and later["transaction_evidence_valid"]
                ):
                    continue
                identities = [
                    later.get(key)
                    for key in (
                        "accept_event",
                        "response_event",
                        "setpoint_feedback_event",
                        "power_feedback_event",
                    )
                ]
                if not all(identity and identity in inputs.records for identity in identities):
                    continue
                completion_rows = [
                    inputs.records[identity][1] for identity in identities if identity
                ]
                superseded = max(row["available_at"] for row in completion_rows)
                refs.extend(inputs.ref(row) for row in (next_command, *completion_rows))
                break
        refs = list({(r.path, r.record_id, r.role): r for r in refs}.values())
        findings.append(
            ServiceFinding(
                finding_id=f"c_{len(findings):06d}",
                kind="command",
                station_id=station_id,
                task_id=command["task_id"],
                ioa=command["ioa"],
                outcome=outcome,
                service_violation=violation if known else None,
                label_status=status,
                start_utc_ns=deadline if violation else start,
                end_utc_ns=recovery
                if (violation or outcome == "execution_result_uncertain") and recovery
                else superseded,
                observable_at_utc_ns=deadline if violation else None,
                recovery_utc_ns=recovery,
                recovery_censored=recovery is None,
                recovery_kind=recovery_kind,
                execution_recovery_utc_ns=execution_recovery,
                superseded_at_utc_ns=superseded,
                evidence=tuple(refs),
            )
        )
    return findings


def full_recovery(
    inputs: LabelInputs, station_id: str, after: int | None
) -> tuple[int | None, list[EvidenceRef]]:
    """A new successful GI with actual measurements, not first queued telemetry."""
    if after is None:
        return None, []
    site = next(
        s
        for s in power_document(inputs.root / "power_config.json").protocol.stations
        if s.station_id == station_id
    )
    address = inputs.manifest["network"]["addresses"][
        list(power_document(inputs.root / "power_config.json").protocol.stations).index(site)
    ]
    requests = sorted(
        (
            r
            for r in (
                inputs.master.for_types("master_interrogation_requested")
                if isinstance(inputs.master, EvidenceRows)
                else inputs.master
            )
            if r["event_type"] == "master_interrogation_requested"
            and r.get("station_id") == station_id
            and r["available_at"] >= after
        ),
        key=lambda r: r["available_at"],
    )
    for request in requests:
        results_source = (
            inputs.master.for_types("master_interrogation_result").time_window(
                inputs.manifest["run_id"], "available_at", request["available_at"] + 1, 2**63 - 1
            )
            if isinstance(inputs.master, EvidenceRows)
            else inputs.master
        )
        results = [
            r
            for r in results_source
            if r["event_type"] == "master_interrogation_result"
            and r.get("station_id") == station_id
            and r.get("dispatch_id") == request.get("dispatch_id")
            and r["available_at"] > request["available_at"]
            and r.get("success")
        ]
        if len(results) != 1:
            continue
        result = results[0]
        wire_source = (
            inputs.objects.time_window(
                inputs.manifest["run_id"],
                "available_at",
                request["available_at"],
                result["available_at"],
            )
            if isinstance(inputs.objects, EvidenceRows)
            else inputs.objects
        )
        window = [
            r
            for r in wire_source
            if r.get("ca") == site.common_address
            and request["available_at"] <= r["available_at"] < result["available_at"]
            and not r.get("test_flag")
            and not r.get("negative_confirm")
        ]
        sent = [
            r
            for r in window
            if r.get("type_id") == 100 and r.get("cot") == 6 and r.get("dst_ip") == address
        ]
        if len(sent) != 1:
            continue
        responses = [
            r
            for r in window
            if r.get("src_ip") == address
            and r.get("flow_id") == sent[0].get("flow_id")
            and r["available_at"] >= sent[0]["available_at"]
        ]
        if not {7, 10}.issubset({r["cot"] for r in responses if r["type_id"] == 100}):
            continue
        if not {1001, 1002, 1003, 1006, 1008, 2001}.issubset(
            {r["ioa"] for r in responses if r["cot"] == 20}
        ):
            continue
        return max(r["available_at"] for r in responses), [
            inputs.ref(request),
            inputs.ref(result),
            inputs.ref(sent[0]),
            *(inputs.ref(r) for r in responses),
        ]
    return None, []


def build_labels(inputs: LabelInputs) -> list[EventLabel]:
    config = power_document(inputs.root / "power_config.json")
    report = inputs.report
    fault_path = inputs.root / "truth/fault/effective.json"
    fault = (
        FaultScenarioConfig.model_validate_json(fault_path.read_bytes())
        if fault_path.exists()
        else None
    )
    quality = report.get("experiment_quality", report.get("experiment", {}))
    quality_ok = bool(quality.get("passed"))
    rows: list[EventLabel] = []
    journal = read_jsonl([inputs.root / "truth/fault/events.jsonl"]) if fault else []
    all_inputs = inputs
    for station in config.protocol.stations:
        inputs = all_inputs.for_station(station.station_id)
        target = fault is not None and station.station_id in fault.target_stations()
        findings = command_findings(inputs, station.station_id)
        findings.extend(reception_findings(inputs, station.station_id, station.telemetry_period_s))
        violation = (
            True
            if any(f.service_violation for f in findings)
            else None
            if any(f.service_violation is None for f in findings)
            else False
        )
        refs = [inputs.file_ref(inputs.report_path)]
        if target:
            refs.append(inputs.file_ref(fault_path))
            refs.append(inputs.file_ref(inputs.root / "truth/fault/events.jsonl"))
        actual = [
            r
            for r in journal
            if r["event_type"] == "apply_verified"
            and (r.get("after", {}).get("station_id") in (None, station.station_id))
        ]
        restored = [
            r
            for r in journal
            if r["event_type"] == "restore_verified"
            and (r.get("after", {}).get("station_id") in (None, station.station_id))
        ]
        if target and fault and fault.fault.fault_type == "A06":
            # Arming does not suppress feedback. The actual accepted command starts the hold.
            actual = [
                r
                for r in inputs.terminal
                if r.get("station_id") == station.station_id
                and r.get("fault_event_id") == fault.fault.event_id
                and r["event_type"] == "terminal_fault_feedback_hold"
            ]
            refs.extend(inputs.ref(r) for r in actual)
        fault_start = min((r["ts_event_utc_ns"] for r in actual), default=None) if target else None
        fault_end = max((r["ts_event_utc_ns"] for r in restored), default=None) if target else None
        fault_ok = report.get("fault_verification", {}).get("passed") if target else False
        # Endpoint loss/delay is transport evidence; application suppression alone is not.
        transport = (
            True
            if target
            and fault
            and fault.fault.fault_type in ("A01", "A02")
            and report.get("communication_effects", {}).get("passed")
            else None
        )
        effects = report.get("communication_effects", {})
        effect = effects.get("stations", {}).get(station.station_id, {}) if target else {}
        impact, impact_start, impact_end = None, None, None
        if target and fault:
            kind = fault.fault.fault_type
            if kind == "A01" and effect.get("withheld_evidence"):
                transport = impact = True
                impact_start, impact_end = effects["verified_blocked_interval_utc_ns"]
            elif kind == "A02":
                measured = [
                    r
                    for r in effects.get("directions", [])
                    if r["station_id"] == station.station_id and r["targeted"]
                ]
                if measured and all(r["passed"] for r in measured):
                    transport = impact = True
                    impact_start, impact_end = effects["windows_utc_ns"]["active"]
            elif kind in ("A04", "A05", "A06", "A08") and effect.get("passed"):
                impact = True
                impact_start, impact_end = effect["begin_utc_ns"], effect["end_utc_ns"]
                if kind == "A05":
                    waits = [
                        r
                        for r in inputs.terminal
                        if r.get("station_id") == station.station_id
                        and r.get("fault_event_id") == fault.fault.event_id
                        and r["event_type"]
                        in ("terminal_response_delay_started", "terminal_response_delay_finished")
                    ]
                    if len(waits) == 2:
                        impact_start = min(r["ts_event_utc_ns"] for r in waits)
                        impact_end = max(r["ts_event_utc_ns"] for r in waits)
                        refs.extend(inputs.ref(r) for r in waits)
                    else:
                        impact, impact_start, impact_end = None, None, None
        recovered, recovery_refs = full_recovery(inputs, station.station_id, fault_end)
        refs.extend(recovery_refs)
        if not target or (fault and fault.fault.fault_type in ("A04", "A05", "A06", "A08")):
            endpoints = quality.get("transport_observations", {})
            if endpoints and all(r["same_bytes"] for r in endpoints.values()):
                # No demonstrated transport degradation, not a proof of zero latency.
                transport = None
        invalid = not quality_ok or (target and not fault_ok)
        rows.append(
            EventLabel(
                run_id=inputs.manifest["run_id"],
                anomaly_id=f"e_{len(rows):06d}",
                station_id=station.station_id,
                region_id=station.region_id,
                scope=fault.fault.scope.kind if target and fault else "station",
                fault_applied=bool(fault_ok) if target else False,
                fault_type=(fault.fault.fault_type,) if target and fault else (),
                fault_start_utc_ns=fault_start,
                fault_end_utc_ns=fault_end,
                transport_impact=transport,
                communication_impact=impact,
                communication_impact_start_utc_ns=impact_start,
                communication_impact_end_utc_ns=impact_end,
                recovery_complete_utc_ns=recovered,
                recovery_censored=recovered is None,
                service_violation=None if invalid else violation,
                observable_anomaly=None if invalid or violation is None else violation,
                operating_context=tuple(
                    sorted(
                        {
                            "command"
                            if any(f.kind == "command" for f in findings)
                            else "periodic_telemetry"
                        }
                        | (
                            {"authorized_maintenance"}
                            if any(
                                r["event_type"] == "master_maintenance_plan"
                                and r.get("station_id") == station.station_id
                                for r in inputs.master
                            )
                            else set()
                        )
                    )
                ),
                label_status="invalid"
                if invalid
                else "uncertain"
                if violation is None
                else "valid",
                findings=tuple(findings),
                evidence=tuple(refs),
                uncertainty_reasons=(
                    ("transport_not_fully_characterized",) if transport is None else ()
                )
                + (("experiment_quality_or_injection_invalid",) if invalid else ()),
            )
        )
    return rows


def label_run(root: Path) -> dict[str, Any]:
    destination = root / "labels" / VERSION
    if destination.exists():
        raise FileExistsError(f"labels already exist: {destination}")
    with load_label_inputs(root) as inputs:
        return write_labels(root, inputs)


def write_labels(
    root: Path, inputs: LabelInputs, *, destination: Path | None = None
) -> dict[str, Any]:
    destination = destination or root / "labels" / VERSION
    if destination.exists():
        raise FileExistsError(f"labels already exist: {destination}")
    rows = build_labels(inputs)
    pa, pq = importlib.import_module("pyarrow"), importlib.import_module("pyarrow.parquet")
    repository = Path(__file__).resolve().parents[3]
    sha = subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()
    dirty = bool(
        subprocess.check_output(["git", "-C", str(repository), "status", "--porcelain"], text=True)
    )
    result = dict(
        label_version=VERSION,
        run_id=inputs.manifest["run_id"],
        source_hashes=inputs.hashes,
        run_code_version=inputs.manifest["code_version"],
        evaluation_code_version=sha,
        evaluation_code_dirty=dirty,
        rows=len(rows),
        scope="Oracle_labels_never_M2_features",
    )
    destination.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".labels-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "result"
        stage.mkdir()
        serialized = [row.model_dump(mode="json") for row in rows]
        (stage / "event_labels.jsonl").write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in serialized), encoding="utf-8"
        )
        # JSON payload preserves nested evidence exactly; indexed layers have explicit Arrow types.
        schema = pa.schema(
            [
                pa.field("run_id", pa.string(), nullable=False),
                pa.field("station_id", pa.string(), nullable=False),
                pa.field("service_violation", pa.bool_()),
                pa.field("label_status", pa.string(), nullable=False),
                pa.field("payload_json", pa.string(), nullable=False),
            ],
            metadata={b"scope": b"Oracle", b"pvcomm_schema": b"0.4-label.3", b"utc_unit": b"ns"},
        )
        projection = [
            dict(
                run_id=r["run_id"],
                station_id=r["station_id"],
                service_violation=r["service_violation"],
                label_status=r["label_status"],
                payload_json=json.dumps(r, sort_keys=True),
            )
            for r in serialized
        ]
        table = pa.Table.from_pylist(projection, schema=schema)
        pq.write_table(table, stage / "event_labels.parquet", compression="zstd")
        if not pq.read_table(stage / "event_labels.parquet").equals(table, check_metadata=True):
            raise ValueError("label Arrow roundtrip mismatch")
        result["label_sha256"] = file_sha256(stage / "event_labels.jsonl")
        result["parquet_sha256"] = file_sha256(stage / "event_labels.parquet")
        (stage / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return result
