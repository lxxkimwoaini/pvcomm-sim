"""Generated layer-association evidence, never a real protocol acceptance gate."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, ValidationError
from test_longrun_events import UTC, build_run, row, write_rows

from pvcomm.pipeline.longrun_layers import (
    assemble_event_layers,
    associate_findings,
    evaluate_longrun_layers,
    join_observable,
    measured_intervals,
)
from pvcomm.pipeline.observable import master_observable_rows
from pvcomm.qc.longrun_layers import audit_associations


def mechanism(kind: str = "A04", identity: str = "fault1") -> dict[str, Any]:
    return dict(
        fault_event_id=identity,
        station_id="PV01",
        fault_type=kind,
        fault_applied=True,
        mechanism_passed=True,
        event_qc_status="valid",
        actual_phases=[
            dict(event_type="fault_active", ts_event_utc_ns=100),
            dict(event_type="restore_verified", ts_event_utc_ns=200),
        ],
        communication_effects=dict(
            stations=dict(
                PV01=dict(passed=True, begin_utc_ns=100, end_utc_ns=200, suppressed_ioas=[1001])
            )
        ),
    )


def finding(identity: str = "PV01:f1", start: int = 110) -> dict[str, Any]:
    return dict(
        finding_id=identity,
        kind="reception_freshness",
        station_id="PV01",
        task_id=None,
        ioa=1001,
        start_utc_ns=start,
        end_utc_ns=210,
        recovery_utc_ns=210,
        recovery_censored=False,
        service_violation=True,
        label_status="valid",
        evidence=[],
    )


def test_suppressed_ioa_actual_onset_matches_and_unplanned_findings_survive() -> None:
    rows = [finding(), finding("before", 90), finding("at_end", 200)]
    rows.append(dict(finding("other_ioa"), ioa=1002))
    events = [mechanism()]
    links = associate_findings(
        dict(PV01=rows, PV02=[dict(finding("healthy"), station_id="PV02")]), events
    )
    assert [r["association_status"] for r in links] == ["associated"] + ["unassociated"] * 4
    assert not links[0]["exclusive_causation_claimed"]
    # Completely arbitrary plan/reservation changes do not affect actual association.
    events[0].update(reserved_start_s=0, reserved_end_s=99999, planned_start_utc_ns=1)
    assert links == associate_findings(
        dict(PV01=rows, PV02=[dict(finding("healthy"), station_id="PV02")]), events
    )


def test_ambiguous_and_invalid_mechanisms_never_claim_unique_attribution() -> None:
    events = [mechanism(), mechanism(identity="fault2")]
    rows = dict(PV01=[finding()])
    result = associate_findings(rows, events)[0]
    assert result["fault_event_id"] is None and result["association_status"] == "ambiguous"
    events[1]["mechanism_passed"] = False
    assert associate_findings(rows, events)[0]["fault_event_id"] == "fault1"
    events[0]["mechanism_passed"] = False
    assert associate_findings(rows, events)[0]["association_status"] == "unassociated"
    assert measured_intervals(events[0])["communication_impact"] is None


@pytest.mark.parametrize("problem", ["omit", "fake", "wrong_event", "candidates", "false_cause"])
def test_independent_association_audit_rejects_forged_or_omitted_links(problem: str) -> None:
    rows, events = dict(PV01=[finding()]), [mechanism()]
    links = associate_findings(rows, events)
    assert audit_associations(rows, events, links)["passed"]
    if problem == "omit":
        links.clear()
    elif problem == "fake":
        links[0]["finding_id"] = "absent"
    elif problem == "wrong_event":
        links[0]["fault_event_id"] = "absent"
    elif problem == "candidates":
        links[0]["candidate_event_ids"] = []
    else:
        links[0]["exclusive_causation_claimed"] = True
    assert not audit_associations(rows, events, links)["passed"]


@pytest.mark.parametrize("problem", ["task", "station", "record", "transaction", "activation"])
def test_command_association_needs_actual_transaction_and_online_send_evidence(
    problem: str,
) -> None:
    event = mechanism("A02")
    event.update(
        command_association_passed=True,
        actual_command=dict(task_id="task", station_id="PV01", event_id="sent"),
        command_assessment=dict(command_event="sent", transaction_evidence_valid=True),
    )
    command = dict(
        finding(), kind="command", task_id="task", evidence=[dict(record_id="sent", role="online")]
    )
    assert associate_findings(dict(PV01=[command]), [event])[0]["fault_event_id"] == "fault1"
    if problem == "task":
        command["task_id"] = "other"
    elif problem == "station":
        event["actual_command"]["station_id"] = "PV02"
    elif problem == "record":
        command["evidence"][0]["record_id"] = "other"
    elif problem == "transaction":
        event["command_assessment"]["transaction_evidence_valid"] = False
    else:
        event["command_association_passed"] = False
    assert associate_findings(dict(PV01=[command]), [event])[0]["fault_event_id"] is None


def test_degradation_and_recovery_come_from_actual_layers_without_multiple_event_counting() -> None:
    rows = dict(PV01=[finding(), finding("second_ioa", 120)])
    service = dict(findings=rows, observed_business_interval_utc_ns=[0, 300])
    events = [mechanism()]
    links = associate_findings(rows, events)
    result = assemble_event_layers(service, events, links)[0]
    assert result["positive_finding_ids"] == ["PV01:f1", "second_ioa"]
    assert result["pre_service_communication_degradation_interval_utc_ns"] == [100, 110]
    assert result["business_recovery_utc_ns"] == 210
    assert result["association_interval_utc_ns"] == [100, 210]
    rows["PV01"][0].update(end_utc_ns=None, recovery_utc_ns=None, recovery_censored=True)
    result = assemble_event_layers(service, events, links)[0]
    assert result["business_recovery_utc_ns"] is None
    assert result["business_recovery_censored"]
    assert result["association_interval_utc_ns"] == [100, 300]
    no_links = assemble_event_layers(
        service, events, [dict(r, fault_event_id=None) for r in links]
    )[0]
    assert no_links["service_violation"] is None and not no_links["negative_event_certified"]
    assert no_links["pre_service_communication_degradation_interval_utc_ns"] is None


def test_independent_observable_unknown_does_not_erase_business_positive_or_create_advance() -> (
    None
):
    rows = dict(PV01=[finding(start=100)])
    service = dict(findings=rows, observed_business_interval_utc_ns=[0, 300])
    events = [mechanism()]
    summaries = assemble_event_layers(service, events, associate_findings(rows, events))
    original = copy.deepcopy(summaries[0])
    intervals = [
        dict(
            station_id="PV01",
            start_utc_ns=a,
            end_utc_ns=b,
            observable_anomaly=s,
            evaluated_at_utc_ns=a,
            latest_input_available_at=a - 1,
            rules={},
        )
        for a, b, s in [(0, 150, "unknown"), (150, 300, "true")]
    ]
    report = join_observable(iter(intervals), summaries)
    assert report["station_nanoseconds"]["PV01"] == dict(true=150, false=0, unknown=150)
    overlap = summaries[0]["observable_overlap"]
    assert overlap["station_nanoseconds"] == dict(true=60, false=0, unknown=50)
    assert overlap["first_true_utc_ns"] == 150
    assert summaries[0]["service_violation"] is True
    assert summaries[0]["pre_service_communication_degradation_interval_utc_ns"] is None
    assert all(summaries[0][k] == v for k, v in original.items())
    # No fault identity changes the separately computed whole-axis state/count/hash.
    assert join_observable(iter(intervals), []) == report


def test_observable_gap_or_overlap_is_not_silently_joined() -> None:
    for second_start in (9, 11):
        intervals = [
            dict(station_id="PV01", start_utc_ns=a, end_utc_ns=b, observable_anomaly="false")
            for a, b in [(0, 10), (second_start, 20)]
        ]
        with pytest.raises(ValueError, match="contiguous"):
            join_observable(intervals, [])


def test_existing_unrelated_violation_does_not_become_claimed_advance() -> None:
    rows = dict(PV01=[finding(), finding("unplanned", 90)])
    service = dict(findings=rows, observed_business_interval_utc_ns=[0, 300])
    events = [mechanism()]
    result = assemble_event_layers(service, events, associate_findings(rows, events))[0]
    assert result["positive_finding_ids"] == ["PV01:f1"]
    assert result["pre_service_communication_degradation_interval_utc_ns"] is None


def test_source_order_clock_regression_is_not_hidden_by_offline_sorting(tmp_path: Path) -> None:
    write_rows(
        tmp_path / "observed/master_events_fixture.jsonl",
        [
            row("master_business_started", 10, "begin"),
            row("master_business_finished", 9, "end"),
        ],
    )
    with pytest.raises(ValueError, match="clock regression"):
        list(master_observable_rows(tmp_path, "fixture"))


def test_full_generated_run_preserves_unassociated_violations_and_separate_unknown(
    tmp_path: Path,
) -> None:
    build_run(tmp_path)
    master = [row("master_business_started", 2, "business_started")]
    for at in (99, 125, 899, 925):
        for ioa in (1001, 1002, 1003, 1008, 2001):
            master.append(
                row(
                    "master_observed_point",
                    at,
                    f"p-{at}-{ioa}",
                    station_id="PV01",
                    ioa=ioa,
                    quality_valid=True,
                    value=1.0,
                )
            )
    master.append(row("master_business_finished", 10002, "business_finished"))
    write_rows(tmp_path / "observed/master_events_fixture.jsonl", master)
    result = evaluate_longrun_layers(tmp_path, Path("configs/v11-observable-anomaly-rules.json"))
    contract = json.loads(Path("schemas/v11-layer-association.schema.json").read_bytes())
    Draft202012Validator(contract).validate(result)
    with pytest.raises(ValidationError, match="False"):
        Draft202012Validator(contract).validate(dict(result, formal_release_eligible=True))
    assert not result["formal_release_eligible"] and not result["engineering_gate_complete"]
    assert result["service_evidence"]["independent_service_audit"]["passed"]
    assert result["independent_association_audit"]["passed"]
    assert [e["service_violation"] for e in result["events"]] == [True, True]
    assert [len(e["positive_finding_ids"]) for e in result["events"]] == [3, 3]
    assert result["unassociated_positive_finding_ids"]
    observable = result["observable_timeline"]
    assert observable["full_master_timeline_evaluated"]
    for counts in observable["station_nanoseconds"].values():
        assert sum(counts.values()) == 10000 * 10**9
    assert observable["station_intervals_utc_ns"]["PV01"] == [UTC + 2 * 10**9, UTC + 10002 * 10**9]
