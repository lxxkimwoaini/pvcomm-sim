"""Offline validation only. Never opens a network or writes into a source run."""

import importlib
import json
import math
from contextlib import closing
from pathlib import Path
from typing import Any

from pvcomm.pipeline.features import Observations, business_features
from pvcomm.pipeline.phase2 import NS, REAL, Row, load, read, save_stages, transactions, write
from pvcomm.storage.hashing import file_sha256

SUPPLEMENT = "record_supplement"
PERIODS = {"PV01": 2, "PV02": 5, "PV03": 10}
CASES = {
    "periodic_gap": ("2", "3", "5"),
    "late": ("1.2", "2.5"),
    "point_replay": ("180",),
    "station_replay": ("180",),
    "fdia": ("ramp", "scale", "bias"),
    "overlap": ("1", "2", "3", "same"),
    "feedback": ("missing", "delay"),
    "execution": ("device",),
}
NEGATIVES = {
    "cloud_passage": ("cloud", "PV01", 10, 420),
    "single_limit": ("clear", "PV01", 440, 459),
    "maintenance": ("clear", "PV03", 180, 245),
    "negative_ack": ("clear", "PV01", 565, 585),
    "early_feedback": ("clear", "PV01", 440, 445),
}


def verdict(
    paths: list[set[str]], *, pruned: bool = False
) -> tuple[bool | None, list[str], list[str], str]:
    possible = sorted(set().union(*paths)) if paths else []
    if pruned:
        return None, [], possible, "undetermined_pruned"
    if not paths:
        return None, [], [], "empty_compatible_check_model"
    common = sorted(set.intersection(*paths))
    if any(not path for path in paths):
        return False, [], possible, "normal_compatible"
    if not common:
        return True, [], possible, "detected_unlocalized"
    return (
        True,
        common,
        possible,
        "localized_unique" if len(common) == len(possible) == 1 else "localized_common_set",
    )


def boundary(
    p: float,
    widths: tuple[float, float],
    *,
    settled: bool = True,
    independent: bool = True,
    quality: bool = True,
) -> Row:
    if any(not math.isfinite(v) or v < 0 for v in (p, *widths)):
        raise ValueError("invalid power or uncertainty")
    before, after = min(80.0, p), min(60.0, p)
    gap = before - after
    eligible = settled and independent and quality
    zone = (
        "unavailable"
        if not eligible
        else "indistinguishable"
        if not gap
        else "overlap"
        if gap <= sum(widths)
        else "separated"
    )
    paths = [{"execution"}]
    if zone != "separated":
        paths.append(set())
    return dict(
        p_avail_kw=p,
        before=before,
        after=after,
        gap_kw=gap,
        zone=zone,
        tracking=verdict([set()]),
        deviation=verdict(paths),
    )


def scan(dest: Path) -> None:
    rows = []
    for p in (40, 60, 64, 70, 90):
        case = boundary(p, (2.0, 2.0))
        for branch in ("tracking", "deviation"):
            detected, common, possible, status = case[branch]
            for second in range(4):
                power = (
                    case["before"]
                    if branch == "deviation"
                    else max(case["after"], case["before"] - 10 * second)
                )
                rows.append(
                    dict(
                        evidence_track=SUPPLEMENT,
                        pair=p,
                        branch=branch,
                        second=second,
                        p_kw=power,
                        gap_kw=case["gap_kw"],
                        zone=case["zone"],
                        fixture_only=True,
                        detected=detected if second >= 2 else None,
                        F_common=common if second >= 2 else [],
                        F_possible=possible if second >= 2 else [],
                        status=status if second >= 2 else "transition",
                    )
                )
    write(dest / "boundary.parquet", rows)


