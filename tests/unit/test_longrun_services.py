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
