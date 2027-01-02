"""V2 real-run projection and dual-capture QC. No terminal input to online tables."""

import importlib
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pvcomm.pipeline.iec104_parser import PARSER_VERSION, parse_run
from pvcomm.pipeline.master_records import export_master_records
from pvcomm.power.trajectory import STATIONS
from pvcomm.qc.pcap import read_apdus
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

Row = dict[str, Any]
NS = 10**9
REAL = "real_closed_loop"
TX_FIELDS = {
    "station_id": "string",
    "session_id": "string",
    "record_id": "string",
    "available_at": "int64",
    "stage": "string",
    "value": "float64",
    "candidate_ids": "list<string>",
    "transaction_id": "string",
    "version": "int64",
    "ioa": "int64",
    "ack_deadline": "int64",
    "execution_deadline": "int64",
    "status": "string",
}


def read(path: Path) -> Row:
    return dict(json.loads(path.read_bytes()))


def write(path: Path, rows: list[Row], schema: Any = None) -> None:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    if path.exists() or not rows:
        raise ValueError(f"expected new nonempty evidence: {path}")
    table = pa.Table.from_pylist(rows, schema=schema)
    tmp = path.with_suffix(".tmp")
    pq.write_table(table, tmp, compression="zstd")
    tmp.replace(path)


def load(path: Path) -> list[Row]:
    return list(importlib.import_module("pyarrow.parquet").read_table(path).to_pylist())


def transactions(rows: list[Row], periods: tuple[int, ...] = (2, 5, 10)) -> list[Row]:
    """Append-only observations. Candidates are alternatives, never duplicated assignments."""
    pending: dict[str, list[Row]] = defaultdict(list)
    stages = []
    powers: dict[str, Row] = {}
    versions: Counter[str] = Counter()
    visible = sorted(
        (r for r in rows if r["available_at"] is not None and not r["test"]),
        key=lambda r: r["available_at"],
    )
    for r in visible:
        if r["ioa"] == 1001 and r["quality_valid"]:
            powers[r["session_id"]] = r
        if r["ioa"] == 3001 and r["cot"] == 6 and r["direction"] == "send":
            stage = "sent"
        elif r["ioa"] == 3001 and r["cot"] == 7 and r["direction"] == "receive":
            stage = "rejected" if r["negative_confirm"] else "confirmed"
        elif r["ioa"] == 1006 and r["cot"] == 3 and r["quality_valid"]:
            stage = "feedback"
        else:
            continue
        candidates = pending[r["session_id"]]
        ids = []
        if stage == "sent":
            period = periods[STATIONS.index(r["station_id"])]
            power = powers.get(r["session_id"])
            distance = max(100 - r["value"], r["value"])
            if power and 0 < r["available_at"] - power["available_at"] <= (2 * period + 1) * NS:
                distance = abs(r["value"] - power["value"])
            execution_ms = math.ceil(max(10, min(60, distance / 10 + 2 * period + 1)) * 1000)
            owner = dict(
                r,
                seen=set(),
                ack_deadline=r["available_at"] + 3 * NS,
                execution_deadline=r["available_at"] + execution_ms * 10**6,
            )
            candidates.append(owner)
        else:
            key = "ack" if stage != "feedback" else stage
            valid = [
                c
                for c in candidates
                if c["available_at"] < r["available_at"]
                and c["station_id"] == r["station_id"]
                and key not in c["seen"]
                and abs(c["value"] - r["value"]) <= 0.1
            ]
            ids = [c["record_id"] for c in valid]
            owner = valid[0] if len(valid) == 1 else {}
            if len(valid) == 1:
                valid[0]["seen"].add(key)
                if stage == "rejected":
                    valid[0]["seen"].add("feedback")
        identity = owner.get("record_id")
        if identity is not None:
            versions[identity] += 1
        stages.append(
            dict(
                transaction_id=identity,
                version=versions[identity] if identity else None,
                ioa=r["ioa"],
                ack_deadline=owner.get("ack_deadline"),
                execution_deadline=owner.get("execution_deadline"),
                status="linked" if identity else "ambiguous" if ids else "unmatched",
                station_id=r["station_id"],
                session_id=r["session_id"],
                record_id=r["record_id"],
                available_at=r["available_at"],
                value=r["value"],
                stage=stage,
                candidate_ids=ids,
            )
        )
    return stages


