"""Render audit tables/plots from retained diagnostic CSVs; never reads UI state."""

from __future__ import annotations

import argparse
import csv
import importlib
import json
from pathlib import Path
from typing import Any


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def render(root: Path) -> None:
    matplotlib = importlib.import_module("matplotlib")
    matplotlib.use("Agg")
    plt = importlib.import_module("matplotlib.pyplot")

    colors = {"PV01": "#2676a6", "PV02": "#d28a29", "PV03": "#49936d"}
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    )
    figures = root / "plots"
    figures.mkdir(exist_ok=True)
    audits = {}
    table = []
    resources = []
    for directory in sorted((root / "analysis").iterdir()):
        path = directory / "audit.json"
        if not path.exists():
            continue
        audit = json.loads(path.read_text(encoding="utf-8"))
        audits[directory.name] = audit
        duration = audit["resources"]["duration_s"]
        for sid, s in audit["stations"].items():
            reasons = s["telemetry_reason_counts"]
            table.append(
                dict(
                    run=directory.name,
                    station=sid,
                    duration_s=duration,
                    ghi_min=s["ghi_w_m2"]["min"],
                    ghi_max=s["ghi_w_m2"]["max"],
                    transmission_min=s["optical_transmittance"]["min"],
                    actual_min=s["p_actual_kw"]["min"],
                    actual_max=s["p_actual_kw"]["max"],
                    available_min=s["p_avail_kw"]["min"],
                    available_max=s["p_avail_kw"]["max"],
                    abs_rate_p95_kw_s=s["absolute_power_rate_kw_s"]["p95"],
                    mismatch_mean_fraction=s["mismatch_fraction"]["mean"],
                    mismatch_max_fraction=s["mismatch_fraction"]["max"],
                    periodic_attempts=reasons.get("periodic", 0),
                    active_attempts=reasons.get("power_deadband", 0),
                    active_per_min=reasons.get("power_deadband", 0) / (duration / 60),
                    active_context=json.dumps(
                        s.get("active_report_timing", {}).get("diagnostic_context_counts", {}),
                        sort_keys=True,
                    ),
                )
            )
        r = audit["resources"]
        resources.append(
            dict(
                run=directory.name,
                wall_s=r["wall_s"],
                duration_s=duration,
                disk_bytes=r["disk_bytes"]["total"],
                pcap_bytes=r["disk_bytes"]["pcap"],
                jsonl_bytes=r["disk_bytes"]["jsonl"],
                parquet_bytes=r["disk_bytes"]["parquet"],
                rss_peak_bytes=r["rss_bytes"]["max"],
                cpu_mean_percent=r["cpu_percent_one_core"]["mean"],
                cpu_peak_percent=r["cpu_percent_one_core"]["max"],
                disk_168h_bytes=r["disk_168h_bytes_linear"],
            )
        )
    for name, records in [("station-comparison", table), ("resource-cost", resources)]:
        with (root / (name + ".csv")).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, list(records[0]))
            writer.writeheader()
            writer.writerows(records)

    def save(fig: Any, name: str) -> None:
        fig.savefig(figures / (name + ".png"), dpi=170, bbox_inches="tight")
        fig.savefig(figures / (name + ".svg"), bbox_inches="tight")
        plt.close(fig)

    data = csv_rows(root / "analysis/original/physical-timeseries.csv")
    events = csv_rows(root / "analysis/original/terminal-reports.csv")
    fig, axes = plt.subplots(5, 1, figsize=(12, 11), sharex=True, layout="constrained")
    for sid, color in colors.items():
        own = [r for r in data if r["station_id"] == sid]
        t = [float(r["sim_elapsed_s"]) / 60 for r in own]
        axes[0].plot(t, [float(r["ghi_w_m2"]) for r in own], color=color, label=sid, lw=1.3)
        axes[1].plot(t, [float(r["optical_transmittance"]) for r in own], color=color, lw=1.3)
        capacity = audits["original"]["stations"][sid]["station_config"]["capacity_kw"]
        axes[2].plot(t, [float(r["p_actual_kw"]) / capacity for r in own], color=color, lw=1.3)
        axes[2].plot(
            t, [float(r["p_avail_kw"]) / capacity for r in own], color=color, lw=0.8, ls="--"
        )
        axes[3].plot(
            t,
            [
                100 * float(r["mismatch_loss_kw"]) / float(r["module_mpp_total_kw"])
                if float(r["module_mpp_total_kw"]) > 0
                else 0
                for r in own
            ],
            color=color,
            lw=1,
        )
        active = [
            float(r["sim_elapsed_s"]) / 60
            for r in events
            if r["station_id"] == sid and r["reason"] == "power_deadband"
        ]
        axes[4].plot(
            active, [list(colors).index(sid)] * len(active), "|", color=color, ms=12, label=sid
        )
    for ax, label in zip(
        axes,
        [
            "GHI (W/m2)",
            "Transmittance",
            "AC power / rated",
            "Mismatch / MPP (%)",
            "Active telemetry",
        ],
        strict=True,
    ):
        ax.set_ylabel(label)
        ax.grid(alpha=0.18)
        ax.axvspan(10, 15, color="#d1c3a4", alpha=0.18)
    axes[0].legend(ncol=3)
    axes[2].set_title("Solid: actual AC; dashed: available AC. Shading: 10 kW dispatch interval.")
    axes[4].set_yticks([0, 1, 2], list(colors))
    axes[-1].set_xlabel("Simulation time (min)")
    fig.suptitle("Existing correlated-cloud trial: model truth and real IEC104 report events")
    save(fig, "normal-cloud-power-telemetry")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), layout="constrained")
    for i, kind in enumerate(["v1-n03", "original"]):
        vals = [
            next(r for r in table if r["run"] == kind and r["station"] == sid)["active_per_min"]
            for sid in colors
        ]
        axes[0].bar(
            [j + (i - 0.5) * 0.34 for j in range(3)],
            vals,
            width=0.34,
            label=f"{kind} ({audits[kind]['resources']['duration_s']} s)",
        )
    axes[0].set_xticks(range(3), list(colors))
    axes[0].set_ylabel("Deadband reports / min")
    axes[0].legend()
    for kind, ls in [("v1-n03", "--"), ("original", "-")]:
        data = csv_rows(root / ("analysis/" + kind + "/physical-timeseries.csv"))
        for sid, color in colors.items():
            own = [r for r in data if r["station_id"] == sid]
            cap = audits[kind]["stations"][sid]["station_config"]["capacity_kw"]
            vals = sorted(
                abs(float(b["p_actual_kw"]) - float(a["p_actual_kw"]))
                / (float(b["sim_elapsed_s"]) - float(a["sim_elapsed_s"]))
                / cap
                for a, b in zip(own, own[1:], strict=False)
                if float(b["sim_elapsed_s"]) > float(a["sim_elapsed_s"])
            )
            axes[1].plot(
                vals,
                [(j + 1) / len(vals) for j in range(len(vals))],
                color=color,
                ls=ls,
                label=f"{sid} {kind}",
            )
    axes[1].set_xscale("symlog", linthresh=1e-5)
    axes[1].set_xlabel("|dP/dt| / rated (1/s)")
    axes[1].set_ylabel("Empirical CDF")
    axes[1].legend(fontsize=7, ncol=2)
    fig.suptitle("Descriptive comparison: different durations, layouts, models and dispatch")
    save(fig, "v1-v2-descriptive-comparison")

    available = [kind for kind in ["a02", "a04", "a06"] if kind in audits and "normal" in audits]
    if available:
        fig, axes = plt.subplots(
            3, len(available), figsize=(5 * len(available), 8), squeeze=False, layout="constrained"
        )
        for col, kind in enumerate(available):
            left, right = (285, 325) if kind == "a04" else (580, 645)
            for name, color in [("normal", "#2676a6"), (kind, "#b85252")]:
                points = csv_rows(root / ("analysis/" + name + "/master-points.csv"))
                own = [r for r in points if r["station_id"] == "PV01" and r["ioa"] == "1001"]
                axes[0, col].plot(
                    [float(r["sim_elapsed_s"]) for r in own],
                    [float(r["value"]) for r in own],
                    ".",
                    ms=3,
                    label=name,
                    color=color,
                )
                arrivals = sorted(float(r["sim_elapsed_s"]) for r in own)
                from bisect import bisect_right

                times = list(range(left, right + 1))
                ages = []
                for sample_second in times:
                    idx = bisect_right(arrivals, sample_second) - 1
                    ages.append(sample_second - arrivals[idx] if idx >= 0 else float("nan"))
                axes[1, col].plot(times, ages, color=color, label=name)
                axes[2, col].plot(arrivals, [name != "normal"] * len(arrivals), "|", color=color)
            for row in range(3):
                axes[row, col].set_xlim(left, right)
                axes[row, col].grid(alpha=0.18)
            axes[0, col].set_title(kind.upper() + " vs common normal / PV01")
            axes[0, col].set_ylabel("Master received P (kW)")
            axes[0, col].legend()
            axes[1, col].axhline(5, color="#555", ls="--", lw=0.8)
            axes[1, col].set_ylabel("P last-value age (s); budget 5s")
            axes[2, col].set_yticks([0, 1], ["Normal", kind.upper()])
            axes[2, col].set_xlabel("Simulation time (s)")
            axes[2, col].set_ylabel("Actual reception events")
        fig.suptitle("Paired abnormal trials: reception gaps and freshness, not interpolated truth")
        save(fig, "paired-reception-freshness")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    render(args.root)


if __name__ == "__main__":
    main()
