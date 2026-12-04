"""Synthetic evidence only; no fixture here certifies a real IEC104 experiment."""

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest


def module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, f"scripts/{name}.py")
    assert spec and spec.loader
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_shared_physics_and_preselected_mechanism_windows() -> None:
    generator = module("make_v2_science_configs")
    base = json.loads(Path("configs/trials/correlated-cloud-30m.json").read_text())
    normal = generator.make(base, "normal")
    for kind in ("A02", "A04", "A06"):
        fault = generator.make(base, kind)
        assert fault["background"] == normal
        assert fault["background"]["simulation"]["cloud_field"] == base["cloud_field"]
        assert fault["background"]["simulation"]["devices"] == base["devices"]
        assert (
            fault["background"]["simulation"]["protocol"]["stations"]
            == base["protocol"]["stations"]
        )
    a06 = generator.make(base, "A06")["fault"]
    assert a06["start_s"] <= 600 < a06["start_s"] + a06["duration_s"]
    assert generator.make(base, "A04")["fault"]["duration_s"] == 10


def test_evidence_time_units_and_primary_capture(tmp_path: Path) -> None:
    audit = module("audit_v2_science")
    root, output = tmp_path / "run", tmp_path / "audit"

    def json_file(name: str, value: Any, lines: bool = False) -> None:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "\n".join(json.dumps(r) for r in value) if lines else json.dumps(value),
            encoding="utf-8",
        )

    origin = 10**18
    site = dict(
        station_id="PV01",
        common_address=1,
        address="10.0.0.2",
        capacity_kw=30,
        telemetry_period_s=2,
    )
    json_file(
        "manifest.json",
        dict(run_id="synthetic", status="completed", code_version="fixture", code_dirty=False),
    )
    json_file("power_config.json", dict(protocol=dict(duration_s=20, stations=[site])))
    json_file("scene.json", dict(start_utc_ns=origin, start_mono_ns=100 * 10**9))
    physical = [
        dict(
            station_id="PV01",
            event_type="electrical_state",
            source="pvlib_module_string_v1",
            model_mono_ns=(100 + t) * 10**9,
            p_actual_kw=p,
            p_avail_kw=p,
            ghi_w_m2=500,
            optical_transmittance=0.5,
        )
        for t, p in [(1, 5), (3, 7)]
    ]
    json_file(
        "truth/electrical_state_rtu1.jsonl",
        physical + [dict(station_id="PV01", event_type="electrical_state", source="command")],
        True,
    )
    event = dict(
        station_id="PV01",
        ts_event_utc_ns=origin + 4 * 10**9,
        event_type="terminal_telemetry_report",
        reason="power_deadband",
    )
    json_file("truth/terminal_events_rtu1.jsonl", [event], True)
    point = dict(
        station_id="PV01",
        event_type="master_observed_point",
        ioa=1001,
        available_at=origin + 4 * 10**9 + 20 * 10**6,
        ts_event_utc_ns=origin + 4 * 10**9,
        quality_valid=True,
        value=7,
        cot="SPONTANEOUS",
    )
    json_file("observed/master_events_master.jsonl", [point], True)
    folder = "parsed/tshark-pdml-v2/"
    packet = dict(capture_id="primary", ts_capture_utc_ns=origin, packet_len=80)
    json_file(folder + "packets.jsonl", [packet, dict(packet, capture_id="diagnostic_rtu1")], True)
    json_file(
        folder + "iec104_apdu.jsonl",
        [dict(capture_id="primary", type_id=13, frame_type="I", cot=3)],
        True,
    )
    json_file(
        folder + "iec104_objects.jsonl",
        [
            dict(
                capture_id="primary",
                type_id=13,
                ca=1,
                ioa=1001,
                src_ip="10.0.0.2",
                quality_raw="0x00",
            )
        ],
        True,
    )
    result = audit.build_audit(root, output)
    assert result["stations"]["PV01"]["power_rate_kw_s"]["mean"] == 1
    assert result["stations"]["PV01"]["telemetry_reason_counts"] == {"power_deadband": 1}
    assert result["traffic"]["primary_packets"] == 1
    assert result["stations"]["PV01"]["ioa"]["1001"]["unknown_seconds"] == 5
    assert float(
        (output / "active-report-relations.csv").read_text().splitlines()[1].split(",")[4]
    ) == pytest.approx(0.02)
    with pytest.raises(ValueError, match="outside"):
        audit.build_audit(root, root / "new-audit")
    json_file("observed/master_events_master.jsonl", "broken")
    with pytest.raises(ValueError, match="non-object"):
        audit.build_audit(root, output)


def test_corrupt_evidence_fails_closed(tmp_path: Path) -> None:
    audit = module("audit_v2_science")
    path = tmp_path / "bad.jsonl"
    path.write_text('{"valid":1}\n{"partial":')
    with pytest.raises(ValueError, match="malformed evidence"):
        list(audit.rows([path]))
