"""Phase 3 server driver. Run from a clean checkout, never as host root."""

import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pvcomm.experiments.formal import derive
from pvcomm.experiments.phase2 import alerts
from pvcomm.pipeline.formal import A, B, quality
from pvcomm.pipeline.phase2 import NS, load
from pvcomm.power.oahu_groups import GROUPS
from pvcomm.scenario.formal import (
    FORMAL,
    PHYSICAL,
    Task,
    capture,
    freeze_driver,
    matrix,
    policy,
)
from pvcomm.scenario.phase2 import PLAN, publish, read
from pvcomm.storage.hashing import file_sha256

Row = dict[str, Any]
GIB = 1024**3
SCRIPT = Path(__file__).resolve()


def utc() -> str:
    return datetime.now(UTC).isoformat()


def record(root: Path, **status: Any) -> None:
    state = dict(at=utc(), pid=os.getpid(), **status)
    publish(root / "status.json", state)
    print(json.dumps(state), flush=True)


def checksums(folder: Path) -> str:
    lines = []
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError("symbolic link in release")
        if path.is_file() and path != folder / "SHA256SUMS":
            lines.append(f"{file_sha256(path)}  {path.relative_to(folder).as_posix()}\n")
    if not lines:
        raise ValueError("empty evidence directory")
    return "".join(lines)


def verify(folder: Path) -> str:
    manifest = folder / "SHA256SUMS"
    if manifest.read_text() != checksums(folder):
        raise ValueError("published evidence changed")
    return file_sha256(manifest)


def seal(folder: Path) -> None:
    for path in sorted(folder.rglob("*"), reverse=True):
        path.chmod(0o500 if path.is_dir() else 0o400)
    folder.chmod(0o500)


