"""Synthetic text only; native strace/c104 validation is a separate server check."""

import hashlib
from pathlib import Path
from typing import Any

import pytest
from test_socket_audit import fixture, manifest_fixture
from test_v20_production import helper

from pvcomm.capture.socket_audit import BOUNDED_VERSION, SocketAudit
from pvcomm.qc.socket_audit import read_socket_calls, resolve_test_attempts, socket_call_window


def bounded_fixture(root: Path, extra: str = "") -> dict[str, Any]:
    manifest = manifest_fixture(root)
    audit = manifest["socket_audit"]
    audit.update(
        version=BOUNDED_VERSION,
        profile="testfr_prefix_v1",
        payload_limit_bytes=6,
        payload_semantics="prefix_only_full_payload_in_P0_P1",
    )
    path = root / audit["files"][0]["path"]
    text = path.read_text()
    path.write_text(extra + text, encoding="utf-8")
    audit["files"][0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return manifest


def send(payload: str, size: int) -> str:
    return (
        "11.000000 sendto(8<TCP:[10.204.1.1:12345->10.204.1.2:2404]>, "
        f"{payload}, {size}, MSG_DONTWAIT|MSG_NOSIGNAL, NULL, 0) = {size}\n"
    )


def test_incomplete_prefix_never_masquerades_as_testfr(tmp_path: Path) -> None:
    prefix = '"\\x68\\x04\\x43\\x00\\x00\\x00"...'
    manifest = bounded_fixture(tmp_path, send(prefix, 240))
    calls = read_socket_calls(tmp_path, manifest)
    assert calls[0]["data_hex"] is None
    assert calls[0]["payload_prefix_hex"] == "680443000000"
    assert calls[0]["payload_complete"] is False and calls[0]["size"] == 240
    extras, _ = fixture()
    proof = resolve_test_attempts(extras, calls, {"PV01": "10.204.1.2"}, 10 * 10**9, 14 * 10**9)
    assert proof["passed"] and proof["count"] == 1
    assert proof["resolved"][0]["send"]["size"] == 6
    assert socket_call_window(tmp_path, manifest, 11 * 10**9, 12 * 10**9) == (calls[:1], 4)


@pytest.mark.parametrize(
    "payload,size",
    [
        ('"\\x68\\x04"...', 240),
        ('"\\x68\\x04\\x43\\x00\\x00\\x00"', 240),
        ('"\\x68\\x04\\x43\\x00\\x00\\x00"...', 6),
        ('"\\x68\\x04\\x43\\x00\\x00\\x00\\x00"...', 240),
    ],
)
def test_wrong_prefix_length_or_truncation_rejected(
    tmp_path: Path, payload: str, size: int
) -> None:
    manifest = bounded_fixture(tmp_path, send(payload, size))
    with pytest.raises(ValueError, match="prefix|truncation"):
        read_socket_calls(tmp_path, manifest)


@pytest.mark.parametrize("payload,size", [('""', 0), ('"\\x68"', 1)])
def test_complete_short_and_empty_sends_are_not_testfr(
    tmp_path: Path, payload: str, size: int
) -> None:
    calls = read_socket_calls(tmp_path, bounded_fixture(tmp_path, send(payload, size)))
    assert calls[0]["payload_complete"] is True and calls[0]["size"] == size


def test_compact_evidence_retains_strict_inventory_tail_and_bounded_line(tmp_path: Path) -> None:
    manifest = bounded_fixture(tmp_path)
    manifest["socket_audit"]["payload_limit_bytes"] = 7
    with pytest.raises(ValueError, match="contract"):
        read_socket_calls(tmp_path, manifest)
    manifest["socket_audit"]["payload_limit_bytes"] = 6
    path = tmp_path / manifest["socket_audit"]["files"][0]["path"]
    path.write_text("x" * 4097 + "\n")
    manifest["socket_audit"]["files"][0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="bound"):
        read_socket_calls(tmp_path, manifest)


def test_explicit_bounded_command_and_manifest_keep_legacy_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("pvcomm.capture.socket_audit.shutil.which", lambda _: "/usr/bin/strace")
    monkeypatch.setattr(
        "pvcomm.capture.socket_audit.subprocess.check_output", lambda *a, **k: "unit_fixture\n"
    )
    audit = SocketAudit(tmp_path / "bounded", profile="testfr_prefix_v1")
    command = audit.command("master", ["python"])
    assert command[command.index("-s") + 1] == "6"
    audit.workers["master"] = {"worker_pid": 100, "tracer_pid": 999999999}
    (audit.directory / "master.100").write_text("13.000000 +++ exited with 0 +++\n")
    report = audit.finish()
    assert report["version"] == BOUNDED_VERSION and report["payload_limit_bytes"] == 6
    legacy = SocketAudit(tmp_path / "legacy").command("master", ["python"])
    assert legacy[legacy.index("-s") + 1] == "65535"


def test_projection_retains_all_calls_and_does_not_overwrite_source(tmp_path: Path) -> None:
    review = helper("v11_socket_prefix_review")
    manifest = manifest_fixture(tmp_path / "source")
    source = tmp_path / "source" / manifest["socket_audit"]["files"][0]["path"]
    original = source.read_bytes()
    destination = tmp_path / "prefix"
    review.project_trace(source, destination)
    assert source.read_bytes() == original
    assert destination.read_text() == source.read_text()
    with pytest.raises(FileExistsError):
        review.project_trace(source, destination)


def test_wire_comparison_checks_bytes_across_syscall_and_apdu_boundaries() -> None:
    compare = helper("v11_socket_prefix_development").compare_wire
    _, calls = fixture()
    wire = [
        dict(src_ip="10.204.1.1", src_port=12345, dst_ip="10.204.1.2", dst_port=2404, data_hex=data)
        for data in ("680443000000", "680443000000")
    ]
    call = dict(calls[0], payload_prefix_hex="680443000000", size=12, returned=12)
    assert compare([call], wire, "master")["passed"]
    partial = dict(call, payload_prefix_hex="680443", size=3, returned=3)
    remaining = dict(call, payload_prefix_hex="000000680443", size=9, returned=9)
    assert compare([partial, remaining], wire, "master")["passed"]
    assert not compare([call], wire[:1], "master")["passed"]
    assert not compare([call], wire + wire, "master")["passed"]
    assert not compare([dict(call, payload_prefix_hex="ffffffffffff")], wire, "master")["passed"]


def test_live_plan_is_development_and_keeps_occupied_weather(tmp_path: Path) -> None:
    plan = helper("v11_socket_prefix_development").build_plan(tmp_path, "unit_prefix_plan")
    assert plan.purpose == "longrun_development" and plan.dataset == "engineering"
    assert (
        plan.background.simulation.weather.source_start.isoformat() == "2024-06-14T03:00:00+00:00"
    )
    assert len(plan.background.maintenance_windows) == 2 and len(plan.events) == 0
