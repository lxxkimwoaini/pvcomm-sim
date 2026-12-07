"""Generated fixtures compare companion refresh with independent full extraction."""

import copy
import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest
from test_longrun_config import template
from test_longrun_feature_export import joint_fixture
from test_longrun_features import NS, UTC

from pvcomm.cli import main
from pvcomm.config.longrun import LongRunConfig
from pvcomm.domain.validity import JointValidityReview
from pvcomm.pipeline.longrun_features import MODES, export_longrun_features
from pvcomm.pipeline.longrun_refresh import refresh_longrun_features
from pvcomm.storage.hashing import file_sha256

pytestmark = pytest.mark.data


def prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path, Path]:
    pytest.importorskip("pyarrow.parquet")
    root = tmp_path / "raw"
    layers, validity, rules = joint_fixture(root)
    old = json.loads(validity.read_bytes())
    old["masks"][0].update(start_utc_ns=UTC + 80 * NS, end_utc_ns=UTC + 81 * NS)
    global_mask = copy.deepcopy(old["masks"][0])
    global_mask.update(
        mask_id="quality:protocol",
        station_ids=["PV01", "PV02", "PV03"],
        start_utc_ns=UTC + 2 * NS,
        end_utc_ns=UTC + 100 * NS,
    )
    old["masks"].append(global_mask)
    old.update(
        protocol_coverage_status="failed",
        physical_quality_status="passed",
        quality_checks=dict(protocol_passed=False, physical_passed=True),
        clock_review=dict(passed=True, sources=[]),
    )
    validity.write_text(JointValidityReview.model_validate(old).model_dump_json())
    raw = template()
    raw.update(purpose="longrun_production", dataset="A", split="test", effective_duration_s=86400)
    raw["background"]["simulation"]["protocol"].update(duration_s=86402, run_id="fixture")
    plan = LongRunConfig.model_validate(raw)
    for module in ("longrun_features", "longrun_refresh"):
        monkeypatch.setattr(f"pvcomm.pipeline.{module}.production_plan", lambda _: plan)
    source = tmp_path / "old/features-W30"
    export_longrun_features(root, layers, validity, rules, source, "W30")
    joint = tmp_path / "new/joint"
    shutil.copytree(validity.parent, joint)
    new = copy.deepcopy(old)
    new["masks"].pop()
    new.update(
        protocol_coverage_status="passed",
        quality_checks=dict(protocol_passed=True, physical_passed=True),
    )
    (joint / "validity.json").write_text(JointValidityReview.model_validate(new).model_dump_json())
    return root, source, joint, rules


def test_refresh_equals_full_export_preserves_peer_context_and_hardlinks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    root, source, joint, rules = prepare(tmp_path, monkeypatch)
    expected = tmp_path / "full-export"
    export_longrun_features(
        root, joint / "layers.json", joint / "validity.json", rules, expected, "W30"
    )
    before = {p: file_sha256(p) for p in source.rglob("*") if p.is_file()}
    monkeypatch.setattr(
        "pvcomm.pipeline.longrun_features.observation_windows",
        lambda *a, **k: pytest.fail("refresh recomputed numeric features"),
    )
    destination = tmp_path / "new/features-W30"
    result = refresh_longrun_features(root, source, joint, destination)
    assert result["refresh"]["removed_mask_ids"] == ["quality:protocol"]
    assert result["formal_release_eligible"]
    assert result["evaluation_eligible_rows_by_mode"]["M0"] > result["evaluation_eligible_rows"]
    assert (
        result["tables"]["labels"]
        != json.loads((source / "report.json").read_bytes())["tables"]["labels"]
    )
    for name in (*MODES, "rules", "index", "labels"):
        assert pq.read_table(destination / f"{name}.parquet").equals(
            pq.read_table(expected / f"{name}.parquet")
        )
    for name in (*MODES, "rules"):
        assert os.path.samefile(source / f"{name}.parquet", destination / f"{name}.parquet")
    assert all(file_sha256(p) == digest for p, digest in before.items())
    with pytest.raises(FileExistsError):
        refresh_longrun_features(root, source, joint, destination)


