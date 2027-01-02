"""Single-host V2 lab. Fixed owned namespaces, real time, no host link changes."""

import importlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
from queue import SimpleQueue
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from pvcomm.capture.tcpdump import TcpdumpCapture
from pvcomm.clock import ClockOrigin, SceneClock
from pvcomm.config.lab import V01Config, V01Contract, V01StationConfig, load_v01_config
from pvcomm.network.isolated import IsolatedNetwork
from pvcomm.power.device import Inverter
from pvcomm.power.feeder import RadialFeeder
from pvcomm.power.oahu_groups import GROUPS
from pvcomm.power.trajectory import STATIONS, PhysicalConfig, read_frozen_drivers
from pvcomm.protocol.c104_runtime import C104Master, C104StationEndpoint
from pvcomm.protocol.reporting import PointReports, ReportingPolicy
from pvcomm.storage.events import RunRecorder
from pvcomm.storage.hashing import file_sha256

PLAN = Path("configs/v2/phase2.json")
Row = dict[str, Any]


class BurstPlan(V01Contract):
    duration_s: Literal[60]
    maintenance: tuple[Literal[20], Literal[25]]
    gi_seconds: tuple[float, ...]
    commands: tuple[tuple[float, Literal[1], float], ...]
    intervals: tuple[tuple[float, float], ...]

    @model_validator(mode="after")
    def validate_burst(self) -> Self:
        if len(self.commands) != 3 or any(
            not 0 < t < 60 or not 0 <= v <= 100 for t, _, v in self.commands
        ):
            raise ValueError("invalid short dispatch")
        if any(not 0 < a < b < 60 for a, b in self.intervals) or any(
            not 0 < t < 60 for t in self.gi_seconds
        ):
            raise ValueError("invalid short schedule")
        return self


class LabPlan(V01Contract):
    burst: BurstPlan
    version: Literal["2.0-lab.1"]
    sources: dict[
        Literal["clear", "low", "cloud", "loss", "backlog", "control", "burst"],
        Literal["clear", "cloud", "low"],
    ]
    seed: int = Field(ge=1, lt=2**32 - 3)
    periods: tuple[Literal[2], Literal[5], Literal[10]]
    reporting: ReportingPolicy
    gi_seconds: tuple[float, ...]
    commands: tuple[tuple[float, int, float], ...]
    control_commands: tuple[tuple[float, int, float], ...]
    maintenance: tuple[int, int]
    deferred_ack_s: dict[int, float]
    normal: tuple[int, int, int]
    impairments: dict[
        Literal["loss", "backlog", "control"], tuple[tuple[int, int, int, int, int], ...]
    ]

    @model_validator(mode="after")
    def validate_lab(self) -> Self:
        if self.sources != dict(
            clear="clear",
            cloud="cloud",
            low="low",
            loss="cloud",
            backlog="cloud",
            control="clear",
            burst="clear",
        ):
            raise ValueError("invalid pairing")
        if not 0 < self.maintenance[0] < self.maintenance[1] < 600 or any(
            not 0 < s < 600 for s in self.gi_seconds
        ):
            raise ValueError("invalid master schedule")
        if any(
            not 0 < s < 600 or i not in (1, 2, 3) or not 0 <= v <= 105
            for s, i, v in self.commands + self.control_commands
        ):
            raise ValueError("invalid dispatch")
        if (
            set(self.reporting.deadbands) != {1001, 1002, 1003, 2001}
            or min(self.reporting.deadbands.values()) < 0
        ):
            raise ValueError("invalid deadband")
        if not 0 <= self.normal[1] <= self.normal[0] <= 150 or self.normal[2] != 0:
            raise ValueError("invalid normal link")
        for intervals in self.impairments.values():
            prior = 0
            for a, b, d, j, loss in intervals:
                if not prior < a < b < 600 or not 0 <= j <= d <= 6000 or not 0 <= loss <= 100:
                    raise ValueError("invalid impairment")
                prior = b
        return self


def read(path: Path) -> Row:
    return dict(json.loads(path.read_bytes()))


def publish(path: Path, value: Any) -> None:
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, allow_nan=False))
    pending.replace(path)


def until(deadline: float) -> None:
    time.sleep(max(0, deadline - time.monotonic()))


