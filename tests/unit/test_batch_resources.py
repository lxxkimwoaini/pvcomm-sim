"""Synthetic filesystem fixtures validate measurement ownership and accounting."""

from pathlib import Path
from typing import Any

import pytest

from pvcomm.scenario.batch_resources import BatchResources, active_storage, descendants


def test_only_owned_descendants_are_sampled_even_when_threads_spawn(tmp_path: Path) -> None:
    for pid, tid, children in ((10, 10, "20 30"), (20, 21, "40"), (30, 30, "10"), (99, 99, "100")):
        path = tmp_path / str(pid) / "task" / str(tid) / "children"
        path.parent.mkdir(parents=True)
        path.write_text(children)
    assert descendants(10, tmp_path) == [20, 30, 40]


def test_storage_counts_only_active_attempt_and_preserves_sources(tmp_path: Path) -> None:
    directory = tmp_path / "job/attempt_1"
    files = {
        "run/parsed/.parse-a/capture.pdml": 10,
        "run/parsed/.parse-a/tables/x.jsonl": 20,
        "run/.label-index-a/evidence.sqlite": 30,
        "run/raw/pcap/primary.pcap": 40,
    }
    for relative, size in files.items():
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
    state: dict[str, Any] = dict(
        tasks=[
            dict(
                attempts=[
                    dict(status="completed", retained_bytes=1000),
                    dict(status="running", directory="job/attempt_1"),
                ]
            )
        ]
    )
    assert active_storage(tmp_path, state) == dict(
        finalized_retained_bytes=1000,
        active_bytes=100,
        parse_temporary_bytes=30,
        pdml_bytes=10,
        label_index_bytes=30,
    )
    assert all((directory / p).stat().st_size == n for p, n in files.items())
    state["tasks"][0]["attempts"][1]["directory"] = "../escape"
    with pytest.raises(ValueError, match="unsafe"):
        active_storage(tmp_path, state)


def test_sampler_reads_compact_projection_instead_of_large_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    from types import SimpleNamespace
    from typing import cast

    from pvcomm.scenario.resources import ResourceSampler

    output, measurement = tmp_path / "queue", tmp_path / "measurement"
    output.mkdir()
    measurement.mkdir()
    (output / "summary.json").write_text('{"tasks": []}')
    (output / "manifest.json").write_text("not valid JSON; polling must not read this fixture")
    # Linux process samples are replaced only in this explicit bookkeeping unit fixture.
    sampler = object.__new__(BatchResources)
    sampler.output, sampler.measurement = output, measurement
    sampler.sampler = cast(ResourceSampler, SimpleNamespace(sample=lambda _pids: None))
    sampler.samples, sampler.peak = 0, {}
    monkeypatch.setattr("pvcomm.scenario.batch_resources.descendants", lambda _pid: [])
    stamps = iter([100, 200])
    monkeypatch.setattr(
        "pvcomm.scenario.batch_resources.time",
        SimpleNamespace(monotonic_ns=lambda: next(stamps), time_ns=lambda: 1000),
    )
    sampler.sample()
    assert sampler.samples == 1
    record = json.loads((measurement / "storage.jsonl").read_bytes())
    assert record["active_bytes"] == 0 and record["free_bytes"] > 0
    sampler.sample()
    records = [
        json.loads(line) for line in (measurement / "storage.jsonl").read_bytes().splitlines()
    ]
    assert sampler.samples == 2 and len(records) == 2
    assert records[0] == record
    assert records[1]["ts_mono_ns"] > records[0]["ts_mono_ns"]


def test_resource_sampler_retains_prior_samples_and_clock_anchors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    from types import SimpleNamespace

    from pvcomm.clock import ClockOrigin
    from pvcomm.qc.clock import audit_clock_records
    from pvcomm.scenario import resources

    # Synthetic /proc bookkeeping only; the real Linux sampler is checked separately.
    monkeypatch.setattr(resources, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(resources, "os", SimpleNamespace(getpid=lambda: -1))
    clock = iter([10.0, 10.5, 11.0, 12.0, 12.1])
    monkeypatch.setattr(resources, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    origin = ClockOrigin(100_000_000_000, 0, 1)
    anchors = iter(
        ClockOrigin(100_000_000_000 + int(i * 1_000_000_000), int(i * 1_000_000_000), 1)
        for i in (10, 11, 12, 12.1)
    )
    monkeypatch.setattr(resources, "ClockOrigin", SimpleNamespace(capture=lambda: next(anchors)))
    sampler = resources.ResourceSampler(tmp_path, origin)
    for _ in range(4):
        sampler.sample([])
    sampler.sample([], force=True)
    records = [
        json.loads(line) for line in (tmp_path / "resources.jsonl").read_bytes().splitlines()
    ]
    assert len(records) == 4
    assert records[-1]["ts_mono_ns"] == 12_100_000_000
    assert records[0]["cpu_percent_one_core"] is None
    assert records[-1]["cpu_percent_one_core"] == 0.0
    assert audit_clock_records(records, origin)["piecewise_alignment_valid"]
