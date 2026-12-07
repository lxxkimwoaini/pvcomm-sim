"""Synthetic publication fixtures only; no server execution or real-data acceptance."""

import copy
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_longrun_config import template
from test_longrun_feature_export import joint_fixture
from test_longrun_features import NS, UTC
from test_longrun_schedule import base
from test_longrun_schedule import complete as complete

from pvcomm.cli import main
from pvcomm.config.longrun import LongRunConfig
from pvcomm.domain.validity import JointValidityReview
from pvcomm.pipeline.dataset import read_json, write_json
from pvcomm.pipeline.longrun_admission import production_plan, row_eligibility
from pvcomm.pipeline.longrun_features import export_longrun_features
from pvcomm.pipeline.longrun_release import (
    RetainedHashes,
    assemble_scale,
    contained,
    coverage_table,
    frozen_plans,
    leakage_check,
    normal_business,
    publish_longrun,
    resource_check,
    verify_retained_arrow,
)
from pvcomm.storage.hashing import file_sha256


def production_raw() -> dict[str, Any]:
    raw = template()
    raw.update(purpose="longrun_production", dataset="A", split="train", effective_duration_s=86400)
    raw["background"]["simulation"]["protocol"]["duration_s"] = 86402
    return raw


def test_production_identity_preserves_development_and_fails_closed(tmp_path: Path) -> None:
    assert production_plan(tmp_path) is None
    path = tmp_path / "truth/longrun/effective.json"
    path.parent.mkdir(parents=True)
    write_json(path, template())
    assert production_plan(tmp_path) is None
    path.write_text(json.dumps(production_raw()))
    plan = production_plan(tmp_path)
    assert plan is not None and plan.split == "train"
    path.write_text('{"purpose":"longrun_production"}')
    with pytest.raises(ValueError):
        production_plan(tmp_path)


def test_masks_are_mode_specific_and_observable_unknown_is_not_a_business_mask() -> None:
    index = dict(m0_m1_input_mask_ids=[], m2_input_mask_ids=["peer"])
    label = dict(
        service_label_status="valid",
        service_at_end=1,
        service_any=1,
        business_mask_ids=[],
        observable_at_end="unknown",
    )
    assert row_eligibility(index, label) == {
        "M0": True,
        "M1": True,
        "M2": False,
        "M2-without-rule-proxies": False,
    }
    label["service_at_end"] = None
    assert not any(row_eligibility(index, label).values())


def test_hash_snapshot_rejects_mutation_and_path_escape(tmp_path: Path) -> None:
    path = tmp_path / "artifact"
    path.write_bytes(b"retained evidence")
    hashes = RetainedHashes()
    hashes.verify(path, file_sha256(path))
    path.write_bytes(b"changed evidence")
    with pytest.raises(ValueError, match="changed"):
        hashes.references()
    with pytest.raises(ValueError, match="unsafe"):
        contained(tmp_path, "../escape")


def retained_export(tmp_path: Path) -> tuple[Path, dict[str, Any], LongRunConfig]:
    pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "raw"
    layers, validity, rules = joint_fixture(root)
    document = read_json(validity)
    # This independent fixture has a late gap; the original fixture's persistent
    # 5s command context correctly masks every M2 row after its early 20s gap.
    document["masks"][0].update(start_utc_ns=UTC + 80 * NS, end_utc_ns=UTC + 81 * NS)
    validity.write_text(json.dumps(document))
    member = tmp_path / "A1"
    member.mkdir()
    shutil.copytree(validity.parent, member / "joint")
    validity = member / "joint/validity.json"
    layers = member / "joint/layers.json"
    export_longrun_features(root, layers, validity, rules, member / "features-W30", "W30")
    bundle = dict(
        root=root,
        validity=JointValidityReview.model_validate_json(validity.read_bytes()),
        layers=read_json(layers),
    )
    return member, bundle, LongRunConfig.model_validate(production_raw())


