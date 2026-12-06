"""Generated callbacks and TCP controls only; never real A01 acceptance evidence."""

import copy
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_fault_fragments import sources
from test_socket_audit import fixture
from test_v20_production import helper

from pvcomm.qc.longrun_a01 import (
    account_a01_quality,
    resolve_terminal_attempts,
    resolve_windowed_tests,
    station_telemetry_points,
    unmatched_callbacks,
    windowed_fragments,
)


def window(identity: str = "first", station: str = "PV01", start: int = 10) -> dict[str, Any]:
    return dict(
        fault_event_id=identity,
        station_id=station,
        address="10.204.1.2",
        start_utc_ns=start * 10**9,
        end_utc_ns=(start + 4) * 10**9,
    )


def two_attempts() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    extras, calls = fixture()
    for row in calls:
        row["socket"] = "10.204.1.1:12345->10.204.1.2:2404"
    later = copy.deepcopy(extras[0])
    later.update(event_id="later", ts_event_utc_ns=later["ts_event_utc_ns"] + 20 * 10**9)
    later_calls = copy.deepcopy(calls)
    for row in later_calls:
        row["ts_utc_ns"] += 20 * 10**9
        row["evidence_ref"] += ":later"
        row["socket"] = "10.204.1.1:12400->10.204.1.2:2404"
    return extras + [later], calls + later_calls


def test_repeated_testfr_and_reused_descriptor_stay_with_actual_event() -> None:
    extras, calls = two_attempts()
    result = resolve_windowed_tests(
        iter(extras), calls, {"PV01": "10.204.1.2"}, [window(), window("later", start=30)]
    )
    assert result["passed"] and result["count"] == 2
    assert [r["fault_event_id"] for r in result["resolved"]] == ["first", "later"]
    assert len({r["send"]["evidence_ref"] for r in result["resolved"]}) == 2


@pytest.mark.parametrize(
    "problem", ["station", "boundary", "ambiguous", "repeat", "close", "socket", "I_frame"]
)
def test_cross_event_or_unproven_callbacks_cannot_be_accounted_as_a01(problem: str) -> None:
    extras, calls = two_attempts()
    windows = [window(), window("later", start=30)]
    if problem == "station":
        windows[0]["station_id"] = "PV02"
    elif problem == "boundary":
        windows[0]["end_utc_ns"] = extras[0]["ts_event_utc_ns"]
    elif problem == "ambiguous":
        windows.append(copy.deepcopy(windows[0]))
    elif problem == "repeat":
        extras.insert(1, copy.deepcopy(extras[0]))
    elif problem == "close":
        calls.pop()
    elif problem == "socket":
        calls[1]["socket"] = "10.204.1.1:9999->10.204.1.2:2404"
    else:
        extras[0]["data_hex"] = "680400000000"
    result = resolve_windowed_tests(iter(extras), calls, {"PV01": "10.204.1.2"}, windows)
    assert not result["passed"]


def fragment_setup() -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    fragment, primary = sources()
    checks = dict(
        independent_endpoint_capture_quality=dict(
            passed=False,
            evidence={
                "PV02": dict(incomplete_bytes=0, terminal_callback_match=True),
                "PV01": dict(incomplete_bytes=6, terminal_callback_match=True),
            },
        )
    )
    captures = dict(
        primary=dict(apdus=primary),
        diagnostic_rtu1=dict(incomplete_streams=[fragment], incomplete_byte_count=6),
        diagnostic_rtu2=dict(incomplete_streams=[], incomplete_byte_count=0),
    )
    windows = [
        dict(
            fault_event_id="first",
            station_id="PV01",
            address="10.1.1.2",
            start_utc_ns=10,
            end_utc_ns=20,
        )
    ]
    return dict(data_quality=dict(checks=checks)), captures, windows


def test_s_only_fragment_keeps_original_bytes_and_uses_explicit_station_order() -> None:
    quality, captures, windows = fragment_setup()
    before = copy.deepcopy(captures)
    proof = windowed_fragments(quality, captures, windows, ("PV01", "PV02"))
    assert proof["passed"] and proof["incomplete_bytes_still_retained"]
    assert proof["stations"]["PV01"]["fragments"][0]["candidates"][0]["fault_event_id"] == "first"
    assert captures == before


