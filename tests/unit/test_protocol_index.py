"""Generated exact disk counter/FIFO regressions; no real protocol gate evidence."""

import gc
import json
import tracemalloc
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from test_longrun_events import build_run, row, write_json, write_rows

from pvcomm.config.lab import load_v01_config, v01_config_sha256
from pvcomm.domain.power import SPATIAL_STATION_SOURCE
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.qc.protocol_index import ProtocolIndex
from pvcomm.qc.v01 import _iter_raw_messages, _p99, evaluate_run


@pytest.mark.parametrize("size", [0, 1, 17, 1001])
def test_exact_multiplicity_and_percentile_match_in_memory_reference(
    tmp_path: Path, size: int
) -> None:
    evidence = ProtocolIndex(tmp_path, {})
    try:
        left: list[tuple[Any, ...]] = [(i % 7, str(i % 3), None) for i in range(size)]
        right: list[tuple[Any, ...]] = left[3:] + [("extra", 1)] * 2
        for key in left:
            evidence.count("left", key)
        for key in right:
            evidence.count("right", key)
        a, b = Counter(left), Counter(right)
        assert evidence.comparison("left", "right") == dict(
            left=len(left),
            right=len(right),
            matched=sum((a & b).values()),
            missing=sum((a - b).values()),
            extra=sum((b - a).values()),
        )
        delays = [float(i % 31) / 10 for i in range(size)]
        for delay in delays:
            evidence.add_timing(delay)
        assert evidence.timing_summary() == dict(
            samples=size, p99_ms=_p99(delays), max_ms=max(delays, default=None)
        )
    finally:
        evidence.close()
    assert not list(tmp_path.glob(".label-index-*"))


def test_disk_fifo_is_exact_stable_and_preserves_duplicate_callbacks(tmp_path: Path) -> None:
    evidence = ProtocolIndex(tmp_path, {})
    try:
        key = ("PV01", "master_send", "680407000000")
        for mono, utc in [(20, 100), (10, 90), (20, 101)]:
            evidence.add_callback(key, dict(ts_mono_ns=mono, ts_event_utc_ns=utc))
        evidence.add_callback(("PV02", *key[1:]), dict(ts_mono_ns=1, ts_event_utc_ns=80))
        evidence.prepare_callbacks()
        assert [evidence.take_callback(key) for _ in range(4)] == [90, 100, 101, None]
        assert evidence.callback_count() == 1
    finally:
        evidence.close()


def test_raw_callback_split_is_streamed_and_incomplete_frames_rejected() -> None:
    rows = [dict(data_hex="68040700000068040b000000", event_id="original")]
    assert [r["data_hex"] for r in _iter_raw_messages(iter(rows))] == [
        "680407000000",
        "68040b000000",
    ]
    with pytest.raises(ValueError, match="incomplete"):
        list(_iter_raw_messages([dict(data_hex="680407")]))


def test_indexed_sources_stay_lazy_and_equal_model_time_uses_last_original(tmp_path: Path) -> None:
    manifest = build_run(tmp_path)
    manifest["network"] = dict(addresses=["10.0.1.2", "10.0.2.2", "10.0.3.2"])
    write_rows(tmp_path / "parsed/tshark-pdml-v2/iec104_apdu.jsonl", [])
    states: list[dict[str, Any]] = [
        row(
            "physics",
            at,
            identity,
            station_id="PV01",
            source=SPATIAL_STATION_SOURCE,
            model_mono_ns=model,
            p_avail_kw=available,
        )
        for at, model, available, identity in [
            (3, 2, 10, "first"),
            (4, 2, 20, "last"),
            (5, 10, 30, "future"),
        ]
    ]
    write_rows(tmp_path / "truth/electrical_state_fixture.jsonl", states)
    with ProtocolIndex(tmp_path, manifest) as evidence:
        assert evidence.prior_physical("PV01", 1) is None
        assert evidence.prior_physical("PV01", 2) == states[1]
        assert evidence.prior_physical("PV01", 10) == states[2]
        assert len(evidence.captures["primary"]["apdus"]) > 0
    assert not list(tmp_path.glob(".label-index-*"))


def test_counters_and_fifo_do_not_retain_all_python_history(tmp_path: Path) -> None:
    evidence = ProtocolIndex(tmp_path, {})
    gc.collect()
    tracemalloc.start()
    try:
        for i in range(20000):
            evidence.count("many", (i, "unique-key"))
            evidence.add_callback(
                (str(i), "master_send", "680407000000"), dict(ts_mono_ns=i, ts_event_utc_ns=i)
            )
            evidence.add_timing(float(i))
        evidence.prepare_callbacks()
        assert evidence.total("many") == evidence.callback_count() == 20000
        assert evidence.timing_summary()["p99_ms"] == 19799.0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        evidence.close()
    assert peak < 3 * 1024 * 1024


def test_full_generated_protocol_qc_keeps_failures_and_duplicate_id_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = build_run(tmp_path)
    config = json.loads((tmp_path / "power_config.json").read_bytes())
    write_json(tmp_path / "scenario.yaml", config)
    protocol = load_v01_config(tmp_path / "scenario.yaml")
    manifest.update(
        status="completed",
        cleanup_errors=[],
        code_version="fixture",
        code_dirty=False,
        config_sha256=v01_config_sha256(protocol),
        capture_topology="isolated_master_P0_and_RTU_P1",
        network=dict(addresses=[r["address"] for r in config["protocol"]["stations"]]),
    )
    for capture in manifest["captures"]:
        capture.update(exit_code=0, statistics=dict(packets_dropped_by_kernel=0))
    write_json(tmp_path / "manifest.json", manifest)
    rows = read_capture_apdus(tmp_path, manifest["captures"][0])["apdus"]
    write_rows(
        tmp_path / "parsed/tshark-pdml-v2/iec104_apdu.jsonl",
        [dict(r, parse_status="complete") for r in rows],
    )
    lifecycle = [
        row("master_business_started", 0, "begin"),
        row("master_business_finished", 10002, "end"),
    ]
    write_rows(tmp_path / "observed/master_events_fixture.jsonl", lifecycle)
    monkeypatch.setattr(
        "pvcomm.qc.v01.verify_parquet", lambda _: dict(passed=True, synthetic_fixture=True)
    )
    report = evaluate_run(tmp_path)
    checks = report["checks"]
    assert checks["complete_apdu_parse_rate"]["passed"]
    assert checks["complete_apdu_parse_rate"]["evidence"]["matched"] == len(rows)
    assert not checks["business_callback_correspondence"]["passed"]
    assert checks["business_callback_correspondence"]["evidence"]["missing_callbacks"] == len(rows)
    assert checks["event_identity_and_causality"]["passed"]
    assert not report["passed"]
    lifecycle[1]["event_id"] = lifecycle[0]["event_id"]
    write_rows(tmp_path / "observed/master_events_fixture.jsonl", lifecycle)
    repeated = evaluate_run(tmp_path)
    assert not repeated["checks"]["event_identity_and_causality"]["passed"]
    assert not list(tmp_path.glob(".label-index-*"))