class Transit(IsolatedNetwork):
    def __init__(self, plan: Row) -> None:
        super().__init__()
        self.plan = plan
        self.history: list[Row] = []

    def _link_station(self, i: int, namespace: str) -> None:
        bridge = f"{self.master}-via{i}"
        self._bridge(bridge, (self.master, f"p0_{i}"), (namespace, "p1"))
        for side in ("left", "right"):
            self.shape(i, side, self.plan["normal"], "add")

    def shape(self, i: int, side: str, params: list[int], op: str = "change") -> None:
        ns = f"{self.master}-via{i}"
        self.prefix(ns)
        delay, jitter, loss = params
        args = ("netns", "exec", ns, "tc")

        def stats() -> Any:
            return json.loads(self._run(*args, "-j", "-s", "-d", "qdisc", "show", "dev", side))

        before = stats()
        self._run(
            *args,
            "qdisc",
            op,
            "dev",
            side,
            "root",
            "netem",
            "limit",
            "10000",
            "delay",
            f"{delay}ms",
            f"{jitter}ms",
            "loss",
            f"{loss}%",
            "seed",
            str(self.plan["seed"] + i),
        )
        self.history.append(
            dict(
                at=time.time_ns(), station=i, side=side, params=params, before=before, after=stats()
            )
        )


class LiveDevice:
    def __init__(self, station: str, root: Path, scene: SceneClock) -> None:
        self.scene = scene
        self.root = root
        self.station = station
        self.values = read(root / "ground_truth" / "inputs.json")[station]
        model = PhysicalConfig.model_validate(read(root / "source.json")["config"])
        cfg = model.device(station)
        self.inv = Inverter(
            cfg, cfg.initial_setpoint_kw, min(cfg.initial_setpoint_kw, self.values[0])
        )
        self.step = -1
        self.voltage = read(root / "voltage.json")[station]["voltage_kv"]
        self.rows: list[Row] = []

    @property
    def actual_kw(self) -> float:
        return self.inv.actual_kw

    @property
    def available_kw(self) -> float:
        return float(self.values[max(self.step, 0)])

    @property
    def accepted_setpoint_kw(self) -> float:
        return self.inv.accepted_setpoint_kw

    def advance(self, now: float) -> None:
        second = int(self.scene.elapsed(round(now * 1e9)))
        if second <= self.step or second >= len(self.values) or self.scene.start_mono_ns is None:
            return
        if second != self.step + 1:
            raise RuntimeError("missed driver second")
        self.step = second
        self.inv.advance(self.available_kw, second)
        self.voltage = read(self.root / "voltage.json")[self.station]["voltage_kv"]
        state = dict(p_actual_kw=self.actual_kw, q_actual_kvar=self.inv.reactive_kvar)
        self.rows.append(
            dict(
                station_id=self.station,
                second=second,
                p_avail_kw=self.available_kw,
                setpoint_kw=self.accepted_setpoint_kw,
                voltage_kv=self.voltage,
                **state,
            )
        )
        if second % 5 == 0:
            publish(self.root / f"{self.station}.json", dict(second=second, **state))

    def accept(self, target: float, now: float) -> bool:
        self.advance(now)
        return self.inv.accept(target)

    def telemetry(self) -> dict[int, float | bool]:
        return {1002: self.inv.reactive_kvar, 1003: self.voltage, 2001: self.inv.running}