@pytest.mark.parametrize(
    "problem", ["station", "duplicate", "healthy_callback", "bytes", "I_frame"]
)
def test_fragment_accounting_does_not_borrow_event_or_ignore_other_endpoint_failure(
    problem: str,
) -> None:
    quality, captures, windows = fragment_setup()
    if problem == "station":
        windows[0]["station_id"] = "PV02"
    elif problem == "duplicate":
        windows.append(copy.deepcopy(windows[0]))
    elif problem == "healthy_callback":
        quality["data_quality"]["checks"]["independent_endpoint_capture_quality"]["evidence"][
            "PV02"
        ]["terminal_callback_match"] = False
    elif problem == "bytes":
        captures["diagnostic_rtu1"]["incomplete_byte_count"] = 7
    else:
        captures["diagnostic_rtu1"]["incomplete_streams"][0]["data_hex"] = "680400000000"
    assert not windowed_fragments(quality, captures, windows, ("PV01", "PV02"))["passed"]


def generated_callbacks(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    observed = root / "observed"
    observed.mkdir()
    station = dict(station_id="PV01", address="10.204.1.2")
    (root / "power_config.json").write_text(json.dumps(dict(protocol=dict(stations=[station]))))
    with (observed / "master_apdu_events_master.jsonl").open("w") as stream:
        for index in range(1041):
            stream.write(
                json.dumps(
                    dict(
                        run_id="fixture",
                        event_id=f"raw-{index}",
                        station_id="PV01",
                        direction="master_send",
                        data_hex="680443000000",
                        ts_mono_ns=index,
                        ts_event_utc_ns=index + 1000,
                    )
                )
                + "\n"
            )
    wire = [
        dict(
            src_ip="10.204.1.1", dst_ip="10.204.1.2", data_hex="680443000000", available_at=i + 1000
        )
        for i in range(1040)
    ]
    return dict(run_id="fixture", network=dict(addresses=["10.204.1.2"])), wire


def test_disk_fifo_consumes_equal_bytes_once_over_complete_axis_and_cleans_on_close(
    tmp_path: Path,
) -> None:
    manifest, wire = generated_callbacks(tmp_path)
    remaining = list(unmatched_callbacks(tmp_path, manifest, wire))
    assert [r["event_id"] for r in remaining] == ["raw-1040"]
    assert not list(tmp_path.glob(".a01-callbacks-*"))
    pending = unmatched_callbacks(tmp_path, manifest, [])
    assert next(pending)["event_id"] == "raw-0"
    pending.close()
    assert not list(tmp_path.glob(".a01-callbacks-*"))


def test_cross_run_or_corrupt_raw_callbacks_fail_with_disk_cleanup(tmp_path: Path) -> None:
    manifest, wire = generated_callbacks(tmp_path)
    manifest["run_id"] = "other"
    with pytest.raises(ValueError, match="cross-run"):
        list(unmatched_callbacks(tmp_path, manifest, wire))
    assert not list(tmp_path.glob(".a01-callbacks-*"))


@pytest.mark.parametrize(
    "problem", [None, "receive", "prefix", "length", "socket", "close", "window", "duplicate"]
)
@pytest.mark.parametrize("bounded", [False, True])
def test_terminal_attempt_requires_unique_send_and_exact_disconnected_socket(
    problem: str | None,
    bounded: bool,
) -> None:
    extras, calls = fixture()
    raw = "68128e5b04000d0101000100e903009b5a104000"
    extras[0].update(direction="rtu_send", data_hex=raw)
    for call in calls:
        call.update(role="rtu1", socket="10.204.1.2:2404->10.204.1.1:34400")
    calls[0].update(
        data_hex=None if bounded else raw,
        size=20,
        returned=20,
        payload_complete=not bounded,
        payload_prefix_hex=raw[:12],
    )
    windows = [window()]
    if problem == "receive":
        extras[0]["direction"] = "rtu_receive"
    elif problem == "prefix":
        calls[0].update(data_hex=None, payload_prefix_hex="681200000000")
    elif problem == "length":
        calls[0]["returned"] = 19
    elif problem == "socket":
        calls[1]["socket"] = "10.204.1.2:2404->10.204.1.1:9999"
    elif problem == "close":
        calls.pop()
    elif problem == "window":
        windows[0]["end_utc_ns"] = extras[0]["ts_event_utc_ns"]
    elif problem == "duplicate":
        calls.append(dict(calls[0], evidence_ref="ambiguous"))
    proof = resolve_terminal_attempts(
        iter(extras),
        calls,
        "rtu1",
        "10.204.1.2",
        1,
        windows,
        station_telemetry_points(dict(point_table="pvcomm-v03")),
    )
    assert proof["passed"] is (problem is None)
    if proof["passed"]:
        assert proof["resolved"][0]["identity_basis"] == (
            "unique_header_length_time_socket" if bounded else "full_payload_time_socket"
        )


def test_repeated_terminal_u_frames_match_actual_time_not_fifo(tmp_path: Path) -> None:
    manifest, _ = generated_callbacks(tmp_path)
    (tmp_path / "truth").mkdir()
    rows = [
        dict(
            run_id="fixture",
            event_id=f"u{i}",
            station_id="PV01",
            direction="rtu_send",
            data_hex="680443000000",
            ts_mono_ns=i,
            ts_event_utc_ns=i * 10**9,
        )
        for i in (1, 2, 3)
    ]
    (tmp_path / "truth/terminal_apdu_events_rtu1.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n"
    )
    wire = [
        dict(
            src_ip="10.204.1.2",
            dst_ip="10.204.1.1",
            data_hex="680443000000",
            available_at=i * 10**9,
        )
        for i in (2, 3)
    ]
    assert [
        r["event_id"] for r in unmatched_callbacks(tmp_path, manifest, wire, terminal_number=1)
    ] == ["u1"]


@pytest.mark.parametrize(
    "data",
    [
        "680401001a7e",
        *(
            f"6804{v}000000"
            for v in (
                "07",
                "0b",
                "13",
                "23",
                "43",
                "83",
            )
        ),
    ],
)
@pytest.mark.parametrize("terminal", [False, True])
def test_sent_s_and_all_standard_u_controls_require_exact_socket_evidence(
    data: str,
    terminal: bool,
) -> None:
    extras, calls = fixture()
    extras[0]["data_hex"] = calls[0]["data_hex"] = data
    if terminal:
        extras[0]["direction"] = "rtu_send"
        for call in calls:
            call.update(role="rtu1", socket="10.204.1.2:2404->10.204.1.1:12345")
        proof = resolve_terminal_attempts(
            iter(extras),
            calls,
            "rtu1",
            "10.204.1.2",
            1,
            [window()],
            {},
        )
    else:
        proof = resolve_windowed_tests(iter(extras), calls, {"PV01": "10.204.1.2"}, [window()])
    assert proof["passed"] and proof["count"] == 1


@pytest.mark.parametrize("ioa", [1001, 1002, 1003, 1004, 1005, 1006, 1008, 1009, 1010, 1011, 2001])
@pytest.mark.parametrize("problem", [None, "unconfigured", "wrong_type", "wrong_ca", "command"])
def test_station_point_table_telemetry_keeps_asdu_type_and_common_address_boundary(
    ioa: int,
    problem: str | None,
) -> None:
    points = station_telemetry_points(dict(point_table="pvcomm-v03"))
    kind = 1 if ioa == 2001 else 13
    common_address = 2 if problem == "wrong_ca" else 1
    if problem == "unconfigured":
        points.pop(ioa)
    elif problem == "wrong_type":
        kind = 13 if kind == 1 else 1
    elif problem == "command":
        kind = 50
    payload = b"\x01" if kind == 1 else b"\x00" * 5
    asdu = bytes((kind, 1, 3, 0)) + common_address.to_bytes(2, "little")
    asdu += ioa.to_bytes(3, "little") + payload
    raw = (bytes((0x68, len(asdu) + 4)) + b"\x22\x7e\x24\x00" + asdu).hex()
    extras, calls = fixture()
    extras[0].update(direction="rtu_send", data_hex=raw)
    for call in calls:
        call.update(role="rtu1", socket="10.204.1.2:2404->10.204.1.1:12345")
    calls[0].update(data_hex=raw, size=len(bytes.fromhex(raw)), returned=len(bytes.fromhex(raw)))
    proof = resolve_terminal_attempts(
        iter(extras),
        calls,
        "rtu1",
        "10.204.1.2",
        1,
        [window()],
        points,
    )
    assert proof["passed"] is (problem is None)


@pytest.mark.parametrize("terminal", [False, True])
@pytest.mark.parametrize(
    "problem",
    [
        "socket",
        "fd",
        "EPIPE",
        "ECONNRESET",
        "close_error",
        "window_end",
        "send_error",
        "malformed_s",
        "malformed_u",
        "unknown_u",
        "receive",
        "duplicate",
    ],
)
def test_control_allowlist_never_waives_disconnection_or_exact_frame_proof(
    terminal: bool,
    problem: str,
) -> None:
    extras, calls = fixture()
    raw = "680401001a7e"
    if problem == "malformed_s":
        raw = "680401001b7e"
    elif problem == "malformed_u":
        raw = "680443010000"
    elif problem == "unknown_u":
        raw = "6804c3000000"
    extras[0]["data_hex"] = calls[0]["data_hex"] = raw
    if terminal:
        extras[0]["direction"] = "rtu_send"
        for call in calls:
            call.update(role="rtu1", socket="10.204.1.2:2404->10.204.1.1:12345")
    if problem == "socket":
        calls[1]["socket"] += "other"
    elif problem == "fd":
        calls[1]["fd"] += 1
    elif problem in ("EPIPE", "ECONNRESET"):
        calls[1]["error"] = problem
    elif problem == "close_error":
        calls[2].update(returned=-1, error="EBADF")
    elif problem == "window_end":
        calls[2]["ts_utc_ns"] = 14 * 10**9
    elif problem == "send_error":
        calls[0].update(returned=-1, error="EPIPE")
    elif problem == "receive":
        extras[0]["direction"] = "rtu_receive" if terminal else "master_receive"
    elif problem == "duplicate":
        extras.append(dict(extras[0], event_id="repeat"))
    proof = (
        resolve_terminal_attempts(iter(extras), calls, "rtu1", "10.204.1.2", 1, [window()], {})
        if terminal
        else resolve_windowed_tests(iter(extras), calls, {"PV01": "10.204.1.2"}, [window()])
    )
    assert not proof["passed"]


def test_point_table_does_not_include_oracle_command_or_newer_revision_ioas() -> None:
    old = station_telemetry_points(dict(point_table="pvcomm-v02"))
    assert 1005 in old and 2001 in old and 1009 not in old
    current = station_telemetry_points(dict(point_table="pvcomm-v03"))
    assert {1009, 1010, 1011} <= current.keys()
    assert not {1007, 3001} & current.keys()
    with pytest.raises(ValueError, match="point table"):
        station_telemetry_points(dict(point_table="unknown"))


@pytest.mark.parametrize("delay_ms", [126, 984, 2024])
def test_terminal_i_frames_survive_tcp_queue_delay_and_preserve_fifo(
    tmp_path: Path, delay_ms: int
) -> None:
    manifest, _ = generated_callbacks(tmp_path)
    (tmp_path / "truth").mkdir()
    raw = "680e1400020064010700010000000014"
    rows = [
        dict(
            run_id="fixture",
            event_id=f"i{i}",
            station_id="PV01",
            direction=direction,
            data_hex=raw,
            ts_mono_ns=i,
            ts_event_utc_ns=i * 10**9,
        )
        for i, direction in [(1, "rtu_send"), (2, "rtu_send"), (3, "rtu_receive")]
    ]
    (tmp_path / "truth/terminal_apdu_events_rtu1.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n"
    )
    wire = [
        dict(
            src_ip="10.204.1.2",
            dst_ip="10.204.1.1",
            data_hex=raw,
            available_at=10**9 + delay_ms * 10**6,
        )
    ]
    assert [
        r["event_id"] for r in unmatched_callbacks(tmp_path, manifest, wire, terminal_number=1)
    ] == ["i2", "i3"]
    assert not list(tmp_path.glob(".a01-callbacks-*"))


def test_equal_terminal_bytes_cannot_match_a_different_tcp_session(tmp_path: Path) -> None:
    manifest, _ = generated_callbacks(tmp_path)
    (tmp_path / "truth").mkdir()
    raw = "680e1400020064010700010000000014"
    rows = [
        dict(
            run_id="fixture",
            event_id=f"session{i}",
            station_id="PV01",
            direction="rtu_send",
            data_hex=raw,
            ts_mono_ns=t,
            ts_event_utc_ns=t,
        )
        for i, t in [(1, 10**9), (2, 4 * 10**9)]
    ]
    (tmp_path / "truth/terminal_apdu_events_rtu1.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n"
    )
    states = [
        dict(
            event_type="master_connection_state",
            station_id="PV01",
            state=s,
            ts_event_utc_ns=t * 10**9,
        )
        for t, s in [
            (0, "OPEN_MUTED"),
            (2, "CLOSED_AWAIT_OPEN"),
            (3, "OPEN_MUTED"),
            (5, "OPEN_MUTED"),
        ]
    ]
    (tmp_path / "observed/master_events_master.jsonl").write_text(
        "\n".join(json.dumps(r) for r in states) + "\n"
    )
    wire = [dict(src_ip="10.204.1.2", dst_ip="10.204.1.1", data_hex=raw, available_at=6 * 10**9)]
    assert [
        r["event_id"] for r in unmatched_callbacks(tmp_path, manifest, wire, terminal_number=1)
    ] == ["session1"]


@pytest.mark.parametrize("problem", [None, "proof", "count", "exception", "healthy_callback"])
def test_joint_accounting_retains_strict_result_and_fails_on_incomplete_proof(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str | None
) -> None:
    sites = [
        SimpleNamespace(station_id=s, address=f"10.0.0.{i}")
        for i, s in enumerate(("PV01", "PV02"), 2)
    ]
    captures = {
        name: dict(incomplete_streams=[], incomplete_byte_count=0)
        for name in ("primary", "diagnostic_rtu1", "diagnostic_rtu2")
    }
    fake = SimpleNamespace(
        plan=SimpleNamespace(
            background=SimpleNamespace(
                simulation=SimpleNamespace(protocol=SimpleNamespace(stations=sites))
            )
        ),
        manifest={},
        captures=captures,
        capture_groups={name: i for i, name in enumerate(captures)},
        rows=lambda _: [],
    )

    @contextmanager
    def evidence(_root: Path) -> Iterator[Any]:
        yield fake

    def proof(*_args: Any) -> dict[str, Any]:
        if problem == "exception":
            raise ValueError("generated corrupt trace tail")
        return dict(passed=problem != "proof", count=2 if problem == "count" else 1)

    monkeypatch.setattr("pvcomm.qc.longrun_a01.LongRunEvidence", evidence)
    monkeypatch.setattr("pvcomm.qc.longrun_a01.audit_windowed_socket", proof)
    callback = dict(passed=False, evidence=dict(missing_callbacks=0, extra_callbacks=1))
    quality: dict[str, Any] = dict(
        passed=False,
        qc_version="synthetic",
        run_integrity=dict(passed=True),
        normal_regression=dict(passed=False),
        data_quality=dict(
            passed=False,
            checks=dict(
                business_callback_correspondence=copy.deepcopy(callback),
                independent_endpoint_capture_quality=dict(
                    passed=problem != "healthy_callback",
                    evidence={
                        s.station_id: dict(
                            incomplete_bytes=0,
                            terminal_callback_match=problem != "healthy_callback"
                            or s.station_id != "PV02",
                        )
                        for s in sites
                    },
                ),
            ),
        ),
    )
    layers = dict(
        mechanism_reviews=[
            dict(
                fault_type="A01",
                station_id="PV01",
                fault_event_id="first",
                operations=dict(passed=True),
                communication_effects=dict(verified_blocked_interval_utc_ns=[10, 20]),
            )
        ]
    )
    account_a01_quality(tmp_path, layers, quality)
    assert quality["passed"] is (problem is None)
    assert quality["normal_regression"]["passed"] is False
    actual = quality["data_quality"]["checks"]["business_callback_correspondence"]
    assert actual.get("strict_normal_comparison", actual) == callback


def test_real_development_plan_reserves_recovery_and_ten_minute_gap(tmp_path: Path) -> None:
    plan = helper("v11_a01_development").build_plan(tmp_path, "generated_plan_only")
    assert plan.effective_duration_s == 960
    assert plan.background.simulation.protocol.duration_s == 962
    assert plan.socket_audit_profile == "testfr_prefix_v1"
    assert plan.events[1].reserved_start_s - plan.events[0].reserved_end_s >= 600
    assert all(e.fault.duration_s == 60 and e.profile == "coverage" for e in plan.events)
    assert all(e.reserved_end_s + 60 <= 962 for e in plan.events)
    assert len(plan.background.maintenance_windows) == 2
    assert plan.purpose == "longrun_development" and plan.dataset == "engineering"


@pytest.mark.parametrize("change", ["plan", "weather", "code", "dirty"])
def test_development_freeze_detects_changes_before_any_real_lab_operation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    module = helper("v11_a01_development")
    weather = tmp_path / "weather"
    weather.mkdir()
    (weather / "weather.json").write_text("{}")
    (weather / "source.json").write_text("{}")
    identity = dict(code_version="generated_fixture", code_dirty=False)
    monkeypatch.setattr(module, "code_record", lambda: dict(identity))
    monkeypatch.setenv("PVCOMM_ALLOW_LAB", "1")
    path = tmp_path / "plan.json"
    module.freeze(module.build_plan(weather, "generated_fixture"), path)
    if change == "plan":
        path.write_text(path.read_text() + " ")
    elif change == "weather":
        (weather / "weather.json").write_text('{"changed":true}')
    elif change == "code":
        identity["code_version"] = "other"
    else:
        identity["code_dirty"] = True
    with pytest.raises(ValueError, match="freeze identity"):
        module.execute(path, tmp_path / "must_not_exist")
    assert not (tmp_path / "must_not_exist").exists()