def test_legacy_parquet_reuse_only_writes_partition_overlay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    member, bundle, plan = retained_export(tmp_path)
    source = member / "features-W30"
    before = {p: file_sha256(p) for p in tmp_path.rglob("*") if p.is_file()}
    monkeypatch.setattr(
        "pvcomm.pipeline.longrun_features.export_longrun_features",
        lambda *a, **k: pytest.fail("publication repeated extraction"),
    )
    monkeypatch.setattr(
        "pvcomm.pipeline.iec104_parser.parse_run",
        lambda *a, **k: pytest.fail("publication repeated parsing"),
    )
    result = assemble_scale(
        source, tmp_path / "release-index.parquet", bundle, plan, "W30", RetainedHashes()
    )
    assert result["rows"] == 207
    assert 0 < result["evaluation_eligible_rows_by_mode"]["M2"] < 207
    assert (
        result["evaluation_eligible_rows_by_mode"]["M0"]
        > result["evaluation_eligible_rows_by_mode"]["M2"]
    )
    overlay = pq.read_table(tmp_path / "release-index.parquet").to_pylist()
    assert {r["split"] for r in overlay} == {"train"}
    assert any(r["eligible_M2"] for r in overlay)
    assert not any(pq.read_table(source / "index.parquet")["evaluation_eligible"].to_pylist())
    assert {p: file_sha256(p) for p in before} == before


@pytest.mark.parametrize(
    "problem", ["hash", "future", "identity", "label", "mask", "whitelist", "missing"]
)
def test_existing_feature_defects_block_assembly(tmp_path: Path, problem: str) -> None:
    pa, pq = pytest.importorskip("pyarrow"), pytest.importorskip("pyarrow.parquet")
    member, bundle, plan = retained_export(tmp_path)
    source = member / "features-W30"
    report = read_json(source / "report.json")
    if problem == "missing":
        (source / "M0.parquet").unlink()
    elif problem in ("future", "identity", "mask", "label"):
        name = "labels" if problem == "label" else "index"
        table = pq.read_table(source / f"{name}.parquet")
        rows = table.to_pylist()
        if problem == "future":
            rows[0]["latest_input_available_at"] = rows[0]["window_end_utc_ns"]
        elif problem == "identity":
            rows[0]["run_id"] = "other"
        elif problem == "label":
            rows[0]["service_any"] = 1 - rows[0]["service_any"]
        else:
            for row in rows:
                row["m2_input_mask_ids"] = []
        pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), source / f"{name}.parquet")
        report["tables"][name] = file_sha256(source / f"{name}.parquet")
    elif problem == "whitelist":
        report["mode_columns"]["M2"].append("fault_type")
    else:
        report["tables"]["M0"] = "0" * 64
    (source / "report.json").write_text(json.dumps(report))
    with pytest.raises((ValueError, FileNotFoundError)):
        assemble_scale(source, tmp_path / "index.parquet", bundle, plan, "W30", RetainedHashes())


@pytest.mark.parametrize(
    "field,value",
    [
        ("rss_peak_bytes", 8 * 1024**3 + 1),
        ("temporary_peak_bytes", 15 * 1024**3 + 1),
        ("temporary_peak_bytes", 0),
        ("returncode", 1),
    ],
)
def test_resource_limits_remain_measured_and_enforced(
    tmp_path: Path, field: str, value: int
) -> None:
    report = dict(returncode=0, rss_peak_bytes=1024, temporary_peak_bytes=1024, limit_reason=None)
    write_json(tmp_path / "resource-summary.json", report)
    assert resource_check(tmp_path)["returncode"] == 0
    report[field] = value
    (tmp_path / "resource-summary.json").write_text(json.dumps(report))
    with pytest.raises(ValueError):
        resource_check(tmp_path)


def test_publication_refuses_overwrite_and_reports_missing_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    destination = tmp_path / "published"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        publish_longrun(tmp_path / "missing.json", tmp_path, destination)
    assert (
        main(
            [
                "publish-longrun",
                "--freeze",
                str(tmp_path / "missing.json"),
                "--postprocess-root",
                str(tmp_path),
                "--output",
                str(tmp_path / "new"),
            ]
        )
        == 1
    )
    assert "missing.json" in capsys.readouterr().err
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("problem", ["cloud", "weather", "source", "pair"])
def test_leakage_includes_weather_dates_cloud_and_source_groups(problem: str) -> None:
    first, second = base(0).model_dump(mode="json"), base(1).model_dump(mode="json")
    if problem == "cloud":
        second["background"]["simulation"]["cloud_field"] = first["background"]["simulation"][
            "cloud_field"
        ]
    elif problem == "weather":
        second["background"]["simulation"]["weather"] = first["background"]["simulation"]["weather"]
    elif problem == "source":
        second["background"]["source_group_id"] = first["background"]["source_group_id"]
    else:
        first["background"]["pair_id"] = second["background"]["pair_id"] = "shared_pair"
    with pytest.raises(ValueError, match="leakage"):
        leakage_check(
            {"A1": LongRunConfig.model_validate(first), "A2": LongRunConfig.model_validate(second)}
        )
    assert leakage_check({"A1": base(0), "A2": base(1)})["passed"]


