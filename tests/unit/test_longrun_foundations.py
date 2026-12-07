"""Synthetic long-run regression fixtures; never formal protocol evidence."""

from __future__ import annotations

import copy
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pvcomm.config.normal_scenes import normal_scenario
from pvcomm.config.power import WeatherConfig
from pvcomm.config.scenes import ScenarioConfig, load_scenario
from pvcomm.pipeline.iec104_parser import extract_pdml
from pvcomm.power import runtime
from pvcomm.protocol.c104_runtime import C104StationEndpoint
from pvcomm.protocol.confirmation import Confirmation, ConfirmationTracker
from pvcomm.qc.maintenance import audit_maintenance
from pvcomm.storage.hashing import file_sha256


def scene() -> dict[str, Any]:
    raw = normal_scenario("N01").model_dump(mode="json")
    raw.update(schema_version="0.4-scenario.3", business_schedule=[])
    raw["simulation"]["protocol"].update(duration_s=604_802, warmup_s=2)
    raw["maintenance_windows"] = [
        dict(
            maintenance_id=f"m{i}",
            scope="stations",
            station_ids=["PV01"],
            start_s=100 + i * 100,
            duration_s=30,
        )
        for i in range(2)
    ]
    return raw


def test_repeated_maintenance_uses_disjoint_recovery_and_unique_handshakes() -> None:
    config = ScenarioConfig.model_validate(scene())
    first, second = config.expanded_maintenance()
    assert first.ready_file != second.ready_file
    assert first.resumed_file != second.resumed_file
    raw = scene()
    raw["maintenance_windows"][1]["start_s"] = 144
    with pytest.raises(ValueError, match="maintenance/recovery intervals overlap"):
        ScenarioConfig.model_validate(raw)
    raw["maintenance_windows"][1]["start_s"] = 145
    assert ScenarioConfig.model_validate(raw)


def test_week_plus_startup_and_bounded_large_schedule(tmp_path: Path) -> None:
    raw = scene()
    raw["maintenance_windows"] = []
    raw["business_schedule"] = [
        dict(
            kind="setpoint",
            schedule_id=f"task{i}",
            at_s=100 + 70 * i,
            station_ids=["PV01"],
            targets_kw={"PV01": 20.0},
        )
        for i in range(500)
    ]
    path = tmp_path / "week.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    config = load_scenario(path)
    assert len(config.business_schedule) == 500
    assert config.simulation.protocol.duration_s == 604_802
    old = copy.deepcopy(raw)
    old["schema_version"] = "0.4-scenario.2"
    with pytest.raises(ValueError, match="long schedules require"):
        ScenarioConfig.model_validate(old)
    raw["simulation"]["protocol"]["duration_s"] = 608_401
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)


def test_only_authorized_neighbor_month_is_supported() -> None:
    weather = scene()["simulation"]["weather"]
    weather["source_id"] = "NASA_POWER_Hourly_huixian_20240701_31"
    assert WeatherConfig.model_validate(weather)
    weather["source_id"] = "NASA_POWER_Hourly_huixian_20240801_31"
    with pytest.raises(ValueError):
        WeatherConfig.model_validate(weather)


def test_streaming_pdml_keeps_old_reassembly_dependencies_and_nanoseconds(tmp_path: Path) -> None:
    def packet(number: int, stamp: str, content: str = "") -> str:
        return (
            "<packet><proto><field name='frame.number' show='" + str(number) + "'/>"
            "<field name='frame.time_epoch' show='" + stamp + "'/></proto>" + content + "</packet>"
        )

    # Timestamp steps backwards: available_at must still use the earlier fragment's
    # larger wallclock timestamp; an arrival index is not a clock correction.
    segments = (
        "<proto><field name='tcp.segment' show='1'/></proto>"
        "<proto name='iec60870_104'><field name='iec60870_104.type' show='3'/></proto>"
    )
    raw = (
        "<pdml>"
        + packet(1, "10.000000009")
        + "".join(packet(i, "9.0") for i in range(2, 5001))
        + packet(5001, "9.000000001", segments)
        + "</pdml>"
    ).encode()
    out = tmp_path / "parsed"
    summary = extract_pdml(io.BytesIO(raw), out, "synthetic_stream")
    assert summary["packet_count"] == 5001
    apdu = json.loads((out / "iec104_apdu.jsonl").read_text())
    assert apdu["source_frame_refs"] == [1, 5001]
    assert apdu["available_at"] == 10_000_000_009
    assert not list(out.glob("*.sqlite"))


