"""Phase 3 validation, evidence linkage, and a default-deny research view."""

import json
from bisect import bisect_left
from collections import Counter
from pathlib import Path
from typing import Literal

from pvcomm.pipeline.master_records import known_context, online_batches
from pvcomm.pipeline.phase2 import NS, REAL, Row, load, read, summarize, write
from pvcomm.power.oahu import SENSORS
from pvcomm.power.trajectory import STATIONS
from pvcomm.scenario.formal import Task
from pvcomm.storage.hashing import file_sha256

A = "track_a_real"
B = "track_b_supplement"
SUP = "record_supplement"
TRACKS = {A: REAL, B: SUP}
MASTER = "master_records.parquet"
CONTROL = "control_transactions.parquet"


def table(path: Path, track: str) -> list[Row]:
    rows = load(path)
    if not rows or any(r.get("evidence_track") != track for r in rows):
        raise ValueError("missing or mixed evidence tracks")
    return rows


def research_view(
    root: Path,
    split: Literal["train", "val"],
    key: str,
    before: int,
    *,
    track: str = A,
    masked: frozenset[str] = frozenset(),
) -> Row:
    """Only published data enter this view. Test is sealed even for ordinary evaluation."""
    if split not in ("train", "val") or track not in TRACKS or (track == B and split == "train"):
        raise ValueError("unavailable partition")
    if not key or not key.replace("_", "").isalnum():
        raise ValueError("invalid member")
    base = root / track / split
    job = base / key
    if job.resolve().parent != base.resolve() or job.is_symlink():
        raise ValueError("untrusted member")
    directory = job / "records"
    if not ((job if track == A else base) / "SHA256SUMS").is_file() or directory.is_symlink():
        raise ValueError("unpublished member")
    records = table(directory / MASTER, TRACKS[track])
    tx = table(directory / CONTROL, TRACKS[track])
    events = json.loads((directory / "context.json").read_bytes())
    # During verification exclude transaction and context derivatives of the
    # inspected group before graph construction, including candidate links.
    visible = [r for r in records if r["record_id"] not in masked]
    controls = (
        []
        if masked
        else [
            {
                k: r[k]
                for k in (
                    "station_id",
                    "ioa",
                    "available_at",
                    "value",
                    "stage",
                    "ack_deadline",
                    "execution_deadline",
                    "status",
                )
            }
            for r in tx
            if r["available_at"] < before
        ]
    )
    return dict(
        master_records=list(online_batches(records, before, masked)),
        control_transactions=controls,
        G0=read(directory / "g0.json"),
        U=known_context([*events, *visible], before),
    )


def evaluation_labels(root: Path, track: str, key: str) -> list[Row]:
    """Separate offline evaluator for Val. Has no parameter to opt into Test."""
    if track not in TRACKS or not key.replace("_", "").isalnum():
        raise ValueError("unknown member")
    base = root / track / "val"
    folder = base / key
    if (
        folder.resolve().parent != base.resolve()
        or not ((folder if track == A else base) / "SHA256SUMS").is_file()
    ):
        raise ValueError("unpublished member")
    return table(folder / "records/ground_truth/anomaly_labels.parquet", TRACKS[track])


def persistent(
    baseline: list[Row], records: list[Row], links: list[Row], scene: Row, band: float
) -> list[Row]:
    """Prove silence on three later physical seconds, with no intervening master refresh."""
    origin = scene["start_utc_ns"] - scene["start_mono_ns"]
    attempts = [r for r in baseline if r["station_id"] == "PV03" and r["ioa"] == 1001]
    master = sorted(
        (
            r
            for r in records
            if r["station_id"] == "PV03"
            and r["ioa"] == 1001
            and r["quality_valid"]
            and r["available_at"] is not None
        ),
        key=lambda r: r["available_at"],
    )
    times = [r["available_at"] for r in master]
    sent = {
        link["g_k_mono_ns"]
        for link in links
        if link["station_id"] == "PV03" and link["ioa"] == 1001
    }
    quiet = {
        r["driver_second"]: r
        for r in attempts
        if r["send_status"] == "not_triggered" and r["recorded_mono_ns"] >= scene["start_mono_ns"]
    }
    proof = []
    for r in attempts:
        if r["send_status"] != "rtu_buffer_discard":
            continue
        g = r["g_k_mono_ns"]
        if (
            g in sent
            or r["cot"] != 3
            or r["baseline_after"] != r["sample"]
            or abs(r["sample"] - r["baseline_before"]) <= band
        ):
            raise ValueError("invalid buffer evidence")
        idx = bisect_left(times, g + origin)
        if not idx:
            continue
        prior = master[idx - 1]
        seconds = list(range(r["driver_second"] + 1, r["driver_second"] + 4))
        if not all(s in quiet for s in seconds):
            continue
        checks = [quiet[s] for s in seconds]
        if (
            not g
            < checks[0]["recorded_mono_ns"]
            < checks[1]["recorded_mono_ns"]
            < checks[2]["recorded_mono_ns"]
        ):
            continue
        if idx < len(times) and times[idx] <= checks[-1]["recorded_mono_ns"] + origin:
            continue
        if all(
            c["baseline_before"] == r["sample"]
            and abs(c["sample"] - r["sample"]) <= band
            and abs(c["sample"] - prior["value"]) > band
            for c in checks
        ):
            proof.append(
                dict(
                    evidence_track=REAL,
                    mechanism="rtu_buffer_discard",
                    g_k_mono_ns=g,
                    station_id="PV03",
                    ioa=1001,
                    driver_second=r["driver_second"],
                    silent_seconds=seconds,
                    sample=r["sample"],
                    baseline_before=r["baseline_before"],
                    baseline_after=r["baseline_after"],
                    silent_values=[c["sample"] for c in checks],
                    previous_record=prior["record_id"],
                    previous_value=prior["value"],
                    next_record=master[idx]["record_id"] if idx < len(times) else None,
                )
            )
    return proof


