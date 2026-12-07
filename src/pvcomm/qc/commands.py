"""Conservative Oracle audit of serialized IEC 104 commands, never model input.

IEC 104 has no task ID. Each task owns a half-open time interval on its
station/IOA. Ambiguous accept/confirmation/wire evidence fails closed. Feedback
may precede the synchronous transmit() return, but never terminal acceptance.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from pvcomm.storage.evidence_index import EvidenceRows


class _RunTimeIndex:
    """One construction per source; queries retain only a command's time interval."""

    def __init__(self, rows: Iterable[dict[str, Any]], time_key: str) -> None:
        self.source = rows if isinstance(rows, EvidenceRows) else None
        self.time_key = time_key
        self.rows: dict[str | None, list[dict[str, Any]]] = {}
        self.times: dict[str | None, list[int]] = {}
        if self.source is not None:
            return
        for row in rows:
            self.rows.setdefault(row.get("run_id"), []).append(row)
        for run_id, own in self.rows.items():
            own.sort(key=lambda r: r[time_key])
            self.times[run_id] = [r[time_key] for r in own]

    def window(self, run_id: str | None, start: int, end: int) -> list[dict[str, Any]]:
        if self.source is not None:
            return list(self.source.time_window(run_id, self.time_key, start, end))
        times = self.times.get(run_id, [])
        return self.rows.get(run_id, [])[bisect_left(times, start) : bisect_left(times, end)]

    def cutoff(self, run_id: str | None, default: int) -> int:
        if self.source is not None:
            return self.source.time_cutoff(run_id, self.time_key, default)
        times = self.times.get(run_id, [])
        return times[-1] if times else default