def planned_reviews(plan: LongRunConfig) -> list[dict[str, Any]]:
    return [
        dict(
            fault_event_id=e.fault.event_id,
            station_id=plan.single_event(e).target_stations()[0],
            fault_type=e.fault.fault_type,
            event_qc_status="valid",
            evaluation_eligible=True,
            service_violation=True,
            positive_finding_ids=["synthetic_positive"],
        )
        for e in plan.events
    ]


def test_exact_coverage_requires_measured_positive_in_every_partition_cell(complete: Any) -> None:
    plans, _ = complete
    named = {f"A{i + 1}": p for i, p in enumerate(plans[:7])}
    bundles = {
        name: {"validity": type("SyntheticReviews", (), {"event_reviews": planned_reviews(p)})()}
        for name, p in named.items()
    }
    assert len(coverage_table(named, bundles)) == 54
    target = bundles["A5"]["validity"].event_reviews[0]
    for row in bundles["A5"]["validity"].event_reviews:
        if (row["station_id"], row["fault_type"]) == (target["station_id"], target["fault_type"]):
            row["service_violation"] = False
    with pytest.raises(ValueError, match="valid positives=0"):
        coverage_table(named, bundles)
    b = {"B": plans[7]}
    assert (
        len(
            coverage_table(
                b,
                {
                    "B": {
                        "validity": type(
                            "SyntheticReviews",
                            (),
                            {
                                "event_reviews": planned_reviews(plans[7]),
                            },
                        )()
                    }
                },
            )
        )
        == 18
    )


def normal_fixture(plan: LongRunConfig, timeline: dict[str, Any]) -> dict[str, Any]:
    tasks = {}
    stations = {}
    maintenance = {}
    for row in timeline["stations"]:
        station = row["station_id"]
        stations[station] = dict(
            tasks=[
                dict(schedule_id=k, passed=True, sent=1)
                for k in row["qualifying_normal_control_ids"]
            ]
        )
        for k in row["qualifying_normal_control_ids"]:
            tasks[k] = dict(schedule_id=k, passed=True)
        for k in [*row["normal_gi_ids"], *row["predicted_legal_rejection_ids"]]:
            tasks[k] = dict(schedule_id=k, passed=True)
        for k in row["normal_maintenance_ids"]:
            maintenance[f"{k}:{station}"] = dict(
                station_id=station,
                maintenance_id=k,
                passed=True,
                business_recovered_within_deadline=True,
            )
    return dict(
        scheduled_business=dict(tasks=list(tasks.values())),
        normal_controls=dict(stations=stations),
        authorized_maintenance=dict(events=maintenance, stations={}),
    )


def test_normal_business_counts_unique_actual_tasks_and_requires_recovery(complete: Any) -> None:
    plans, timelines = complete
    plan, timeline = plans[4], timelines[4]
    schedule = normal_fixture(plan, timeline)
    rows = normal_business(plan, timeline, schedule)
    assert all(r["normal_controls"] >= 2 * r["associated_controls"] for r in rows)
    altered = copy.deepcopy(schedule)
    next(iter(altered["authorized_maintenance"]["events"].values()))[
        "business_recovered_within_deadline"
    ] = False
    with pytest.raises(ValueError, match="maintenance failed"):
        normal_business(plan, timeline, altered)
    task = schedule["normal_controls"]["stations"]["PV01"]["tasks"][0]
    task["sent"] = 2
    with pytest.raises(ValueError, match="normal control failed"):
        normal_business(plan, timeline, schedule)


def test_fault_linked_maintenance_deadline_is_not_normal_recovery_failure(complete: Any) -> None:
    plans, timelines = complete
    plan, timeline = plans[4], timelines[4]
    schedule = normal_fixture(plan, timeline)
    original = normal_business(plan, timeline, schedule)
    for event in plan.events:
        if event.fault.fault_type == "A08":
            station = plan.single_event(event).target_stations()[0]
            schedule["authorized_maintenance"]["events"][f"{event.maintenance_id}:{station}"] = {
                "station_id": station,
                "maintenance_id": event.maintenance_id,
                "passed": True,
                "business_recovered_within_deadline": False,
            }
    assert normal_business(plan, timeline, schedule) == original


