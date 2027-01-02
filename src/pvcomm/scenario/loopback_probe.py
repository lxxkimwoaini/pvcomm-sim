"""Short real Windows c104 capability probe. No production or NetEm admission."""

import importlib
import json
import struct
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from queue import SimpleQueue
from typing import Any, Literal, Self

import yaml
from pydantic import Field, model_validator

from pvcomm.capture.loopback import capture_probe
from pvcomm.config.lab import V01Contract, V01StationConfig
from pvcomm.config.service import UniqueKeyLoader
from pvcomm.protocol.c104_runtime import C104Master, C104StationEndpoint
from pvcomm.protocol.reporting import PointReports, ReportingPolicy, measurement_objects
from pvcomm.qc.pcap import read_apdus
from pvcomm.storage.events import RunRecorder
from pvcomm.storage.hashing import file_sha256


class ProbeConfig(V01Contract):
    schema_version: Literal["2.0-probe.1"]
    station: V01StationConfig
    reporting: ReportingPolicy
    max_inflight: Literal[1, 2]
    interval_s: float = Field(ge=1, le=3)
    first_response_delay_s: float = Field(gt=0, lt=3)
    targets_kw: tuple[float, float]

    @model_validator(mode="after")
    def validate_targets(self) -> Self:
        a, b = self.targets_kw
        if min(a, b) < 0 or max(a, b) > self.station.available_kw or abs(a - b) <= 0.2:
            raise ValueError("probe requires distinct admissible targets")
        return self


def wire_summary(capture: Path, cfg: ProbeConfig) -> dict[str, Any]:
    parsed = read_apdus(capture)
    commands = []
    for order, row in enumerate(parsed["apdus"]):
        if row["frame_type"] != "I" or row["ca"] != cfg.station.common_address:
            continue
        data = bytes.fromhex(row["data_hex"])
        ioa = int.from_bytes(data[12:15], "little")
        incoming = row["src_port"] == cfg.station.port
        if row["type_id"] == 50 and ioa == 3001 and row["cot"] == (7 if incoming else 6):
            kind = "ACT_CON" if incoming else "send"
            if data[8] & 64:
                kind = "negative"
            value = struct.unpack_from("<f", data, 15)[0]
        elif incoming and row["type_id"] == 13 and row["cot"] == 3:
            feedback = [
                v for address, v, q in measurement_objects(data) if address == 1006 and not q
            ]
            if len(feedback) != 1:
                continue
            kind, value = "1006", feedback[0]
        else:
            continue
        commands.append(
            dict(
                order=order,
                packet=row["packet_index"],
                at=row["available_at"],
                kind=kind,
                value=value,
            )
        )
    first, second = cfg.targets_kw

    def find(kind: str, target: float) -> dict[str, Any] | None:
        found = [r for r in commands if r["kind"] == kind and abs(r["value"] - target) < 0.1]
        return found[0] if len(found) == 1 else None

    start, next_send, ack = find("send", first), find("send", second), find("ACT_CON", first)
    interval = (next_send["at"] - start["at"]) / 1e9 if next_send and start else None
    overlap = bool(
        start and next_send and ack and start["order"] < next_send["order"] < ack["order"]
    )
    early = []
    complete = len(commands) == 6 and not parsed["incomplete_byte_count"]
    for target in cfg.targets_kw:
        sent, reply, point = find("send", target), find("ACT_CON", target), find("1006", target)
        if (
            not sent
            or not reply
            or not point
            or sent["order"] >= min(reply["order"], point["order"])
        ):
            complete = False
        elif point["order"] < reply["order"]:
            early.append(target)
    return dict(
        p0=commands,
        packets=parsed["packet_count"],
        complete_apdus=parsed["complete_apdu_count"],
        incomplete_bytes=parsed["incomplete_byte_count"],
        interval_s=interval,
        overlap=overlap,
        both_recovered=complete,
        feedback_first_kw=early,
        wire_overlap_verified=bool(complete and overlap and interval and 1 <= interval <= 3),
    )


def run_probe(config: Path, dest: Path) -> dict[str, Any]:
    cfg = ProbeConfig.model_validate(
        yaml.load(config.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    )
    if version("c104") != "2.2.1":
        raise RuntimeError("probe requires c104==2.2.1")
    dest.mkdir(parents=True, exist_ok=False)
    capture = dest / "primary.pcap"
    truth = dest / "ground_truth"
    truth.mkdir()
    log = RunRecorder(dest, "phase1_probe")
    first_sent = threading.Event()
    rows: list[dict[str, Any]] = []
    station = cfg.station
    reports = PointReports(station.station_id, cfg.reporting, rows.append)
    confirmations: SimpleQueue[tuple[float, Callable[[], None]]] = SimpleQueue()

    def defer_positive(target: float, confirm: Callable[[], None]) -> bool:
        if abs(target - cfg.targets_kw[0]) > 0.1:
            return False
        confirmations.put((time.monotonic() + cfg.first_response_delay_s, confirm))
        return True

    def raw(direction: str, station_id: str, data: bytes) -> None:
        log.record_raw(direction, station_id, data)
        if direction == "master_send" and len(data) == 20 and data[6] == 50:
            first_sent.set()

    origin = time.monotonic()
    endpoint = C104StationEndpoint(
        station,
        "127.0.0.1",
        log.record_event,
        raw,
        defer_positive=defer_positive,
        logical_elapsed=lambda t: t - origin,
        reports=reports,
    )
    master = C104Master(
        "127.0.0.1",
        (station,),
        log.record_event,
        raw,
        managed_lifecycle=True,
        max_inflight=cfg.max_inflight,
    )
    results = []
    errors = []
    try:
        with capture_probe(capture, station.port):
            endpoint.start()
            try:
                master.start()
                try:
                    master.wait_until_open()
                    master.interrogate_all()
                    endpoint.tick()
                    with ThreadPoolExecutor(max_workers=2) as pool:

                        def issue(index: int) -> None:
                            if index:
                                if not first_sent.wait(3):
                                    raise TimeoutError("first command was not transmitted")
                                time.sleep(cfg.interval_s)
                            result = master.send_setpoint(
                                station,
                                cfg.targets_kw[index],
                                f"probe{index}",
                                raise_on_failure=False,
                            )
                            results.append(asdict(result))

                        work = [pool.submit(issue, index) for index in (0, 1)]
                        pending = None
                        while not all(f.done() for f in work):
                            if pending is None and not confirmations.empty():
                                pending = confirmations.get()
                            if pending and time.monotonic() >= pending[0]:
                                pending[1]()
                                pending = None
                            endpoint.tick()
                            time.sleep(0.05)
                        for task in work:
                            try:
                                task.result()
                            except (ValueError, RuntimeError, TimeoutError) as exc:
                                errors.append(str(exc))
                    endpoint.tick()
                finally:
                    master.stop()
            finally:
                endpoint.stop()
    finally:
        log.close()
        if rows:
            pa = importlib.import_module("pyarrow")
            pq = importlib.import_module("pyarrow.parquet")
            pq.write_table(pa.Table.from_pylist(rows), truth / "terminal_baseline_truth.parquet")
    result = dict(
        scope="loopback_capability_only",
        c104=version("c104"),
        config=cfg.model_dump(mode="json"),
        sha256=file_sha256(capture),
        commands=results,
        errors=errors,
        **wire_summary(capture, cfg),
    )
    result["supported"] = bool(
        result["wire_overlap_verified"]
        and not errors
        and len(results) == 2
        and all(r["outcome"] == "accepted" and r["stack_result"] for r in results)
    )
    (dest / "probe.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
