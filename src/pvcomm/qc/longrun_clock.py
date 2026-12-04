"""Read original anchor order and isolate unsupported UTC mappings, without repair."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pvcomm.clock import ClockOrigin
from pvcomm.domain.labels import EvidenceRef
from pvcomm.domain.validity import ValidityMask
from pvcomm.qc.clock import ClockSegment
from pvcomm.storage.hashing import file_sha256
from pvcomm.storage.parquet import iter_jsonl

VERSION = "v11-clock-validity-v1"
TOLERANCE_NS = 100_000_000  # Existing log/PCAP alignment budget, not a new SLA.


def audit_source(
    path: Path,
    root: Path,
    manifest: dict[str, Any],
    stations: tuple[str, ...],
    effective_utc: tuple[int, int],
    effective_mono: tuple[int, int],
    *,
    require_full_coverage: bool,
) -> tuple[dict[str, Any], list[ValidityMask]]:
    """One bounded source row at a time; raw order is never sorted for validation.

    Locally suspect spans include preceding and following anchors. Missing resource
    coverage, unbracketed anchors or reversal cannot establish a local safe envelope.
    The caller must not interpret a clean clock as certification of capture coverage.
    """
    relative = path.relative_to(root).as_posix()
    digest = file_sha256(path)
    reference = EvidenceRef(path=relative, sha256=digest, tier="Oracle", role="retrospective")
    mapping = manifest["clock_origin"]
    origin = ClockOrigin(
        mapping["ts_utc_ns"], mapping["ts_mono_ns"], mapping.get("mapping_uncertainty_ns", 0)
    )
    masks: list[ValidityMask] = []
    pending: tuple[int, int] | None = None
    fatal = set()
    if "mapping_uncertainty_ns" not in mapping:
        fatal.add("unbracketed_clock_origin")
    count, unknown, unbracketed = 0, 0, 0
    first: ClockOrigin | None = None
    previous: ClockOrigin | None = None
    maximum_offset, maximum_change = 0, 0
    first_mono, last_mono = effective_mono
    utc_start, utc_end = effective_utc

    def retain(left: int, right: int, reason: str, *, global_scope: bool = False) -> None:
        left, right = max(utc_start, left), min(utc_end, right)
        if left < right:
            masks.append(
                ValidityMask(
                    mask_id=f"clock:{relative}:{len(masks)}",
                    station_ids=stations,
                    start_utc_ns=left,
                    end_utc_ns=right,
                    status="uncertain",
                    reason=reason,
                    coordinate_basis="requested_effective_interval"
                    if global_scope
                    else "raw_clock_envelope",
                    evidence=(reference,),
                )
            )

    for row in iter_jsonl([path]):
        if row.get("run_id", manifest["run_id"]) != manifest["run_id"]:
            fatal.add("cross_run_clock_source")
        mono = row.get("ts_mono_ns")
        utc = row.get("ts_utc_ns", row.get("ts_event_utc_ns"))
        uncertainty = row.get("clock_uncertainty_ns")
        if type(mono) is not int or type(utc) is not int:
            fatal.add("missing_clock_coordinates")
            continue
        count += 1
        if uncertainty is None:
            unbracketed += 1
            fatal.add("unbracketed_clock_source")
            uncertainty = 0
        if type(uncertainty) is not int or uncertainty < 0:
            fatal.add("invalid_clock_uncertainty")
            continue
        anchor = ClockOrigin(utc, mono, uncertainty)
        offset = abs(utc - origin.utc_ns(mono)) + uncertainty + origin.mapping_uncertainty_ns
        maximum_offset = max(maximum_offset, offset)
        if previous is not None:
            if mono <= previous.ts_mono_ns:
                fatal.add("monotonic_source_not_continuous")
            if utc <= previous.ts_utc_ns:
                # A wall reversal makes raw UTC interval identity ambiguous. Do not
                # hide it by sorting or pretend a unique local envelope is proven.
                fatal.add("raw_utc_reversal_or_duplicate")
            segment = ClockSegment(previous, anchor, TOLERANCE_NS)
            maximum_change = max(maximum_change, abs(segment.offset_change_ns))
            compatible = (
                segment.mapped
                and offset <= TOLERANCE_NS
                and abs(previous.ts_utc_ns - origin.utc_ns(previous.ts_mono_ns))
                + previous.mapping_uncertainty_ns
                + origin.mapping_uncertainty_ns
                <= TOLERANCE_NS
            )
            if not compatible:
                unknown += 1
                left = min(
                    previous.ts_utc_ns - previous.mapping_uncertainty_ns,
                    utc - uncertainty,
                    origin.utc_ns(previous.ts_mono_ns) - origin.mapping_uncertainty_ns,
                    origin.utc_ns(mono) - origin.mapping_uncertainty_ns,
                )
                right = (
                    max(
                        previous.ts_utc_ns + previous.mapping_uncertainty_ns,
                        utc + uncertainty,
                        origin.utc_ns(previous.ts_mono_ns) + origin.mapping_uncertainty_ns,
                        origin.utc_ns(mono) + origin.mapping_uncertainty_ns,
                    )
                    + 1
                )
                pending = (
                    (min(pending[0], left), max(pending[1], right)) if pending else (left, right)
                )
            elif pending is not None:
                retain(*pending, "origin_or_piecewise_clock_mapping_exceeds_existing_budget")
                pending = None
        first = first or anchor
        previous = anchor
    if pending is not None:
        retain(*pending, "origin_or_piecewise_clock_mapping_exceeds_existing_budget")
    if count < 2:
        fatal.add("insufficient_clock_anchors")
    covers = bool(
        first is not None
        and previous is not None
        and first.ts_mono_ns <= first_mono
        and previous.ts_mono_ns >= last_mono
    )
    if require_full_coverage and not covers:
        fatal.add("resource_clock_history_does_not_cover_effective_run")
    if fatal:
        masks.clear()
        retain(utc_start, utc_end, ";".join(sorted(fatal)), global_scope=True)
    return (
        dict(
            path=relative,
            sha256=digest,
            anchors=count,
            unbracketed=unbracketed,
            incompatible_segments=unknown,
            first_mono_ns=first.ts_mono_ns if first else None,
            last_mono_ns=previous.ts_mono_ns if previous else None,
            effective_interval_covered=covers,
            maximum_origin_offset_with_uncertainty_ns=maximum_offset,
            maximum_adjacent_offset_change_ns=maximum_change,
            unbounded_failure_reasons=sorted(fatal),
            passed=not masks and not fatal,
            requires_full_coverage=require_full_coverage,
        ),
        masks,
    )


def clock_source_paths(root: Path) -> Iterator[Path]:
    for pattern in (
        "resources.jsonl",
        "observed/master_events*.jsonl",
        "observed/master_apdu_events*.jsonl",
        "truth/terminal_events*.jsonl",
        "truth/terminal_apdu_events*.jsonl",
        "truth/electrical_state*.jsonl",
    ):
        yield from sorted(root.glob(pattern))


def evaluate_longrun_clock(
    root: Path, manifest: dict[str, Any], protocol: dict[str, Any]
) -> tuple[dict[str, Any], list[ValidityMask]]:
    scene = manifest["scene_clock"]
    mono = tuple(scene["start_mono_ns"] + protocol[k] * 10**9 for k in ("warmup_s", "duration_s"))
    utc = tuple(scene["start_utc_ns"] + protocol[k] * 10**9 for k in ("warmup_s", "duration_s"))
    stations = tuple(s["station_id"] for s in protocol["stations"])
    sources, masks = [], []
    empty_sources = []
    required = {
        "resources.jsonl",
        "observed/master_events_master.jsonl",
        "observed/master_apdu_events_master.jsonl",
        *(
            f"truth/{kind}_rtu{i}.jsonl"
            for i in range(1, len(stations) + 1)
            for kind in ("terminal_events", "terminal_apdu_events", "electrical_state")
        ),
    }
    present = set()
    for path in clock_source_paths(root):
        relative = path.relative_to(root).as_posix()
        if path.stat().st_size == 0:
            empty_sources.append(relative)
            continue  # Recorder creates inactive endpoint files; not an active clock source.
        present.add(relative)
        is_resource = path.name == "resources.jsonl"
        source, invalid = audit_source(
            path,
            root,
            manifest,
            stations,
            (utc[0], utc[1]),
            (mono[0], mono[1]),
            require_full_coverage=is_resource,
        )
        sources.append(source)
        masks.extend(invalid)
    missing = required - present
    if missing:
        masks.append(
            ValidityMask(
                mask_id="clock:required_sources_missing",
                station_ids=stations,
                start_utc_ns=utc[0],
                end_utc_ns=utc[1],
                status="uncertain",
                reason="required_clock_sources_missing:" + ",".join(sorted(missing)),
                coordinate_basis="requested_effective_interval",
                evidence=(
                    EvidenceRef(
                        path="manifest.json",
                        sha256=file_sha256(root / "manifest.json"),
                        tier="Oracle",
                        role="retrospective",
                    ),
                ),
            )
        )
    return dict(
        clock_version=VERSION,
        sources=sources,
        inactive_empty_sources=empty_sources,
        missing_required_sources=sorted(missing),
        passed=bool(sources) and not missing and all(s["passed"] for s in sources),
        tolerance_ns=TOLERANCE_NS,
        raw_times_rewritten=False,
        extrapolation_allowed=False,
        piecewise_correction_applied=False,
        scope="raw_anchor_certification_with_fixed_origin_consumers_fail_closed",
    ), masks
