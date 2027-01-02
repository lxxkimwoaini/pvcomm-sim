"""Immutable normal parents -> independent, tagged 10-minute counterfactuals."""

import importlib
import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from pvcomm.experiments.phase2 import CASES, NEGATIVES, alerts, transform, verdict
from pvcomm.pipeline.formal import MASTER, SUP, table
from pvcomm.pipeline.phase2 import NS, REAL, Row, read, save_stages, write
from pvcomm.scenario.formal import Policy, Task
from pvcomm.storage.hashing import file_sha256

# Half-open windows per 600 s block. Sources and targets for replays
# occupy different seconds, and the two replays use distinct stations.
WINDOWS = {
    "periodic_gap": ("PV01", 418, 430),
    "late": ("PV01", 16, 30),
    "point_replay": ("PV01", 230, 410),
    "station_replay": ("PV02", 230, 410),
    "fdia": ("PV03", 230, 410),
    "overlap": ("PV01", 440, 510),
    "feedback": ("PV02", 444, 514),
    "execution": ("PV03", 450, 520),
}
NEGATIVE_WINDOWS = {
    "single_limit": ("PV01", 42, 62),
    "early_feedback": ("PV02", 444, 455),
    "maintenance": ("PV03", 191, 243),
    "negative_ack": ("PV01", 565, 585),
    "cloud_passage": ("PV01", 230, 410),
}


def check_parent(task: Task, folder: Path, split: str) -> Row:
    if split not in ("val", "test") or task.split != split or task.branch != "normal":
        raise ValueError("only within-split normal Val/Test records may be used")
    if Task.model_validate_json((folder / "task.json").read_bytes()) != task:
        raise ValueError("foreign parent")
    qc = read(folder / "joint.json")
    if (
        not qc["passed"]
        or qc["evidence_track"] != REAL
        or file_sha256(folder / "records" / MASTER) != qc["master"]["sha256"]
    ):
        raise ValueError("invalid parent evidence")
    return qc


def boundary_rows(task: Task, powers: list[float], cfg: Policy) -> list[Row]:
    """Publish separations, not uncalibrated choices of uncertainty radius."""
    cases = []
    for hi, lo in cfg.limits_kw:
        for p in (lo - 20, lo, lo + 4, lo + 10, hi + 10):
            idx = min(range(len(powers)), key=lambda k: abs(powers[k] - p))
            for basis, value in (("analytic", p), ("nearest_actual", powers[idx])):
                before = min(hi, value)
                after = min(lo, value)
                for branch in ("tracked", "held"):
                    gap = before - after
                    paths = [set[str]()] if branch == "tracked" else [{"execution"}]
                    if branch == "held" and gap <= 4:
                        paths.append(set())
                    detected, common, possible, status = verdict(paths)
                    cases.append(
                        dict(
                            fixture_widths_kw=[2.0, 2.0],
                            detected=detected,
                            F_common=common,
                            F_possible=possible,
                            status=status,
                            zone="indistinguishable"
                            if gap == 0
                            else "overlap"
                            if gap <= 4
                            else "separated",
                            evidence_track=SUP,
                            source_day=str(task.day),
                            basis=basis,
                            source_second=idx if basis == "nearest_actual" else None,
                            station_id="PV01",
                            target_availability=p,
                            p_avail_kw=value,
                            old_limit=hi,
                            new_limit=lo,
                            branch=branch,
                            p_steady_kw=after if branch == "tracked" else before,
                            separation_kw=before - after,
                            condition="inseparable"
                            if before == after
                            else "separation_gt_width_sum",
                        )
                    )
    return cases