def freeze_fixture(tmp_path: Path, complete: Any) -> tuple[Path, Path]:
    from pvcomm.pipeline.longrun_plan_audit import review_plan_set

    plans, timelines = complete
    names = [*(f"A{i}" for i in range(1, 8)), "B"]
    members = []
    for name, plan, timeline in zip(names, plans, timelines, strict=True):
        files = {}
        for suffix, value in (
            ("plan", plan.model_dump(mode="json")),
            ("timeline", timeline),
            ("forecast", {"scope": "explicit synthetic unit forecast"}),
        ):
            path = tmp_path / f"{name}-{suffix}.json"
            write_json(path, value)
            files[path.name] = file_sha256(path)
        members.append(dict(name=name, files=files))
    review = review_plan_set(plans, timelines, set())
    review["members"] = members
    review_path = tmp_path / "draft-review.json"
    write_json(review_path, review)
    original = tmp_path / "freeze.json"
    write_json(original, dict(hashes={str(review_path): file_sha256(review_path)}))
    freeze = tmp_path / "production-freeze.json"
    write_json(
        freeze,
        dict(
            original_freeze=str(original),
            original_freeze_sha256=file_sha256(original),
            code_version="3c58f5f",
            code_dirty=False,
            approval=dict(
                coverage_combinations=18,
                A01_real_chain_accepted=True,
                QC_and_scientific_thresholds_unchanged=True,
                stress_168h_deferred_until_A_acceptance_before_B=True,
            ),
            workers=[
                dict(member=n, split=p.split) for n, p in zip(names[:7], plans[:7], strict=True)
            ],
        ),
    )
    return freeze, review_path


def test_all_eight_frozen_plans_are_reused_without_forecast_or_source_simulation(
    tmp_path: Path,
    complete: Any,
) -> None:
    freeze, review = freeze_fixture(tmp_path, complete)
    _, plans, timelines = frozen_plans(freeze, review, RetainedHashes())
    assert len(plans) == len(timelines) == 8
    path = tmp_path / "A1-plan.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        frozen_plans(freeze, review, RetainedHashes())


def test_failed_member_never_creates_formal_release_and_keeps_reason(
    tmp_path: Path,
    complete: Any,
) -> None:
    freeze, _ = freeze_fixture(tmp_path, complete)
    destination = tmp_path / "pvcomm_daily"
    with pytest.raises(ValueError, match="release blocked"):
        publish_longrun(freeze, tmp_path / "missing-postprocess", destination)
    assert not destination.exists()
    failures = list(tmp_path.glob(".release-incomplete-*/acceptance.json"))
    assert len(failures) == 1 and read_json(failures[0])["formal_release_eligible"] is False


def test_B_requires_accepted_A_and_complete_stress(tmp_path: Path, complete: Any) -> None:
    freeze, _ = freeze_fixture(tmp_path, complete)
    document = read_json(freeze)
    document["workers"] = [dict(member="B")]
    freeze.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="B requires accepted A and full 168h stress"):
        publish_longrun(freeze, tmp_path, tmp_path / "pvcomm_continuous")