def commit_folder(pending: Path, dest: Path, *, readonly: bool) -> str:
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    manifest = pending / "SHA256SUMS"
    with manifest.open("x") as out:
        out.write(checksums(pending))
        out.flush()
        os.fsync(out.fileno())
    digest = verify(pending)
    if readonly:
        seal(pending)
    pending.rename(dest)
    if os.name == "nt":
        return digest
    fd = os.open(dest.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return digest


def memory(pid: int) -> int:
    # Descendants of this exact worker only. Never scan another user's processes.
    base = Path("/proc") / str(pid)
    try:
        kb = next(
            (
                int(s.split()[1])
                for s in (base / "status").read_text().splitlines()
                if s.startswith("VmRSS:")
            ),
            0,
        )
        children: set[int] = set()
        for t in (base / "task").iterdir():
            try:
                children.update(map(int, (t / "children").read_text().split()))
            except (FileNotFoundError, ProcessLookupError):
                continue
        return kb * 1024 + sum(memory(child) for child in children)
    except (FileNotFoundError, ProcessLookupError):
        return 0


def disk(folder: Path) -> int:
    size = 0
    for path in folder.rglob("*"):
        try:
            if path.is_file():
                size += path.stat().st_size
        except FileNotFoundError:
            continue
    return size


def preflight(root: Path, remaining_hours: float) -> None:
    available = next(
        int(v.split()[1]) * 1024
        for v in Path("/proc/meminfo").read_text().splitlines()
        if v.startswith("MemAvailable:")
    )
    if (
        available < 16 * GIB
        or shutil.disk_usage(root).free < (20 + 15 + 5 + 0.56 * remaining_hours) * GIB
    ):
        raise RuntimeError("insufficient memory or disk reserve")


def target(root: Path, t: Task) -> Path:
    if t.branch in ("gate", "stress"):
        return root / "engineering" / t.key
    return root / A / t.split / t.key


def worker(job: Path) -> None:
    task = Task.model_validate_json((job / "task.json").read_bytes())
    capture(job, job / "drivers")
    if subprocess.check_output(["ip", "netns", "list"]).strip():
        raise RuntimeError("unreleased namespace")
    (job / "capture_complete").touch()
    qc = quality(job, task)
    publish(job / "joint.json", qc)


def run_one(root: Path, t: Task, driver: Path, parallel: int, lock: int) -> Row:
    final = target(root, t)
    if final.exists():
        verify(final)
        return read(final / "joint.json")
    attempts = root / "attempts"
    if len(list(attempts.glob(t.key + ".*/FAILED"))) >= 2:
        raise RuntimeError("two failed attempts, operator review required")
    job = Path(tempfile.mkdtemp(dir=attempts, prefix=t.key + "."))
    publish(job / "task.json", t.model_dump(mode="json"))
    shutil.copytree(driver, job / "drivers")
    tmp = job / "spool"
    tmp.mkdir()
    command = [
        "sh",
        "scripts/run_userns_lab.sh",
        sys.executable,
        "-u",
        str(SCRIPT),
        "--worker",
        str(job),
    ]
    start = time.monotonic()
    samples = []
    with (job / "run.log").open("x") as log, (job / "resources.jsonl").open("x") as events:
        proc = subprocess.Popen(
            command,
            env={**os.environ, "TMPDIR": str(tmp)},
            pass_fds=(lock,),
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        while True:
            row = dict(
                elapsed_s=time.monotonic() - start,
                rss=memory(proc.pid),
                disk=disk(job),
                temporary=disk(tmp),
                processing=(job / "capture_complete").exists(),
            )
            samples.append(row)
            events.write(json.dumps(row) + "\n")
            events.flush()
            try:
                proc.wait(3 if row["processing"] else 15)
                break
            except subprocess.TimeoutExpired:
                continue
    if proc.returncode:
        (job / "FAILED").write_text(str(proc.returncode))
        return dict(passed=False, issues=["worker"], drops=None)
    qc = read(job / "joint.json")
    peak = max(r["rss"] for r in samples)
    spool = max(r["temporary"] for r in samples)
    elapsed = time.monotonic() - start
    slopes = [
        (r["disk"] - left["disk"]) / (r["elapsed_s"] - left["elapsed_s"])
        for left, r in zip(samples, samples[1:], strict=False)
        if not r["processing"]
    ]
    if peak > 8 * GIB or spool > 15 * GIB or elapsed < t.duration:
        qc["issues"].append("resources")
    if t.branch == "gate":
        steady = [r for r in samples if not r["processing"] and 300 <= r["elapsed_s"] <= t.duration]
        if len(steady) < 100 or max(r["rss"] for r in steady) - min(r["rss"] for r in steady) > GIB:
            qc["issues"].append("growth")
        if steady:
            qc["rss_range_bytes"] = max(r["rss"] for r in steady) - min(r["rss"] for r in steady)
            qc["capture_gib_per_h"] = (
                (steady[-1]["disk"] - steady[0]["disk"])
                / GIB
                * 3600
                / max(1, steady[-1]["elapsed_s"] - steady[0]["elapsed_s"])
            )
            if not 0 < qc["capture_gib_per_h"] <= 0.56:
                qc["issues"].append("disk_growth")
    qc.update(
        passed=not qc["issues"],
        rss_peak=peak,
        temp_peak=spool,
        wall_s=elapsed,
        disk_bytes=disk(job),
        peak_capture_bytes_per_s=max(slopes, default=0),
        parallel=parallel,
    )
    publish(job / "joint.json", qc)
    if not qc["passed"]:
        (job / "FAILED").write_text("qc")
        return qc
    commit_folder(job, final, readonly=t.split == "test")
    return qc


def tune(width: int, results: list[Row], slow: int, cores: int) -> int:
    noisy = any(
        not r["passed"] or r["drops"] != 0 or any(v["p99"] > slow for v in r["timing_ms"].values())
        for r in results
    )
    if not noisy or width <= 3:
        return width
    return min(width - 1, 4 if cores >= 20 else 3)


def validate_pair(root: Path, t: Task) -> None:
    if t.branch not in ("loss", "backlog", "drift"):
        return
    clean = target(root, t.model_copy(update={"branch": "normal"}))
    paired = target(root, t)
    a, b = [read(path / "joint.json") for path in (clean, paired)]
    if a["source"] != b["source"]:
        raise ValueError("different exogenous drivers")
    if t.branch != "backlog" and a["response_sha256"] != b["response_sha256"]:
        raise ValueError("different actual response in fixed-physics pair")


def summary(root: Path, waves: list[list[Task]]) -> Row:
    report: Row = {}
    for split in ("train", "val"):
        jobs = [
            t
            for wave in waves
            for t in wave
            if t.split == split and t.branch not in ("gate", "stress")
        ]
        data = [read(target(root, t) / "joint.json") for t in jobs]
        counts: Counter[str] = Counter()
        for qc in data:
            counts.update(qc["cot"])
        commands = [
            c
            for t, qc in zip(jobs, data, strict=True)
            if t.branch == "normal"
            for c in qc["commands"]
            if not c["rejected"] and c["ack_s"] <= 3
        ]
        report[split] = dict(
            records=sum(q["master"]["rows"] for q in data),
            measurement_cot={k: counts[k] / sum(counts.values()) for k in ("1", "3", "20")},
            temporary_drift=sum(q["drift"] for q in data),
            persistent_drift=sum(q["persistent"] for q in data),
            accepted=len(commands),
            mean_command_events=sum(1 + bool(c["ack"]) + bool(c["feedback"]) for c in commands)
            / len(commands),
            early_feedback=sum(c["early"] for c in commands),
            p99_ms=max(v["p99"] for q in data for v in q["timing_ms"].values()),
            drops=sum(q["drops"] for q in data),
            parse_rate=sum(q["matched"] for q in data) / sum(q["p0"] for q in data),
        )
    if report["train"]["accepted"] < 250:
        raise ValueError("normal transaction coverage")
    hits = total = 0
    for task in waves[4]:
        folder = target(root, task)
        late = [c for c in read(folder / "joint.json")["commands"] if c["ack_s"] > 3]
        if late:
            rows = load(folder / "records/master_records.parquet")
            context = json.loads((folder / "records/context.json").read_bytes())
            for c in late:
                total += 1
                hits += bool(
                    alerts(rows, context, c["station_id"], c["start"], c["start"] + 12 * NS)
                )
    report["val"]["hard_timeout_rule"] = dict(alarms=hits, n=total)
    report["val_supplement"] = read(root / B / "val/joint.json")
    gate = read(target(root, waves[1][0]) / "joint.json")
    report["gate"] = {
        k: gate[k]
        for k in (
            "passed",
            "duration_s",
            "business_s",
            "peak_capture_bytes_per_s",
            "rss_range_bytes",
            "capture_gib_per_h",
            "wall_s",
            "rss_peak",
            "temp_peak",
            "disk_bytes",
            "drops",
            "p0",
            "matched",
            "timing_ms",
            "clock_max_ms",
        )
    }
    report["test"] = "QC passed, SHA-256 registered, read-only"
    return report


def batch(root: Path, lock: int) -> None:
    cfg = policy()
    waves = matrix(cfg)
    cores = len(importlib.import_module("os").sched_getaffinity(0))
    width = min(6, max(1, cores // 4))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"]):
        raise RuntimeError("dirty tracked production checkout")
    freeze = dict(
        commit=commit,
        files={str(p): file_sha256(p) for p in (PLAN, FORMAL, PHYSICAL, GROUPS, Path("uv.lock"))},
        jobs=[[t.model_dump(mode="json") for t in wave] for wave in waves],
    )
    if (root / "freeze.json").exists():
        if read(root / "freeze.json") != freeze:
            raise ValueError("changed code or manifest on resume")
        width = (
            min(width, read(root / "status.json").get("width", width))
            if (root / "status.json").exists()
            else width
        )
    else:
        publish(root / "freeze.json", freeze)
    if (root / "status.json").exists() and read(root / "status.json").get("state") == "complete":
        for name, digest in read(root / "checksums.json").items():
            if verify((root / name).parent) != digest:
                raise ValueError("invalid archive")
        print("verified complete archive", flush=True)
        return
    (root / "attempts").mkdir(exist_ok=True)
    remaining = (
        sum(t.duration for wave in waves for t in wave if not target(root, t).exists()) / 3600
    )
    for index, wave in enumerate(waves):
        pending = []
        for task in wave:
            dest = target(root, task)
            if dest.exists():
                verify(dest)
                if not read(dest / "joint.json")["passed"]:
                    raise ValueError("refuse unqualified checkpoint")
            else:
                pending.append(task)
        while pending:
            preflight(root, remaining)
            group, pending = pending[:width], pending[width:]
            record(root, state="running", wave=index, width=width)
            drivers = [freeze_driver(t, root / "drivers" / t.split) for t in group]
            with ThreadPoolExecutor(width) as pool:
                results = list(
                    pool.map(
                        lambda args: run_one(root, *args),
                        [(t, d, width, lock) for t, d in zip(group, drivers, strict=True)],
                    )
                )
            width = tune(width, results, cfg.slow_p99_ms, cores)
            failed = []
            for t, r in zip(group, results, strict=True):
                if not r["passed"]:
                    failed.append(t)
                else:
                    remaining -= t.duration / 3600
            record(root, state="retry" if failed else "checkpoint", wave=index, width=width)
            pending = failed + pending
        for t in wave:
            validate_pair(root, t)
        if index == 2:
            accepted = sum(
                not c["rejected"]
                for t in wave
                for c in read(target(root, t) / "joint.json")["commands"]
            )
            if accepted < 250:
                raise ValueError("insufficient train controls")
        if index in (4, 6):
            split = wave[0].split
            if split == "test":
                seal(root / "drivers" / split)
                seal(root / A / split)
            output = root / B / split
            if output.exists():
                verify(output)
            else:
                work = Path(tempfile.mkdtemp(dir=root / "attempts", prefix="derived-"))
                stats = derive(work, [(t, target(root, t)) for t in waves[index - 1]], split, cfg)
                publish(work / "joint.json", stats)
                commit_folder(work, output, readonly=split == "test")
    manifests = {
        p.relative_to(root).as_posix(): verify(p.parent)
        for directory in (A, B, "engineering")
        for p in (root / directory).rglob("SHA256SUMS")
    }
    publish(root / "checksums.json", manifests)
    report = summary(root, waves)
    report.update(
        code=commit,
        all_passed=True,
        manifest_sha256=file_sha256(root / "checksums.json"),
        freeze_sha256=file_sha256(root / "freeze.json"),
        elapsed_hours=(time.time() - (root / "freeze.json").stat().st_mtime) / 3600,
        failed_attempts=len(list((root / "attempts").glob("*/FAILED"))),
    )
    publish(root / "qc-summary.json", report)
    card = Path("docs/v2-dataset-card.md").read_text(encoding="utf-8")
    (root / "v2-dataset-card.md").write_text(
        card
        + "\n\n## 实测验收摘要\n\n```json\n"
        + json.dumps(report, indent=2, ensure_ascii=False)
        + "\n```\n",
        encoding="utf-8",
    )
    digest = file_sha256(root / "qc-summary.json")
    (root / "progress.md").write_text(
        f"## {utc()} Phase 3 服务器批处理完成\n"
        f"代码 {commit}，从清单冻结起 {report['elapsed_hours']:.2f} h，"
        f"失败尝试 {report['failed_attempts']}。\n"
        f"长稳 {report['gate']['business_s']:.2f} 秒，"
        f"Train 正常事务 {report['train']['accepted']}。\n"
        f"QC 摘要 SHA-256 `{digest}`。\n"
        f"证据清单 SHA-256 `{report['manifest_sha256']}`。\n"
        "Test 双轨已核验并只读封存，未进行建模。\n",
        encoding="utf-8",
    )
    record(
        root,
        state="complete",
        width=width,
        qc_sha256=digest,
        card_sha256=file_sha256(root / "v2-dataset-card.md"),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/v2_formal"))
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        raise RuntimeError("requires authorized unprivileged Linux lab")
    os.umask(0o077)
    if args.worker:
        worker(args.worker)
        return
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    fcntl = importlib.import_module("fcntl")
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            batch(root, lock.fileno())
        except Exception:
            prior = read(root / "status.json") if (root / "status.json").exists() else {}
            record(root, state="blocked", wave=prior.get("wave"), width=prior.get("width", 3))
            raise


if __name__ == "__main__":
    main()
