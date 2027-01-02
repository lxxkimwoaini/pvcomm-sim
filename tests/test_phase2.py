"""Small invented observation rows exercise logic only. Real evidence needs the lab marker."""

import json
import os
from pathlib import Path

import pytest

from pvcomm.experiments.phase2 import (
    CASES,
    NEGATIVES,
    SUPPLEMENT,
    alerts,
    boundary,
    transform,
    verdict,
)
from pvcomm.pipeline.master_records import ONLINE, online_batches
from pvcomm.pipeline.phase2 import NS, REAL, Row, load, read, transactions
from pvcomm.power.oahu_groups import DEVELOPMENT, GROUPS, REGIMES, classify, partition
from pvcomm.qc.pcap import read_apdus
from pvcomm.scenario.phase2 import PLAN, LabPlan
from pvcomm.storage.hashing import file_sha256


def test_day_group_isolation() -> None:
    assert LabPlan.model_validate_json(PLAN.read_bytes()).periods == (2, 5, 10)
    groups = read(GROUPS)
    splits = groups["splits"]
    days = groups["regimes"]
    assert partition(days) == splits and set(splits["val"]) >= DEVELOPMENT
    assert sorted(d for items in splits.values() for d in items) == sorted(days)
    assert len(days) == 61
    for items in splits.values():
        assert set(REGIMES) == {days[d] for d in items}
    assert [classify(x, y) for x, y in [(0.5, 12), (0.75, 30), (0.75, 31)]] == [
        "low",
        "clear",
        "broken",
    ]
    with pytest.raises(ValueError):
        partition({"2010-06-01": "low"})


def fixture() -> list[Row]:
    rows: list[Row] = []

    def add(second: float, ioa: int, cot: int, value: float) -> None:
        rows.append(
            dict(
                record_id=str(len(rows)),
                session_id="PV01.1",
                available_at=int(second * NS),
                station_id="PV01",
                ioa=ioa,
                cot=cot,
                direction="send" if cot == 6 else "receive",
                negative_confirm=False,
                test=False,
                quality_valid=True,
                value=value,
                value_status="present",
                quality_raw=0,
                has_source_time=False,
                type_id=50 if ioa == 3001 else 13,
            )
        )

    for t in range(0, 540, 2):
        for ioa in (1001, 1002, 1003, 2001):
            add(t, ioa, 1, 40.0 + t % 17 if ioa == 1001 else 1.0)
        if t in (60, 150, 240, 330, 390):
            add(t + 0.1, 1001, 20, 50.0)
            add(t + 0.1, 1006, 20, 80.0)
    add(440.0, 3001, 6, 60.0)
    add(440.1, 1006, 3, 60.0)
    add(440.6, 3001, 7, 60.0)
    return sorted(rows, key=lambda r: r["available_at"])


@pytest.mark.parametrize(
    ("kind", "variant"), [(k, v) for k, variants in CASES.items() for v in variants]
)
def test_supplement(kind: str, variant: str) -> None:
    rows = fixture()
    untouched = json.dumps(rows)
    rounds = {r["record_id"]: i for i, r in enumerate(rows) if r["cot"] == 1}
    out, truth, start, end = transform(rows, 0, kind, variant, rounds)
    assert json.dumps(rows) == untouched
    assert (out, truth, start, end) == transform(rows, 0, kind, variant, rounds)
    assert {r["evidence_track"] for r in truth} == {SUPPLEMENT}
    assert all(set(row) == set(ONLINE) for _, batch in online_batches(out, end) for row in batch)
    if kind == "periodic_gap":
        assert len(truth) == int(variant) and all(r["true_round_id"] is not None for r in truth)
        assert any(r["cot"] == 20 and r["available_at"] > start for r in out)
    elif kind == "late":
        assert truth[0]["derived_at"] - truth[0]["original_at"] == int(float(variant) * 2 * NS)
    elif "replay" in kind:
        refs = {r["record_id"]: r for r in rows}
        assert all(refs[c["source_history"]]["available_at"] < start for c in truth)
        assert len({r["ioa"] for r in truth}) == (1 if kind == "point_replay" else 5)
    elif kind == "fdia":
        assert all(0 <= c["derived_value"] <= 100 and c["ioa"] == 1001 for c in truth)
    elif kind == "overlap":
        tx = transactions(out)
        assert [r["stage"] for r in tx] == ["sent", "sent", "feedback", "confirmed", "confirmed"]
        assert len(tx[2]["candidate_ids"]) == (2 if variant == "same" else 1)
        assert tx[0]["ack_deadline"] == 443 * NS
    elif kind == "feedback":
        assert bool(alerts(out, [], "PV01", start, end)) == (variant == "missing")
    else:
        assert all(r["ioa"] == 1001 for r in truth)
        assert transactions(rows) == transactions(out)


def test_transaction_visibility_and_epoch() -> None:
    rows = fixture()
    tx = transactions(rows)
    assert transactions([r for r in rows if r["available_at"] < 441 * NS]) == tx
    assert [r["version"] for r in tx] == [1, 2, 3]
    assert tx[0]["ack_deadline"] == tx[-1]["ack_deadline"]
    for row in rows:
        if row["cot"] == 7:
            row["session_id"] = "PV01.2"
    assert transactions(rows)[-1]["candidate_ids"] == []
    assert not {
        "evidence_track",
        "transaction_id",
        "true_round_id",
        "g_k_mono_ns",
        "p_avail_kw",
    } & set(ONLINE)


