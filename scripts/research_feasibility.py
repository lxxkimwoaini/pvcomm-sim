"""Read-only V1.1 evidence collection and frozen-split lightweight reassessment.

Collect on the data host, evaluate the exported W60 tables locally. Inputs are
never written. Event plans are used exclusively for stratified offline scoring.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import io
import json
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def collect(release: Path, output: Path) -> None:
    """Export existing W60 companions and audit all three scales and raw captures."""
    np = importlib.import_module("numpy")
    pq = importlib.import_module("pyarrow.parquet")
    output.mkdir(parents=True, exist_ok=False)
    runs = read(release / "runs.json")
    audit: dict[str, Any] = {
        "checked_at": datetime.now(UTC).isoformat(),
        "release": read(release / "release.json"),
        "leakage": read(release / "leakage.json"),
        "sources_missing_or_size_changed": [],
        "runs": [],
        "rule_scales": [],
        "hash_checks": [],
    }
    for item in read(release / "sources.json"):
        p = Path(item["path"])
        if not p.is_file() or p.stat().st_size != item["bytes"]:
            audit["sources_missing_or_size_changed"].append(str(p))
    for line in (release / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        p = release / name.lstrip(" *")
        assert digest(p) == expected, str(p)
    with tarfile.open(output / "evidence.tar", "w") as archive:
        for name in ["runs.json", "release.json", "leakage.json", "coverage.json"]:
            archive.add(release / name, arcname=name)
        for run in runs:
            member = run["member"]
            raw = Path(run["raw_directory"])
            manifest = read(raw / "manifest.json")
            post = Path(run["postprocess_directory"])
            q = read(post / "joint/quality.json")
            summary = dict(
                member=member,
                split=run["split"],
                status=manifest["status"],
                qc_passed=q["passed"],
                events=len(run["events"]),
                eligible_events=sum(e["evaluation_eligible"] for e in run["events"]),
                service_positive_events=sum(e["service_violation"] is True for e in run["events"]),
            )
            audit["runs"].append(summary)
            arrivals: dict[str, list[int]] = {}
            arrival_source = raw / "parsed/parquet-v01/master_events.parquet"
            source_entry = next(
                s for s in read(release / "sources.json") if s["path"] == str(arrival_source)
            )
            assert digest(arrival_source) == source_entry["sha256"]
            for batch in pq.ParquetFile(arrival_source).iter_batches(
                columns=["event_type", "station_id", "available_at", "payload_json"],
                batch_size=65536,
            ):
                for item in batch.to_pylist():
                    if item["event_type"] != "master_observed_point":
                        continue
                    payload = json.loads(item["payload_json"])
                    if payload.get("ioa") == 1001 and payload.get("quality_valid") is True:
                        arrivals.setdefault(item["station_id"], []).append(item["available_at"])
            content = json.dumps(arrivals).encode()
            info = tarfile.TarInfo(f"{member}/arrivals.json")
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
            for cap in manifest["captures"]:
                for shard in cap["shards"]:
                    p = raw / shard["path"]
                    assert digest(p) == shard["sha256"], str(p)
                    audit["hash_checks"].append(str(p))
            for name in ["layers.json", "validity.json", "quality.json"]:
                archive.add(post / "joint" / name, arcname=f"{member}/{name}")
            plan = Path("/home/zy/pvcomm-data/plans/longrun/final-ce634e1") / f"{member}-plan.json"
            archive.add(plan, arcname=f"{member}/plan.json")
            for feature in run["features"]:
                folder = Path(feature["source_directory"])
                scale = feature["scale"]
                tables = {}
                for name in ["labels", "rules", "index"]:
                    p = folder / f"{name}.parquet"
                    assert digest(p) == feature["tables"][name], str(p)
                    tables[name] = pq.read_table(p).to_pandas()
                admit = pq.read_table(release / "indexes" / member / f"{scale}.parquet").to_pandas()
                ids = tables["index"]["sample_id"]
                assert all(ids.equals(t["sample_id"]) for t in [*tables.values(), admit])
                idx = tables["index"]
                assert (
                    (idx.latest_input_available_at.isna())
                    | (idx.latest_input_available_at < idx.window_end_utc_ns)
                ).all()
                labels = tables["labels"]
                selected = (
                    admit.eligible_M2
                    & (labels.service_label_status == "valid")
                    & labels.service_at_end.isin([0, 1])
                )
                y = labels.loc[selected, "service_at_end"].to_numpy()
                pred = tables["rules"].loc[selected, "business_rule"].to_numpy()
                audit["rule_scales"].append(
                    dict(
                        member=member,
                        split=run["split"],
                        scale=scale,
                        total=len(labels),
                        eligible=int(selected.sum()),
                        tp=int(np.sum((y == 1) & (pred == 1))),
                        fp=int(np.sum((y == 0) & (pred == 1))),
                        fn=int(np.sum((y == 1) & (pred == 0))),
                        tn=int(np.sum((y == 0) & (pred == 0))),
                    )
                )
                if scale == "W60":
                    for name in ["M2", "index", "labels", "rules"]:
                        p = folder / f"{name}.parquet"
                        assert digest(p) == feature["tables"][name], str(p)
                        archive.add(p, arcname=f"{member}/{name}.parquet")
                    archive.add(
                        release / "indexes" / member / "W60.parquet",
                        arcname=f"{member}/admission.parquet",
                    )
        b = Path("/home/zy/pvcomm-data/runs/longrun/dataset-B-a3ca9d7/v11_B_20240718")
        m = read(b / "manifest.json")
        audit["B"] = dict(
            status=m["status"],
            qc_status=m["qc_status"],
            finished_at=m.get("finished_at"),
            derived_directories={
                n: (b / n).exists() for n in ["parsed", "labels", "features", "qc"]
            },
            captures=[c["statistics"] for c in m["captures"]],
        )
        for cap in m["captures"]:
            for shard in cap["shards"]:
                p = b / shard["path"]
                assert digest(p) == shard["sha256"], str(p)
                audit["hash_checks"].append(str(p))
    (output / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "archive_bytes": (output / "evidence.tar").stat().st_size,
                "verified_raw_shards": len(audit["hash_checks"]),
                "audit": str(output / "audit.json"),
            }
        ),
        flush=True,
    )


def point_metrics(y: Any, scores: Any, threshold: float) -> dict[str, Any]:
    np = importlib.import_module("numpy")
    metrics = importlib.import_module("sklearn.metrics")
    pred = scores >= threshold
    tp, fp = int(np.sum(pred & (y == 1))), int(np.sum(pred & (y == 0)))
    fn, tn = int(np.sum(~pred & (y == 1))), int(np.sum(~pred & (y == 0)))
    return dict(
        n=len(y),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
        fpr=fp / max(1, fp + tn),
        ap=float(metrics.average_precision_score(y, scores)) if len(set(y)) == 2 else None,
    )


def empirical_tail(reference: Any, values: Any) -> Any:
    """Smoothed empirical survival of sampled ages, NOT interarrival survival."""
    np = importlib.import_module("numpy")
    ordered = np.sort(reference[np.isfinite(reference)])
    return -np.log10(
        (len(ordered) - np.searchsorted(ordered, values, side="left") + 1) / (len(ordered) + 1)
    )


def score_event(times: Any, scores: Any, threshold: float, left: int, right: int) -> dict[str, Any]:
    np = importlib.import_module("numpy")
    mask = (times >= left) & (times < right)
    hits = times[mask & (scores >= threshold)]
    return dict(
        endpoints=int(mask.sum()),
        detected=bool(len(hits)),
        delay_s=float((np.min(hits) - left) / 1e9) if len(hits) else None,
    )


def evaluate(bundle: Path, output: Path) -> None:
    np = importlib.import_module("numpy")
    pd = importlib.import_module("pandas")
    pq = importlib.import_module("pyarrow.parquet")
    ensemble = importlib.import_module("sklearn.ensemble")
    from pvcomm.domain.feature_contract import RULE_PROXIES
    from pvcomm.experiments.baselines import choose_threshold
    from pvcomm.pipeline.features import FEATURES

    output.mkdir(parents=True, exist_ok=False)
    runs = read(bundle / "runs.json")
    frames, events, count = [], [], []
    for run in runs:
        member = run["member"]
        root = bundle / member
        tables = {
            n: pq.read_table(root / f"{n}.parquet").to_pandas()
            for n in ["M2", "labels", "rules", "index", "admission"]
        }
        ids = tables["index"].sample_id
        assert all(ids.equals(t.sample_id) for t in tables.values())
        x = tables["M2"].drop(columns="sample_id")
        index, labels = tables["index"], tables["labels"]
        eligible = (
            tables["admission"].eligible_M2
            & (labels.service_label_status == "valid")
            & labels.service_at_end.isin([0, 1])
        )
        x["station_id"] = index.station_id
        x["time"] = index.window_end_utc_ns
        x["scene_s"] = index.scene_end_s
        x["y"] = labels.service_at_end
        x["any_y"] = labels.service_any
        x["rule"] = tables["rules"].business_rule
        x["member"], x["split"] = member, run["split"]
        x["eligible"] = eligible
        frames.append(x)
        count.append(
            dict(
                member=member,
                split=run["split"],
                total=len(x),
                eligible=int(eligible.sum()),
                positive=int((eligible & (x.y == 1)).sum()),
            )
        )
        layer = read(root / "layers.json")
        plans = {e["fault"]["event_id"]: e for e in read(root / "plan.json")["events"]}
        final = {e["fault_event_id"]: e for e in run["events"]}
        findings = {
            f["finding_id"]: f for fs in layer["service_evidence"]["findings"].values() for f in fs
        }
        for event in layer["events"]:
            e = dict(event)
            verdict = final[e["fault_event_id"]]
            plan = plans[e["fault_event_id"]]
            e.update(
                member=member,
                split=run["split"],
                eligible=verdict["evaluation_eligible"],
                final_status=verdict["event_qc_status"],
                service_violation=verdict["service_violation"],
                profile=plan["profile"],
                strength=plan["fault"],
                positive_findings=[findings[k] for k in e["positive_finding_ids"] if k in findings],
            )
            events.append(e)
    full = pd.concat(frames, ignore_index=True)
    # Retain the entire frozen eligible test population; no resampling of tests.
    frame = full.loc[full.eligible].reset_index(drop=True)
    y = frame.y.to_numpy(dtype=int)
    train = (frame.split == "train").to_numpy()
    val = (frame.split == "validation").to_numpy()
    test = (frame.split == "test").to_numpy()
    normal = train & (y == 0)
    features = list(FEATURES["M2"])
    peer = [c for c in features if c.startswith("peer_")]
    physical = ["power_kw", "available_kw", "voltage_kv", "last_target_kw"]
    nonproxy = [c for c in features if c not in RULE_PROXIES]
    groups = {
        "M0": list(FEATURES["M0"]),
        "M1": list(FEATURES["M1"]),
        "M2": features,
        "no_rule_proxies": nonproxy,
        "no_rule_no_peer": [c for c in nonproxy if c not in peer],
        "no_rule_no_physical": [c for c in nonproxy if c not in physical],
        "M1_plus_same_station_physical": list(FEATURES["M1"]) + physical,
    }
    records, event_rows = [], []
    # Uniform chronological fit thinning is fixed before looking at labels.
    fit_indices = np.flatnonzero(train)[::4]
    normal_fit = np.flatnonzero(normal)[::4]

    def record(name: str, scores: Any, threshold: float, detail: dict[str, Any]) -> None:
        result = dict(
            model=name,
            threshold=float(threshold),
            **detail,
            test=point_metrics(y[test], scores[test], threshold),
            strata={},
        )
        for column in ["station_id", "member"]:
            for value in sorted(frame.loc[test, column].unique()):
                mask = test & (frame[column].to_numpy() == value)
                result["strata"][f"{column}:{value}"] = point_metrics(
                    y[mask], scores[mask], threshold
                )
        # Daylight/low power stratification uses received available power, not truth.
        for name2, regime in [
            ("available_positive", frame.available_kw.to_numpy() > 0.1),
            ("available_low", frame.available_kw.to_numpy() <= 0.1),
        ]:
            mask = test & regime
            result["strata"][name2] = point_metrics(y[mask], scores[mask], threshold)
        for e in events:
            if e["split"] != "test" or not e["eligible"]:
                continue
            match = (frame.member == e["member"]) & (frame.station_id == e["station_id"])
            ts = frame.loc[match, "time"].to_numpy()
            sc = scores[match.to_numpy()]
            intervals = e["actual_intervals_utc_ns"]
            impact = intervals.get("communication_impact") or intervals.get("activation")
            row = {
                k: e[k]
                for k in [
                    "member",
                    "fault_event_id",
                    "fault_type",
                    "station_id",
                    "profile",
                    "service_violation",
                ]
            }
            row["model"] = name
            row["impact_basis"] = intervals.get("impact_basis")
            if impact and impact[0] is not None and impact[1] is not None:
                row["impact"] = score_event(ts, sc, threshold, *impact)
            before = e.get("pre_service_communication_degradation_interval_utc_ns")
            if before and all(v is not None for v in before) and before[0] < before[1]:
                row["pre_violation"] = score_event(ts, sc, threshold, *before)
            # Preserve finding intervals; one injection counts once even with many findings.
            segments = [
                (
                    max(f["start_utc_ns"], f.get("observable_at_utc_ns") or f["start_utc_ns"]),
                    f.get("end_utc_ns") or run_end(e["member"]),
                )
                for f in e["positive_findings"]
                if f["label_status"] == "valid" and f["service_violation"] is True
            ]
            measured = [score_event(ts, sc, threshold, a, b) for a, b in segments if a < b]
            row["service"] = dict(
                endpoints=sum(v["endpoints"] for v in measured),
                detected=any(v["detected"] for v in measured),
            )
            event_rows.append(row)
        # False alert episodes on all normal eligible endpoints, gaps break episodes.
        false_episodes = 0
        for _, part in frame.loc[test].groupby(["member", "station_id"]):
            ix = part.index.to_numpy()
            order = np.argsort(part.time.to_numpy())
            ix = ix[order]
            fp = (scores[ix] >= threshold) & (y[ix] == 0)
            prev = np.r_[False, fp[:-1]]
            gap = np.r_[True, np.diff(frame.loc[ix, "time"].to_numpy()) > 5e9]
            false_episodes += int(np.sum(fp & (~prev | gap)))
        result["false_normal_episodes"] = false_episodes
        result["false_normal_episodes_per_station_hour"] = false_episodes / max(
            1, np.sum(test & (y == 0)) * 5 / 3600
        )
        records.append(result)
        print(name, result["test"], flush=True)

    def run_end(member: str) -> int:
        return int(
            next(r for r in runs if r["member"] == member)["requested_effective_interval_utc_ns"][1]
        )

    record("business_rule", frame.rule.to_numpy(float), 0.5, {"fit": "none"})
    record(
        "fixed_freshness_timeout",
        frame.power_age_budget_ratio.fillna(0).to_numpy(),
        1.0,
        {"fit": "none", "scope": "freshness only; no maintenance exemption"},
    )
    age = frame.power_age_s.fillna(0).to_numpy()
    quantile_scores, survivor = np.zeros(len(frame)), np.zeros(len(frame))
    quantiles = {}
    for station in sorted(frame.station_id.unique()):
        selected = (frame.station_id == station).to_numpy()
        ref = age[normal & selected]
        q = max(float(np.quantile(ref, 0.99)), 1e-6)
        quantiles[station] = q
        quantile_scores[selected] = age[selected] / q
        survivor[selected] = empirical_tail(ref, age[selected])
    record(
        "historical_age_q99",
        quantile_scores,
        1.0,
        {"fit": "normal train per station", "quantiles_s": quantiles},
    )
    record(
        "empirical_age_survival",
        survivor,
        choose_threshold(y[val], survivor[val]),
        {
            "fit": "normal train; val F1",
            "scope": "sampled-age survival, not renewal/interarrival phi",
        },
    )
    # Causal adaptive score: only prior observed ages, never current/future labels.
    adaptive = np.zeros(len(full))
    for _, part in full.groupby(["member", "station_id"], sort=False):
        part = part.sort_values("time")
        previous = part.power_age_s.shift(1).rolling(720, min_periods=30).quantile(0.99)
        previous = previous.fillna(quantiles[part.station_id.iloc[0]]).clip(lower=0.1)
        adaptive[part.index] = part.power_age_s.fillna(0).to_numpy() / previous.to_numpy()
    adaptive = adaptive[full.eligible.to_numpy()]
    record(
        "adaptive_age_q99_1h",
        adaptive,
        1.0,
        {"fit": "prior 720 endpoints only; train fallback; contamination allowed"},
    )
    # Genuine interarrival survivor, fit only fully normal training windows.
    gap_refs: dict[str, list[float]] = {}
    arrivals_by_run = {r["member"]: read(bundle / r["member"] / "arrivals.json") for r in runs}
    for (member, station), part in full.loc[full.split == "train"].groupby(
        ["member", "station_id"]
    ):
        part = part.sort_values("time")
        arrivals = np.array(arrivals_by_run[member][station], dtype=np.int64)
        assert np.all(np.diff(arrivals) >= 0)
        gap = np.diff(arrivals) / 1e9
        endpoints = part.time.to_numpy()
        positions = np.searchsorted(endpoints, arrivals[1:], side="left")
        valid = positions < len(endpoints)
        positions = np.minimum(positions, len(endpoints) - 1)
        clean = (part.eligible & (part.any_y == 0)).to_numpy()[positions]
        covered = arrivals[:-1] >= endpoints[positions] - 60_000_000_000
        gap_refs.setdefault(station, []).extend(gap[valid & clean & covered].tolist())
    arrival_phi = np.zeros(len(frame))
    arrival_quantile = np.zeros(len(frame))
    for (member, station), part in frame.groupby(["member", "station_id"]):
        arrivals = np.array(arrivals_by_run[member][station], dtype=np.int64)
        times = part.time.to_numpy()
        prior = np.searchsorted(arrivals, times, side="left") - 1
        assert (prior >= 0).all()
        elapsed = (times - arrivals[prior]) / 1e9
        ref = np.array(gap_refs[station])
        arrival_phi[part.index] = empirical_tail(ref, elapsed)
        arrival_quantile[part.index] = elapsed / max(float(np.quantile(ref, 0.99)), 1e-6)
    record(
        "interarrival_q99",
        arrival_quantile,
        1.0,
        {
            "fit": "completed train gaps in valid service-normal W60 windows",
            "samples": {s: len(v) for s, v in gap_refs.items()},
        },
    )
    record(
        "interarrival_empirical_phi",
        arrival_phi,
        choose_threshold(y[val], arrival_phi[val]),
        {
            "fit": "completed train gaps; val F1",
            "formula": "-log10((N_ge(t)+1)/(N+1)); last arrival strictly before t",
            "samples": {s: len(v) for s, v in gap_refs.items()},
        },
    )
    for group, columns in groups.items():
        x = frame[columns].to_numpy(float)
        med = np.nanmedian(x[fit_indices], axis=0)
        med = np.nan_to_num(med)
        x = np.where(np.isfinite(x), x, med)
        if group == "no_rule_proxies":
            reference = x[normal_fit]
            center = np.median(reference, axis=0)
            scale = np.quantile(reference, 0.75, axis=0) - np.quantile(reference, 0.25, axis=0)
            scale = np.where(scale > 1e-8, scale, 1.0)
            scores = np.max(np.abs((x - center) / scale), axis=1)
            record(
                "robust_multivariate_IQR",
                scores,
                choose_threshold(y[val], scores[val]),
                {"columns": columns, "fit_rows": len(normal_fit)},
            )
            model = ensemble.IsolationForest(
                n_estimators=100, max_samples=256, random_state=17, n_jobs=1
            ).fit(reference)
            scores = -model.decision_function(x)
            record(
                "isolation_forest_no_rule",
                scores,
                choose_threshold(y[val], scores[val]),
                {"columns": columns, "fit_rows": len(normal_fit), "seed": 17},
            )
        for seed in [17, 29, 43]:
            model = ensemble.RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=seed,
                n_jobs=2,
            )
            model.fit(x[fit_indices], y[fit_indices])
            scores = model.predict_proba(x)[:, list(model.classes_).index(1)]
            record(
                f"RF_{group}_{seed}",
                scores,
                choose_threshold(y[val], scores[val]),
                {
                    "columns": columns,
                    "fit_rows": len(fit_indices),
                    "seed": seed,
                    "importances": dict(
                        zip(columns, model.feature_importances_.tolist(), strict=True)
                    ),
                },
            )
    result = dict(
        scale="W60",
        step_s=5,
        counts=count,
        events=events,
        models=records,
        event_scores=event_rows,
        protocol={
            "test_resampled": False,
            "train_stride": 4,
            "threshold_partition": "validation",
            "input_columns": features,
            "seeds": [17, 29, 43],
            "sample_independence_unit": "injection event clustered within run; windows correlated",
        },
        versions={
            m: importlib.import_module(m).__version__
            for m in ["numpy", "pandas", "pyarrow", "sklearn"]
        },
    )
    (output / "results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def communication_review(bundle: Path, output: Path) -> None:
    """Separate evidence-timed communication-impact task; no existing label edits.

    Normal controls must lie outside the complete event audit scopes. Other
    event-scope endpoints are unknown, except inside certified measured impact.
    This is a conditional diagnostic population, not an all-timeline accuracy.
    """
    np = importlib.import_module("numpy")
    pd = importlib.import_module("pandas")
    pq = importlib.import_module("pyarrow.parquet")
    ensemble = importlib.import_module("sklearn.ensemble")
    from pvcomm.domain.feature_contract import RULE_PROXIES
    from pvcomm.experiments.baselines import choose_threshold
    from pvcomm.pipeline.features import FEATURES

    output.mkdir(parents=True, exist_ok=False)
    parts = []
    events = []
    for run in read(bundle / "runs.json"):
        member = run["member"]
        root = bundle / member
        x = pq.read_table(root / "M2.parquet").to_pandas()
        ix = pq.read_table(root / "index.parquet").to_pandas()
        lab = pq.read_table(root / "labels.parquet").to_pandas()
        admit = pq.read_table(root / "admission.parquet").to_pandas()
        rules = pq.read_table(root / "rules.parquet").to_pandas()
        assert all(x.sample_id.equals(z.sample_id) for z in [ix, lab, admit, rules])
        x["station_id"] = ix.station_id
        x["time"] = ix.window_end_utc_ns
        x["split"] = run["split"]
        x["member"] = member
        x["rule"] = rules.business_rule
        target = np.full(len(x), -1, dtype=int)
        normal = (
            admit.eligible_M2.to_numpy()
            & (lab.service_label_status == "valid").to_numpy()
            & (lab.service_at_end == 0).to_numpy()
        )
        for e in run["events"]:
            left, right = e["audit_interval_utc_ns"]
            normal &= ~(
                (x.station_id == e["station_id"]).to_numpy()
                & (x.time.to_numpy() >= left)
                & (x.time.to_numpy() < right)
            )
        target[normal] = 0
        final = {e["fault_event_id"]: e for e in run["events"]}
        for e in read(root / "layers.json")["events"]:
            v = final[e["fault_event_id"]]
            if not v["evaluation_eligible"]:
                continue
            impact = e["actual_intervals_utc_ns"].get("communication_impact")
            if not impact or any(t is None for t in impact):
                continue
            inside = (
                (x.station_id == e["station_id"]).to_numpy()
                & (x.time.to_numpy() >= impact[0])
                & (x.time.to_numpy() < impact[1])
                & admit.eligible_M2.to_numpy()
            )
            target[inside] = 1
            events.append(
                dict(
                    member=member,
                    split=run["split"],
                    station_id=e["station_id"],
                    event_id=e["fault_event_id"],
                    fault_type=e["fault_type"],
                    service_violation=v["service_violation"],
                    left=impact[0],
                    right=impact[1],
                    eligible_endpoints=int(inside.sum()),
                )
            )
        x["target"] = target
        parts.append(x.loc[target >= 0])
    frame = pd.concat(parts, ignore_index=True)
    y = frame.target.to_numpy()
    train = (frame.split == "train").to_numpy()
    val = (frame.split == "validation").to_numpy()
    test = (frame.split == "test").to_numpy()
    fit = np.flatnonzero(train)[::4]
    records = []
    outcomes = []

    def record(name: str, scores: Any, threshold: float) -> None:
        records.append(
            dict(
                model=name,
                threshold=float(threshold),
                **point_metrics(y[test], scores[test], threshold),
            )
        )
        for e in events:
            if e["split"] != "test":
                continue
            mask = (frame.member == e["member"]) & (frame.station_id == e["station_id"])
            outcomes.append(
                dict(
                    e,
                    model=name,
                    **score_event(
                        frame.loc[mask, "time"].to_numpy(),
                        scores[mask.to_numpy()],
                        threshold,
                        e["left"],
                        e["right"],
                    ),
                )
            )
        print("communication", records[-1], flush=True)

    record("business_rule_on_communication", frame.rule.to_numpy(), 0.5)
    for group, cols in {
        "M1": list(FEATURES["M1"]),
        "no_rule_proxies": [c for c in FEATURES["M2"] if c not in RULE_PROXIES],
    }.items():
        x = frame[cols].to_numpy(float)
        median = np.nan_to_num(np.nanmedian(x[fit], axis=0))
        x = np.where(np.isfinite(x), x, median)
        for seed in [17, 29, 43]:
            model = ensemble.RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=seed,
                n_jobs=2,
            )
            model.fit(x[fit], y[fit])
            scores = model.predict_proba(x)[:, list(model.classes_).index(1)]
            record(f"RF_comm_{group}_{seed}", scores, choose_threshold(y[val], scores[val]))
    result = dict(
        models=records,
        event_scores=outcomes,
        events=events,
        population=(
            "certified measured impact positives; valid service-normal controls outside "
            "all event audit scopes; other endpoints unknown"
        ),
        counts={
            s: {
                "n": int((frame.split == s).sum()),
                "positive": int(((frame.split == s) & (frame.target == 1)).sum()),
            }
            for s in ["train", "validation", "test"]
        },
    )
    (output / "communication.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def export_tables(root: Path, output: Path) -> None:
    """Export small reviewable research results, excluding original payloads."""
    result = read(root / "evaluation/results.json")
    communication = read(root / "communication/communication.json")
    output.mkdir(parents=True, exist_ok=True)

    def table(name: str, rows: list[dict[str, Any]]) -> None:
        columns = list(dict.fromkeys(k for row in rows for k in row))
        with (output / name).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)

    table(
        "models.csv",
        [
            dict(
                task="service",
                model=m["model"],
                threshold=m["threshold"],
                **m["test"],
                false_episodes_per_station_hour=m["false_normal_episodes_per_station_hour"],
            )
            for m in result["models"]
        ]
        + [dict(task="communication", **m) for m in communication["models"]],
    )
    table(
        "strata.csv",
        [
            dict(model=m["model"], stratum=s, **metrics)
            for m in result["models"]
            for s, metrics in m["strata"].items()
        ],
    )
    rows = []
    for e in result["event_scores"]:
        row = {
            k: e[k]
            for k in [
                "model",
                "member",
                "fault_event_id",
                "fault_type",
                "station_id",
                "profile",
                "service_violation",
            ]
        }
        for name in ["service", "impact", "pre_violation"]:
            v = e.get(name, {})
            row[name + "_has_endpoint"] = v.get("endpoints", 0) > 0
            row[name + "_detected"] = v.get("detected", False)
            row[name + "_delay_s"] = v.get("delay_s")
        rows.append(row)
    table("service_events.csv", rows)
    table("communication_events.csv", communication["event_scores"])
    table(
        "event_catalog.csv",
        [
            dict(
                member=e["member"],
                split=e["split"],
                fault_event_id=e["fault_event_id"],
                station_id=e["station_id"],
                fault_type=e["fault_type"],
                eligible=e["eligible"],
                status=e["final_status"],
                service_violation=e["service_violation"],
                profile=e["profile"],
                strength=json.dumps(e["strength"], sort_keys=True),
                first_service_violation_utc_ns=e.get("first_service_violation_utc_ns"),
                business_recovery_utc_ns=e.get("business_recovery_utc_ns"),
                business_recovery_censored=e.get("business_recovery_censored"),
            )
            for e in result["events"]
        ],
    )
    table("rule_scales.csv", read(root / "audit.json")["rule_scales"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["collect", "evaluate", "communication", "export"])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "collect":
        collect(args.input, args.output)
    elif args.action == "evaluate":
        evaluate(args.input, args.output)
    elif args.action == "communication":
        communication_review(args.input, args.output)
    else:
        export_tables(args.input, args.output)


if __name__ == "__main__":
    main()
