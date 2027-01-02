"""Deterministic HST source groups. No protocol or model results enter the split."""

import calendar
import hashlib
import importlib
import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from pvcomm.power.oahu import HST, read_day
from pvcomm.power.trajectory import load_config
from pvcomm.storage.hashing import file_sha256

GROUPS = Path("configs/v2/oahu-groups.json")
REGIMES = ("clear", "broken", "low")
DEVELOPMENT = {"2010-06-07", "2010-06-27", "2010-06-28"}


def classify(index: float, ramp: float) -> str:
    if index <= 0.5:
        return "low"
    return "clear" if index >= 0.75 and ramp <= 30 else "broken"


def partition(days: dict[str, str]) -> dict[str, list[str]]:
    splits: dict[str, list[str]] = {"train": [], "val": [], "test": []}
    for regime in REGIMES:
        candidates = sorted(
            (d for d in days if days[d] == regime),
            key=lambda d: hashlib.sha256(("pvcomm-v2:" + d).encode()).digest(),
        )
        held = [d for d in candidates if d in DEVELOPMENT]
        remaining = [d for d in candidates if d not in DEVELOPMENT]
        n = max(1, round(len(candidates) * 0.2))
        validation = held + remaining[: max(0, n - len(held))]
        rest = [d for d in remaining if d not in validation]
        if not validation or len(rest) <= n:
            raise ValueError(f"insufficient independent days: {regime}")
        splits["val"].extend(validation)
        splits["test"].extend(rest[:n])
        splits["train"].extend(rest[n:])
    return {name: sorted(items) for name, items in splits.items()}


def freeze(output: Path) -> dict[str, Any]:
    np = importlib.import_module("numpy")
    pd = importlib.import_module("pandas")
    pv = importlib.import_module("pvlib")
    cfg = load_config(Path("configs/v2/physical-oahu.yaml"))
    site = pv.location.Location(21.3128, -158.08163, altitude=11)
    days: dict[str, str] = {}
    excluded = {}
    summaries = []
    hashes = {}
    for month in (6, 12):
        if month == 12 and list(days.values()).count("low") >= 4:
            break
        digest = file_sha256(Path(f"data/raw/oahu/2010{month:02d}.zip"))
        if digest != json.loads(GROUPS.read_bytes())["sha256"][f"2010{month:02d}"]:
            raise ValueError("archive differs from pinned Oahu source")
        hashes[f"2010{month:02d}"] = digest
        for n in range(1, calendar.monthrange(2010, month)[1] + 1):
            day = date(2010, month, n)
            try:
                series = read_day(day, cfg.sensors, digest)
            except (KeyError, ValueError) as exc:
                excluded[day.isoformat()] = str(exc)
                continue
            values = np.array([samples[14400:36000] for samples, _ in series.values()])
            reference = site.get_clearsky(
                pd.date_range(f"{day} 09:00", periods=360, freq="min", tz=HST)
            )
            ratio = float(values.mean() / reference.ghi.mean())
            rms = float(np.sqrt(np.mean(np.diff(values, axis=1) ** 2)))
            days[str(day)] = classify(ratio, rms)
            summaries.append(
                dict(
                    day=str(day),
                    ghi_mean=float(values.mean()),
                    index=ratio,
                    ramp_rms=rms,
                    missing=[int(m.sum()) for _, m in series.values()],
                )
            )
    result = dict(
        version="2.0-groups.1",
        sensors=list(cfg.sensors),
        sha256=hashes,
        regimes=days,
        excluded=excluded,
        splits=partition(days),
    )
    output.mkdir(parents=True, exist_ok=False)
    (output / "weather.json").write_text(json.dumps(summaries, indent=2))
    (output / "oahu-groups.json").write_text(json.dumps(result, indent=2) + "\n")
    return {
        m: dict(Counter(v for d, v in days.items() if d.startswith(m)))
        for m in ("2010-06", "2010-12")
    }