@pytest.mark.parametrize("name", NEGATIVES)
def test_hard_negative(name: str) -> None:
    rows = fixture()
    context = []
    start, end = 440, 459
    if name == "maintenance":
        rows = [r for r in rows if not 180 * NS <= r["available_at"] < 205 * NS]
        context = [
            dict(
                station_id="PV01",
                event_type="master_maintenance_plan",
                available_at=1,
                window_start_utc_ns=180 * NS,
                window_end_utc_ns=205 * NS,
            )
        ]
        start, end = 180, 220
    elif name == "negative_ack":
        rows = [
            dict(r, negative_confirm=True) if r["cot"] == 7 else r for r in rows if r["cot"] != 3
        ]
    elif name == "cloud_passage":
        start, end = 10, 410
    elif name == "early_feedback":
        assert transactions(rows)[1]["stage"] == "feedback"
    assert not alerts(rows, context, "PV01", start * NS, end * NS)


def test_identifiability_boundary() -> None:
    samples = [boundary(p, (2.0, 2.0)) for p in (40, 60, 64, 70, 90)]
    assert [s["gap_kw"] for s in samples] == [0, 0, 4, 10, 20]
    assert [s["deviation"][0] for s in samples] == [False, False, False, True, True]
    for key in ("quality", "settled", "independent"):
        assert not boundary(90, (2.0, 2.0), **{key: False})["deviation"][0]
    assert verdict([])[0] is None
    assert verdict([{"a"}], pruned=True)[0] is None
    assert verdict([{"a"}, {"b"}]) == (True, [], ["a", "b"], "detected_unlocalized")
    assert verdict([{"a", "b"}, {"b"}]) == (True, ["b"], ["a", "b"], "localized_common_set")
    assert verdict([set(), {"a"}])[3] == "normal_compatible"


@pytest.mark.lab
def test_phase2_netem_closure() -> None:
    if not os.getenv("PVCOMM_PHASE2"):
        pytest.skip("requires an acquired and evaluated Phase 2 batch")
    root = Path(os.environ["PVCOMM_PHASE2"])
    report = read(root / "records/summary.json")
    assert set(report) == set(read(PLAN)["sources"])
    for name, r in report.items():
        assert r["passed"] and r["paired"] and r["drops"] == 0
        assert r["matched"] / r["p0"] >= 0.995
        assert r["sites"]["PV03"]["sessions"] >= 2
        assert name == "burst" or all(
            s["active"] and s["periodic"] and s["gi"] for s in r["sites"].values()
        )
        assert name == "burst" or any(c["early"] and c["gi"] for c in r["commands"])
        assert name == "burst" or any(c["rejected"] for c in r["commands"])
        src = root / "raw" / name
        records = root / "records" / name
        frames = read_apdus(src / "raw/pcap/primary.pcap")["apdus"]
        assert (
            len(
                {
                    f["src_port"]
                    for f in frames
                    if f["dst_port"] == 25043 and f["data_hex"] == "680407000000"
                }
            )
            >= 2
        )
        data = load(records / "master_records.parquet")
        assert file_sha256(records / "master_records.parquet") == r["master"]["sha256"]
        assert all(x["available_at"] >= x["wire_at"] for x in data)
        assert (
            not {"true_round_id", "baseline_before", "p_avail_kw", "g_k_mono_ns"} & data[0].keys()
        )
        assert all(x["ioa"] != 1008 for x in data)
        second_session = [x for x in data if x["session_id"] == "PV03.2"]
        assert any(x["cot"] == 20 for x in second_session)
        if name != "burst":
            assert any(x["ioa"] == 3001 and x["cot"] == 7 for x in second_session)
        for cap in read(src / "manifest.json")["captures"]:
            assert file_sha256(src / cap["path"]) == cap["sha256"]
        assert (
            len(load(root / "records" / name / "ground_truth/physical_truth.parquet"))
            == 3 * r["duration_s"]
        )
    assert len({report[n]["source"] for n in ("loss", "cloud", "backlog")}) == 1
    assert any(
        set(c["lost"]) == {"confirmed", "feedback"} and c["periodic"] >= 2
        for c in report["burst"]["commands"]
    )
    assert (
        len(
            {
                file_sha256(root / "records" / n / "ground_truth/physical_truth.parquet")
                for n in ("loss", "cloud", "backlog")
            }
        )
        == 1
    )
    actual = load(root / "records/clear/ground_truth/physical_truth.parquet")
    assert [
        x["p_actual_kw"] for x in actual if x["station_id"] == "PV01" and 440 <= x["second"] <= 442
    ] == [80, 70, 60]
    assert report["loss"]["drift"] and report["backlog"]["cross_round"]
    assert any(c["lost"] for c in report["control"]["commands"])
    assert any(c["periodic"] and c["ack_s"] > 3 for c in report["control"]["commands"])
    diag = read(root / "supplements/diagnostic.json")
    assert {r["kind"] for r in diag[SUPPLEMENT]} == set(CASES)
    assert {r["kind"] for r in diag[REAL] if r["negative"]} == set(NEGATIVES)
    assert not set(CASES) & {r["kind"] for r in diag[REAL]}