def save_stages(dest: Path, rows: list[Row], *, track: str | None = None) -> list[Row]:
    pa = importlib.import_module("pyarrow")
    schema = pa.schema(
        [
            (k, pa.list_(pa.string()) if k == "candidate_ids" else pa.type_for_alias(v))
            for k, v in TX_FIELDS.items()
        ]
    )
    tx = transactions(rows)
    if track:
        schema = schema.append(pa.field("evidence_track", pa.string()))
        for stage in tx:
            stage["evidence_track"] = track
    write(dest / "control_transactions.parquet", tx, schema)
    return tx


def frame_key(r: Row) -> tuple[Any, ...]:
    return tuple(r[k] for k in ("src_port", "dst_port", "tcp_start_seq", "data_hex"))


def decoder_key(r: Row) -> tuple[Any, ...]:
    return tuple(
        r[k] for k in ("src_port", "dst_port", "frame_type", "type_id", "cot", "ca", "send_seq")
    )


def buckets(segment: Row) -> range | tuple[int, ...]:
    """Index TCP byte ranges by KiB including a possible sequence wrap."""
    start = segment["seq"] >> 10
    stop = ((segment["seq"] + segment["size"] - 1) >> 10) + 1
    if stop <= 1 << 22:
        return range(start, stop)
    return tuple(i % (1 << 22) for i in range(start, stop))


def link_evidence(
    rows: list[Row],
    p0: list[Row],
    p1: list[Row],
    payloads: list[Row],
    arrivals: list[Row],
    baseline: list[Row],
    scene: Row,
    plan: Row,
) -> list[Row]:
    peers = {frame_key(r): r for r in p1}
    segments: dict[tuple[int, int, int], list[Row]] = defaultdict(list)
    for seg in payloads:
        if 25041 <= seg["src_port"] <= 25043:
            for bucket in buckets(seg):
                segments[seg["src_port"], seg["dst_port"], bucket].append(seg)
    delivery: dict[tuple[int, int, int], list[Row]] = defaultdict(list)
    for seg in arrivals:
        for bucket in buckets(seg):
            delivery[seg["src_port"], seg["dst_port"], bucket].append(seg)
    attempts: dict[tuple[Any, ...], list[Row]] = defaultdict(list)
    silent: dict[tuple[str, int], Row] = {}
    offset = scene["start_utc_ns"] - scene["start_mono_ns"]
    for entry in reversed(baseline):
        station = entry["station_id"]
        point = (station, entry["ioa"])
        if entry["send_status"] == "not_triggered":
            silent[point] = entry
        elif entry["send_status"] == "sent_attempt" and entry["cot"] in (1, 3, 20):
            following = silent.pop(point, None) if entry["cot"] != 20 else None
            entry["next_silent_ns"] = following["recorded_mono_ns"] + offset if following else None
            entry["silent_value"] = following["sample"] if following else None
            attempts[(*point, entry["cot"], entry["sample"])].append(entry)
    for group in attempts.values():
        group.sort(key=lambda r: r["recorded_mono_ns"])
    evidence = []
    last: dict[tuple[str, int], float] = {}
    for row in rows:
        if row["direction"] != "receive":
            continue
        f = p0[row["apdu_id"]]
        peer = peers.get(frame_key(f))
        if not peer:
            continue
        key = (row["station_id"], row["ioa"])
        at = peer["available_at"]
        possible = attempts[(*key, row["cot"], row["value"])]
        # The IEC 104 send queue can hold accepted reports for several rounds.
        # Respect FIFO across identical objects. Reject unaccounted attempts below.
        generation = possible.pop(0) if possible else None
        if (
            generation
            and generation["g_k_mono_ns"] is not None
            and generation["g_k_mono_ns"] + offset > at + 5_000_000
        ):
            raise ValueError("generation follows P1 departure")
        copies = [
            s
            for s in segments[f["src_port"], f["dst_port"], f["tcp_start_seq"] >> 10]
            if (f["tcp_start_seq"] - s["seq"]) % (2**32) < s["size"]
        ]
        # Require a second P1 transmission before the first P0 byte of this
        # APDU. Out-of-order delivery behind an earlier hole is insufficient.
        received = next(
            (
                s
                for s in delivery[f["src_port"], f["dst_port"], f["tcp_start_seq"] >> 10]
                if (f["tcp_start_seq"] - s["seq"]) % (2**32) < s["size"]
            ),
            None,
        )
        first_lost = (
            len(copies) > 1
            and received is not None
            and copies[1]["at"] < received["at"]
            and any(0 < received["at"] - retry["at"] < 100_000_000 for retry in copies[1:])
        )
        drift = False
        if (
            generation
            and first_lost
            and row["cot"] == 3
            and key in last
            and generation.get("next_silent_ns")
            and at < generation["next_silent_ns"] < f["available_at"]
        ):
            band = plan["reporting"]["deadbands"][str(row["ioa"])]
            drift = (
                abs(generation["silent_value"] - last[key]) > band
                and abs(generation["silent_value"] - generation["baseline_after"]) <= band
                and generation["baseline_after"] == generation["sample"]
                and abs(generation["sample"] - generation["baseline_before"]) > band
            )
        prior = last.get(key)
        if row["quality_valid"]:
            last[key] = row["value"]
        period = plan["periods"][row["ca"] - 1]
        evidence.append(
            dict(
                record_id=row["record_id"],
                station_id=key[0],
                ioa=key[1],
                cot=row["cot"],
                p0_packet=row["packet_id"],
                p1_packet=peer["packet_index"],
                p1_at=at,
                p0_at=f["available_at"],
                retry_packet=copies[1]["packet"] if len(copies) > 1 else None,
                tcp_seq=f["tcp_start_seq"],
                first_lost=first_lost,
                drift=drift,
                master_previous=prior,
                value=row["value"],
                silent_at=generation["next_silent_ns"] if generation else None,
                silent_sample=generation["silent_value"] if generation else None,
                baseline_before=generation["baseline_before"] if generation else None,
                baseline_after=generation["baseline_after"] if generation else None,
                true_round_id=generation["true_round_id"] if generation else None,
                g_k_mono_ns=generation["g_k_mono_ns"] if generation else None,
                cross_round=row["cot"] == 1 and f["available_at"] - at > period * NS,
            )
        )
    if any(attempts.values()):
        raise ValueError("terminal submissions without matching wire objects")
    return evidence


