"""Arrow export on explicitly generated fixtures; no real protocol or release evidence."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from test_longrun_features import NS, UTC, finding, invalid, setup_observations

from pvcomm.domain.validity import JointValidityReview, ValidityReview
from pvcomm.pipeline.features import FEATURES
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.pipeline.longrun_features import export_longrun_features
from pvcomm.pipeline.observable import (
    ObservableRules,
    iter_observable_intervals,
    master_observable_rows,
)
from pvcomm.storage.hashing import file_sha256

pytestmark = pytest.mark.data


def fixture(root: Path) -> tuple[Path, Path, Path]:
    root.mkdir()
    db, _, config = setup_observations(root / "temporary.sqlite")
    try:
        master: list[dict[str, Any]] = []
        for station, timestamp, raw in db.connection.execute(
            "SELECT station,ts,detail FROM r ORDER BY ts,rowid"
        ):
            row = json.loads(raw)
            row.update(
                run_id="fixture",
                event_id=f"generated-{len(master)}",
                ts_event_utc_ns=timestamp,
                ts_mono_ns=timestamp - UTC,
                clock_uncertainty_ns=1,
            )
            if station:
                row["station_id"] = station
            master.append(row)
    finally:
        db.close()
    (root / "temporary.sqlite").unlink()
    observed = root / "observed/master_events_master.jsonl"
    observed.parent.mkdir()
    observed.write_text("".join(json.dumps(r) + "\n" for r in master))
    addresses = [f"10.0.0.{i}" for i in (2, 3, 4)]
    for i, site in enumerate(config["protocol"]["stations"]):
        site.update(address=addresses[i], common_address=i + 1)
    (root / "power_config.json").write_text(json.dumps(config))
    pcap = root / "raw/pcap/primary.pcap"
    pcap.parent.mkdir(parents=True)
    pcap.write_bytes(b"explicit synthetic unit fixture; no real IEC104 exchange")
    manifest = dict(
        run_id="fixture",
        scene_clock=dict(start_utc_ns=UTC, start_mono_ns=0),
        network=dict(addresses=addresses),
        captures=[dict(path="raw/pcap/primary.pcap", sha256=file_sha256(pcap))],
    )
    (root / "manifest.json").write_text(json.dumps(manifest))
    parsed = root / "parsed" / PARSER_VERSION
    parsed.mkdir(parents=True)
    for name in ("packets", "iec104_apdu", "iec104_objects"):
        (parsed / f"{name}.jsonl").write_text("")
    (parsed / "summary.json").write_text(
        json.dumps(
            dict(run_id="fixture", parser_version=PARSER_VERSION, pcap_sha256=file_sha256(pcap))
        )
    )
    rules_path = Path("configs/v11-observable-anomaly-rules.json").resolve()
    rules = ObservableRules.model_validate_json(rules_path.read_bytes())
    periods = {s["station_id"]: s["telemetry_period_s"] for s in config["protocol"]["stations"]}
    digest = hashlib.sha256()
    for interval in iter_observable_intervals(
        master_observable_rows(root, "fixture"), periods, rules, UTC + 2 * NS, UTC + 100 * NS
    ):
        digest.update((json.dumps(interval, sort_keys=True, allow_nan=False) + "\n").encode())
    layers: dict[str, Any] = dict(
        run_id="fixture",
        independent_association_audit=dict(passed=True),
        observable_rules_sha256=file_sha256(rules_path),
        observable_timeline=dict(canonical_timeline_sha256=digest.hexdigest()),
        service_evidence=dict(
            run_id="fixture",
            independent_service_audit=dict(passed=True),
            injection_times_used_for_service_labels=False,
            manifest_sha256=file_sha256(root / "manifest.json"),
            source_hashes={
                "manifest.json": file_sha256(root / "manifest.json"),
                "power_config.json": file_sha256(root / "power_config.json"),
                "observed/master_events_master.jsonl": file_sha256(observed),
            },
            requested_effective_interval_utc_ns=[UTC + 2 * NS, UTC + 100 * NS],
            findings=dict(
                PV01=[finding(UTC + 50 * NS, UTC + 80 * NS).model_dump(mode="json")],
                PV02=[],
                PV03=[],
            ),
        ),
    )
    layers_path = root / "layers-fixture.json"
    layers_path.write_text(json.dumps(layers))
    validity = ValidityReview(
        validity_version="v11-validity-review-v1",
        run_id="fixture",
        manifest_sha256=file_sha256(root / "manifest.json"),
        layer_report_sha256=file_sha256(layers_path),
        clock_review=dict(sources=[], passed=False),
        masks=(invalid("PV02", UTC + 20 * NS, UTC + 21 * NS),),
        station_timeline={},
        window_masks={},
        requested_effective_interval_utc_ns=(UTC + 2 * NS, UTC + 100 * NS),
        original_business_findings_modified=False,
        observable_unknown_used_as_business_mask=False,
        protocol_coverage_status="not_certified",
        physical_quality_status="not_certified",
        event_negative_certification_status="not_evaluated",
        scope="clock_and_uncertain_business_validity_development_not_formal_release",
        formal_release_eligible=False,
        engineering_gate_complete=False,
        code_version="fixture",
        code_dirty=True,
    )
    validity_path = root / "validity-fixture.json"
    validity_path.write_text(validity.model_dump_json())
    return layers_path, validity_path, rules_path


def test_arrow_all_modes_labels_masks_and_projection_keep_same_samples(tmp_path: Path) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "fixture"
    layers, validity, rules = fixture(root)
    destination = tmp_path / "new-export"
    before = {path: file_sha256(path) for path in root.rglob("*") if path.is_file()}
    report = export_longrun_features(root, layers, validity, rules, destination, "W30")
    assert report["rows"] == 207 and report["evaluation_eligible_rows"] == 0
    assert not report["formal_release_eligible"] and report["oracle_feature_columns"] == []
    contract = json.loads(Path("schemas/v11-longrun-features.contract.json").read_bytes())
    index = pq.read_table(destination / "index.parquet")
    assert index.column_names == contract["index_fields"]
    ids = index["sample_id"].to_pylist()
    for mode, columns in contract["mode_columns"].items():
        table = pq.read_table(destination / f"{mode}.parquet")
        assert table.column_names == ["sample_id", *columns]
        assert table["sample_id"].to_pylist() == ids
    full = pq.read_table(destination / "M2.parquet")
    reduced = pq.read_table(destination / "M2-without-rule-proxies.parquet")
    assert reduced.equals(full.select(reduced.column_names), check_metadata=False)
    assert len(full.column_names) == len(FEATURES["M2"]) + 1
    for name in ("labels", "rules"):
        table = pq.read_table(destination / f"{name}.parquet")
        assert table["sample_id"].to_pylist() == ids
        assert table.column_names == contract["label_fields" if name == "labels" else "rule_fields"]
    assert any(r["m2_input_mask_ids"] for r in index.to_pylist())
    assert all(r["evaluation_eligible"] is False for r in index.to_pylist())
    assert {path: file_sha256(path) for path in before} == before
    assert all(
        file_sha256(destination / f"{name}.parquet") == digest
        for name, digest in report["tables"].items()
    )
    with pytest.raises(FileExistsError):
        export_longrun_features(root, layers, validity, rules, destination, "W30")


def test_wrong_independent_timeline_digest_retains_failed_stage(tmp_path: Path) -> None:
    pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "fixture"
    layers, validity, rules = fixture(root)
    data = json.loads(layers.read_bytes())
    data["observable_timeline"]["canonical_timeline_sha256"] = "0" * 64
    layers.write_text(json.dumps(data))
    data = json.loads(validity.read_bytes())
    data["layer_report_sha256"] = file_sha256(layers)
    validity.write_text(json.dumps(data))
    destination = tmp_path / "failed-export"
    with pytest.raises(ValueError, match="full-axis digest"):
        export_longrun_features(root, layers, validity, rules, destination, "W30")
    assert not destination.exists()
    stages = list(tmp_path.glob(".longrun-features-incomplete-*"))
    assert len(stages) == 1
    assert (stages[0] / "error.json").exists() and (
        stages[0] / "observable_intervals.jsonl"
    ).exists()


def joint_fixture(root: Path) -> tuple[Path, Path, Path]:
    layers, validity, rules = fixture(root)
    directory = root / "joint-fixture"
    directory.mkdir()
    artifacts = {}
    for name in (
        "quality.json",
        "layers.json",
        "clock-validity.json",
        "power/report.json",
        "power/feeder_diagnostics.jsonl",
    ):
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(layers.read_bytes() if name == "layers.json" else b"{}\n")
        artifacts[name] = file_sha256(target)
    document = json.loads(validity.read_bytes())
    document.update(
        validity_version="v11-validity-review-v2",
        protocol_coverage_status="passed",
        physical_quality_status="failed",
        event_negative_certification_status="evaluated",
        scope="joint_quality_and_event_validity_development_not_formal_release",
        quality_artifacts=artifacts,
        quality_checks=dict(explicitly_generated_fixture=True),
        event_reviews=[],
        independent_event_audit=dict(passed=True),
    )
    target = directory / "validity.json"
    target.write_text(JointValidityReview.model_validate(document).model_dump_json())
    return directory / "layers.json", target, rules


def test_joint_arrow_export_retains_complete_companions_and_original_masks(tmp_path: Path) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "fixture"
    layers, validity, rules = joint_fixture(root)
    destination = tmp_path / "joint-export"
    report = export_longrun_features(root, layers, validity, rules, destination, "W30")
    assert report["rows"] == 207
    assert report["protocol_quality_status"] == "passed"
    assert report["physical_quality_status"] == "failed"
    for relative, digest in report["joint_quality_artifacts_sha256"].items():
        assert file_sha256(destination / relative) == digest
    index = pq.read_table(destination / "index.parquet")
    assert any(r["m2_input_mask_ids"] for r in index.to_pylist())
    assert not any(r["evaluation_eligible"] for r in index.to_pylist())
    full = pq.read_table(destination / "M2.parquet")
    reduced = pq.read_table(destination / "M2-without-rule-proxies.parquet")
    assert reduced.equals(full.select(reduced.column_names), check_metadata=False)


def test_production_arrow_admission_counts_eligible_rows_and_keeps_masks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_longrun_config import template

    from pvcomm.config.longrun import LongRunConfig

    pq = pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "fixture"
    layers, validity, rules = joint_fixture(root)
    document = json.loads(validity.read_bytes())
    document["masks"][0].update(start_utc_ns=UTC + 80 * NS, end_utc_ns=UTC + 81 * NS)
    document.update(
        physical_quality_status="passed",
        clock_review=dict(passed=True, sources=[]),
        quality_checks=dict(protocol_passed=True, physical_passed=True),
    )
    validity.write_text(JointValidityReview.model_validate(document).model_dump_json())
    raw = template()
    raw.update(purpose="longrun_production", dataset="A", split="test", effective_duration_s=86400)
    raw["background"]["simulation"]["protocol"].update(duration_s=86402, run_id="fixture")
    plan = LongRunConfig.model_validate(raw)
    monkeypatch.setattr("pvcomm.pipeline.longrun_features.production_plan", lambda _: plan)
    output = tmp_path / "production-export"
    report = export_longrun_features(root, layers, validity, rules, output, "W30")
    assert report["formal_release_eligible"] is True
    assert report["split_status"] == "frozen_production_test_pending_dataset_acceptance"
    rows = pq.read_table(output / "index.parquet").to_pylist()
    assert report["evaluation_eligible_rows"] == sum(r["evaluation_eligible"] for r in rows)
    assert 0 < report["evaluation_eligible_rows"] < report["rows"]
    assert all(not r["evaluation_eligible"] for r in rows if r["m2_input_mask_ids"])


@pytest.mark.parametrize("problem", ["changed", "missing", "escape", "absolute"])
def test_joint_arrow_rejects_corrupted_or_unsafe_companions(tmp_path: Path, problem: str) -> None:
    pytest.importorskip("pyarrow.parquet")
    layers, validity, rules = joint_fixture(tmp_path / "fixture")
    if problem == "changed":
        (validity.parent / "power/report.json").write_text('{"changed":true}')
    elif problem == "missing":
        (validity.parent / "power/report.json").unlink()
    else:
        document = json.loads(validity.read_bytes())
        document["quality_artifacts"]["../outside" if problem == "escape" else "/outside"] = (
            "0" * 64
        )
        validity.write_text(json.dumps(document))
    destination = tmp_path / "invalid-export"
    with pytest.raises((ValueError, FileNotFoundError)):
        export_longrun_features(tmp_path / "fixture", layers, validity, rules, destination, "W30")
    assert not destination.exists()