def serve(
    root: Path, idx: int, station: V01StationConfig, plan: Row, log: RunRecorder, scene: SceneClock
) -> None:
    state = LiveDevice(station.station_id, root, scene)
    pending: SimpleQueue[tuple[float, Callable[[], None]]] = SimpleQueue()

    def defer(target: float, confirm: Callable[[], None]) -> bool:
        delay = plan["deferred_ack_s"].get(str(int(target)))
        if not delay:
            return False
        pending.put((time.monotonic() + delay, confirm))
        return True

    truth = root / "ground_truth"
    with (truth / f"baseline{idx}.jsonl").open("x") as stream:
        last_silent: dict[int, int] = {}

        def record(row: Row) -> None:
            if "formal" in plan:
                row["driver_second"] = state.step
                # Retain one held sample per point and independent driver second,
                # plus the first silent check after any transmission.
                ioa = row["ioa"]
                if row["send_status"] == "not_triggered":
                    if last_silent.get(ioa) == state.step:
                        return
                    last_silent[ioa] = state.step
                else:
                    last_silent.pop(ioa, None)
            stream.write(json.dumps(row) + "\n")

        reports = PointReports(
            station.station_id,
            ReportingPolicy.model_validate(plan["reporting"]),
            record,
            discard_after_enqueue=lambda ioa: (
                idx == 3 and ioa == 1001 and state.step in plan.get("discard_seconds", ())
            ),
        )
        endpoint = C104StationEndpoint(
            station,
            IsolatedNetwork().addresses[idx - 1],
            log.record_event,
            log.record_raw,
            state=state,
            logical_elapsed=lambda t: scene.elapsed(round(t * 1e9)),
            defer_positive=defer,
            reports=reports,
        )
        endpoint.start()
        try:
            (root / f"ready{idx}").touch()
            due = None
            while not (root / "stop").exists():
                if due is None and not pending.empty():
                    due = pending.get()
                if due and time.monotonic() >= due[0]:
                    due[1]()
                    due = None
                if scene.elapsed(time.monotonic_ns()) < len(state.values):
                    endpoint.tick()
                time.sleep(0.05)
        finally:
            endpoint.stop()
            publish(truth / f"device{idx}.json", state.rows)


def operate(root: Path, cfg: V01Config, plan: Row, log: RunRecorder) -> None:
    master = C104Master(
        cfg.host,
        cfg.stations,
        log.record_event,
        log.record_raw,
        station_hosts=dict(zip(STATIONS, IsolatedNetwork().addresses, strict=True)),
        managed_lifecycle=True,
        resolve_late_confirmations=True,
    )
    master.start()
    try:
        master.wait_until_open()
        master.interrogate_all()
        anchor = ClockOrigin.capture()
        start = anchor.ts_mono_ns + 2_000_000_000
        windows = plan.get("maintenance_windows", [plan["maintenance"]])
        for a, b in windows:
            log.record_event(
                "master_maintenance_plan",
                dict(
                    station_id="PV03",
                    window_start_utc_ns=anchor.utc_ns(start) + a * 10**9,
                    window_end_utc_ns=anchor.utc_ns(start) + b * 10**9,
                ),
            )
        publish(root / "scene.json", dict(start_mono_ns=start, start_utc_ns=anchor.utc_ns(start)))
        schedule = [(s, "gi", i, 0) for s in plan["gi_seconds"] for i in (1, 2, 3)]
        for a, b in windows:
            schedule.extend([(a, "off", 3, 0), (b, "on", 3, 0)])
        commands = plan["commands"] + (plan["control_commands"] if root.name == "control" else [])
        schedule.extend((s, "cmd", i, v) for s, i, v in commands)
        with ThreadPoolExecutor(5) as pool:
            tasks: list[Future[Any]] = []
            for s, kind, i, v in sorted(schedule):
                until(start / 1e9 + s)
                station = cfg.stations[i - 1]
                if kind == "gi":
                    tasks.append(
                        pool.submit(
                            master.interrogate,
                            station,
                            dispatch_id=f"gi{s}",
                            allow_during_command=True,
                            raise_on_failure=False,
                        )
                    )
                elif kind == "cmd":
                    tasks.append(
                        pool.submit(
                            master.send_setpoint,
                            station,
                            float(v),
                            "dispatch",
                            raise_on_failure=False,
                        )
                    )
                elif kind == "off":
                    master.suspend_for_maintenance(station.station_id)
                else:
                    master.resume_connection(station.station_id)
                    master.recover(station.station_id)
            for task in tasks:
                task.result()
        until(start / 1e9 + cfg.duration_s + 0.5)
        if "formal" in plan:
            publish(root / "business_end.json", dict(end_mono_ns=time.monotonic_ns()))
    finally:
        master.stop()


