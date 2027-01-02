"""Frozen Phase 3 matrix and isolated capture entry point."""

import hashlib
import sys
from datetime import date, time
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from pvcomm.config.lab import V01Contract
from pvcomm.power.oahu_groups import DEVELOPMENT, GROUPS
from pvcomm.power.trajectory import PhysicalConfig, drivers, load_config
from pvcomm.scenario.phase2 import PLAN, LabPlan, Row, acquire, publish, read
from pvcomm.storage.hashing import file_sha256

FORMAL = Path("configs/v2/formal.json")
PHYSICAL = Path("configs/v2/physical-oahu.yaml")
Command = tuple[float, int, float]


class Policy(V01Contract):
    version: Literal["2.0-formal.1"]
    groups_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    gate_day: date
    starts_hst: tuple[time, time]
    block_seconds: Literal[600]
    gi_seconds: tuple[float, ...]
    maintenance: tuple[int, int]
    commands: tuple[Command, ...]
    damage: dict[str, tuple[tuple[int, int, int, int, int], ...]]
    discard_after_s: tuple[int, int]
    late_ack: Command
    late_ack_delay_s: float = Field(gt=3, lt=10)
    stress_seconds: Literal[90]
    slow_p99_ms: int = Field(gt=0, lt=100)
    limits_kw: tuple[tuple[int, int], ...]
    minimum_events: Literal[15]
    target_events: Literal[20]

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        if any(
            not (0 < t < 590 and i in (1, 2, 3) and 0 < v <= 105)
            for t, i, v in (*self.commands, self.late_ack)
        ):
            raise ValueError("invalid formal dispatch")
        if len(self.commands) < 4 or not all(0 < t < 595 for t in self.gi_seconds):
            raise ValueError("invalid schedule")
        if any(not 0 < a < b < 600 for a, b in (self.maintenance, self.discard_after_s)):
            raise ValueError("invalid event interval")
        if set(self.damage) != {"loss", "backlog", "gate"} or any(
            not (0 < a < b < 600 and 0 <= j <= d <= 6000 and 0 <= p <= 8)
            for windows in self.damage.values()
            for a, b, d, j, p in windows
        ):
            raise ValueError("invalid lab profile")
        if not self.limits_kw or any(not 0 < lo < hi <= 100 for hi, lo in self.limits_kw):
            raise ValueError("invalid boundary scan")
        return self


class Task(V01Contract):
    split: Literal["train", "val", "test"]
    day: date
    start: time
    regime: Literal["clear", "broken", "low"]
    branch: Literal["normal", "loss", "backlog", "drift", "gate", "stress"]
    replica: int = Field(ge=0, le=5)

    @property
    def key(self) -> str:
        return f"{self.split}_{self.regime}_{self.replica}_{self.branch}"

    @property
    def duration(self) -> int:
        return {"gate": 7200, "stress": 90}.get(self.branch, 3600)


