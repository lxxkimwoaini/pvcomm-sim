"""离线反馈采样对齐；不向在线特征或主站提供物理真值。"""

import struct
from collections.abc import Sequence
from typing import Any

from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.storage.evidence_index import EvidenceRows


def sampled_power_state(
    states: Sequence[dict[str, Any]],
    observation: dict[str, Any],
    station: str,
    run_id: str,
    not_before: int,
    target: float,
    *,
    objects: Sequence[dict[str, Any]] | None = None,
    sends: Sequence[dict[str, Any]] | None = None,
    common_address: int | None = None,
    address: str | None = None,
) -> dict[str, Any] | None:
    """以 IEC 104 单精度原值定位已发生的物理采样，不按接收时刻取新云影真值。

    无设备时标的遥测只能用原始采样账本核销。必须精确匹配 float32，
    多个候选的可执行功率不一致时保留不确定；0.1 kW 仅用于后续业务裁决。
    """
    if observation.get("quality_valid") is not True or observation.get("value") is None:
        return None
    received = observation["ts_mono_ns"]
    if objects is not None or sends is not None:
        if objects is None or sends is None:
            return None
        wire_rows = (
            objects.protocol_window(
                run_id,
                13,
                observation["available_at"] - (received - not_before),
                observation["available_at"] + 1,
            )
            if isinstance(objects, EvidenceRows)
            else objects
        )
        primary = [
            row
            for row in wire_rows
            if row.get("type_id") == 13
            and row.get("ca") == common_address
            and row.get("src_ip") == address
            and row.get("ioa") == 1001
            and row.get("quality_raw") == 0
            and not row.get("test_flag")
            and row.get("value_num") is not None
            and row["available_at"] <= observation["available_at"]
            and struct.pack("<f", row["value_num"]) == struct.pack("<f", observation["value"])
        ]
        if not primary:
            return None
        wire = max(primary, key=lambda row: row["available_at"])
        callbacks = (
            sends.for_station(station, include_context=False).time_window(
                run_id, "ts_mono_ns", not_before, received + 1
            )
            if isinstance(sends, EvidenceRows)
            else sends
        )
        matched = []
        for callback in callbacks:
            if (
                callback.get("direction") != "rtu_send"
                or callback.get("station_id") != station
                or not not_before <= callback["ts_mono_ns"] <= received
                or callback["ts_event_utc_ns"] > wire["available_at"]
            ):
                continue
            payload = bytes.fromhex(callback["data_hex"])
            while len(payload) >= 6 and payload[0] == 0x68 and len(payload) >= payload[1] + 2:
                frame, payload = payload[: payload[1] + 2], payload[payload[1] + 2 :]
                if (
                    len(frame) == 20
                    and frame[2] & 1 == 0
                    and frame[6:8] == bytes((13, 1))
                    and int.from_bytes(frame[2:4], "little") >> 1 == wire.get("send_seq")
                    and int.from_bytes(frame[10:12], "little") == common_address
                    and frame[8] & 0x3F == wire.get("cot")
                    and int.from_bytes(frame[12:15], "little") == 1001
                    and frame[15:19] == struct.pack("<f", observation["value"])
                ):
                    matched.append(callback)
        if len(matched) != 1:
            return None
        # 先核销同一站点、序号、IOA、原始值的实际发送，再定位它之前的采样。
        received = matched[0]["ts_mono_ns"]
    rows = (
        states.for_station(station, include_context=False).time_window(
            run_id, "model_mono_ns", not_before, received + 1
        )
        if isinstance(states, EvidenceRows)
        else states
    )
    encoded = struct.pack("<f", observation["value"])
    matches = [
        state
        for state in rows
        if state.get("station_id") == station
        and state.get("run_id") == run_id
        and state.get("source") in POWER_STATE_SOURCES
        and not_before <= state["model_mono_ns"] <= received
        and state.get("p_actual_kw") is not None
        and struct.pack("<f", state["p_actual_kw"]) == encoded
    ]
    if (
        not matches
        or len({struct.pack("<f", min(target, state["p_avail_kw"])) for state in matches}) != 1
    ):
        return None
    return max(matches, key=lambda state: state["model_mono_ns"])
