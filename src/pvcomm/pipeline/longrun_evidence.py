"""Offline, disposable indexes for one immutable long run and its independent captures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pvcomm.capture.artifacts import capture_integrity, capture_members
from pvcomm.config.longrun import LongRunConfig, load_longrun
from pvcomm.config.scenes import canonical_hash
from pvcomm.pipeline.iec104_parser import PARSER_VERSION
from pvcomm.pipeline.labels import record_identity
from pvcomm.qc.pcap import read_capture_apdus
from pvcomm.storage.evidence_index import EvidenceIndex, EvidenceRows
from pvcomm.storage.hashing import file_sha256


class LongRunEvidence:
    """Keep original logs by byte location and independent APDUs on temporary disk.

    A capture's complete TCP stream is consumed before querying any local event;
    event windows never restart reassembly or discard prior retransmission evidence.
    This index alone does not certify data quality, labels or production eligibility.
    """

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.manifest = json.loads((root / "manifest.json").read_bytes())
        effective = json.loads((root / "truth/longrun/effective.json").read_bytes())
        self.plan = LongRunConfig.model_validate(effective)
        self.run_id = self.manifest["run_id"]
        contract = self.manifest["longrun_contract"]
        if (
            self.plan.background.simulation.protocol.run_id != self.run_id
            or contract["version"] != self.plan.schema_version
            or contract["scope"] != "Oracle"
            # Hash the actual retained document. New optional defaults must not
            # rewrite the identity of historical evidence when it is read.
            or canonical_hash(effective) != contract["effective_sha256"]
            or file_sha256(root / "truth/longrun/source.yaml") != contract["source_sha256"]
            or file_sha256(root / "truth/longrun/execution.json") != contract["execution_sha256"]
            or load_longrun(root / "truth/longrun/source.yaml") != self.plan
            or json.loads((root / "power_config.json").read_bytes())
            != self.plan.background.simulation.model_dump(mode="json")
        ):
            raise ValueError("long-run source identity or configuration integrity failed")
        self.execution = json.loads((root / "truth/longrun/execution.json").read_bytes())
        self.index = EvidenceIndex(root)
        self.capture_groups: dict[str, int] = {}
        self.captures: dict[str, dict[str, Any]] = {}
        self.hashes: dict[str, str] = {}

    def __enter__(self) -> LongRunEvidence:
        try:
            self._load()
        except BaseException:
            self.index.close()
            raise
        return self

    def __exit__(self, *_args: object) -> None:
        self.index.close()

    def _load(self) -> None:
        for relative in (
            "manifest.json",
            "power_config.json",
            "truth/longrun/effective.json",
            "truth/longrun/source.yaml",
            "truth/longrun/execution.json",
        ):
            self.hashes[relative] = file_sha256(self.root / relative)
        groups = (
            sorted((self.root / "observed").glob("master_events*.jsonl")),
            sorted((self.root / "truth").glob("terminal_events*.jsonl")),
            sorted((self.root / "truth").glob("electrical_state*.jsonl")),
            [self.root / "parsed" / PARSER_VERSION / "iec104_objects.jsonl"],
            sorted((self.root / "truth").glob("terminal_apdu_events*.jsonl")),
        )
        stations = self.plan.background.simulation.protocol.stations
        for group, paths in enumerate(groups):
            if not paths and group != 4:
                raise ValueError("missing long-run evidence group")
            for path in paths:
                relative = path.relative_to(self.root).as_posix()
                self.hashes[relative] = file_sha256(path)
                for row, location in self.index.file_records(path):
                    if row.get("run_id") != self.run_id:
                        raise ValueError("cross-run long-run evidence")
                    station_id = row.get("station_id")
                    if group == 3:
                        station_id = next(
                            (
                                s.station_id
                                for s in stations
                                if s.common_address == row.get("ca")
                                and s.address in (row.get("src_ip"), row.get("dst_ip"))
                            ),
                            None,
                        )
                    self.index.add(
                        record_identity(row),
                        relative,
                        group,
                        station_id,
                        row,
                        location=location,
                    )
        for number, capture in enumerate(self.manifest["captures"], 10):
            name = Path(capture["path"]).stem
            if name in self.capture_groups:
                raise ValueError("duplicate logical capture identity")
            if not capture_integrity(self.root, capture):
                raise ValueError("capture integrity failed")
            for path, digest in capture_members(self.root, capture):
                self.hashes[path.relative_to(self.root).as_posix()] = digest
            self.capture_groups[name] = number
            ordinal = 0

            def retain(
                row: dict[str, Any],
                name: str = name,
                path: str = capture["path"],
                group: int = number,
            ) -> None:
                nonlocal ordinal
                ordinal += 1
                self.index.add(
                    f"capture:{name}:{ordinal}",
                    path,
                    group,
                    None,
                    dict(row, run_id=self.run_id),
                )

            self.captures[name] = read_capture_apdus(self.root, capture, record_sink=retain)
        expected = {"primary", *(f"diagnostic_rtu{i}" for i in range(1, 4))}
        if set(self.capture_groups) != expected:
            raise ValueError("long run lacks the four independent logical captures")
        self.index.freeze()

    def rows(self, group: int) -> EvidenceRows:
        return EvidenceRows(self.index, group)

    def window(self, group: int, start: int, end: int) -> list[dict[str, Any]]:
        return list(self.rows(group).time_window(self.run_id, "available_at", start, end))

    def capture_window(self, start: int, end: int) -> dict[str, dict[str, Any]]:
        return {
            name: {**self.captures[name], "apdus": self.window(group, start, end)}
            for name, group in self.capture_groups.items()
        }
