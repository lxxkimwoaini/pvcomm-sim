"""Exact streaming export of M2 minus the nine previously frozen rule proxies."""

import hashlib
import importlib
import json
import shutil
import tempfile
from contextlib import closing
from itertools import zip_longest
from pathlib import Path
from typing import Any

from pvcomm.domain.feature_contract import RULE_PROXIES, RULE_PROXY_VERSION
from pvcomm.pipeline.dataset import code_record, read_json, write_json
from pvcomm.pipeline.features import FEATURES
from pvcomm.storage.hashing import file_sha256

MODE = "M2-without-rule-proxies"


def project_without_rule_proxies(root: Path, scale: str | None = None) -> dict[str, Any]:
    folder = root / scale if scale else root
    source = folder / "features-M2"
    destination = folder / f"features-{MODE}"
    if destination.exists():
        raise FileExistsError("rule-proxy projection already exists")
    quality = read_json(source / "quality.json")
    whitelist = read_json(source / "whitelist.json")
    if not quality["passed"] or whitelist["features"] != list(FEATURES["M2"]):
        raise ValueError("projection requires the unchanged 39-field M2 contract")
    for name in ("features", "labels", "rules", "index"):
        if file_sha256(source / f"{name}.parquet") != quality["tables"][name]:
            raise ValueError("M2 source hash changed before projection")
    columns = ["sample_id", *(name for name in FEATURES["M2"] if name not in RULE_PROXIES)]
    pq = importlib.import_module("pyarrow.parquet")
    pa = importlib.import_module("pyarrow")
    with closing(pq.ParquetFile(source / "features.parquet")) as original:
        if original.schema_arrow.names != ["sample_id", *FEATURES["M2"]]:
            raise ValueError("M2 schema has an unknown, missing or reordered field")
        schema = original.schema_arrow
        schema = pa.schema(
            [schema.field(name) for name in columns],
            metadata={
                b"scope": MODE.encode(),
                b"contract": b"1.1-feature-projection.1",
            },
        )
        count = 0
        with tempfile.TemporaryDirectory(prefix=".proxy-projection-", dir=folder) as temporary:
            stage = Path(temporary) / "tables"
            stage.mkdir()
            with pq.ParquetWriter(stage / "features.parquet", schema, compression="zstd") as writer:
                for batch in original.iter_batches(batch_size=512, columns=columns):
                    writer.write_batch(batch.replace_schema_metadata(schema.metadata))
                    count += batch.num_rows
            with closing(pq.ParquetFile(stage / "features.parquet")) as projected:
                for before, after in zip_longest(
                    original.iter_batches(batch_size=512, columns=columns),
                    projected.iter_batches(batch_size=512),
                ):
                    if (
                        before is None
                        or after is None
                        or not before.equals(after, check_metadata=False)
                    ):
                        raise ValueError("rule-proxy projection failed exact readback")
            for name in ("labels", "rules", "index"):
                shutil.copyfile(source / f"{name}.parquet", stage / f"{name}.parquet")
                if file_sha256(stage / f"{name}.parquet") != quality["tables"][name]:
                    raise ValueError("unaltered sample/label companion copy differs")
            report = dict(
                passed=True,
                mode=MODE,
                rows=count,
                retained_features=columns[1:],
                excluded_rule_proxies=list(RULE_PROXIES),
                exclusion_version=RULE_PROXY_VERSION,
                source_quality_sha256=file_sha256(source / "quality.json"),
                source_tables=quality["tables"],
                tables={
                    name: file_sha256(stage / f"{name}.parquet")
                    for name in ("features", "labels", "rules", "index")
                },
                exact_projection_verified=True,
                labels_and_sample_index_unchanged=True,
                limitation=(
                    "remaining raw observations may still permit reconstructing business rules"
                ),
                **code_record(),
            )
            write_json(
                stage / "whitelist.json",
                dict(
                    mode=MODE,
                    features=columns[1:],
                    exclusion_version=RULE_PROXY_VERSION,
                    excluded=list(RULE_PROXIES),
                ),
            )
            report["exclusion_sha256"] = hashlib.sha256(
                json.dumps(list(RULE_PROXIES), separators=(",", ":")).encode()
            ).hexdigest()
            write_json(stage / "quality.json", report)
            stage.rename(destination)
        return report