def transform(
    source: list[Row],
    origin: int,
    kind: str,
    variant: str,
    rounds: dict[str, int],
    *,
    station: str = "PV01",
    bounds: tuple[int, int] | None = None,
) -> tuple[list[Row], list[Row], int, int]:
    """Each branch starts from the same untouched normal ledger. Times are UTC ns."""
    if variant not in CASES[kind]:
        raise ValueError("unknown validation variant")
    records = {r["record_id"]: r.copy() for r in source}
    if len(records) != len(source):
        raise ValueError("duplicate source record")
    site = [r for r in source if r["station_id"] == station and r["available_at"] is not None]
    changes: list[Row] = []

    def window(a: float, b: float) -> list[Row]:
        return [r for r in site if origin + a * NS <= r["available_at"] < origin + b * NS]

    def edit(
        r: Row, op: str, *, donor: Row | None = None, tx: str | None = None, **patch: Any
    ) -> None:
        rid = r["record_id"]
        new = patch.get("record_id", rid)
        if op == "remove":
            del records[rid]
        else:
            records[new] = {**r, **patch}
        changes.append(
            dict(
                evidence_track=SUPPLEMENT,
                kind=kind,
                variant=variant,
                operation=op,
                parent_id=rid,
                record_id=new,
                source_history=donor["record_id"] if donor else None,
                true_round_id=rounds.get(rid) if op != "insert" else None,
                transaction_id=tx,
                original_at=r["available_at"],
                original_value=r["value"],
                ioa=r["ioa"],
                derived_at=records[new]["available_at"] if op != "remove" else None,
                derived_value=records[new]["value"] if op != "remove" else None,
            )
        )

    if kind in ("periodic_gap", "late"):
        a, b = bounds or (388, 404)
        count = int(variant) if kind == "periodic_gap" else 1
        selected = [r for r in window(a, b) if r["ioa"] == 1001 and r["cot"] == 1][:count]
        if len(selected) != count or any(r["record_id"] not in rounds for r in selected):
            raise ValueError("incomplete periodic truth")
        for r in selected:
            if kind == "periodic_gap":
                edit(r, "remove")
            else:
                edit(
                    r,
                    "delay",
                    available_at=r["available_at"] + int(PERIODS[station] * float(variant) * NS),
                )
        if kind == "periodic_gap" and not any(
            r["ioa"] == 1001 and r["cot"] in (3, 20)
            for r in window(a, a + PERIODS[station] * count)
        ):
            raise ValueError("periodic omission lacks masking report")
    elif kind in ("point_replay", "station_replay", "fdia"):
        a, b = 230, 410
        history = window(10, 190)
        for r in window(a, b):
            if r["ioa"] not in (
                (1001, 1002, 1003, 1006, 2001) if kind == "station_replay" else (1001,)
            ):
                continue
            elapsed = (r["available_at"] - origin) / NS - a
            value = r["value"]
            donor = None
            if kind == "fdia":
                changed = {"ramp": value + elapsed / 60, "scale": value * 0.85, "bias": value + 10}[
                    variant
                ]
            else:
                candidates = [
                    d
                    for d in history
                    if d["ioa"] == r["ioa"] and d["cot"] == r["cot"] and d["quality_valid"]
                ]
                if not candidates:
                    raise ValueError("missing history stream")
                donor = min(
                    candidates, key=lambda d: abs(d["available_at"] + 220 * NS - r["available_at"])
                )
                blend = min(1.0, elapsed / 15, (180 - elapsed) / 15)
                changed = value + (donor["value"] - value) * blend
            if r["ioa"] == 1001 and not 0 <= changed <= 100:
                raise ValueError("outside station envelope")
            edit(r, "replace", value=changed, donor=donor)
    else:
        a, b = bounds or (440, 510)
        segment = window(a, b)
        command = next(r for r in segment if r["ioa"] == 3001 and r["cot"] == 6)
        feedback = next(r for r in segment if r["ioa"] == 1006 and r["cot"] == 3)
        ack = next(r for r in segment if r["ioa"] == 3001 and r["cot"] == 7)
        txid = command["record_id"]
        if kind == "execution":
            prior = max(
                (r for r in window(a - 20, a) if r["ioa"] == 1001), key=lambda r: r["available_at"]
            )
            for r in segment:
                if r["ioa"] == 1001:
                    edit(r, "hold", tx=txid, value=prior["value"], donor=prior)
        elif kind == "feedback":
            if variant == "delay":
                edit(feedback, "delay", tx=txid, available_at=feedback["available_at"] + 6 * NS)
            else:
                edit(feedback, "remove", tx=txid)
        else:
            interval = 2 if variant == "same" else int(variant)
            target = 60.0 if variant == "same" else 70.0
            sent = command["available_at"] + interval * NS
            second = f"derived-{txid}"
            edit(feedback, "remove", tx=txid)
            edit(ack, "delay", tx=txid, available_at=sent + 750_000_000)
            for template, delta in ((command, 0), (feedback, 150_000_000), (ack, 500_000_000)):
                edit(
                    template,
                    "insert",
                    tx=second,
                    record_id="derived-" + template["record_id"],
                    available_at=sent + delta,
                    value=target,
                    wire_at=None,
                    packet_id=None,
                    packet_refs=[],
                    apdu_id=None,
                    object_index=None,
                    application_observed=False,
                )
            for r in segment:
                if r["ioa"] == 1001 and r["available_at"] > sent and bounds is None:
                    edit(r, "response", tx=second, value=target)
    if not changes:
        raise ValueError("empty supplement")
    return (
        sorted(records.values(), key=lambda r: r["available_at"] or 2**63),
        changes,
        origin + a * NS,
        origin + b * NS,
    )


