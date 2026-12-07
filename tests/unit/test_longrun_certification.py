"""Synthetic report composition only; live protocol QC is performed separately."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from pvcomm.domain.labels import EvidenceRef
from pvcomm.domain.validity import JointValidityReview, ValidityMask
from pvcomm.pipeline.longrun_certification import (
    assemble_joint_validity,
    export_joint_validity,
    qualify_events,
    quality_states,
    verify_retained_sources,
)
from pvcomm.pipeline.longrun_validity import validity_summaries
from pvcomm.qc.longrun_certification import audit_event_qualification
from pvcomm.storage.hashing import file_sha256


def setup(root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, str]]:
    (root / "manifest.json").write_text(json.dumps(dict(run_id="fixture")))
    digest = file_sha256(root / "manifest.json")
    reviews = [
        dict(
            fault_event_id=f"event{i}",
            station_id="PV01",
            fault_type="A04",
            event_qc_status="valid",
            mechanism_passed=True,
            fault_applied=True,
            audited_window_utc_ns=[90 + 200 * i, 170 + 200 * i],
            actual_phases=[
                dict(event_type=kind, ts_event_utc_ns=at + 200 * i)
                for kind, at in (
                    ("fault_active", 100),
                    ("restore_verified", 150),
                    ("fault_finished", 160),
                )
            ],
        )
        for i in range(2)
    ]
    layers = dict(
        run_id="fixture",
        service_evidence=dict(
            run_id="fixture",
            manifest_sha256=digest,
            requested_effective_interval_utc_ns=[0, 600],
            findings=dict(PV01=[], PV02=[], PV03=[]),
            independent_service_audit=dict(passed=True),
        ),
        independent_association_audit=dict(passed=True),
        finding_associations=[],
        mechanism_reviews=reviews,
    )
    base = dict(
        validity_version="v11-validity-review-v1",
        run_id="fixture",
        manifest_sha256=digest,
        layer_report_sha256="0" * 64,
        clock_review=dict(passed=True),
        requested_effective_interval_utc_ns=[0, 600],
        original_business_findings_modified=False,
        observable_unknown_used_as_business_mask=False,
        protocol_coverage_status="not_certified",
        physical_quality_status="not_certified",
        event_negative_certification_status="not_evaluated",
        scope="clock_and_uncertain_business_validity_development_not_formal_release",
        formal_release_eligible=False,
        engineering_gate_complete=False,
        code_version="synthetic",
        code_dirty=False,
        **validity_summaries([], ("PV01", "PV02", "PV03"), 0, 600),
    )
    quality = dict(
        run_id="fixture",
        run_integrity=dict(passed=True, checks=dict(frozen_code=dict(passed=True))),
        data_quality=dict(
            checks={
                "check_classification_complete": dict(passed=True),
                "callback": dict(passed=True),
                "physical/pvlib": dict(passed=True),
            }
        ),
        normal_regression=dict(passed=False),
    )
    artifacts = {
        p: "0" * 64
        for p in (
            "quality.json",
            "layers.json",
            "clock-validity.json",
            "power/report.json",
            "power/feeder_diagnostics.jsonl",
        )
    }
    return layers, base, quality, artifacts


def positive(layers: dict[str, Any], *, censored: bool = False, uncertain: bool = False) -> None:
    layers["service_evidence"]["findings"]["PV01"].append(
        dict(
            finding_id="finding0",
            kind="reception_freshness",
            task_id=None,
            service_violation=None if uncertain else True,
            label_status="uncertain" if uncertain else "valid",
            start_utc_ns=110,
            end_utc_ns=None if censored else 155,
            recovery_censored=censored,
        )
    )
    layers["finding_associations"].append(
        dict(
            candidate_event_ids=["event0"],
            finding_id="finding0",
            fault_event_id="event0",
            association_status="associated",
        )
    )


def test_verified_negative_is_distinct_from_no_evidence_and_observable_unknown(
    tmp_path: Path,
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    layers["observable_timeline"] = dict(unknown=600)
    original = copy.deepcopy(layers)
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    assert [r["service_violation"] for r in result["event_reviews"]] == [False, False]
    assert all(r["negative_event_certified"] for r in result["event_reviews"])
    assert not result["masks"] and layers == original
    assert result["quality_checks"]["normal_regression_passed"] is False
    assert not result["formal_release_eligible"]
    Draft202012Validator(
        json.loads(Path("schemas/v11-joint-validity.schema.json").read_text())
    ).validate(result)


def test_production_run_admission_uses_real_quality_and_preserves_development(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_longrun_config import template

    from pvcomm.config.longrun import LongRunConfig

    raw = template()
    raw.update(purpose="longrun_production", dataset="A", split="train", effective_duration_s=86400)
    raw["background"]["simulation"]["protocol"]["duration_s"] = 86402
    plan = LongRunConfig.model_validate(raw)
    monkeypatch.setattr("pvcomm.pipeline.longrun_certification.production_plan", lambda _: plan)
    layers, base, quality, artifacts = setup(tmp_path)
    report = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    assert report["formal_release_eligible"] is True
    assert report["scope"] == "production_run_joint_quality_pending_dataset_acceptance"
    report["scope"] = "joint_quality_and_event_validity_development_not_formal_release"
    with pytest.raises(ValueError, match="production"):
        JointValidityReview.model_validate(report)
    quality["data_quality"]["checks"]["callback"]["passed"] = False
    assert (
        assemble_joint_validity(tmp_path, layers, base, quality, artifacts)[
            "formal_release_eligible"
        ]
        is False
    )


@pytest.mark.parametrize("status", ["invalid", "not_executed", "uncertain"])
def test_local_event_problem_retains_other_event_and_healthier_stations(
    tmp_path: Path, status: str
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    if status == "uncertain":
        positive(layers, uncertain=True)
    else:
        layers["mechanism_reviews"][0].update(event_qc_status=status, mechanism_passed=False)
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    assert [r["event_qc_status"] for r in result["event_reviews"]] == [status, "valid"]
    assert not result["event_reviews"][0]["negative_event_certified"]
    assert result["event_reviews"][1]["negative_event_certified"]
    assert result["station_timeline"]["PV02"]["provisional_evaluable_duration_ns"] == 600
    if status != "uncertain":
        assert result["station_timeline"]["PV01"]["provisional_evaluable_duration_ns"] == 520


def test_unrecovered_positive_blocks_later_negative_only_on_affected_station(
    tmp_path: Path,
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    positive(layers, censored=True)
    healthy = copy.deepcopy(layers["mechanism_reviews"][1])
    healthy.update(fault_event_id="healthy", station_id="PV02")
    layers["mechanism_reviews"].append(healthy)
    original = copy.deepcopy(layers)
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    first, later, other_station = result["event_reviews"]
    assert first["event_qc_status"] == "censored" and first["service_violation"] is True
    assert later["event_qc_status"] == "uncertain"
    assert "unattributed_business_violation_in_audit_scope" in later["reasons"]
    assert not later["negative_event_certified"]
    assert other_station["negative_event_certified"]
    assert result["station_timeline"]["PV02"]["provisional_evaluable_duration_ns"] == 600
    assert layers == original


@pytest.mark.parametrize("failure", ["protocol", "physical", "unbounded_event"])
def test_unlocatable_failures_do_not_silently_pass_other_intervals(
    tmp_path: Path, failure: str
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    if failure == "protocol":
        quality["data_quality"]["checks"]["callback"]["passed"] = False
    elif failure == "physical":
        quality["data_quality"]["checks"]["physical/pvlib"]["passed"] = False
    else:
        layers["mechanism_reviews"][0].update(
            event_qc_status="invalid", reason="event_journal_missing"
        )
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    assert all(
        r["provisional_evaluable_duration_ns"] == 0 for r in result["station_timeline"].values()
    )
    assert all(not r["negative_event_certified"] for r in result["event_reviews"])


def test_positive_finding_survives_quality_failure_and_is_not_false_negative(
    tmp_path: Path,
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    positive(layers)
    original = copy.deepcopy(layers["service_evidence"]["findings"])
    quality["data_quality"]["checks"]["callback"]["passed"] = False
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    first = result["event_reviews"][0]
    assert first["service_violation"] is True and first["event_qc_status"] == "uncertain"
    assert first["positive_finding_ids"] == ["finding0"] and not first["evaluation_eligible"]
    assert layers["service_evidence"]["findings"] == original


@pytest.mark.parametrize("change", ["omit", "negative", "eligible", "scope", "reason", "finding"])
def test_independent_audit_rejects_forged_event_qualification(tmp_path: Path, change: str) -> None:
    layers, _, quality, _ = setup(tmp_path)
    states = quality_states(quality)
    events = qualify_events(layers, [], states)
    assert audit_event_qualification(layers, [], states, events)["passed"]
    if change == "omit":
        events.pop()
    elif change == "negative":
        events[0]["service_violation"] = True
    elif change == "eligible":
        events[0]["evaluation_eligible"] = False
    elif change == "scope":
        events[0]["audit_interval_utc_ns"][0] += 1
    elif change == "reason":
        events[0]["reasons"] = ["made_up"]
    else:
        events[0]["finding_ids"] = ["made_up"]
    assert not audit_event_qualification(layers, [], states, events)["passed"]


def test_clock_masks_block_only_overlapping_event_and_command_negative_needs_finding(
    tmp_path: Path,
) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    mask = ValidityMask(
        mask_id="clock:local",
        station_ids=("PV01",),
        start_utc_ns=110,
        end_utc_ns=120,
        status="uncertain",
        reason="generated_local_clock_gap",
        coordinate_basis="raw_clock_envelope",
        evidence=(
            EvidenceRef(
                path="manifest.json",
                sha256=file_sha256(tmp_path / "manifest.json"),
                tier="Oracle",
                role="retrospective",
            ),
        ),
    )
    base.update(validity_summaries([mask], ("PV01", "PV02", "PV03"), 0, 600))
    layers["mechanism_reviews"][1]["fault_type"] = "A02"
    result = assemble_joint_validity(tmp_path, layers, base, quality, artifacts)
    assert [r["event_qc_status"] for r in result["event_reviews"]] == ["uncertain", "uncertain"]
    assert "expected_command_finding_missing" in result["event_reviews"][1]["reasons"]
    assert result["station_timeline"]["PV01"]["excluded_duration_ns"] == 90


def test_cross_run_quality_is_rejected(tmp_path: Path) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    quality["run_id"] = "other"
    with pytest.raises(ValueError, match="source identity"):
        assemble_joint_validity(tmp_path, layers, base, quality, artifacts)


@pytest.mark.parametrize("problem", ["interval", "service_identity", "stations"])
def test_joint_source_coordinates_must_agree(tmp_path: Path, problem: str) -> None:
    layers, base, quality, artifacts = setup(tmp_path)
    if problem == "interval":
        base["requested_effective_interval_utc_ns"][1] -= 1
    elif problem == "service_identity":
        layers["service_evidence"]["run_id"] = "other"
    else:
        del base["station_timeline"]["PV03"]
    with pytest.raises(ValueError, match="source identity"):
        assemble_joint_validity(tmp_path, layers, base, quality, artifacts)


def test_changed_raw_event_source_is_rejected(tmp_path: Path) -> None:
    layers, base, _, _ = setup(tmp_path)
    source = tmp_path / "journal.jsonl"
    source.write_text("original generated fixture")
    layers["service_evidence"]["source_hashes"] = {}
    layers["mechanism_reviews"][0]["source_hashes"] = {source.name: file_sha256(source)}
    base["clock_review"]["sources"] = []
    verify_retained_sources(tmp_path, layers, base)
    source.write_text("changed generated fixture")
    with pytest.raises(ValueError, match="retained source changed"):
        verify_retained_sources(tmp_path, layers, base)


def test_joint_failure_retains_stage_and_refuses_existing_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    (root / "manifest.json").write_text("{}")
    rules = tmp_path / "rules.json"
    rules.write_text("{}")

    def fail(_root: Path, destination: Path) -> dict[str, Any]:
        destination.mkdir()
        (destination / "retained.txt").write_text("generated partial QC evidence")
        raise ValueError("generated failure")

    monkeypatch.setattr("pvcomm.pipeline.longrun_certification.export_streamed_power", fail)
    destination = tmp_path / "output"
    with pytest.raises(ValueError, match="generated failure"):
        export_joint_validity(root, rules, destination)
    assert not destination.exists()
    stages = list(tmp_path.glob(".joint-qc-incomplete-*"))
    assert len(stages) == 1
    assert (stages[0] / "power/retained.txt").is_file()
    assert json.loads((stages[0] / "error.json").read_bytes())["error_type"] == "ValueError"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        export_joint_validity(root, rules, destination)


@pytest.mark.parametrize("problem", [None, "changed_physics", "foreign_manifest"])
def test_joint_refresh_reuses_hashed_physics_and_preserves_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str | None
) -> None:
    import os

    root = tmp_path / "raw"
    root.mkdir()
    layers, base, quality, _ = setup(root)
    rules = tmp_path / "rules.json"
    rules.write_text("{}")
    layers["observable_rules_sha256"] = file_sha256(rules)
    layers["service_evidence"]["source_hashes"] = {
        "manifest.json": file_sha256(root / "manifest.json")
    }
    base["clock_review"]["sources"] = []
    retained = tmp_path / "old-joint"
    retained.mkdir()
    physical = dict(
        manifest_sha256=file_sha256(root / "manifest.json"),
        checks=dict(independent_protocol_evidence=dict(evidence={})),
    )
    documents = {
        "layers.json": layers,
        "quality.json": quality,
        "clock-validity.json": base,
        "power/report.json": physical,
        "power/feeder_diagnostics.jsonl": {"fixture": True},
    }
    artifacts = {}
    for relative, document in documents.items():
        path = retained / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document))
        artifacts[relative] = file_sha256(path)
    old = assemble_joint_validity(root, layers, base, quality, artifacts)
    (retained / "validity.json").write_text(json.dumps(old))
    before = {p: file_sha256(p) for p in retained.rglob("*") if p.is_file()}
    if problem == "changed_physics":
        (retained / "power/report.json").write_text("{}")
    elif problem == "foreign_manifest":
        (root / "manifest.json").write_text('{"run_id":"foreign"}')
    module = "pvcomm.pipeline.longrun_certification."
    monkeypatch.setattr(
        module + "export_streamed_power",
        lambda *a, **k: pytest.fail("refresh reran physical extraction"),
    )
    monkeypatch.setattr(module + "classify_quality", lambda *a: copy.deepcopy(quality))
    monkeypatch.setattr(module + "evaluate_longrun_layers", lambda *a, **k: copy.deepcopy(layers))
    monkeypatch.setattr(module + "account_a01_quality", lambda *a: None)
    monkeypatch.setattr(module + "review_longrun_validity", lambda *a: copy.deepcopy(base))
    destination = tmp_path / "refreshed-joint"
    if problem:
        with pytest.raises(ValueError):
            export_joint_validity(root, rules, destination, retained=retained)
        assert not destination.exists()
        return
    report = export_joint_validity(root, rules, destination, retained=retained)
    assert report["quality_checks"] == old["quality_checks"]
    assert os.path.samefile(retained / "power/report.json", destination / "power/report.json")
    assert (
        json.loads((destination / "quality.json").read_bytes())["retained_physical_qc"][
            "recomputed"
        ]
        is False
    )
    assert all(file_sha256(p) == digest for p, digest in before.items())