@pytest.mark.parametrize("evaluation_problem", ["legacy", "uniform", "mixed", "features"])
def test_aggregate_success_writes_one_atomic_release_without_touching_sources(
    tmp_path: Path,
    complete: Any,
    monkeypatch: pytest.MonkeyPatch,
    evaluation_problem: str,
) -> None:
    # QC validators and existing-Parquet readback have independent tests above.
    # This orchestration fixture replaces their expensive inputs, not a real gate.
    freeze, _ = freeze_fixture(tmp_path, complete)
    rules = tmp_path / "v11-observable-anomaly-rules.json"
    rules.write_text("explicit synthetic rule fixture")
    document = read_json(freeze)
    document["execution_hashes"] = {str(rules): file_sha256(rules)}
    freeze.write_text(json.dumps(document))
    plans, timelines = complete
    for name in (f"A{i}" for i in range(1, 8)):
        directory = tmp_path / "postprocess" / name
        directory.mkdir(parents=True)
        write_json(
            directory / "resource-summary.json",
            dict(returncode=0, rss_peak_bytes=1024, temporary_peak_bytes=1024, limit_reason=None),
        )

    def retained_member(
        worker: dict[str, Any],
        plan: LongRunConfig,
        directory: Path,
        hashes: RetainedHashes,
        version: str,
    ) -> dict[str, Any]:
        index = int(worker["member"][1:]) - 1
        review = SimpleNamespace(
            run_id=plan.background.simulation.protocol.run_id,
            requested_effective_interval_utc_ns=(0, 86400 * 10**9),
            masks=[],
            station_timeline={},
            event_reviews=planned_reviews(plan),
            code_version="refreshed",
            code_dirty=False,
        )
        for scale in ("W10", "W30", "W60"):
            (directory / f"features-{scale}").mkdir()
            write_json(
                directory / f"features-{scale}" / "report.json",
                dict(
                    code_version="other" if evaluation_problem == "features" else "refreshed",
                    code_dirty=False,
                ),
            )
        return dict(
            result={}
            if evaluation_problem == "legacy"
            else dict(
                evaluation_code_version="other"
                if evaluation_problem == "mixed" and index == 1
                else "refreshed"
            ),
            validity=review,
            root=directory,
            schedule=normal_fixture(plans[index], timelines[index]),
            layers=dict(
                observable_rules_sha256=file_sha256(rules),
                service_evidence=dict(code_version="refreshed"),
            ),
        )

    def existing_scale(
        directory: Path,
        target: Path,
        bundle: dict[str, Any],
        plan: LongRunConfig,
        scale: str,
        hashes: RetainedHashes,
    ) -> dict[str, Any]:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"synthetic admission index fixture")
        return dict(scale=scale, evaluation_eligible_rows_by_mode={"M2": 1})

    monkeypatch.setattr("pvcomm.pipeline.longrun_release.verify_member", retained_member)
    monkeypatch.setattr("pvcomm.pipeline.longrun_release.assemble_scale", existing_scale)
    monkeypatch.setattr(
        "pvcomm.pipeline.longrun_release.code_record",
        lambda: dict(code_version="refreshed", code_dirty=False),
    )
    destination = tmp_path / "pvcomm_daily"
    if evaluation_problem in ("mixed", "features"):
        with pytest.raises(ValueError, match="version"):
            publish_longrun(freeze, tmp_path / "postprocess", destination)
        assert not destination.exists()
        return
    release = publish_longrun(freeze, tmp_path / "postprocess", destination)
    assert release["formal_release_eligible"] is True
    assert release["feature_extraction_repeated"] is False
    assert len(read_json(destination / "release.json")["members"]) == 7
    assert len(json.loads((destination / "coverage.json").read_bytes())) == 54
    for line in (destination / "SHA256SUMS").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        assert file_sha256(destination / relative) == digest
    assert not list(tmp_path.glob(".release-incomplete-*"))
    assert len(list((destination / "indexes").rglob("*.parquet"))) == 21


def test_retained_protocol_and_power_arrow_require_all_existing_tables(tmp_path: Path) -> None:
    pa, pq = pytest.importorskip("pyarrow"), pytest.importorskip("pyarrow.parquet")
    from pvcomm.storage.parquet import (
        APDU_FIELDS,
        EVENT_FIELDS,
        OBJECT_FIELDS,
        PACKET_FIELDS,
        VERSION,
        arrow_schema,
    )
    from pvcomm.storage.power_parquet import TABLES, schema
    from pvcomm.storage.power_parquet import VERSION as POWER_VERSION

    source = tmp_path / "synthetic-source.txt"
    source.write_text("explicit synthetic Arrow fixture; not real protocol evidence")
    protocols = dict(
        packets=(PACKET_FIELDS, "M1_primary"),
        iec104_apdu=(APDU_FIELDS, "M1_primary"),
        iec104_objects=(OBJECT_FIELDS, "M1_primary"),
        master_events=(EVENT_FIELDS, "M2"),
        terminal_events=(EVENT_FIELDS, "Oracle"),
        electrical_state=(EVENT_FIELDS, "Oracle"),
    )
    schemas = {
        VERSION: {k: arrow_schema(fields, scope) for k, (fields, scope) in protocols.items()},
        POWER_VERSION: {k: schema(fields) for k, fields in TABLES.items()},
    }
    for version, contracts in schemas.items():
        directory = tmp_path / "parsed" / version
        directory.mkdir(parents=True)
        tables = {}
        for name, contract in contracts.items():
            values: dict[str, Any] = {}
            for field in contract:
                kind = field.type
                values[field.name] = (
                    "fixture"
                    if pa.types.is_string(kind)
                    else []
                    if pa.types.is_list(kind)
                    else False
                    if pa.types.is_boolean(kind)
                    else 0
                )
            path = directory / f"{name}.parquet"
            pq.write_table(pa.Table.from_pylist([values], schema=contract), path)
            tables[name] = dict(rows=1, sha256=file_sha256(path))
        write_json(
            directory / "manifest.json",
            dict(
                tables=tables,
                **{
                    "source_sha256" if version == VERSION else "sources": {
                        source.name: file_sha256(source)
                    },
                },
            ),
        )
    verify_retained_arrow(tmp_path, RetainedHashes())
    (tmp_path / "parsed" / POWER_VERSION / "powerflow.parquet").unlink()
    with pytest.raises(FileNotFoundError):
        verify_retained_arrow(tmp_path, RetainedHashes())