def test_streaming_hash_avoids_whole_file_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "payload"
    path.write_bytes(b"abc")
    monkeypatch.setattr(Path, "read_bytes", lambda _: pytest.fail("whole-file evidence read"))
    assert file_sha256(path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_linux_latest_ipc_is_bounded_and_full_record_is_atomic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Patch only the runtime module's platform switch; pathlib keeps its host path type.
    class Posix:
        name = "posix"
        getpid = staticmethod(lambda: 42)

    monkeypatch.setattr(runtime, "os", Posix)
    path = tmp_path / "snapshot.jsonl"
    for sequence in range(200):
        runtime.append_snapshot(path, {"seq": sequence})
    assert runtime.read_snapshot(path) == {"seq": 199}
    assert len(path.read_text().splitlines()) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_point_restoration_does_not_reinstall_transport_or_command_callbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: dict[str, int] = {}

    def count(name: str) -> Any:
        def install(callback: Any) -> None:
            calls[name] = calls.get(name, 0) + 1

        return install

    def point(ioa: int) -> Any:
        return SimpleNamespace(
            io_address=ioa,
            on_before_auto_transmit=count(f"auto{ioa}"),
            on_before_read=count(f"read{ioa}"),
            on_receive=count(f"receive{ioa}"),
        )

    endpoint = C104StationEndpoint.__new__(C104StationEndpoint)
    monkeypatch.setattr(
        endpoint,
        "_c104",
        SimpleNamespace(
            Point=object,
            Information=object,
            IncomingMessage=object,
            ResponseState=object,
            Server=object,
        ),
        raising=False,
    )
    for attr, ioa in (
        ("command_point", 3001),
        ("power_point", 1001),
        ("reactive_point", 1002),
        ("voltage_point", 1003),
        ("status_point", 2001),
    ):
        setattr(endpoint, attr, point(ioa))
    endpoint.extra_points = {}
    endpoint.server = SimpleNamespace(
        on_send_raw=count("raw_send"),
        on_receive_raw=count("raw_receive"),
    )
    endpoint._install_callbacks()
    endpoint._install_callbacks(restored_ioas=frozenset({1001}))
    endpoint._install_callbacks(restored_ioas=frozenset({1001}))
    assert calls["receive3001"] == calls["raw_send"] == calls["raw_receive"] == 1
    assert calls["auto1001"] == calls["read1001"] == 3
    assert calls["auto1002"] == 1


def test_late_response_closes_old_transaction_without_changing_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = ConfirmationTracker(resolve_late=True)
    tracker.state("PV01", "OPEN")
    assert tracker.begin("PV01", "old", 1, 20.0, 10, 20) is None
    monkeypatch.setattr("pvcomm.protocol.confirmation.time.monotonic_ns", lambda: 21)
    assert tracker.finish("PV01") == ("confirmation_timeout", None)
    assert tracker.begin("PV01", "new", 1, 20.0, 25, 30) == "session_quarantined"
    wrong = Confirmation(2, 3001, 20.0, True, "wrong")
    assert tracker.observe("PV01", wrong, 22) is None
    late = Confirmation(1, 3001, 20.0, True, "late")
    assert tracker.observe("PV01", late, 23) == "old"
    assert tracker.observe("PV01", late, 24) is None
    assert tracker.begin("PV01", "new", 1, 20.0, 25, 30) is None
    assert tracker.observe("PV01", late, 24) is None
    fresh = Confirmation(1, 3001, 20.0, True, "new_wire_apci")
    assert tracker.observe("PV01", fresh, 26) == "new"
    assert tracker.finish("PV01") == ("accepted", True)


def test_late_response_at_finish_race_and_epoch_change(monkeypatch: pytest.MonkeyPatch) -> None:
    tracker = ConfirmationTracker(resolve_late=True)
    tracker.state("PV01", "OPEN")
    assert tracker.begin("PV01", "old", 1, 20.0, 10, 20) is None
    late = Confirmation(1, 3001, 20.0, True, "late")
    assert tracker.observe("PV01", late, 20) == "old"
    monkeypatch.setattr("pvcomm.protocol.confirmation.time.monotonic_ns", lambda: 21)
    assert tracker.finish("PV01") == ("confirmation_timeout", None)
    assert "PV01" not in tracker.quarantined
    tracker.state("PV01", "CLOSED")
    tracker.state("PV01", "OPEN")
    assert tracker.observe("PV01", late, 25) is None


def test_duplicate_old_response_cannot_confirm_repeated_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = ConfirmationTracker(resolve_late=True)
    tracker.state("PV01", "OPEN")
    assert tracker.begin("PV01", "old", 1, 20.0, 10, 20) is None
    monkeypatch.setattr("pvcomm.protocol.confirmation.time.monotonic_ns", lambda: 21)
    assert tracker.finish("PV01") == ("confirmation_timeout", None)
    old = Confirmation(1, 3001, 20.0, True, "old_wire_apci")
    assert tracker.observe("PV01", old, 22) == "old"
    assert tracker.begin("PV01", "new", 1, 20.0, 25, 30) is None
    assert tracker.observe("PV01", old, 26) is None
    fresh = Confirmation(1, 3001, 20.0, True, "new_wire_apci")
    assert tracker.observe("PV01", fresh, 31) is None
    assert tracker.finish("PV01") == ("ambiguous_confirmation", None)
    assert tracker.begin("PV01", "third", 1, 20.0, 40, 50) == "session_quarantined"
    tracker.state("PV01", "CLOSED")
    tracker.state("PV01", "OPEN")
    assert tracker.begin("PV01", "third", 1, 20.0, 40, 50) is None
    assert tracker.observe("PV01", old, 41) == "third"
    assert tracker.finish("PV01") == ("accepted", True)


def test_repeated_maintenance_qc_cannot_borrow_later_recovery() -> None:
    from pvcomm.domain.power import SPATIAL_STATION_SOURCE

    raw = scene()
    for window in raw["maintenance_windows"]:
        window["duration_s"] = 10
    config = ScenarioConfig.model_validate(raw)
    master: list[dict[str, Any]] = []
    terminal: list[dict[str, Any]] = []
    objects: list[dict[str, Any]] = []
    states: list[dict[str, Any]] = []
    for maintenance in config.expanded_maintenance():
        begin = maintenance.start_s * 10**9
        end = begin + maintenance.duration_s * 10**9

        def row(
            event_type: str,
            stamp: int,
            maintenance_id: str = maintenance.maintenance_id,
            **payload: Any,
        ) -> dict[str, Any]:
            return dict(
                event_id=f"{maintenance_id}-{event_type}-{stamp}",
                event_type=event_type,
                station_id="PV01",
                maintenance_id=maintenance_id,
                ts_event_utc_ns=stamp,
                available_at=stamp,
                **payload,
            )

        master.extend(
            [
                row(
                    "master_maintenance_plan",
                    0,
                    window_start_utc_ns=begin,
                    window_end_utc_ns=end,
                    recovery_deadline_s=15,
                ),
                row("master_maintenance_connection_closed", begin),
                row("master_connection_state", end + 2 * 10**9, state="OPEN"),
            ]
        )
        terminal.extend(
            [
                row("terminal_suspended", begin + 100_000_000),
                row("terminal_resumed", end + 100_000_000),
            ]
        )
        for ioa in (1001, 1006):
            master.append(
                row(
                    "master_observed_point", end + 3 * 10**9, ioa=ioa, value=0.0, quality_valid=True
                )
            )
        for cot in (7, 10):
            objects.append(
                dict(
                    src_ip=config.simulation.protocol.stations[0].address,
                    type_id=100,
                    cot=cot,
                    available_at=end + cot * 100_000_000,
                    apdu_id=f"{maintenance.maintenance_id}-{cot}",
                )
            )
        states.extend(
            dict(
                station_id="PV01",
                source=SPATIAL_STATION_SOURCE,
                ts_event_utc_ns=begin + second * 10**9,
            )
            for second in range(10)
        )
    report = audit_maintenance(
        config, {"scene_clock": {"start_utc_ns": 0}}, master, terminal, objects, states
    )
    assert report["passed"]
    assert len(report["events"]) == 2
    assert len(report["stations"]["PV01"]["event_keys"]) == 2
    objects.pop(1)  # Remove the FIRST recovery GI end; second event must remain independent.
    report = audit_maintenance(
        config, {"scene_clock": {"start_utc_ns": 0}}, master, terminal, objects, states
    )
    assert not report["passed"]
    assert not report["events"]["m0:PV01"]["passed"]
    assert report["events"]["m1:PV01"]["passed"]