def cloud_lag(values: Any) -> tuple[int, int] | None:
    np = importlib.import_module("numpy")
    lags = []
    for i in range(2):
        a, b = values[:, i], values[:, i + 1]
        if min(np.ptp(a), np.ptp(b)) < 50:
            return None
        scores = []
        for lag in range(-89, 90):
            x = a[max(0, -lag) : len(a) - max(0, lag)]
            y = b[max(0, lag) : len(b) - max(0, -lag)]
            if min(np.std(x), np.std(y)) > 1:
                scores.append((float(np.corrcoef(x, y)[0, 1]), lag))
        if not scores or max(scores)[0] < 0.5 or max(scores)[1] == 0:
            return None
        lags.append(max(scores)[1])
    return lags[0], lags[1]


def save_case(
    folder: Path, source: Path, rows: list[Row], details: list[Row], label: Row, schema: Any
) -> None:
    truth = folder / "ground_truth"
    truth.mkdir(parents=True)
    tagged = [dict(row, evidence_track=SUP) for row in rows]
    if len({r["record_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate derived identity")
    write(folder / MASTER, tagged, schema)
    stages = save_stages(folder, tagged, track=SUP)
    if not stages or any(r["available_at"] is None for r in tagged):
        raise ValueError("missing supplement evidence")
    shutil.copyfile(source / "g0.json", folder / "g0.json")
    context = json.loads((source / "context.json").read_bytes())
    (folder / "context.json").write_text(
        json.dumps([e for e in context if e["event_type"] != "master_command_sent"])
    )
    write(truth / "anomaly_labels.parquet", [label])
    if details:
        write(truth / "record_changes.parquet", details)
    if len(table(folder / MASTER, SUP)) != len(rows):
        raise ValueError("supplement write mismatch")


def derive(root: Path, parents: list[tuple[Task, Path]], split: str, cfg: Policy) -> Row:
    """Never evaluate a model or baseline against Test. No shared parent caches."""
    pq = importlib.import_module("pyarrow.parquet")
    counts: Counter[str] = Counter()
    fired: Counter[str] = Counter()
    opportunities: Counter[str] = Counter()
    used: set[tuple[str, str]] = set()
    scans = []
    rejected: Counter[str] = Counter()
    streams = []
    for task, folder in parents:
        qc = check_parent(task, folder, split)
        source = folder / "records"
        rows = table(source / MASTER, REAL)
        truth = source / "ground_truth"
        links = table(truth / "wire_links.parquet", REAL)
        rounds = {r["record_id"]: r["true_round_id"] for r in links if r["true_round_id"]}
        power = [
            r["p_avail_kw"]
            for r in table(truth / "physical_truth.parquet", REAL)
            if r["station_id"] == "PV01"
        ]
        scans.extend(boundary_rows(task, power, cfg))
        driver = folder / "drivers/ground_truth/external_drivers.parquet"
        if file_sha256(driver) != qc["source"]:
            raise ValueError("driver hash mismatch")
        ghi = pq.read_table(driver, columns=["ghi_w_m2"]).column(0).to_numpy().reshape(-1, 3)
        streams.append((task, source, qc, rows, rounds, ghi))
    if len({str(t.day) for t, _ in parents}) != 6:
        raise ValueError("expected six distinct normal source days")
    for block in range(6):
        for task, source, qc, rows, rounds, ghi in streams:
            origin = qc["start"] + block * 600 * NS
            window = [r for r in rows if origin <= r["available_at"] < origin + 600 * NS]
            context = json.loads((source / "context.json").read_bytes())
            schema = pq.read_schema(source / MASTER)
            for kind, (station, a, b) in {**WINDOWS, **NEGATIVE_WINDOWS}.items():
                if counts[kind] >= cfg.target_events:
                    continue
                negative = kind in NEGATIVES
                start, end = origin + a * NS, origin + b * NS
                subset = [
                    r
                    for r in window
                    if r["station_id"] == station and start <= r["available_at"] < end
                ]
                variant = "observed"
                lag = None
                details: list[Row] = []
                if negative:
                    if kind == "maintenance" and not any(
                        e["event_type"] == "master_maintenance_plan"
                        and e["window_start_utc_ns"] == start
                        for e in context
                    ):
                        continue
                    if kind == "cloud_passage":
                        lag = cloud_lag(ghi[block * 600 + a : block * 600 + b])
                        if not lag or not any(r["ioa"] == 1001 and r["cot"] == 3 for r in subset):
                            continue
                    elif kind != "maintenance":
                        matches = [
                            c
                            for c in qc["commands"]
                            if c["station_id"] == station and start <= c["start"] < end
                        ]
                        if (
                            not matches
                            or (kind == "negative_ack" and not matches[0]["rejected"])
                            or (kind == "early_feedback" and not matches[0]["early"])
                        ):
                            continue
                    derived = window
                else:
                    variants = CASES[kind]
                    variant = variants[counts[kind] % len(variants)]
                    try:
                        derived, details, start, end = transform(
                            window, origin, kind, variant, rounds, station=station, bounds=(a, b)
                        )
                    except ValueError as error:
                        if str(error) not in ("missing history stream", "outside station envelope"):
                            raise
                        rejected[kind] += 1
                        continue
                    if kind in ("point_replay", "station_replay", "execution") and not any(
                        d["ioa"] == 1001 and abs(d["original_value"] - d["derived_value"]) > 0.01
                        for d in details
                    ):
                        rejected[kind] += 1
                        continue
                    for d in details:
                        if d["operation"] == "insert":
                            continue
                        identity = (task.key, d["parent_id"])
                        if identity in used:
                            raise ValueError("reused intervention target")
                        used.add(identity)
                event = f"event_{sum(counts.values()):04d}"
                for d in details:
                    d.update(event_id=event, scope=station)
                if kind == "feedback" and not any(
                    r["ioa"] == 1001
                    and r["cot"] == 1
                    and r["available_at"] > details[0]["original_at"]
                    for r in subset
                ):
                    raise ValueError("feedback contrast without ongoing telemetry")
                service = (
                    False
                    if negative or kind == "execution"
                    else None
                    if kind in ("late", "overlap") or variant == "delay"
                    else True
                )
                label = dict(
                    event_id=event,
                    kind=kind,
                    variant=variant,
                    scope=station,
                    start=start,
                    end=end,
                    evidence_track=SUP,
                    parent_key=task.key,
                    parent_sha256=qc["master"]["sha256"],
                    block=block,
                    source_day=str(task.day),
                    fault_applied=not negative,
                    transport_impact=None,
                    service_violation=service,
                    observable_anomaly=None,
                    operating_context=task.regime,
                    label_status="valid" if service is not None else "uncertain",
                    negative=negative,
                    lags=lag,
                    source_ids=[r["record_id"] for r in subset],
                    rounds=[
                        rounds[r["record_id"]]
                        for r in subset
                        if r["record_id"] in rounds and r["ioa"] == 1001
                    ],
                    transactions=sorted(
                        {r["record_id"] for r in subset if r["ioa"] == 3001 and r["cot"] == 6}
                        | {d["transaction_id"] for d in details if d["transaction_id"]}
                    ),
                )
                save_case(root / event / "records", source, derived, details, label, schema)
                counts[kind] += 1
                if split == "val":
                    alarms = alerts(derived, context, station, start, end)
                    fired[kind] += bool(alarms)
                    opportunities[kind] += len(alarms)
    if any(counts[k] < cfg.minimum_events for k in CASES) or any(not counts[k] for k in NEGATIVES):
        raise ValueError("insufficient independently evidenced cases")
    (root / "ground_truth").mkdir()
    write(root / "ground_truth/boundary.parquet", scans)
    summary: Row = dict(passed=True, track=SUP)
    if split == "val":
        summary.update(
            counts=dict(counts),
            unavailable=dict(rejected),
            rules={
                k: dict(
                    alarms=fired[k],
                    n=n,
                    rate=fired[k] / n,
                    metric="fpr" if k in NEGATIVES else "alarm_rate",
                    alarm_ticks=opportunities[k],
                )
                for k, n in counts.items()
            },
        )
    return summary