def inspect_commands(tx: list[Row], rows: list[Row], links: list[Row]) -> list[Row]:
    linked = {r["record_id"]: r for r in links}
    records = {r["record_id"]: r for r in rows}
    cases = []
    for sent in tx:
        if sent["stage"] != "sent":
            continue
        replies = [t for t in tx if t["candidate_ids"] == [sent["record_id"]]]
        ack = next((r for r in replies if r["stage"] in ("confirmed", "rejected")), None)
        feedback = next((r for r in replies if r["stage"] == "feedback"), None)
        start = sent["available_at"]
        end = ack["available_at"] if ack else start
        during = [
            r
            for r in rows
            if r["session_id"] == sent["session_id"]
            and r["available_at"]
            and start < r["available_at"] < end
        ]
        cases.append(
            dict(
                station_id=sent["station_id"],
                target=sent["value"],
                start=start,
                sent=sent["record_id"],
                ack=ack["record_id"] if ack else None,
                feedback=feedback["record_id"] if feedback else None,
                rejected=bool(ack and ack["stage"] == "rejected"),
                ack_s=(end - start) / NS if ack else None,
                early=bool(
                    ack
                    and feedback
                    and records[feedback["record_id"]]["apdu_id"]
                    < records[ack["record_id"]]["apdu_id"]
                ),
                gi=sum(r["cot"] == 20 for r in during),
                periodic=sum(r["ioa"] == 1001 and r["cot"] == 1 for r in during),
                lost=[r["stage"] for r in replies if linked[r["record_id"]]["first_lost"]],
            )
        )
    return cases


def check_netem(event: Row, seed: int) -> bool:
    q = event["after"][0]
    options = q["options"]
    delay, jitter, loss = event["params"]
    return bool(
        q["kind"] == "netem"
        and options["seed"] == seed + event["station"]
        and abs(options["delay"]["delay"] * 1000 - delay) < 1e-5
        and abs(options["delay"]["jitter"] * 1000 - jitter) < 1e-5
        and abs(options.get("loss-random", {}).get("loss", 0) * 100 - loss) < 1e-4
    )