def policy() -> Policy:
    cfg = Policy.model_validate_json(FORMAL.read_bytes())
    if hashlib.sha256(GROUPS.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != cfg.groups_sha256:
        raise ValueError("unrecognized source-day split")
    return cfg


def matrix(cfg: Policy) -> list[list[Task]]:
    groups = read(GROUPS)
    days = [d for items in groups["splits"].values() for d in items]
    if len(days) != len(set(days)) or set(days) != set(groups["regimes"]):
        raise ValueError("source group leakage")
    trials = [
        Task(
            split="val",
            regime="broken",
            day=cfg.gate_day,
            start=cfg.starts_hst[0],
            branch="stress",
            replica=i,
        )
        for i in range(6)
    ]
    batches = [trials, [trials[0].model_copy(update={"branch": "gate"})]]
    for split in ("train", "val", "test"):
        normal = []
        for regime in ("clear", "broken", "low"):
            candidates = [
                d
                for d in groups["splits"][split]
                if groups["regimes"][d] == regime and d != str(cfg.gate_day)
            ]
            candidates.sort(key=lambda d: (d in DEVELOPMENT, d))
            first = candidates[0]
            other = next((d for d in candidates if d[:7] != first[:7]), candidates[1])
            for i, d in enumerate((first, other)):
                normal.append(
                    Task(
                        split=split,
                        regime=regime,
                        day=date.fromisoformat(d),
                        start=cfg.starts_hst[i],
                        branch="normal",
                        replica=i,
                    )
                )
        batches.append(normal)
        if split != "train":
            batches.append(
                [
                    t.model_copy(update={"branch": branch})
                    for t in normal
                    if t.regime == "broken"
                    for branch in ("loss", "backlog", "drift")
                ]
            )
    return batches


def plan_for(task: Task, cfg: Policy) -> Row:
    base = LabPlan.model_validate_json(PLAN.read_bytes())
    plan = base.model_dump(mode="json")
    duration = task.duration
    commands = []
    gi = []
    maintenance = []
    drops: list[int] = []
    intervals = []
    for idx, offset in enumerate(range(0, duration, cfg.block_seconds)):
        if task.branch == "stress":
            commands.extend(
                [
                    [10, 1, 60.0],
                    [22, 2, 60.0],
                    [34, 3, 60.0],
                    [50, 1, 80.0],
                    [60, 2, 80.0],
                    [70, 3, 80.0],
                ]
            )
            gi.extend([10.25, 42])
            continue
        commands.extend([[t + offset, i, v] for t, i, v in cfg.commands])
        gi.extend([t + offset for t in cfg.gi_seconds])
        if task.split != "train" and idx % 2 == 0:
            maintenance.append([offset + v for v in cfg.maintenance])
        if task.branch in ("gate", "backlog"):
            t, i, v = cfg.late_ack
            commands.append([t + offset, i, v])
        if task.branch in ("gate", "drift"):
            drops.extend(range(offset + cfg.discard_after_s[0], offset + cfg.discard_after_s[1]))
        for a, b, d, j, p in cfg.damage.get(task.branch, ()):
            intervals.append([a + offset, b + offset, d, j, p])
    plan.update(
        duration_s=duration,
        commands=commands,
        gi_seconds=gi,
        maintenance_windows=maintenance,
        discard_seconds=drops,
        formal=dict(**task.model_dump(mode="json"), key=task.key),
        impairments={task.branch: intervals},
        control_commands=[],
    )
    plan["deferred_ack_s"] = {str(k): v for k, v in base.deferred_ack_s.items() if k == 60}
    if task.branch in ("gate", "backlog"):
        plan["deferred_ack_s"][str(int(cfg.late_ack[2]))] = cfg.late_ack_delay_s
    return plan


def freeze_driver(task: Task, root: Path) -> Path:
    """Freeze only the exogenous series. The live end points solve the actual response."""
    cfg = load_config(PHYSICAL).model_dump(mode="json")
    cfg.update(
        day=task.day.isoformat(),
        start_hst=task.start.isoformat(),
        duration_s=task.duration,
        archive_sha256=read(GROUPS)["sha256"][task.day.strftime("%Y%m")],
    )
    physical = PhysicalConfig.model_validate(cfg)
    dest = root / f"{task.day}_{task.duration}"
    if dest.exists():
        if (
            read(dest / "manifest.json")["config"] != cfg
            or file_sha256(dest / "ground_truth/external_drivers.parquet")
            != read(dest / "manifest.json")["sha256"]["external_drivers"]
        ):
            raise ValueError("driver mismatch")
        return dest
    from tempfile import mkdtemp

    root.mkdir(parents=True, exist_ok=True)
    pending = Path(mkdtemp(dir=root, prefix=".driver-"))
    table = pending / "ground_truth/external_drivers.parquet"
    table.parent.mkdir()
    data = drivers(physical)
    data.to_parquet(table, index=False, engine="pyarrow", compression="zstd")
    publish(
        pending / "manifest.json",
        dict(config=cfg, sha256=dict(external_drivers=file_sha256(table)), rows=len(data)),
    )
    pending.rename(dest)
    return dest


def capture(job: Path, source: Path) -> None:
    if sys.platform != "linux" or not Path("/run/netns").is_dir():
        raise RuntimeError("use the authorized Linux user namespace wrapper")
    task = Task.model_validate_json((job / "task.json").read_bytes())
    cfg = policy()
    if task not in [t for wave in matrix(cfg) for t in wave]:
        raise ValueError("unknown task")
    acquire(job / "capture" / task.branch, source, plan_for(task, cfg))


if __name__ == "__main__":
    capture(Path(sys.argv[1]), Path(sys.argv[2]))