def alerts(rows: list[Row], context: list[Row], station: str, start: int, end: int) -> list[int]:
    """Run the repository's latest-command M2 business rule with the V2 report point set."""
    descriptors = dict(station_id=station, telemetry_period_s=PERIODS[station], capacity_kw=100.0)
    actual = [r for r in rows if r["station_id"] == station and r["available_at"] is not None]
    stages = transactions(actual)
    with closing(Observations(Path(":memory:"))) as db:
        for r in actual:
            if r["ioa"] in (1001, 1002, 1003, 1006, 2001):
                db.insert(
                    "master",
                    station,
                    r["available_at"],
                    dict(
                        event_type="master_observed_point",
                        available_at=r["available_at"],
                        ioa=r["ioa"],
                        value=r["value"],
                        quality_valid=r["quality_valid"],
                    ),
                )
        for event in context:
            if event["event_type"] == "master_maintenance_plan" and event["station_id"] == station:
                db.insert(
                    "master",
                    station,
                    event["available_at"],
                    dict(event, recovery_deadline_s=3 * PERIODS[station]),
                )
        for t in stages:
            at = t["available_at"]
            base = dict(
                ioa=3001,
                target_kw=t["value"],
                task_id=t["transaction_id"],
                available_at=at,
                connection_epoch=t["session_id"],
            )
            if t["stage"] == "sent":
                db.insert(
                    "master",
                    station,
                    at,
                    dict(
                        base,
                        event_type="master_command_sent",
                        sent_utc_ns=at,
                        deadline_ms=(t["ack_deadline"] - at) // 10**6,
                        execution_deadline_ms=(t["execution_deadline"] - at) // 10**6,
                    ),
                )
            elif t["stage"] != "feedback":
                db.insert(
                    "master",
                    station,
                    at,
                    dict(
                        base,
                        event_type="master_command_confirmation",
                        matched=t["status"] == "linked",
                        positive_confirmation=t["stage"] == "confirmed",
                    ),
                )
        db.create_indexes()
        flags = []
        for tick in range(start + NS, end + 1, NS):
            x, flag = business_features(
                db, descriptors, tick, required_ioas=(1001, 1002, 1003, 2001)
            )
            if flag or (x["power_kw"] is not None and not 0 <= x["power_kw"] <= 100):
                flags.append(tick)
        return flags


