"""Synthetic business ledger audits; never counted as real protocol gates."""

from pathlib import Path

import pytest
from test_labels_pairs import fixture_inputs

from pvcomm.pipeline.labels import build_labels, load_label_inputs
from pvcomm.pipeline.longrun_services import collect_service_findings
from pvcomm.qc.longrun_services import audit_service_findings


@pytest.mark.parametrize("mode", ["complete", "timeout", "missing_feedback", "reject"])
def test_full_axis_findings_preserve_legacy_business_evidence_without_observable_coupling(
    tmp_path: Path, mode: str
) -> None:
    fixture_inputs(tmp_path, mode, gap=True)
    with load_label_inputs(tmp_path) as inputs:
        expected = {
            r.station_id: [
                f.model_copy(update={"finding_id": f"{r.station_id}:{f.finding_id}"})
                for f in r.findings
            ]
            for r in build_labels(inputs)
        }
        actual = collect_service_findings(inputs)
        assert actual == expected
        report = audit_service_findings(inputs, actual)
        assert report["passed"]
        assert not report["formal_release_eligible"]
        assert report["protocol_quality_status"] == "not_evaluated"


@pytest.mark.parametrize(
    "mutation",
    [
        "omit_station",
        "omit_finding",
        "shift_deadline",
        "drop_refs",
        "wrong_station",
        "forge_hash",
        "duplicate",
    ],
)
def test_independent_service_auditor_rejects_incomplete_or_forged_ledger(
    tmp_path: Path, mutation: str
) -> None:
    fixture_inputs(tmp_path, "timeout", gap=True)
    with load_label_inputs(tmp_path) as inputs:
        rows = collect_service_findings(inputs)
        first = rows["PV01"][0]
        if mutation == "omit_station":
            del rows["PV03"]
        elif mutation == "omit_finding":
            rows["PV01"].pop()
        elif mutation == "shift_deadline":
            rows["PV01"][0] = first.model_copy(update={"start_utc_ns": first.start_utc_ns - 1})
        elif mutation == "drop_refs":
            rows["PV01"][0] = first.model_copy(update={"evidence": ()})
        elif mutation == "wrong_station":
            rows["PV01"][0] = first.model_copy(update={"station_id": "PV02"})
        elif mutation == "forge_hash":
            rows["PV01"][0] = first.model_copy(
                update={
                    "evidence": (
                        first.evidence[0].model_copy(update={"sha256": "0" * 64}),
                        *first.evidence[1:],
                    )
                }
            )
        else:
            rows["PV01"].append(first)
        assert not audit_service_findings(inputs, rows)["passed"]


def test_fault_plan_times_do_not_create_or_move_business_findings(tmp_path: Path) -> None:
    fixture_inputs(tmp_path, "timeout", gap=True)
    with load_label_inputs(tmp_path) as inputs:
        before = collect_service_findings(inputs)
        directory = tmp_path / "truth/fault"
        directory.mkdir()
        (directory / "effective.json").write_text('{"fabricated_plan_for_unit_test":true}')
        (directory / "events.jsonl").write_text('{"ts_event_utc_ns":1}\n')
        assert collect_service_findings(inputs) == before
        freshness = [r for r in before["PV01"] if r.kind == "reception_freshness"]
        assert {(r.start_utc_ns, r.end_utc_ns) for r in freshness} == {(34 * 10**9, 45 * 10**9)}


