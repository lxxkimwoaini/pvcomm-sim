"""Lossless transport fixtures, never research simulation data."""

import hashlib
import json
import runpy
import tarfile
from pathlib import Path

import pytest


def test_archive_relocation_preserves_original_evidence(tmp_path: Path) -> None:
    pack = runpy.run_path("scripts/transfer_valid_runs.py")["pack"]
    run = tmp_path / "original"
    run.mkdir()
    (run / "primary.pcap").write_bytes(b"explicit unit fixture only\x00\xff")
    dev, plan = tmp_path / "dev", tmp_path / "plan"
    dev.mkdir()
    plan.mkdir()
    (dev / "release.json").write_text('{"fixture":true}')
    inventory = tmp_path / "inventory.json"
    record = dict(run_id="run_fixture", path=str(run), eligible=True, site_count=3)
    inventory.write_text(json.dumps(dict(records=[record])))
    archive = tmp_path / "evidence.tar.gz"
    result = pack(inventory, dev, plan, archive)
    assert result["run_relocations"] == {"run_fixture": "runs/run_fixture"}
    with tarfile.open(archive) as source:
        for name, item in result["files"].items():
            payload = source.extractfile(name)
            assert payload
            assert hashlib.sha256(payload.read()).hexdigest() == item["sha256"]
    assert (run / "primary.pcap").read_bytes() == b"explicit unit fixture only\x00\xff"
    with pytest.raises(FileExistsError):
        pack(inventory, dev, plan, archive)
    inventory.write_text(json.dumps(dict(records=[record, record])))
    with pytest.raises(ValueError, match="duplicate"):
        pack(inventory, dev, plan, tmp_path / "invalid.tar.gz")