def audit_commands(
    master: Sequence[dict[str, Any]],
    terminal: Sequence[dict[str, Any]],
    objects: Sequence[dict[str, Any]],
    station_id: str,
    common_address: int,
    address: str,
    reachable_power: Callable[[float, dict[str, Any]], float | None] | None = None,
) -> list[dict[str, Any]]:
    own = (
        master.for_station(station_id, include_context=False)
        if isinstance(master, EvidenceRows)
        else [r for r in master if r.get("station_id") == station_id]
    )
    commands = sorted(
        own.for_types("master_command_sent")
        if isinstance(own, EvidenceRows)
        else (r for r in own if r["event_type"] == "master_command_sent"),
        key=lambda r: r["ts_mono_ns"],
    )
    ids = Counter(r["task_id"] for r in commands)
    master_index = _RunTimeIndex(own, "ts_mono_ns")
    terminal_index = _RunTimeIndex(
        terminal.for_station(station_id, include_context=False).for_types(
            "terminal_command_accepted", "terminal_command_rejected"
        )
        if isinstance(terminal, EvidenceRows)
        else (
            r
            for r in terminal
            if r.get("station_id") == station_id
            and r["event_type"] in ("terminal_command_accepted", "terminal_command_rejected")
        ),
        "ts_mono_ns",
    )
    wire_index = _RunTimeIndex(
        objects
        if isinstance(objects, EvidenceRows)
        else (r for r in objects if r.get("ca") == common_address and r.get("type_id") == 50),
        "available_at",
    )
    following_commands: dict[int, dict[str, Any]] = {}
    next_by_run_ioa: dict[tuple[str | None, int], dict[str, Any]] = {}
    for i in range(len(commands) - 1, -1, -1):
        command = commands[i]
        key = (command.get("run_id"), command["ioa"])
        if key in next_by_run_ioa:
            following_commands[i] = next_by_run_ioa[key]
        next_by_run_ioa[key] = command
    used: set[str] = set()
    results = []
    for index, command in enumerate(commands):
        start = command.get("sent_mono_ns", command["ts_mono_ns"])
        utc = command.get("sent_utc_ns", command["ts_event_utc_ns"])
        following = following_commands.get(index)
        ack_end = start + command["deadline_ms"] * 1_000_000
        end = start + command.get("execution_deadline_ms", 10000) * 1_000_000
        confirmation_deadline = ack_end
        execution_deadline = end
        if following is not None:
            following_start = following.get("sent_mono_ns", following["ts_mono_ns"])
            ack_end = min(ack_end, following_start)
            end = min(end, following_start)
        utc_ack_end = utc + (ack_end - start)
        target = command["target_kw"]
        run_id = command.get("run_id")
        cutoff = master_index.cutoff(run_id, start)
        own_run = master_index.window(run_id, start, max(end, ack_end))
        terminal_run = terminal_index.window(run_id, start, ack_end)
        objects_run = wire_index.window(run_id, utc, utc_ack_end)

        def same_value(row: dict[str, Any], field: str, target: float = target) -> bool:
            value = row.get(field)
            return isinstance(value, (int, float)) and abs(value - target) <= 0.1

        def unique(rows: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
            if len(rows) != 1 or str(rows[0][key]) in used:
                return None
            used.add(str(rows[0][key]))
            return rows[0]

        response = unique(
            [
                r
                for r in own_run
                if r["event_type"] == "master_command_response"
                and r.get("task_id") == command["task_id"]
                and r.get("ioa") == command["ioa"]
                and r.get("positive_confirmation") is True
                and same_value(r, "target_kw")
                and start <= r["ts_mono_ns"] < ack_end
            ],
            "event_id",
        )
        accept = unique(
            [
                r
                for r in terminal_run
                if r["event_type"] == "terminal_command_accepted"
                and r.get("station_id") == station_id
                and r.get("ioa") == command["ioa"]
                and r.get("common_address") == common_address
                and same_value(r, "target_kw")
                and start <= r["ts_mono_ns"] < ack_end
            ],
            "event_id",
        )
        wire = unique(
            [
                r
                for r in objects_run
                if r.get("ca") == common_address
                and r.get("ioa") == command["ioa"]
                and r.get("type_id") == 50
                and r.get("cot") == 6
                and r.get("dst_ip") == address
                and not r.get("test_flag")
                and same_value(r, "value_num")
                and utc <= r["available_at"] < utc_ack_end
            ],
            "apdu_id",
        )
        ack = unique(
            [
                r
                for r in objects_run
                if wire is not None
                and r.get("flow_id") == wire.get("flow_id")
                and r.get("ca") == common_address
                and r.get("ioa") == command["ioa"]
                and r.get("type_id") == 50
                and r.get("cot") == 7
                and r.get("src_ip") == address
                and not r.get("negative_confirm")
                and not r.get("test_flag")
                and same_value(r, "value_num")
                and wire["available_at"] <= r["available_at"] < utc_ack_end
            ],
            "apdu_id",
        )
        feedback: dict[int, dict[str, Any] | None] = {}
        for ioa in (1006, 1001):
            candidates = sorted(
                (
                    r
                    for r in own_run
                    if accept is not None
                    and r["event_type"] == "master_observed_point"
                    and r.get("quality_valid") is not False
                    and r.get("ioa") == ioa
                    and (
                        same_value(r, "value")
                        if ioa == 1006 or reachable_power is None
                        else (
                            expected := reachable_power(
                                target, {**r, "feedback_not_before_mono_ns": accept["ts_mono_ns"]}
                            )
                        )
                        is not None
                        and abs(r["value"] - expected) <= 0.1
                    )
                    and accept["ts_mono_ns"] <= r["ts_mono_ns"] < end
                    and r["event_id"] not in used
                ),
                key=lambda r: r["ts_mono_ns"],
            )
            feedback[ioa] = candidates[0] if candidates else None
            if candidates:
                used.add(candidates[0]["event_id"])
        negative_responses = [
            r
            for r in own_run
            if r["event_type"] == "master_command_response"
            and r.get("task_id") == command["task_id"]
            and r.get("ioa") == command["ioa"]
            and r.get("positive_confirmation") is False
            and same_value(r, "target_kw")
            and start <= r["ts_mono_ns"] < ack_end
        ]
        rejections = [
            r
            for r in terminal_run
            if r["event_type"] == "terminal_command_rejected"
            and r.get("station_id") == station_id
            and r.get("ioa") == command["ioa"]
            and r.get("common_address") == common_address
            and same_value(r, "target_kw")
            and start <= r["ts_mono_ns"] < ack_end
        ]
        negative_acks = [
            r
            for r in objects_run
            if wire is not None
            and r.get("flow_id") == wire.get("flow_id")
            and r.get("src_ip") == address
            and r.get("ca") == common_address
            and r.get("ioa") == command["ioa"]
            and r.get("type_id") == 50
            and r.get("cot") == 7
            and r.get("negative_confirm") is True
            and not r.get("test_flag")
            and same_value(r, "value_num")
            and wire["available_at"] <= r["available_at"] < utc_ack_end
        ]
        negative_response = unique(negative_responses, "event_id")
        rejection = unique(rejections, "event_id")
        negative_ack = unique(negative_acks, "apdu_id")
        successful = (
            ids[command["task_id"]] == 1
            and all((response, accept, wire, ack, feedback[1006], feedback[1001]))
            and not (negative_responses or rejections or negative_acks)
        )
        rejected = (
            ids[command["task_id"]] == 1
            and not accept
            and not response
            and bool(wire)
            and bool(negative_response and rejection and negative_ack)
        )
        outcome = (
            "accepted_complete"
            if successful
            else "rejected"
            if rejected
            else "feedback_missing"
            if response
            and accept
            and wire
            and ack
            and cutoff >= execution_deadline
            and end == execution_deadline
            else "confirmation_timeout"
            if wire
            and not response
            and not ack
            and not negative_acks
            and not negative_responses
            and cutoff >= confirmation_deadline
            and ack_end == confirmation_deadline
            else "incomplete_or_ambiguous"
        )
        results.append(
            {
                "task_id": command["task_id"],
                "passed": bool(successful),
                "outcome": outcome,
                "transaction_evidence_valid": bool(
                    successful
                    or rejected
                    or outcome in ("feedback_missing", "confirmation_timeout")
                ),
                "command_event": command["event_id"],
                "accept_event": accept["event_id"] if accept else None,
                "response_event": response["event_id"] if response else None,
                "wire_apdu": wire["apdu_id"] if wire else None,
                "wire_ack_apdu": ack["apdu_id"] if ack else None,
                "negative_response_event": negative_response["event_id"]
                if negative_response
                else None,
                "rejection_event": rejection["event_id"] if rejection else None,
                "negative_ack_apdu": negative_ack["apdu_id"] if negative_ack else None,
                "setpoint_feedback_event": feedback[1006]["event_id"] if feedback[1006] else None,
                "power_feedback_event": feedback[1001]["event_id"] if feedback[1001] else None,
                "confirmation_ms": (response["ts_mono_ns"] - start) / 1e6 if response else None,
                "deadline_ms": command["deadline_ms"],
                "execution_end_mono_ns_exclusive": end,
                "confirmation_deadline_mono_ns": confirmation_deadline,
                "execution_deadline_mono_ns": execution_deadline,
                "evidence_observed_until_mono_ns": cutoff,
                "method": "serialized_station_ioa_unique_evidence_half_open_intervals",
            }
        )
    return results