def graph(raw: Path) -> Row:
    cfg = read(raw / "source.json")["config"]
    plan = read(raw / "plan.json")
    return dict(
        feeder=cfg["feeder"],
        stations=[
            dict(
                station_id=s,
                rtu=s,
                feeder="F1",
                ca=i + 1,
                period_s=plan["periods"][i],
                capacity_kw=cfg["array"]["rated_kw"],
                coordinates=SENSORS[cfg["sensors"][i]][1:],
                deadbands=plan["reporting"]["deadbands"],
                control=3001,
                feedback=1006,
                measurements=[1001, 1002, 1003, 2001],
            )
            for i, s in enumerate(STATIONS)
        ],
    )


def quality(job: Path, task: Task) -> Row:
    raw = job / "capture" / task.branch
    dest = job / "records"
    report = summarize(raw, dest)
    (dest / "g0.json").write_text(json.dumps(graph(raw)))
    records = table(dest / MASTER, REAL)
    tx = table(dest / CONTROL, REAL)
    truth = dest / "ground_truth"
    links = table(truth / "wire_links.parquet", REAL)
    baseline = table(truth / "terminal_baseline_truth.parquet", REAL)
    physical = table(truth / "physical_truth.parquet", REAL)
    scene = read(raw / "scene.json")
    plan = read(raw / "plan.json")
    issues = report["issues"]
    elapsed = (read(raw / "business_end.json")["end_mono_ns"] - scene["start_mono_ns"]) / NS
    report["business_s"] = elapsed
    if elapsed < task.duration:
        issues.append("duration")
    if any(
        r["available_at"] is None
        or r["available_at"] < r["wire_at"]
        or r["ioa"] == 1008
        or {"g_k_mono_ns", "p_avail_kw", "true_round_id", "baseline_before"} & r.keys()
        for r in records
    ):
        issues.append("projection")
    if any(r["status"] != "linked" for r in tx):
        issues.append("ownership")
    for s in STATIONS:
        seq = [r for r in physical if r["station_id"] == s]
        if [r["second"] for r in seq] != list(range(task.duration)) or any(
            not 0 <= r["p_actual_kw"] <= r["p_avail_kw"] <= 100 for r in seq
        ):
            issues.append("trajectory")
    if task.branch != "stress" and any(not r["active"] for r in report["sites"].values()):
        issues.append("active")
    if task.branch == "normal" and any(not c["ack"] or c["ack_s"] > 3 for c in report["commands"]):
        issues.append("normal_timeout")
    proof = persistent(baseline, records, links, scene, plan["reporting"]["deadbands"]["1001"])
    if proof:
        write(truth / "persistent_drift.parquet", proof)
    if task.branch in ("gate", "drift") and not proof:
        issues.append("persistent_drift")
    if task.branch in ("gate", "backlog") and (
        not report["cross_round"]
        or not any(c["ack_s"] and c["ack_s"] > 3 and c["periodic"] for c in report["commands"])
    ):
        issues.append("delayed_response")
    if task.branch in ("gate", "loss") and not report["netem_drops"]:
        issues.append("loss")
    if task.branch == "gate":
        windows = plan["maintenance_windows"]
        if report["sites"]["PV03"]["sessions"] < 1 + len(windows):
            issues.append("reconnect")
        for _, end in windows:
            if not any(
                r["station_id"] == "PV03"
                and r["cot"] == 20
                and r["ioa"] == 1001
                and end * NS <= r["wire_at"] - report["start"] < (end + 15) * NS
                for r in records
            ):
                issues.append("maintenance_recovery")
        for _, end, *_ in plan["impairments"]["gate"]:
            if not any(
                r["station_id"] == "PV01"
                and r["ioa"] == 1001
                and r["cot"] == 1
                and (end + 10) * NS <= r["wire_at"] - report["start"] < (end + 20) * NS
                for r in records
            ):
                issues.append("link_recovery")
        if (
            max(r["available_at"] or 0 for r in records)
            < report["start"] + (task.duration - 3) * NS
        ):
            issues.append("short_capture")
    counts = Counter(str(r["cot"]) for r in records if r["ioa"] in (1001, 1002, 1003, 2001, 1006))
    report.update(
        persistent=len(proof),
        cot=dict(counts),
        response_sha256=file_sha256(truth / "physical_truth.parquet"),
        passed=not issues,
        events=len(tx),
        waiting_feedback=sum(c["early"] and not c["rejected"] for c in report["commands"]),
    )
    return report