@pytest.mark.parametrize(
    "problem",
    ["rules", "run", "failed_qc", "vector", "raw", "label", "peer_index"],
)
def test_refresh_rejects_stale_or_changed_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    root, source, joint, _ = prepare(tmp_path, monkeypatch)
    validity = json.loads((joint / "validity.json").read_bytes())
    if problem == "new_mask":
        added = copy.deepcopy(validity["masks"][0])
        added["mask_id"] = "new_peer_mask"
        validity["masks"].append(added)
    elif problem == "changed_mask":
        validity["masks"][0]["end_utc_ns"] += NS
    elif problem in ("findings", "rules"):
        layers = json.loads((joint / "layers.json").read_bytes())
        if problem == "findings":
            layers["service_evidence"]["findings"]["PV01"][0]["start_utc_ns"] += NS
        else:
            layers["observable_rules_sha256"] = "0" * 64
        (joint / "layers.json").write_text(json.dumps(layers))
        digest = file_sha256(joint / "layers.json")
        validity["layer_report_sha256"] = digest
        validity["quality_artifacts"]["layers.json"] = digest
    elif problem == "run":
        validity["run_id"] = "foreign-run"
    elif problem == "failed_qc":
        validity["protocol_coverage_status"] = "failed"
    elif problem == "vector":
        with (source / "M2.parquet").open("ab") as f:
            f.write(b"changed")
    elif problem == "raw":
        (root / "power_config.json").write_text("{}")
    elif problem in ("label", "peer_index"):
        path = source / ("labels.parquet" if problem == "label" else "index.parquet")
        table = pq.read_table(path)
        rows = table.to_pylist()
        rows[0]["finding_ids" if problem == "label" else "m2_input_mask_ids"] = ["forged"]
        pq.write_table(table.from_pylist(rows, schema=table.schema), path)
        report = json.loads((source / "report.json").read_bytes())
        report["tables"]["labels" if problem == "label" else "index"] = file_sha256(path)
        (source / "report.json").write_text(json.dumps(report))
    (joint / "validity.json").write_text(json.dumps(validity))
    destination = tmp_path / "rejected"
    with pytest.raises(ValueError):
        refresh_longrun_features(root, source, joint, destination)
    assert not destination.exists()


def test_refresh_cli_routes_to_reuse_entrypoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    received: list[Any] = []

    def refresh(*args: Any) -> dict[str, bool]:
        received.extend(args)
        return {"refreshed": True}

    monkeypatch.setattr("pvcomm.pipeline.longrun_refresh.refresh_longrun_features", refresh)
    paths = [tmp_path / name for name in ("run", "features", "joint", "output")]
    assert (
        main(
            [
                "refresh-longrun-features",
                "--run-dir",
                str(paths[0]),
                "--features-dir",
                str(paths[1]),
                "--joint-dir",
                str(paths[2]),
                "--output",
                str(paths[3]),
            ]
        )
        == 0
    )
    assert received == paths and json.loads(capsys.readouterr().out) == {"refreshed": True}


@pytest.mark.parametrize("change", ["new_mask", "changed_mask", "findings"])
def test_changed_offline_evidence_matches_full_export_without_recomputing_vectors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    root, source, joint, rules = prepare(tmp_path, monkeypatch)
    validity = json.loads((joint / "validity.json").read_bytes())
    if change == "new_mask":
        added = copy.deepcopy(validity["masks"][0])
        added.update(
            mask_id="new_peer_mask",
            station_ids=["PV03"],
            start_utc_ns=UTC + 15 * NS,
            end_utc_ns=UTC + 17 * NS,
        )
        validity["masks"].append(added)
    elif change == "changed_mask":
        validity["masks"][0].update(start_utc_ns=UTC + 10 * NS, end_utc_ns=UTC + 11 * NS)
    else:
        layers = json.loads((joint / "layers.json").read_bytes())
        layers["service_evidence"]["findings"]["PV01"][0]["end_utc_ns"] -= 10 * NS
        layers["service_evidence"]["findings"]["PV01"][0]["recovery_utc_ns"] -= 10 * NS
        (joint / "layers.json").write_text(json.dumps(layers))
        digest = file_sha256(joint / "layers.json")
        validity["layer_report_sha256"] = digest
        validity["quality_artifacts"]["layers.json"] = digest
    (joint / "validity.json").write_text(json.dumps(validity))
    expected = tmp_path / "full-new-evidence"
    export_longrun_features(
        root, joint / "layers.json", joint / "validity.json", rules, expected, "W30"
    )
    before = {p: file_sha256(p) for p in source.rglob("*") if p.is_file()}
    monkeypatch.setattr(
        "pvcomm.pipeline.longrun_features.observation_windows",
        lambda *a, **k: pytest.fail("refresh recomputed numeric vectors"),
    )
    output = tmp_path / "refreshed"
    report = refresh_longrun_features(root, source, joint, output)
    assert report["refresh"]["context_dependencies_reconstructed"]
    for name in (*MODES, "rules", "labels", "index"):
        assert pq.read_table(output / f"{name}.parquet").equals(
            pq.read_table(expected / f"{name}.parquet")
        )
    for name in MODES:
        assert os.path.samefile(output / f"{name}.parquet", source / f"{name}.parquet")
        assert pq.read_table(expected / f"{name}.parquet").equals(
            pq.read_table(source / f"{name}.parquet")
        )
    assert all(file_sha256(p) == digest for p, digest in before.items())