def evaluate(root: Path, dest: Path) -> Row:
    if dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("independent destination required")
    qc = read(root / "summary.json")
    if not all(qc[s]["passed"] for s in ("cloud", "clear", "control", "burst")):
        raise ValueError("admit only QC-passing source runs")
    dest.mkdir(parents=True, exist_ok=False)
    masters = {}
    contexts = {}
    rounds = {}
    for name in ("cloud", "clear", "control", "burst"):
        folder = root / name
        path = folder / "master_records.parquet"
        if file_sha256(path) != qc[name]["master"]["sha256"]:
            raise ValueError("changed parent ledger")
        masters[name] = load(path)
        contexts[name] = json.loads((folder / "context.json").read_bytes())
        rounds[name] = {
            r["record_id"]: r["true_round_id"]
            for r in load(folder / "ground_truth/wire_links.parquet")
            if r["true_round_id"] is not None
        }
    scan(dest)
    results: dict[str, list[Row]] = {REAL: [], SUPPLEMENT: []}
    for name, (source, station, a, b) in NEGATIVES.items():
        origin = qc[source]["start"]
        flags = alerts(masters[source], contexts[source], station, origin + a * NS, origin + b * NS)
        results[REAL].append(
            dict(
                kind=name,
                negative=True,
                alarm=bool(flags),
                ticks=len(flags),
                source=source,
                station=station,
                start=origin + a * NS,
                end=origin + b * NS,
            )
        )
    for run in ("control", "burst"):
        for cmd in qc[run]["commands"]:
            if cmd["ack_s"] is not None and cmd["ack_s"] > 3:
                flags = alerts(
                    masters[run],
                    contexts[run],
                    cmd["station_id"],
                    cmd["start"],
                    cmd["start"] + 12 * NS,
                )
                results[REAL].append(
                    dict(
                        kind="hard_timeout",
                        source=run,
                        negative=False,
                        target=cmd["target"],
                        alarm=bool(flags),
                        ticks=len(flags),
                        first=flags[0] if flags else None,
                    )
                )
    for kind, variants in CASES.items():
        name = "clear" if kind in ("overlap", "feedback", "execution") else "cloud"
        for variant in variants:
            rows, changes, start, end = transform(
                masters[name], qc[name]["start"], kind, variant, rounds[name]
            )
            folder = dest / kind / variant
            truth = folder / "ground_truth"
            truth.mkdir(parents=True)
            schema = importlib.import_module("pyarrow.parquet").read_schema(
                root / name / "master_records.parquet"
            )
            write(folder / "master_records.parquet", rows, schema)
            save_stages(folder, rows)
            write(truth / "record_changes.parquet", changes)
            flags = alerts(rows, contexts[name], "PV01", start, end)
            service = (
                None if kind in ("late", "overlap") or variant == "delay" else kind != "execution"
            )
            label = dict(
                evidence_track=SUPPLEMENT,
                kind=kind,
                variant=variant,
                start=start,
                end=end,
                fault_applied=True,
                transport_impact=None,
                service_violation=service,
                observable_anomaly=None,
                operating_context=name,
                scope="PV01",
                label_status="uncertain" if service is None else "valid",
                parent_sha256=qc[name]["master"]["sha256"],
            )
            write(truth / "anomaly_labels.parquet", [label])
            results[SUPPLEMENT].append(
                dict(
                    kind=kind,
                    variant=variant,
                    alarm=bool(flags),
                    ticks=len(flags),
                    first=flags[0] if flags else None,
                    changes=len(changes),
                )
            )
    (dest / "diagnostic.json").write_text(json.dumps(results, indent=2))
    metrics: dict[str, dict[str, Row]] = {}
    for track, items in results.items():
        metrics[track] = {}
        for key in sorted({item["kind"] for item in items}):
            selected = [item for item in items if item["kind"] == key]
            alarms = sum(r["alarm"] for r in selected)
            metric = "fpr" if selected[0].get("negative") else "event_alarm_rate"
            metrics[track][key] = dict(
                n=len(selected), alarms=alarms, metric=metric, rate=alarms / len(selected)
            )
    (dest / "rates.json").write_text(json.dumps(metrics, indent=2))
    return {track: len(items) for track, items in results.items()}
