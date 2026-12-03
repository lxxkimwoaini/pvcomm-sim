"""Generated evidence fixtures only; no formal protocol or production gate claims."""

import copy
import ipaddress
import json
import struct
from pathlib import Path
from typing import Any

import pytest
from test_disk_tcp_evidence import HEADER
from test_longrun_runtime import plan

from pvcomm.config.longrun import LongRunConfig
from pvcomm.config.scenes import canonical_hash
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.pipeline.longrun_evidence import LongRunEvidence
from pvcomm.qc.longrun_events import (
    audit_event,
    evaluate_longrun_events,
    journal_integrity,
    physical_before,
    physical_preconditions,
)
from pvcomm.storage.hashing import file_sha256

UTC = 1700000000 * 10**9
MEASUREMENT = bytes.fromhex("6812000000000d0103000100e903000000803f00")


def row(kind: str, at: float, identity: str, **fields: Any) -> dict[str, Any]:
    return dict(
        run_id="fixture",
        event_id=identity,
        event_type=kind,
        ts_mono_ns=int(at * 10**9),
        ts_event_utc_ns=UTC + int(at * 10**9),
        available_at=UTC + int(at * 10**9),
        sim_elapsed_ms=int(at * 1000),
        **fields,
    )


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def build_run(root: Path) -> dict[str, Any]:
    config = plan("A04").model_dump(mode="json")
    config["background"]["simulation"]["protocol"]["run_id"] = "fixture"
    write_json(root / "truth/longrun/effective.json", config)
    write_json(root / "truth/longrun/source.yaml", config)
    write_json(root / "power_config.json", config["background"]["simulation"])
    execution: dict[str, Any] = dict(events={}, not_reached=[], cleanup_errors=[])
    terminal = []
    for event in config["events"]:
        identifier, start = event["fault"]["event_id"], event["fault"]["start_s"]
        directory = root / "truth/longrun/events" / identifier
        admission = dict(
            fault_event_id=identifier,
            admitted=True,
            reason="admitted",
            ts_mono_ns=(start - 1) * 10**9,
            ts_event_utc_ns=UTC + (start - 1) * 10**9,
        )
        write_json(directory / "admission.json", admission)
        execution["events"][identifier] = admission
        journal = [
            row(
                kind,
                start + offset,
                f"{identifier}:{kind}",
                fault_event_id=identifier,
                reason="scheduled_end",
                was_applied=True,
            )
            for kind, offset in (
                ("apply_verified", 0.01),
                ("fault_active", 0.02),
                ("restore_verified", 24.01),
                ("fault_finished", 24.02),
            )
        ]
        write_rows(directory / "events.jsonl", journal)
        for kind, offset, mask, registered in (
            ("applied", 0, [1001, 1002, 1003], [1006, 3001]),
            ("restored", 24, [], [1001, 1002, 1003, 1006, 3001]),
        ):
            terminal.append(
                row(
                    "terminal_fault_" + kind,
                    start + offset,
                    f"{identifier}:terminal:{kind}",
                    fault_event_id=identifier,
                    station_id="PV01",
                    suppressed_ioas=mask,
                    registered_ioas=registered,
                    reason="scheduled_end",
                )
            )
    write_json(root / "truth/longrun/execution.json", execution)
    write_rows(root / "truth/terminal_events_fixture.jsonl", terminal)
    write_rows(root / "truth/electrical_state_fixture.jsonl", [])
    write_rows(root / "observed/master_events_fixture.jsonl", [])
    write_rows(root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl", [])
    captures = []
    sites = config["background"]["simulation"]["protocol"]["stations"]
    for name, selected in [
        ("primary", sites),
        *[(f"diagnostic_rtu{i}", [s]) for i, s in enumerate(sites, 1)],
    ]:
        data = bytearray(HEADER)
        for at, sequence in ((98, 99), (99, 100), (125, 120), (899, 140), (925, 160)):
            for site in selected:
                payload = b"" if at == 98 else MEASUREMENT
                tcp = struct.pack(
                    "!HHIIHHHH",
                    2404,
                    12345,
                    sequence,
                    0,
                    0x5002 if at == 98 else 0x5018,
                    4096,
                    0,
                    0,
                )
                ip = struct.pack(
                    "!BBHHHBBH4s4s",
                    0x45,
                    0,
                    40 + len(payload),
                    1,
                    0,
                    64,
                    6,
                    0,
                    ipaddress.ip_address(site["address"]).packed,
                    b"\x0a\x00\x00\x01",
                )
                frame = bytes(12) + b"\x08\x00" + ip + tcp + payload
                data.extend(struct.pack("<IIII", UTC // 10**9 + at, 0, len(frame), len(frame)))
                data.extend(frame)
        path = root / f"{name}.pcap"
        path.write_bytes(data)
        captures.append(dict(path=path.name, sha256=file_sha256(path)))
    manifest = dict(
        run_id="fixture",
        clock_origin=dict(ts_utc_ns=UTC, ts_mono_ns=0),
        scene_clock=dict(start_utc_ns=UTC, start_mono_ns=0),
        captures=captures,
        longrun_contract=dict(
            version=config["schema_version"],
            scope="Oracle",
            effective_sha256=canonical_hash(config),
            source_sha256=file_sha256(root / "truth/longrun/source.yaml"),
            execution_sha256=file_sha256(root / "truth/longrun/execution.json"),
        ),
    )
    write_json(root / "manifest.json", manifest)
    return manifest


def test_repeated_event_results_keep_denied_and_valid_separate(tmp_path: Path) -> None:
    manifest = build_run(tmp_path)
    first = evaluate_longrun_events(tmp_path)
    assert [e["event_qc_status"] for e in first["events"]] == ["valid", "valid"]
    assert first["all_mechanisms_passed"]
    assert first["protocol_quality_status"] == first["service_labels_status"] == "not_evaluated"
    assert not first["formal_release_eligible"] and not first["engineering_gate_complete"]
    directory = tmp_path / "truth/longrun/events/repeat1"
    # Mutate only this synthetic fixture, never retained real evidence.
    (directory / "events.jsonl").unlink()
    admission = json.loads((directory / "admission.json").read_bytes())
    admission.update(admitted=False, reason="previous_business_not_recovered")
    write_json(directory / "admission.json", admission)
    execution_path = tmp_path / "truth/longrun/execution.json"
    execution = json.loads(execution_path.read_bytes())
    execution["events"]["repeat1"] = admission
    write_json(execution_path, execution)
    manifest["longrun_contract"]["execution_sha256"] = file_sha256(execution_path)
    write_json(tmp_path / "manifest.json", manifest)
    result = evaluate_longrun_events(tmp_path)
    assert [e["event_qc_status"] for e in result["events"]] == ["valid", "not_executed"]
    assert not result["all_mechanisms_passed"]
    assert not list(tmp_path.glob(".label-index-*"))


def test_old_document_hash_does_not_gain_new_optional_defaults(tmp_path: Path) -> None:
    manifest = build_run(tmp_path)
    path = tmp_path / "truth/longrun/effective.json"
    effective = json.loads(path.read_bytes())
    effective.pop("socket_audit_profile")
    write_json(path, effective)
    write_json(tmp_path / "truth/longrun/source.yaml", effective)
    manifest["longrun_contract"].update(
        effective_sha256=canonical_hash(effective),
        source_sha256=file_sha256(tmp_path / "truth/longrun/source.yaml"),
    )
    write_json(tmp_path / "manifest.json", manifest)
    with LongRunEvidence(tmp_path) as evidence:
        assert evidence.plan.socket_audit_profile == "full_syscall_v1"
    # Adding even an equivalent default to the retained file changes its hash.
    effective["socket_audit_profile"] = "full_syscall_v1"
    write_json(path, effective)
    with pytest.raises(ValueError, match="integrity"), LongRunEvidence(tmp_path):
        pytest.fail("changed effective evidence must not be accepted")


@pytest.mark.parametrize("problem", ["missing", "cross_event", "clock", "duplicate", "order"])
def test_local_bad_journal_preserves_other_event(tmp_path: Path, problem: str) -> None:
    build_run(tmp_path)
    path = tmp_path / "truth/longrun/events/repeat0/events.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if problem == "missing":
        path.unlink()
    else:
        if problem == "cross_event":
            rows[0]["fault_event_id"] = "repeat1"
        elif problem == "clock":
            rows[0]["ts_event_utc_ns"] += 1
        elif problem == "duplicate":
            rows[1]["event_id"] = rows[0]["event_id"]
        elif problem == "order":
            rows.reverse()
        write_rows(path, rows)
    result = evaluate_longrun_events(tmp_path)
    assert [e["event_qc_status"] for e in result["events"]] == ["invalid", "valid"]


@pytest.mark.parametrize("problem", ["source", "effective", "execution", "power", "capture", "run"])
def test_global_integrity_fails_and_removes_temporary_indexes(tmp_path: Path, problem: str) -> None:
    manifest = build_run(tmp_path)
    paths = dict(
        source="truth/longrun/source.yaml",
        effective="truth/longrun/effective.json",
        execution="truth/longrun/execution.json",
        power="power_config.json",
    )
    if problem in paths:
        write_json(tmp_path / paths[problem], {})
    elif problem == "capture":
        manifest["captures"][0]["sha256"] = "0" * 64
        write_json(tmp_path / "manifest.json", manifest)
    else:
        write_rows(
            tmp_path / "observed/master_events_fixture.jsonl",
            [dict(row("start", 1, "foreign"), run_id="other")],
        )
    with pytest.raises(ValueError), LongRunEvidence(tmp_path):
        pytest.fail("invalid global evidence must not be loaded")
    assert not list(tmp_path.glob(".label-index-*"))


def test_capture_index_windows_do_not_restart_reassembly(tmp_path: Path) -> None:
    build_run(tmp_path)
    with LongRunEvidence(tmp_path) as evidence:
        assert len(evidence.captures["primary"]["apdus"]) == 0
        assert evidence.captures["primary"]["complete_apdu_count"] == 12
        first = evidence.capture_window(UTC + 99 * 10**9, UTC + 125 * 10**9)
        assert len(first["primary"]["apdus"]) == 3
        assert (
            len(evidence.capture_window(UTC + 125 * 10**9, UTC + 126 * 10**9)["primary"]["apdus"])
            == 3
        )
        assert set(first) == {"primary", "diagnostic_rtu1", "diagnostic_rtu2", "diagnostic_rtu3"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("p_avail_kw", 29),
        ("p_actual_kw", 21),
        ("enabled", False),
        ("connected", False),
        ("faulted", True),
        ("model_mono_ns", 11),
    ],
)
def test_physical_preconditions_fail_closed(field: str, value: Any) -> None:
    state = dict(
        event_id="s",
        p_avail_kw=80,
        p_actual_kw=80,
        enabled=True,
        connected=True,
        faulted=False,
        model_mono_ns=9,
    )
    command = dict(target_kw=20, sent_mono_ns=10, execution_deadline_ms=14000)
    assert physical_preconditions(command, state, 100, "A06")["passed"]
    state[field] = value
    assert not physical_preconditions(command, state, 100, "A06")["passed"]
    assert not physical_preconditions(command, None, 100, "A06")["passed"]


def test_feedback_deadline_and_target_bounds_are_physical_requirements() -> None:
    state = dict(
        event_id="s",
        p_avail_kw=80,
        p_actual_kw=80,
        enabled=True,
        connected=True,
        faulted=False,
        model_mono_ns=9,
    )
    command = dict(target_kw=20, sent_mono_ns=10, execution_deadline_ms=50001)
    assert not physical_preconditions(command, state, 100, "A06")["passed"]
    assert physical_preconditions(command, state, 100, "A02")["passed"]
    command.update(target_kw=-1)
    assert not physical_preconditions(command, state, 100, "A02")["passed"]


def test_latest_prior_state_uses_monotonic_clock_and_exact_station(tmp_path: Path) -> None:
    build_run(tmp_path)
    states = [
        row(
            "physics",
            at,
            f"s{i}",
            station_id=station,
            source="physical_model",
            model_mono_ns=at * 10**9,
        )
        for i, (at, station) in enumerate([(20, "PV01"), (10, "PV01"), (25, "PV02")])
    ]
    from pvcomm.domain.power import POWER_STATE_SOURCES

    for item in states:
        item["source"] = POWER_STATE_SOURCES[0]
    states[0]["solved_mono_ns"] = 99 * 10**9
    write_rows(tmp_path / "truth/electrical_state_fixture.jsonl", states)
    with LongRunEvidence(tmp_path) as evidence:
        assert physical_before(evidence, "PV01", 20 * 10**9) == states[0]
        assert physical_before(evidence, "PV01", 19 * 10**9) == states[1]
        assert physical_before(evidence, "PV01", 9 * 10**9) is None


def test_journal_mapping_is_exact_and_half_open_origin_is_preserved() -> None:
    manifest = dict(
        run_id="fixture",
        clock_origin=dict(ts_utc_ns=UTC, ts_mono_ns=0),
        scene_clock=dict(start_mono_ns=0),
    )
    rows = [row("fault_active", 100, "one", fault_event_id="f")]
    assert journal_integrity(rows, manifest, "f")
    mutated = copy.deepcopy(rows)
    mutated[0]["sim_elapsed_ms"] -= 1
    assert not journal_integrity(mutated, manifest, "f")


@pytest.mark.parametrize(
    "problem", ["none", "early", "hold_before_command", "old_accept", "ambiguous", "low_power"]
)
def test_a06_association_uses_actual_hold_and_unique_command_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    """Isolate command association; the mechanism auditor is stubbed explicitly."""
    manifest = build_run(tmp_path)
    path = tmp_path / "truth/longrun/effective.json"
    config = json.loads(path.read_bytes())
    event = config["events"][0]
    event["fault"].update(fault_type="A06", duration_s=60, feedback_duration_s=60)
    del event["fault"]["missing_cycles"]
    event["associated_schedule_id"] = "control"
    config["background"]["business_schedule"] = [
        dict(
            kind="setpoint",
            schedule_id="control",
            at_s=108,
            station_ids=["PV01"],
            targets_kw={"PV01": 20.0},
        )
    ]
    config = LongRunConfig.model_validate(config).model_dump(mode="json")
    write_json(path, config)
    source = tmp_path / "truth/longrun/source.yaml"
    write_json(source, config)
    manifest["longrun_contract"].update(
        effective_sha256=canonical_hash(config), source_sha256=file_sha256(source)
    )
    write_json(tmp_path / "manifest.json", manifest)
    sent = 99 if problem == "early" else 108
    command = row(
        "master_command_sent",
        sent,
        "command",
        station_id="PV01",
        dispatch_id="control",
        task_id="control-task",
        target_kw=20,
        sent_mono_ns=sent * 10**9,
        sent_utc_ns=UTC + sent * 10**9,
        execution_deadline_ms=14000,
    )
    write_rows(tmp_path / "observed/master_events_fixture.jsonl", [command])
    hold = row(
        "terminal_fault_feedback_hold",
        107 if problem == "hold_before_command" else 108.1,
        "hold",
        station_id="PV01",
        fault_event_id="repeat0",
    )
    terminal_path = tmp_path / "truth/terminal_events_fixture.jsonl"
    terminal = [json.loads(line) for line in terminal_path.read_text().splitlines()]
    terminal.append(hold)
    write_rows(terminal_path, terminal)
    from pvcomm.domain.power import SPATIAL_STATION_SOURCE

    state = row(
        "physics",
        98,
        "state",
        station_id="PV01",
        source=SPATIAL_STATION_SOURCE,
        model_mono_ns=98 * 10**9,
        p_avail_kw=1 if problem == "low_power" else 80,
        p_actual_kw=80,
        enabled=True,
        connected=True,
        faulted=False,
    )
    write_rows(tmp_path / "truth/electrical_state_fixture.jsonl", [state])
    monkeypatch.setattr(
        "pvcomm.qc.longrun_events.audit_terminal_effects",
        lambda *_: dict(
            passed=True,
            stations={"PV01": dict(accepted_events=["accepted_current"])},
        ),
    )
    assessment = dict(
        transaction_evidence_valid=problem != "ambiguous",
        accept_event="accepted_old" if problem == "old_accept" else "accepted_current",
    )
    with LongRunEvidence(tmp_path) as evidence:
        result = audit_event(evidence, evidence.plan.events[0], {"command": assessment})
    assert result["mechanism_passed"] is (problem == "none")
    assert result["command_inside_actual_activation"] is (problem != "early")