def summarize(root: Path, dest: Path) -> Row:
    meta = read(root / "manifest.json")
    plan = read(root / "plan.json")
    scene = read(root / "scene.json")
    duration = plan.get("duration_s", 600)
    captures = meta["captures"]
    payloads: list[Row] = []
    arrivals: list[Row] = []
    decoded = []
    for i, cap in enumerate(captures):
        path = root / cap["path"]
        path.resolve().relative_to(root.resolve())
        if file_sha256(path) != cap["sha256"]:
            raise ValueError("capture SHA-256 mismatch")
        decoded.append(read_apdus(path, payload_sink=payloads.append if i else arrivals.append))
    drops = sum(c["stats"]["packets_dropped_by_kernel"] for c in captures)
    p0 = decoded[0]["apdus"]
    p1 = [r for d in decoded[1:] for r in d["apdus"]]
    paired = Counter(map(frame_key, p0)) == Counter(map(frame_key, p1))
    track = REAL if "formal" in plan else None
    master = export_master_records(root, dest, evidence_track=track)
    rows = load(dest / "master_records.parquet")
    tx = save_stages(dest, rows, track=track)
    parsed = parse_run(root, output_root=dest)
    tshark = iter_jsonl([dest / "parsed" / PARSER_VERSION / "iec104_apdu.jsonl"])
    parsed_frames = Counter(decoder_key(r) for r in tshark if r["parse_status"] == "complete")
    matches = sum((parsed_frames & Counter(map(decoder_key, p0))).values())
    truth = dest / "ground_truth"
    truth.mkdir()
    source = root / "ground_truth"
    devices = [
        r for i in range(1, 4) for r in json.loads((source / f"device{i}.json").read_bytes())
    ]
    if track:
        for item in devices:
            item["evidence_track"] = track
    write(truth / "physical_truth.parquet", devices)
    baseline = list(iter_jsonl(sorted(source.glob("baseline*.jsonl"))))
    if track:
        for item in baseline:
            item["evidence_track"] = track
    write(truth / "terminal_baseline_truth.parquet", baseline)
    links = link_evidence(rows, p0, p1, payloads, arrivals, baseline, scene, plan)
    if track:
        for item in links:
            item["evidence_track"] = track
    write(truth / "wire_links.parquet", links)
    commands = inspect_commands(tx, rows, links)
    events = list(iter_jsonl([root / "observed/master_events_master.jsonl"]))
    labels = []
    for c in commands:
        late = c["ack_s"] is not None and c["ack_s"] > 3
        labels.append(
            dict(
                evidence_track=REAL,
                scope=c["station_id"],
                transaction_id=c["sent"],
                fault_applied=bool(late or c["lost"]),
                transport_impact=bool(c["lost"]),
                service_violation=late if c["ack"] else None,
                observable_anomaly=late if c["ack"] else None,
                observable_at=c["start"] + 3 * NS if late else None,
                operating_context="negative" if c["rejected"] else "dispatch",
                label_status="valid" if c["ack"] else "censored",
                ack=c["ack"],
                feedback=c["feedback"],
            )
        )
    write(truth / "anomaly_labels.parquet", labels)
    context = [
        e
        for e in events
        if e["event_type"]
        in ("master_connection_state", "master_maintenance_plan", "master_command_sent")
    ]
    (dest / "context.json").write_text(json.dumps(context))
    sites = {}
    for i, s in enumerate(STATIONS):
        base = [r for r in baseline if r["station_id"] == s and r["ioa"] == 1001]
        rounds = {r["true_round_id"] for r in base if r["true_round_id"]}
        observed = [
            r for r in rows if r["station_id"] == s and r["ioa"] == 1001 and r["available_at"]
        ]
        sites[s] = dict(
            rounds=len(rounds),
            periodic=sum(r["cot"] == 1 for r in observed),
            active=sum(r["cot"] == 3 for r in observed),
            gi=sum(r["cot"] == 20 for r in observed),
            sessions=len({r["session_id"] for r in observed}),
            full=rounds == set(range(1, duration // plan["periods"][i] + 1)),
        )
    timing = {}
    for session in sorted({r["session_id"] for r in rows}):
        delays = sorted(
            (r["available_at"] - r["wire_at"]) / 1e6
            for r in rows
            if r["session_id"] == session and r["available_at"]
        )
        timing[session] = dict(p99=delays[math.ceil(0.99 * len(delays)) - 1], maximum=max(delays))
    netem = json.loads((source / "netem.json").read_bytes())
    site_events = list(iter_jsonl(sorted((root / "truth").glob("terminal_events_rtu*.jsonl"))))
    offsets = [abs(e["clock_offset_from_origin_ns"]) for e in events + site_events]
    controls = [
        e
        for e in site_events
        if e["event_type"] in ("terminal_command_accepted", "terminal_command_rejected")
    ]
    issues = dict(
        capture=len(captures) != 4
        or bool(drops)
        or any(d["incomplete_byte_count"] for d in decoded),
        pairing=not paired,
        parser=matches / len(p0) < 0.995 or parsed["incomplete_apdu_count"] > 0,
        time=any(v["p99"] > 100 for v in timing.values()) or max(offsets) > 100_000_000,
        terminal=Counter(
            (e["station_id"], e["target_kw"], e["event_type"] == "terminal_command_rejected")
            for e in controls
        )
        != Counter((c["station_id"], c["target"], c["rejected"]) for c in commands),
        physical=len(devices) != duration * 3
        or len(json.loads((source / "feeder.json").read_bytes())) != duration // 5,
        coverage=not all(v["full"] and v["gi"] for v in sites.values()),
        control=len(commands)
        != (
            len(plan["commands"]) + (len(plan["control_commands"]) if root.name == "control" else 0)
        )
        or any(not c["ack"] or (not c["rejected"] and not c["feedback"]) for c in commands),
        missing=bool(master["unlinked"])
        or any(r["ioa"] in (1001, 1002, 1003, 2001) and r["g_k_mono_ns"] is None for r in links),
        netem=not all(check_netem(e, plan["seed"]) for e in netem),
    )
    result = dict(
        evidence_track=REAL,
        start=scene["start_utc_ns"],
        source=read(root / "source.json")["sha256"]["external_drivers"],
        p0=len(p0),
        p1=len(p1),
        matched=matches,
        tshark=parsed["apdu_count"],
        drops=drops,
        paired=paired,
        master=master,
        sites=sites,
        duration_s=duration,
        late_from_generation=sum(
            r["ioa"] == 1001
            and r["cot"] == 1
            and r["g_k_mono_ns"] is not None
            and r["p0_at"] - (r["g_k_mono_ns"] + scene["start_utc_ns"] - scene["start_mono_ns"])
            > plan["periods"][STATIONS.index(r["station_id"])] * NS
            for r in links
        ),
        timing_ms=timing,
        clock_max_ms=max(offsets) / 1e6,
        local_failed=sum(b["send_status"] == "local_failed" for b in baseline),
        netem_drops=sum(
            max(
                (
                    e["before"][0].get("drops", 0)
                    for e in netem
                    if e["station"] == i and e["side"] == "left"
                ),
                default=0,
            )
            for i in range(1, 4)
        ),
        commands=commands,
        drift=sum(r["drift"] for r in links),
        cross_round=sum(r["cross_round"] and r["ioa"] == 1001 for r in links),
        retries=sum(r["retry_packet"] is not None for r in links),
        issues=[k for k, v in issues.items() if v],
        passed=not any(issues.values()),
    )
    (dest / "qc.json").write_text(json.dumps(result, indent=2))
    return result


def extract(root: Path, dest: Path) -> Row:
    if dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("derivations must be outside the acquisition")
    dest.mkdir(parents=True, exist_ok=False)
    names = tuple(read(Path("configs/v2/phase2.json"))["sources"])
    with ThreadPoolExecutor(3) as pool:
        jobs = {name: pool.submit(summarize, root / name, dest / name) for name in names}
        report = {name: job.result() for name, job in jobs.items()}
    (dest / "summary.json").write_text(json.dumps(report, indent=2))
    return {n: r["issues"] for n, r in report.items()}
