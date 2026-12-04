"""Publish only a complete, independently checked frozen V2 production queue."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import server_parallel as base
from create_v20_plan import FAULTS
from server_v20 import verify

from pvcomm.config.dataset import DatasetPolicy
from pvcomm.pipeline.coverage import profile_records, run_bounds
from pvcomm.pipeline.dataset import code_record, inspect_run, split_records, write_json
from pvcomm.pipeline.features import FEATURES, build_features
from pvcomm.qc.dataset import qc_dataset
from pvcomm.storage.parquet import source_hash


def storage_sizes(roots: list[Path]) -> dict[str, Any]:
    sizes = dict(pcap=0, jsonl=0, parquet=0, other=0)
    inodes: set[tuple[int, int]] = set()
    allocated = 0
    files = 0
    for root in roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue
            stat = path.stat()
            key = {".pcap": "pcap", ".jsonl": "jsonl", ".parquet": "parquet"}.get(
                path.suffix, "other"
            )
            sizes[key] += stat.st_size
            files += 1
            identity = stat.st_dev, stat.st_ino
            if identity not in inodes:
                allocated += getattr(stat, "st_blocks", 0) * 512
                inodes.add(identity)
    return dict(
        logical_bytes=sizes,
        logical_total_bytes=sum(sizes.values()),
        files=files,
        unique_payload_allocated_bytes=allocated,
        allocation_excludes_directory_overhead=True,
    )


def production_cost(plan: Path, workers: list[dict[str, Any]]) -> dict[str, Any]:
    protocol = base.read(plan / "protocol.json")
    plans = [plan]
    corrective_ids: set[str] = set()
    retained_failures: list[dict[str, Any]] = []
    if recovery := protocol.get("boundary_recovery"):
        evidence = base.read(Path(recovery["path"]))
        original_plan = Path(evidence["original_plan"])
        plans.append(original_plan)
        original_index = base.read(original_plan / "parallel-index.json")
        retained_failures = [
            w for w in original_index["workers"].values() if w["status"] == "failed"
        ]
        corrective_ids = {w["worker_id"] for w in retained_failures}
    host_path = plan.parent / "host-resources-s2.jsonl"
    hosts = [json.loads(line) for line in host_path.open()] if host_path.exists() else []
    process_samples = [
        json.loads(line)
        for source_plan in plans
        for path in source_plan.glob("coordinator-resources-*/resources.jsonl")
        for line in path.open()
    ]
    cohorts = {}
    for phase, label in [
        ("eight_worker", "8"),
        ("production", "12"),
        ("corrective", "corrective_1"),
    ]:
        items = [
            w
            for w in workers
            if (
                w.get("worker_id") in corrective_ids
                if phase == "corrective"
                else w["phase"] == phase and w.get("worker_id") not in corrective_ids
            )
        ]
        if not items:
            continue
        end = max(datetime.fromisoformat(w["ended_at"]).timestamp() for w in items)
        start = min(datetime.fromisoformat(w["started_at"]).timestamp() for w in items)
        span = end - start
        seconds = sum(w["audit"]["runs"][0]["effective_seconds"] for w in items)
        samples = [
            r
            for r in hosts
            if start <= r["ts_utc_s"] <= end
            and (
                phase == "corrective"
                or r["phase"] == ("eight_worker_validation" if label == "8" else "production")
            )
        ]
        cpu = [
            r["host_cpu_percent_all_logical_cores"]
            for r in samples
            if r["host_cpu_percent_all_logical_cores"] is not None
        ]
        processes = [r for r in process_samples if start <= r["ts_utc_ns"] / 1e9 <= end]
        stages: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for worker in items:
            for line in (Path(worker["output"]) / "phase-ledger.jsonl").open():
                row = json.loads(line)
                stages[row["phase"]].append(row)
        cohorts[label] = dict(
            valid_tasks=len(items),
            effective_joint_sim_seconds=seconds,
            wall_span_s=span,
            throughput_joint_sim_hours_per_wall_hour=seconds / span,
            host_samples=len(samples),
            configured_concurrency_samples=dict(Counter(str(r["concurrency"]) for r in samples)),
            host_cpu_mean_percent=sum(cpu) / len(cpu) if cpu else None,
            host_cpu_peak_percent=max(cpu) if cpu else None,
            host_mem_available_min_bytes=min(
                (r["mem_available_bytes"] for r in samples), default=None
            ),
            sampled_process_tree_rss_peak_bytes=max(
                (r["rss_bytes"] for r in processes), default=None
            ),
            process_samples=len(processes),
            process_io_complete_samples=sum(r["process_io_complete"] for r in processes),
            worker_attempt_elapsed_s=[w["audit"]["runs"][0]["elapsed_s"] for w in items],
            phase_command_totals={
                name: dict(
                    wall_s=sum(r["wall_s"] for r in rs),
                    self_cpu_s=sum(r["cpu_self_s"] for r in rs),
                    self_cumulative_peak_rss_bytes=max(
                        (r["self_cumulative_peak_rss_bytes"] for r in rs), default=None
                    ),
                    samples=len(rs),
                )
                for name, rs in stages.items()
            },
            cpu_scope=(
                "whole host includes unrelated load; command self CPU excludes child processes"
            ),
            concurrency_scope=(
                "cohort label is the planned maximum; includes ramp-up, drain and fallback; "
                "corrective serial rerun is separate and excludes intervening idle time"
            ),
        )
    return dict(
        cohorts=cohorts,
        production_tree=storage_sizes(
            [Path(base.read(source_plan / "protocol.json")["output"]) for source_plan in plans]
        ),
        retained_failed_members=retained_failures,
        sampled_peaks_are_lower_bounds=True,
    )


def assignments(records: list[dict[str, Any]], roles: dict[str, str]) -> list[dict[str, Any]]:
    rows = split_records(records, 20261201)
    by_id = {r["run_id"]: r for r in records}
    key_roles: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        record = by_id[row["run_id"]]
        dates = {k.rsplit(":", 1)[-1] for k in record["group_keys"] if k.startswith("weather:")}
        if not dates or not dates.issubset(roles):
            raise ValueError("unfrozen weather source")
        selected = {roles[d] for d in dates}
        if len(selected) != 1:
            raise ValueError("cross-date partition conflict")
        row["partition"] = next(iter(selected))
        for key in [f"run:{row['run_id']}", *row["group_keys"]]:
            key_roles[key].add(row["partition"])
    if any(len(v) > 1 for v in key_roles.values()):
        raise ValueError("connected source partition conflict")
    return rows


def coverage_gate(
    records: list[dict[str, Any]], rows: list[dict[str, Any]], baseline: dict[str, Any]
) -> dict[str, Any]:
    roles = {r["run_id"]: r["partition"] for r in rows}
    positives = {
        p: Counter(
            c
            for r in records
            if roles[r["run_id"]] == p and r["violation_stations"] > 0
            for c in r["fault_types"]
        )
        for p in ("train", "validation", "test")
    }
    normal = [r for r in records if not r["fault_types"] and not r["violation_stations"]]
    seconds = sum((run_bounds(r)[2] - run_bounds(r)[1]) / 1e9 for r in normal)
    missing = [
        f"{p}/{c}"
        for p in positives
        for c in FAULTS
        if positives[p][c] < max(3 if p == "test" else 1, baseline.get(p, {}).get(c, 0))
    ]
    return dict(
        passed=seconds >= 604800 and not missing,
        normal_effective_seconds=seconds,
        normal_hours=seconds / 3600,
        independent_positive_runs={p: dict(v) for p, v in positives.items()},
        missing_positive_coverage=missing,
        normal_runs=len(normal),
        normal_weather_dates=sorted({r["weather"]["source_start"][:10] for r in normal}),
    )


def cumulative_modes(root: Path, scale: str) -> dict[str, Any]:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    origin = root / scale / "features-M2"
    reports = {}
    for mode in ("M0", "M1"):
        folder = root / scale / f"features-{mode}"
        folder.mkdir()
        schema = pa.schema(
            [("sample_id", pa.string()), *((k, pa.float64()) for k in FEATURES[mode])],
            metadata={b"scope": mode.encode(), b"contract": b"0.5.1-features.1"},
        )
        count = 0
        with pq.ParquetWriter(folder / "features.parquet", schema, compression="zstd") as writer:
            for batch in pq.ParquetFile(origin / "features.parquet").iter_batches(
                columns=["sample_id", *FEATURES[mode]]
            ):
                table = pa.Table.from_batches([batch]).replace_schema_metadata(schema.metadata)
                writer.write_table(table)
                count += len(table)
        original = pq.ParquetFile(origin / "features.parquet").iter_batches(
            columns=["sample_id", *FEATURES[mode]]
        )
        projected = pq.ParquetFile(folder / "features.parquet").iter_batches()
        for a, b in zip(original, projected, strict=True):
            if not pa.Table.from_batches([a]).equals(
                pa.Table.from_batches([b]), check_metadata=False
            ):
                raise ValueError("cumulative mode projection mismatch")
        for name in ("labels", "index", "rules"):
            os.link(origin / (name + ".parquet"), folder / (name + ".parquet"))
        write_json(
            folder / "whitelist.json",
            dict(mode=mode, features=FEATURES[mode], cumulative_modes=FEATURES),
        )
        reports[mode] = dict(
            passed=True,
            rows=count,
            columns=len(FEATURES[mode]),
            source="exact column projection of independently checked causal M2",
            auxiliary_tables="immutable hardlinks, separate from features",
            sha256=source_hash(folder / "features.parquet"),
        )
    write_json(root / scale / "cumulative_modes_qc.json", reports)
    return reports


def export(plan: Path, destination: Path) -> dict[str, Any]:
    if code_record()["code_dirty"]:
        raise ValueError("processing source must be frozen and clean")
    begin = time.monotonic()
    p = verify(plan)
    index = base.read(plan / "parallel-index.json")
    if (
        index["status"] != "completed"
        or not index["compatibility_passed"]
        or not index["stage_gate_passed"]
    ):
        raise ValueError("production incomplete or gate failed; release forbidden")
    if destination.exists():
        raise FileExistsError("immutable export destination already exists")
    frozen_workers = {w["worker_id"]: w for w in p["workers"]}
    if set(index["workers"]) != set(frozen_workers):
        raise ValueError("production membership differs from frozen plan")
    core_seconds = sum(
        w["audit"]["runs"][0]["effective_seconds"]
        for w in index["workers"].values()
        if w["status"] == "completed" and w["normal_target"]
    )
    if core_seconds < p["normal_target_seconds"]:
        raise ValueError("core normal duration incomplete")
    records = []
    hashes = set()
    seen = set()
    for worker in index["workers"].values():
        if worker["status"] != "completed":
            raise ValueError("unfinished production member")
        retained = worker["audit"]["runs"][0]
        root = Path(retained["root"])
        r = inspect_run(root)
        frozen_worker = frozen_workers[worker["worker_id"]]
        if any(
            worker[key] != frozen_worker[key]
            for key in ("config", "config_sha256", "output", "task_ids", "attempt_run_ids")
        ):
            raise ValueError("production member identity differs from frozen plan")
        if not root.resolve().is_relative_to(Path(frozen_worker["output"]).resolve()):
            raise ValueError("run outside frozen output")
        if r["run_id"] not in frozen_worker["attempt_run_ids"]:
            raise ValueError("run identity was not frozen before execution")
        expected_code = frozen_worker.get("code_version", p["code_version"])
        if not r["eligible"] or r["code_version"] != expected_code:
            raise ValueError("unqualified/frozen-source mismatch")
        cfg = base.read(root / "power_config.json")
        if cfg.get("station_spatial_pv", {}).get("model") != "pvlib_station_spatial_v1":
            raise ValueError("legacy physics forbidden")
        manifest = base.read(root / "manifest.json")
        primary = next(
            c["sha256"] for c in manifest["captures"] if c["path"].endswith("/primary.pcap")
        )
        if primary in hashes or r["run_id"] in seen:
            raise ValueError("duplicate raw evidence/run identity")
        hashes.add(primary)
        seen.add(r["run_id"])
        r["group_keys"] = sorted(
            [
                *r["group_keys"],
                f"cloud:{cfg['cloud_field']['model']}:{cfg['cloud_field']['correlated']['seed']}",
            ]
        )
        records.append(r)
    rows = assignments(records, p["date_roles"])
    baseline = base.read(plan / "date-audit.json")["baseline_positive_counts"]
    gate = coverage_gate(records, rows, baseline)
    base.save(plan / "final-coverage-check.json", gate)
    if not gate["passed"]:
        raise ValueError(f"coverage incomplete: {gate}")
    destination.mkdir(parents=True)
    with (destination / "runs.jsonl").open("x", encoding="utf-8") as stream:
        for r in records:
            stream.write(json.dumps(r, sort_keys=True) + "\n")
    write_json(
        destination / "inventory.json",
        dict(
            schema_version="0.5-dataset.1",
            version="2.0",
            **code_record(),
            discovered=len(records),
            eligible=len(records),
            run_index_sha256=source_hash(destination / "runs.jsonl"),
            excluded_reasons={},
        ),
    )
    split = destination / "split"
    split.mkdir()
    policy = DatasetPolicy.model_validate(
        base.read(Path(__file__).resolve().parents[1] / "configs/v0.5.1-dataset.json")
    )
    write_json(split / "assignment.json", dict(runs=rows))
    write_json(split / "policy.json", policy.model_dump(mode="json"))
    write_json(split / "source_profile.json", profile_records(records))
    write_json(
        split / "stratification.json",
        dict(
            method="v20_frozen_sources_before_simulation_no_reoptimization",
            plan_sha256=source_hash(plan / "protocol.json"),
            date_roles=p["date_roles"],
            test_sealed=True,
            boundary_recovery=p.get("boundary_recovery"),
        ),
    )
    write_json(
        split / "audit.json",
        dict(
            passed=True,
            **code_record(),
            grouped_before_windowing=True,
            crossed_keys=[],
            partition_runs=dict(Counter(r["partition"] for r in rows)),
            independent_groups=len({r["group_id"] for r in rows}),
            **{
                key: source_hash(split / name)
                for key, name in [
                    ("assignment_sha256", "assignment.json"),
                    ("policy_sha256", "policy.json"),
                    ("profile_sha256", "source_profile.json"),
                    ("stratification_sha256", "stratification.json"),
                ]
            },
            inventory_sha256=source_hash(destination / "inventory.json"),
        ),
    )
    write_json(
        destination / "raw_structured_index.json",
        dict(
            version="2.0",
            runs=[
                dict(
                    run_id=r["run_id"],
                    evidence_root=r["path"],
                    files=r["files"],
                    label_path=r["label_path"],
                    evidence_sha256=r["evidence_sha256"],
                    scene_clock=r["scene_clock"],
                    weather=r["weather"],
                )
                for r in records
            ],
            oracle_boundary="P1, physical/cloud truth and injections are not features",
        ),
    )
    scales = {}
    for scale in ("W10", "W30", "W60"):
        stage_begin = time.monotonic()
        build_features(destination, scale=scale)
        feature_s = time.monotonic() - stage_begin
        stage_begin = time.monotonic()
        qc = qc_dataset(destination, scale=scale)
        qc_s = time.monotonic() - stage_begin
        if not qc["passed"]:
            raise RuntimeError(f"{scale} independent QC failed; no release")
        modes = cumulative_modes(destination, scale)
        scales[scale] = dict(
            qc=qc,
            modes=modes,
            statistics=base.read(destination / scale / "dataset_statistics.json"),
            events=base.read(destination / scale / "event_coverage.json")["by_partition"],
            feature_wall_s=feature_s,
            qc_wall_s=qc_s,
        )
        pq = importlib.import_module("pyarrow.parquet")
        missing = Counter({name: 0 for name in FEATURES["M2"]})
        for batch in pq.ParquetFile(
            destination / scale / "features-M2/features.parquet"
        ).iter_batches():
            for name in FEATURES["M2"]:
                missing[name] += batch.column(batch.schema.get_field_index(name)).null_count
        scales[scale]["missing_feature_values"] = dict(missing)
        print(f"{scale} complete {time.monotonic() - begin:.3f}s", flush=True)
    result = dict(
        version="2.0",
        status="formal_delivery",
        **code_record(),
        production_code=p["code_version"],
        normal_target_hours=168,
        **gate,
        eligible_runs=len(records),
        core_normal_effective_seconds=index["core_normal_seconds"],
        paired_normal_control_effective_seconds=(
            index["valid_normal_seconds"] - index["core_normal_seconds"]
        ),
        partition_runs=dict(Counter(r["partition"] for r in rows)),
        partition_source_groups={
            part: len({r["group_id"] for r in rows if r["partition"] == part})
            for part in ("train", "validation", "test")
        },
        independent_runs_by_fault=dict(Counter(c for r in records for c in r["fault_types"])),
        scales=scales,
        continuous_week=False,
        no_model_training=True,
        elapsed_s=time.monotonic() - begin,
    )
    write_json(destination / "statistics.json", result)
    write_json(destination / "production_protocol.json", p)
    if recovery := p.get("boundary_recovery"):
        (destination / "boundary_recovery.json").write_bytes(Path(recovery["path"]).read_bytes())
    docs = Path(__file__).resolve().parents[1] / "docs"
    (destination / "DATA_CARD.md").write_text(
        (docs / "v20-data-card.md").read_text(encoding="utf-8")
        + "\n\nActual frozen statistics: statistics.json.\n",
        encoding="utf-8",
    )
    (destination / "data_dictionary.md").write_text(
        (docs / "v20-data-dictionary.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    write_json(
        destination / "production_cost.json", production_cost(plan, list(index["workers"].values()))
    )
    write_json(
        destination / "storage_statistics.json",
        dict(
            raw_runs=storage_sizes([Path(r["path"]) for r in records]),
            dataset_before_release_manifest=storage_sizes([destination]),
            note=(
                "logical bytes count linked tables per path; "
                "allocated payload counts hardlinks once"
            ),
        ),
    )
    files = {
        str(f.relative_to(destination)): source_hash(f)
        for f in sorted(destination.rglob("*"))
        if f.is_file()
    }
    write_json(destination / "sha256.json", files)
    if any(source_hash(destination / f) != h for f, h in files.items()):
        raise ValueError("final export hash mismatch")
    write_json(
        destination / "release.json",
        dict(
            version="2.0",
            status="formal_delivery",
            **code_record(),
            files=dict(files, **{"sha256.json": source_hash(destination / "sha256.json")}),
            raw_evidence="in place; required for independent recomputation",
            test_sealed=True,
        ),
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    verify(args.plan)
    while True:
        path = args.plan / "parallel-index.json"
        index = base.read(path) if path.exists() else {}
        status = index.get("status", "not_started")
        if status == "completed":
            break
        if status.startswith("blocked") or status == "completed_with_failures":
            raise RuntimeError(f"production not releasable: {status}")
        if not args.wait:
            raise RuntimeError(f"production pending: {status}")
        time.sleep(30)
    print(json.dumps(export(args.plan, args.dataset_dir)))


if __name__ == "__main__":
    main()
