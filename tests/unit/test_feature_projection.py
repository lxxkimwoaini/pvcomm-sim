"""Small synthetic Arrow rows only; never training or formal dataset evidence."""

import json
from pathlib import Path

import pytest

from pvcomm.domain.feature_contract import RULE_PROXIES
from pvcomm.pipeline.feature_projection import project_without_rule_proxies
from pvcomm.pipeline.features import FEATURES
from pvcomm.storage.hashing import file_sha256

pa = pytest.importorskip("pyarrow")
pq = pytest.importorskip("pyarrow.parquet")


def source(root: Path) -> Path:
    folder = root / "features-M2"
    folder.mkdir()
    rows = [
        dict(
            sample_id=f"synthetic-{i}",
            **{name: None if i % 7 == 0 else float(i) for name in FEATURES["M2"]},
        )
        for i in range(1025)
    ]
    schema = pa.schema([("sample_id", pa.string()), *((n, pa.float64()) for n in FEATURES["M2"])])
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), folder / "features.parquet")
    for name in ("index", "rules", "labels"):
        pq.write_table(
            pa.table(dict(sample_id=[r["sample_id"] for r in rows])), folder / f"{name}.parquet"
        )
    (folder / "whitelist.json").write_text(json.dumps(dict(features=FEATURES["M2"])))
    (folder / "quality.json").write_text(
        json.dumps(
            dict(
                passed=True,
                tables={
                    name: file_sha256(folder / f"{name}.parquet")
                    for name in ("features", "index", "rules", "labels")
                },
            )
        )
    )
    return folder


def test_exact_projection_keeps_nulls_order_labels_and_all_samples(tmp_path: Path) -> None:
    original = source(tmp_path)
    report = project_without_rule_proxies(tmp_path)
    assert report["passed"] and report["rows"] == 1025
    result = pq.read_table(tmp_path / "features-M2-without-rule-proxies/features.parquet")
    keep = ["sample_id", *(n for n in FEATURES["M2"] if n not in RULE_PROXIES)]
    assert result.equals(pq.read_table(original / "features.parquet", columns=keep))
    assert len(keep) == 31
    for name in ("index", "rules", "labels"):
        assert report["tables"][name] == report["source_tables"][name]
    with pytest.raises(FileExistsError):
        project_without_rule_proxies(tmp_path)


def test_changed_source_or_new_feature_fails_closed(tmp_path: Path) -> None:
    folder = source(tmp_path)
    (folder / "whitelist.json").write_text(json.dumps(dict(features=[*FEATURES["M2"], "oracle"])))
    with pytest.raises(ValueError, match="39-field"):
        project_without_rule_proxies(tmp_path)
    (folder / "whitelist.json").write_text(json.dumps(dict(features=FEATURES["M2"])))
    (folder / "features.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="source hash"):
        project_without_rule_proxies(tmp_path)