def worker(root: Path, idx: int) -> None:
    if idx not in range(4) or Path("/proc/self/ns/net").stat().st_ino == int(
        os.environ["PVCOMM_PARENT_NETNS"]
    ):
        raise RuntimeError("worker requires an isolated lab namespace")
    cfg = load_v01_config(root / "scenario.yaml")
    plan = read(root / "plan.json")
    scene = SceneClock(root / "scene.json")
    log = RunRecorder(
        root, cfg.run_id, suffix=f"_rtu{idx}" if idx else "_master", scene_clock=scene
    )
    try:
        if idx:
            serve(root, idx, cfg.stations[idx - 1], plan, log, scene)
        else:
            operate(root, cfg, plan, log)
    finally:
        log.close()


def drive(
    root: Path, net: Transit, feeder: RadialFeeder, children: list[subprocess.Popen[bytes]]
) -> None:
    plan = net.plan
    start = read(root / "scene.json")["start_mono_ns"] / 1e9
    changes = []
    for a, b, *params in plan["impairments"].get(root.name, []):
        changes.extend([(a, params), (b, plan["normal"])])
    solved = []
    duration = plan.get("duration_s", 600)
    if root.name == "burst":
        for a, b in plan["burst"]["intervals"]:
            changes.extend([(a, [*plan["normal"][:2], 100]), (b, plan["normal"])])
    agenda: list[tuple[float, int, list[int] | None]] = [
        (second + 0.35, second, None) for second in range(0, duration, 5)
    ]
    agenda.extend(
        (at if root.name == "burst" else at + 0.35, -1, settings) for at, settings in changes
    )
    for when, second, setting in sorted(agenda):
        until(start + when)
        if any(p.poll() is not None for p in children):
            raise RuntimeError("lab worker stopped before deadline")
        if setting is not None:
            for i in (1, 2, 3) if root.name == "loss" else (1,):
                net.shape(i, "left", setting)
        else:
            states = {s: read(root / f"{s}.json") for s in STATIONS}
            if any(row["second"] != second for row in states.values()):
                raise RuntimeError("late feeder input")
            result = feeder.solve(states)
            publish(root / "voltage.json", result)
            solved.append(dict(second=second, computed_at=time.time_ns(), result=result))
    publish(root / "ground_truth" / "feeder.json", solved)