@pytest.mark.parametrize("different_ioa", [False, True])
@pytest.mark.parametrize("explicit_recovery", [False, True])
def test_uncertain_execution_only_ends_at_verified_success_not_next_dispatch(
    tmp_path: Path, different_ioa: bool, explicit_recovery: bool
) -> None:
    import copy

    from pvcomm.pipeline.labels import command_findings
    from pvcomm.qc.commands import audit_commands
    from pvcomm.qc.labels import audit_command_finding

    inputs = fixture_inputs(tmp_path)
    own = "PV01"
    assert isinstance(inputs.states, list) and isinstance(inputs.records, dict)
    state = next(row for row in inputs.states if row["station_id"] == own)
    state["p_avail_kw"] = 5.0
    recovered = dict(
        state,
        event_id="later-physical",
        model_mono_ns=40500000000,
        ts_mono_ns=40500000000,
        available_at=40500000000,
        p_avail_kw=4.0,
    )
    if explicit_recovery:
        recovered.update(
            model_mono_ns=35500000000,
            ts_mono_ns=35500000000,
            available_at=35500000000,
            p_actual_kw=4.0,
            p_set_accepted_kw=20.0,
        )
    inputs.states.append(recovered)
    inputs.records[recovered["event_id"]] = "truth/electrical_state_test.jsonl", recovered
    # 仅生成测试事件；不作为任何正式仿真证据。
    for collection in (inputs.master, inputs.terminal, inputs.objects):
        assert isinstance(collection, list)
        clones = []
        for row in collection:
            if not (20 * 10**9 <= row.get("ts_mono_ns", row["available_at"]) < 20.01 * 10**9):
                continue
            if row.get("station_id", own) != own:
                continue
            clone = copy.deepcopy(row)
            for key in ("event_id", "apdu_id", "task_id"):
                if key in clone:
                    clone[key] += "_next"
            for key in (
                "available_at",
                "ts_mono_ns",
                "ts_event_utc_ns",
                "sent_mono_ns",
                "sent_utc_ns",
            ):
                if key in clone:
                    clone[key] += 20 * 10**9
            if different_ioa and clone.get("ioa") == 3001:
                clone["ioa"] = 3002
            clones.append(clone)
        collection.extend(clones)
    assert isinstance(inputs.records, dict)
    for collection, path in (
        (inputs.master, "observed/master_events_master.jsonl"),
        (inputs.terminal, "truth/terminal_events_test.jsonl"),
        (inputs.objects, "parsed/tshark-pdml-v2/iec104_objects.jsonl"),
    ):
        for row in collection:
            identity = row.get("event_id") or f"{row['apdu_id']}:{row['object_index']}"
            inputs.records[identity] = path, row
    from pvcomm.config.power import power_document

    site = power_document(tmp_path / "power_config.json").protocol.stations[0]
    assessments = audit_commands(
        inputs.master,
        inputs.terminal,
        inputs.objects,
        own,
        site.common_address,
        inputs.manifest["network"]["addresses"][0],
        lambda target, row: 5.0 if row["ts_mono_ns"] < 40 * 10**9 else 4.0,
    )
    inputs.report["experiment_quality"]["command_assessments"][own] = assessments
    findings = command_findings(inputs, own)
    uncertain = findings[0]
    assert uncertain.outcome == "execution_result_uncertain"
    assert uncertain.service_violation is None
    assert uncertain.recovery_censored is (not explicit_recovery)
    assert audit_command_finding(inputs, uncertain)
    if explicit_recovery:
        assert uncertain.end_utc_ns == uncertain.recovery_utc_ns == 36 * 10**9
        assert uncertain.superseded_at_utc_ns is None
        assert uncertain.execution_recovery_utc_ns == uncertain.recovery_utc_ns
    elif different_ioa:
        assert uncertain.end_utc_ns is None and uncertain.superseded_at_utc_ns is None
    else:
        assert uncertain.end_utc_ns == uncertain.superseded_at_utc_ns
        assert uncertain.end_utc_ns is not None and uncertain.end_utc_ns > 40 * 10**9
        forged = uncertain.model_copy(
            update=dict(end_utc_ns=40 * 10**9, superseded_at_utc_ns=40 * 10**9)
        )
        assert not audit_command_finding(inputs, forged)


def test_power_feedback_matches_sample_float32_instead_of_reception_cloud_truth() -> None:
    import struct

    from pvcomm.qc.feedback import sampled_power_state

    states = [
        dict(
            station_id="PV01",
            run_id="fixture",
            source="pvlib_station_spatial_v1",
            model_mono_ns=t,
            p_actual_kw=p,
            p_avail_kw=p,
        )
        for t, p in ((4, 9.971344808412168), (5, 9.858442127460574))
    ]
    value = struct.unpack("<f", struct.pack("<f", states[0]["p_actual_kw"]))[0]
    point = dict(ts_mono_ns=6, quality_valid=True, value=value)
    state = sampled_power_state(states, point, "PV01", "fixture", 3, 10.371153526069003)
    assert state == states[0]
    assert abs(value - states[-1]["p_avail_kw"]) > 0.1
    assert sampled_power_state(states, point, "PV02", "fixture", 3, 10.37) is None
    assert sampled_power_state(states, point, "PV01", "fixture", 5, 10.37) is None
    assert (
        sampled_power_state(states, dict(point, value=value + 0.01), "PV01", "fixture", 3, 10.37)
        is None
    )
    ambiguous = [*states, dict(states[0], model_mono_ns=5, p_avail_kw=4.0)]
    assert sampled_power_state(ambiguous, point, "PV01", "fixture", 3, 10.37) is None


def test_sample_alignment_requires_same_wire_sequence_and_actual_sender_time() -> None:
    import struct

    from pvcomm.qc.feedback import sampled_power_state

    value = struct.unpack("<f", struct.pack("<f", 9.971344808412168))[0]
    states = [
        dict(
            station_id="PV01",
            run_id="fixture",
            source="pvlib_station_spatial_v1",
            model_mono_ns=t,
            p_actual_kw=p,
            p_avail_kw=p,
        )
        for t, p in ((4, 9.971344808412168), (5, 9.858442127460574))
    ]
    point = dict(ts_mono_ns=7, available_at=7, value=value, quality_valid=True)
    frame = bytes.fromhex("68120e0000000d0101000100e90300") + struct.pack("<f", value) + b"\x00"
    send = dict(
        station_id="PV01",
        direction="rtu_send",
        ts_mono_ns=5,
        ts_event_utc_ns=5,
        data_hex=frame.hex(),
    )
    wire = dict(
        type_id=13,
        ca=1,
        src_ip="10.0.0.2",
        ioa=1001,
        quality_raw=0,
        value_num=value,
        available_at=6,
        send_seq=7,
        cot=1,
    )

    def resolve(sends: list[dict[str, object]], sequence: int = 7) -> object:
        return sampled_power_state(
            states,
            point,
            "PV01",
            "fixture",
            3,
            10.37,
            objects=[dict(wire, send_seq=sequence)],
            sends=sends,
            common_address=1,
            address="10.0.0.2",
        )

    assert resolve([send]) == states[0]
    assert resolve([send], 8) is None
    assert resolve([dict(send, ts_mono_ns=2)]) is None
    assert resolve([send, send]) is None
