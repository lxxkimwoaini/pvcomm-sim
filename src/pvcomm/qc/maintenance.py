"""Independent authorized maintenance evidence, separate from service labels."""

from typing import Any

from pvcomm.config.scenes import ScenarioConfig
from pvcomm.domain.power import POWER_STATE_SOURCES
from pvcomm.qc.schedule_index import (
    Rows,
    event_rows,
    physical_rows,
    protocol_rows,
    station_rows,
    window_rows,
)


def audit_maintenance(
    scenario: ScenarioConfig,
    manifest: dict[str, Any],
    master: Rows,
    terminal: Rows,
    objects: Rows,
    states: Rows,
) -> dict[str, Any]:
    start = manifest["scene_clock"]["start_utc_ns"]
    result = {}
    multiple = scenario.schema_version == "0.4-scenario.3"
    stations = {s.station_id: s for s in scenario.simulation.protocol.stations}
    for event in scenario.expanded_maintenance():
        if not event.planned:
            continue
        begin = start + event.start_s * 10**9
        end = begin + event.duration_s * 10**9
        deadline = end + 15 * 10**9
        next_begin = min(
            (
                start + other.start_s * 10**9
                for other in scenario.expanded_maintenance()
                if other.station_id == event.station_id and other.start_s > event.start_s
            ),
            default=2**63 - 1,
        )
        own = station_rows(master, event.station_id)
        plans = [
            r
            for r in event_rows(own, "master_maintenance_plan")
            if (not multiple or r["available_at"] < next_begin)
            and (not multiple or r.get("maintenance_id") == event.maintenance_id)
        ]
        suspended = [
            r
            for r in event_rows(terminal, "terminal_suspended")
            if r.get("station_id") == event.station_id
            and r["event_type"] == "terminal_suspended"
            and (not multiple or r.get("maintenance_id") == event.maintenance_id)
        ]
        resumed = [
            r
            for r in event_rows(terminal, "terminal_resumed")
            if r.get("station_id") == event.station_id
            and r["event_type"] == "terminal_resumed"
            and (not multiple or r.get("maintenance_id") == event.maintenance_id)
        ]
        closed = [
            r
            for r in event_rows(own, "master_maintenance_connection_closed")
            if r["event_type"] == "master_maintenance_connection_closed"
            and (not multiple or r["available_at"] < next_begin)
            and (not multiple or begin <= r["available_at"] < end)
        ]
        opened = [
            r
            for r in event_rows(own, "master_connection_state")
            if r["event_type"] == "master_connection_state"
            and r["state"] == "OPEN"
            and r["available_at"] >= end
            and (not multiple or r["available_at"] < next_begin)
        ]
        valid_plan = bool(
            len(plans) == 1
            and plans[0]["available_at"] < begin
            and plans[0]["window_start_utc_ns"] == begin
            and plans[0]["window_end_utc_ns"] == end
            and plans[0]["recovery_deadline_s"] == 15
        )
        lifecycle = bool(
            len(suspended) == len(resumed) == len(closed) == 1
            and opened
            and begin <= closed[0]["available_at"] <= suspended[0]["ts_event_utc_ns"] < end
            and resumed[0]["ts_event_utc_ns"] >= end
        )
        site = stations[event.station_id]
        # Wire GI confirms a live protocol session; measurements prove business recovery.
        gi = [
            r
            for r in protocol_rows(objects, 100)
            if r["src_ip"] == site.address
            and r["type_id"] == 100
            and r["cot"] in (7, 10)
            and not r.get("negative_confirm")
            and not r.get("test_flag")
            and r["available_at"] >= end
            and (not multiple or r["available_at"] < next_begin)
        ]
        observations = {}
        for ioa in (1001, 1006):
            seen = (
                r
                for r in window_rows(
                    event_rows(own, "master_observed_point"),
                    end,
                    next_begin if multiple else 2**63 - 1,
                )
                if r["event_type"] == "master_observed_point"
                and r.get("ioa") == ioa
                and r.get("quality_valid") is not False
                and r.get("value") is not None
                and r["available_at"] >= end
                and (not multiple or r["available_at"] < next_begin)
            )
            observations[ioa] = min(seen, key=lambda r: r["available_at"], default=None)
        business_at = (
            max(r["available_at"] for r in observations.values() if r)
            if all(observations.values())
            else None
        )
        times = sorted(
            r["ts_event_utc_ns"]
            for r in physical_rows(states, event.station_id, begin, end)
            if r.get("station_id") == event.station_id
            and r.get("source") in POWER_STATE_SOURCES
            and begin <= r["ts_event_utc_ns"] < end
        )
        gaps = [(b - a) / 1e9 for a, b in zip(times, times[1:], strict=False)]
        physics = bool(
            gaps and times[0] - begin <= 1.5e9 and end - times[-1] <= 1.5e9 and max(gaps) <= 1.5
        )
        protocol_cots = {
            cot: min(r["available_at"] for r in gi if r["cot"] == cot)
            for cot in (7, 10)
            if any(r["cot"] == cot for r in gi)
        }
        identity = f"{event.maintenance_id}:{event.station_id}" if multiple else event.station_id
        result[identity] = dict(
            passed=valid_plan
            and lifecycle
            and physics
            and {7, 10}.issubset({r["cot"] for r in gi}),
            authorized_plan_valid=valid_plan,
            lifecycle_valid=lifecycle,
            maintenance_id=event.maintenance_id,
            station_id=event.station_id,
            planned_interval_utc_ns=[begin, end],
            recovery_deadline_utc_ns=deadline,
            connection_recovered_utc_ns=opened[0]["available_at"] if opened else None,
            protocol_recovered_utc_ns=max(protocol_cots.values())
            if len(protocol_cots) == 2
            else None,
            business_recovered_utc_ns=business_at,
            business_recovered_within_deadline=business_at is not None and business_at <= deadline,
            physical_continuity=dict(
                passed=physics, samples=len(times), maximum_gap_s=max(gaps, default=None)
            ),
            plan_event_refs=[r["event_id"] for r in plans],
            terminal_event_refs=[r["event_id"] for r in [*suspended, *resumed]],
            connection_event_refs=[r["event_id"] for r in [*closed, *opened]],
            protocol_apdu_refs=[r["apdu_id"] for r in gi],
            business_event_refs=[r["event_id"] for r in observations.values() if r],
        )
    by_station = {}
    for station_id in stations:
        entries = [r for r in result.values() if r["station_id"] == station_id]
        if len(entries) == 1:
            by_station[station_id] = entries[0]
        elif entries:
            by_station[station_id] = dict(
                passed=all(r["passed"] for r in entries),
                business_recovered_within_deadline=all(
                    r["business_recovered_within_deadline"] for r in entries
                ),
                event_keys=[k for k, r in result.items() if r["station_id"] == station_id],
            )
    return dict(
        passed=all(r["passed"] for r in result.values()),
        stations=by_station,
        **({"events": result} if multiple else {}),
        scope="authorized_plan_and_recovery_evidence_not_service_labels",
    )