def acquire(root: Path, source: Path, plan: Row) -> None:
    if root.name == "burst":
        plan = {**plan, **plan["burst"]}
    duration = plan.get("duration_s", 600)
    truth = root / "ground_truth"
    truth.mkdir(parents=True)
    source_meta = read(source / "manifest.json")
    physical = PhysicalConfig.model_validate(source_meta["config"])
    groups = read(GROUPS)
    formal = plan.get("formal")
    if formal:
        if (
            str(physical.day) != formal["day"]
            or str(physical.day) not in groups["splits"][formal["split"]]
            or physical.duration_s != duration
            or physical.source != "oahu"
            or list(physical.sensors) != groups["sensors"]
            or physical.archive_sha256 != groups["sha256"][physical.day.strftime("%Y%m")]
        ):
            raise ValueError("formal driver and partition disagree")
    elif (
        str(physical.day) not in groups["splits"]["val"]
        or groups["regimes"][str(physical.day)]
        != {"cloud": "broken", "low": "low", "clear": "clear"}[plan["sources"][root.name]]
        or list(physical.sensors) != groups["sensors"]
        or physical.duration_s != 600
        or physical.archive_sha256 != groups["sha256"][physical.day.strftime("%Y%m")]
    ):
        raise ValueError("expected a validation day with pinned archive")
    data = read_frozen_drivers(source, physical)
    values = {s: data[data.station_id == s].p_avail_kw.tolist()[:duration] for s in STATIONS}
    publish(truth / "inputs.json", values)
    publish(root / "source.json", source_meta)
    publish(root / "plan.json", plan)
    stations = tuple(
        V01StationConfig(
            station_id=s,
            region_id="R01",
            common_address=i,
            port=25040 + i,
            capacity_kw=physical.device(s).rated_kw,
            available_kw=physical.device(s).rated_kw,
            initial_setpoint_kw=physical.device(s).initial_setpoint_kw,
            ramp_kw_per_s=physical.device(s).ramp_up_kw_s,
            telemetry_period_s=plan["periods"][i - 1],
        )
        for i, s in enumerate(STATIONS, 1)
    )
    cfg = V01Config(
        schema_version="0.1",
        purpose="iec104_lab",
        parameter_basis="simulation_assumption",
        run_id=formal["key"] if formal else "validation_" + root.name,
        seed=plan["seed"],
        topology="isolated",
        duration_s=duration,
        warmup_s=2,
        command_after_s=int(plan["commands"][0][0]),
        release_after_s=int(plan["commands"][2 if root.name == "burst" else 3][0]),
        command_kw=float(plan["commands"][0][2]),
        stations=stations,
    )
    publish(root / "scenario.yaml", cfg.model_dump(mode="json"))
    feeder = RadialFeeder(physical.feeder, STATIONS)
    publish(
        root / "voltage.json",
        feeder.solve(
            {
                s: dict(
                    p_actual_kw=min(values[s][0], physical.device(s).initial_setpoint_kw),
                    q_actual_kvar=0.0,
                )
                for s in STATIONS
            }
        ),
    )
    net = Transit(plan)
    captures = []
    children: list[subprocess.Popen[bytes]] = []

    def launch(idx: int, ns: str) -> subprocess.Popen[bytes]:
        with (root / f"worker{idx}.log").open("xb") as out:
            p = subprocess.Popen(
                [
                    *net.prefix(ns),
                    sys.executable,
                    "-m",
                    __name__ if __name__ != "__main__" else "pvcomm.scenario.phase2",
                    str(root),
                    str(idx),
                ],
                env={
                    **os.environ,
                    "PVCOMM_PARENT_NETNS": str(Path("/proc/self/ns/net").stat().st_ino),
                },
                stdout=out,
                stderr=subprocess.STDOUT,
            )
        children.append(p)
        return p

    def ready(paths: list[Path]) -> None:
        end = time.monotonic() + 60
        while not all(p.exists() for p in paths):
            if time.monotonic() > end or any(p.poll() is not None for p in children):
                raise RuntimeError(f"worker startup failed: {root}")
            time.sleep(0.1)

    with ExitStack() as stack:
        net.create()
        stack.callback(net.close)
        for idx, ns in enumerate((net.master, *net.rtus)):
            name = "primary" if not idx else f"diagnostic_rtu{idx}"
            cap = TcpdumpCapture(
                "p1" if idx else "any",
                root / f"raw/pcap/{name}.pcap",
                "tcp",
                command_prefix=net.prefix(ns),
                native_spool=True,
                immediate_mode=False,
                drain_on_stop=True,
            )
            cap.start()
            stack.callback(cap.stop)
            captures.append(cap)
        try:
            for i, ns in enumerate(net.rtus, 1):
                launch(i, ns)
            ready([root / f"ready{i}" for i in range(1, 4)])
            master = launch(0, net.master)
            ready([root / "scene.json"])
            print(root.name, "live", read(root / "scene.json"), flush=True)
            drive(root, net, feeder, children)
            if master.wait(20):
                raise RuntimeError("master failed")
        finally:
            (root / "stop").touch()
            for p in children:
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            publish(truth / "netem.json", net.history)
        if any(p.returncode for p in children):
            raise RuntimeError("worker exit failure")
    publish(
        root / "manifest.json",
        dict(
            status="completed",
            run_id=cfg.run_id,
            c104=version("c104"),
            capture_topology="isolated_master_P0_and_RTU_P1",
            captures=[
                dict(
                    path=c.output_path.relative_to(root).as_posix(),
                    sha256=file_sha256(c.output_path),
                    stats=c.stats,
                )
                for c in captures
            ],
        ),
    )
    print(root.name, "completed", flush=True)


def batch(dest: Path, sources: Path) -> None:
    if sys.platform != "linux" or os.geteuid() != 0 or version("c104") != "2.2.1":
        raise RuntimeError("requires authorized Linux namespace lab and c104 2.2.1")
    plan = LabPlan.model_validate_json(PLAN.read_bytes()).model_dump(mode="json")
    dest.mkdir(parents=True, exist_ok=False)
    importlib.import_module("pandapower")
    with ThreadPoolExecutor(6) as pool:
        tasks = [
            pool.submit(acquire, dest / name, sources / f"oahu-{source}", plan)
            for name, source in plan["sources"].items()
        ]
        for task in tasks:
            task.result()


if __name__ == "__main__":
    worker(Path(sys.argv[1]), int(sys.argv[2]))
