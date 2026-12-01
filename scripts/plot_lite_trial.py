"""Scientific figures/tables for the fixed lightweight trial acceptance."""

from __future__ import annotations

import argparse
import csv
import importlib
import json
from pathlib import Path
from typing import Any


def records(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def render(root: Path, comparison_folder: str = "comparison") -> None:
    matplotlib = importlib.import_module("matplotlib")
    matplotlib.use("Agg")
    plt = importlib.import_module("matplotlib.pyplot")
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    )
    plots = root / "plots"
    plots.mkdir(exist_ok=True)
    comparison = root / "analysis" / comparison_folder
    report = json.loads((comparison / "physical-comparison.json").read_bytes())
    data = records(comparison / "comparison-grid.csv")
    colors = {"component": "#366c94", "lite": "#ce8232"}
    fig, axes = plt.subplots(3, 3, figsize=(15, 9), sharex=True, layout="constrained")
    for row, sid in enumerate(("PV01", "PV02", "PV03")):
        own = [r for r in data if r["station_id"] == sid]
        t = [float(r["sim_elapsed_s"]) / 60 for r in own]
        capacity = report["stations"][sid]["capacity_kw"]
        for version, color in colors.items():
            axes[row, 0].plot(
                t,
                [float(r[version + "_ghi_w_m2"]) for r in own],
                color=color,
                label=version,
                lw=1.1,
                ls="--" if version == "lite" else "-",
            )
            axes[row, 1].plot(
                t,
                [float(r[version + "_p_actual_kw"]) / capacity for r in own],
                color=color,
                lw=1.1,
                label=version + " actual",
            )
            axes[row, 1].plot(
                t,
                [float(r[version + "_p_avail_kw"]) / capacity for r in own],
                color=color,
                lw=0.85,
                ls="--",
                label=version + " available",
            )
        for field, color in [("p_actual_kw", "#9a5858"), ("p_avail_kw", "#50846a")]:
            axes[row, 2].plot(
                t,
                [
                    (float(r["lite_" + field]) - float(r["component_" + field])) / capacity * 100
                    for r in own
                ],
                color=color,
                lw=1,
                label=field,
            )
        for col in range(3):
            axes[row, col].grid(alpha=0.18)
            axes[row, col].axvspan(10, 15, color="#c6b997", alpha=0.12)
        axes[row, 0].set_ylabel(sid + " GHI (W/m2)")
        axes[row, 1].set_ylabel("AC / rated")
        axes[row, 2].set_ylabel("(Lite - component) / rated (%)")
        if row == 0:
            for col in range(3):
                axes[row, col].legend(fontsize=7, ncol=2)
        if row == 2:
            for col in range(3):
                axes[row, col].set_xlabel("Simulation time (min)")
    fig.suptitle("Real 1800 s trials: fixed nine-point aggregate PV vs component/string reference")

    def save(fig: Any, name: str) -> None:
        fig.savefig(plots / (name + ".png"), dpi=170, bbox_inches="tight")
        fig.savefig(plots / (name + ".svg"), bbox_inches="tight")
        plt.close(fig)

    save(fig, "physical-comparison")

    audits = {
        name: json.loads((root / ("analysis/" + folder + "/audit.json")).read_bytes())
        for name, folder in [("V1", "v1"), ("component", "component"), ("lite", "lite-final")]
    }
    report_events = {
        name: records(root / ("analysis/" + folder + "/terminal-reports.csv"))
        for name, folder in [("component", "component"), ("lite", "lite-final")]
    }
    fig, axes = plt.subplots(3, 1, figsize=(12, 8), sharex=True, layout="constrained")
    for row, sid in enumerate(("PV01", "PV02", "PV03")):
        own = [r for r in data if r["station_id"] == sid]
        for name, color in colors.items():
            axes[row].plot(
                [float(r["sim_elapsed_s"]) / 60 for r in own],
                [float(r[name + "_optical_transmittance"]) for r in own],
                color=color,
                label=name + " T",
                lw=1,
            )
            events = [
                float(r["sim_elapsed_s"]) / 60
                for r in report_events[name]
                if r["station_id"] == sid and r["reason"] == "power_deadband"
            ]
            axes[row].plot(
                events,
                [0.02 if name == "component" else 0.07] * len(events),
                "|",
                ms=9,
                color=color,
                label=name + " spontaneous report",
            )
        axes[row].set_ylabel(sid + " transmittance / event rug")
        axes[row].set_ylim(-0.02, 1.05)
        axes[row].axvspan(10, 15, color="#c6b997", alpha=0.12)
        axes[row].grid(alpha=0.18)
        axes[row].legend(fontsize=7, ncol=4)
    axes[-1].set_xlabel("Simulation time (min)")
    fig.suptitle(
        "Frozen cloud response and actual deadband reporting; shaded interval: 10 kW dispatch"
    )
    save(fig, "cloud-telemetry")

    fig, axes = plt.subplots(1, 3, figsize=(14, 4), layout="constrained")
    for idx, kind in enumerate(("component", "lite")):
        for col, reason in enumerate(("periodic", "power_deadband")):
            values = [
                audits[kind]["stations"][sid]["telemetry_reason_counts"].get(reason, 0)
                for sid in ("PV01", "PV02", "PV03")
            ]
            axes[col].bar(
                [i + (idx - 0.5) * 0.35 for i in range(3)],
                values,
                width=0.35,
                color=colors[kind],
                label=kind,
            )
            axes[col].set_xticks([0, 1, 2], ["PV01", "PV02", "PV03"])
            axes[col].set_ylabel("Report attempts" if reason == "periodic" else "Deadband reports")
    cot_keys = ["1", "3", "20", "6", "7", "10"]
    for idx, kind in enumerate(("component", "lite")):
        values = [audits[kind]["iec104"]["cot_counts"].get(k, 0) for k in cot_keys]
        axes[2].bar(
            [i + (idx - 0.5) * 0.35 for i in range(len(cot_keys))],
            values,
            width=0.35,
            color=colors[kind],
            label=kind,
        )
    axes[2].set_xticks(range(len(cot_keys)), ["COT " + k for k in cot_keys], rotation=25)
    axes[2].set_yscale("log")
    axes[2].set_ylabel("P0 ASDUs (log scale)")
    for ax in axes:
        ax.legend()
    save(fig, "communication-comparison")

    costs = []
    station_rows = []
    for name, audit in audits.items():
        r = audit["resources"]
        costs.append(
            dict(
                version=name,
                run_id=audit["run_id"],
                duration_s=r["duration_s"],
                wall_s=r["wall_s"],
                pcap_bytes=r["disk_bytes"]["pcap"],
                jsonl_bytes=r["disk_bytes"]["jsonl"],
                parquet_bytes=r["disk_bytes"]["parquet"],
                other_bytes=r["disk_bytes"]["other"],
                total_bytes=r["disk_bytes"]["total"],
                mb_per_hour=r["disk_bytes"]["total"] / 1e6 * 3600 / r["duration_s"],
                storage_168h_gb=r["disk_168h_bytes_linear"] / 1e9,
                rss_peak_bytes=r["rss_bytes"]["max"],
                cpu_mean_one_core_percent=r["cpu_percent_one_core"]["mean"],
                cpu_peak_one_core_percent=r["cpu_percent_one_core"]["max"],
            )
        )
        for sid, s in audit["stations"].items():
            station_rows.append(
                dict(
                    version=name,
                    station_id=sid,
                    periodic=s["telemetry_reason_counts"].get("periodic", 0),
                    deadband=s["telemetry_reason_counts"].get("power_deadband", 0),
                    power_received=s["ioa"]["1001"]["master_received"],
                    power_stale_s=s["ioa"]["1001"]["stale_seconds"],
                    ghi_received=s["ioa"]["1005"]["master_received"],
                    available_received=s["ioa"]["1008"]["master_received"],
                )
            )
    for name, values in [("resource-comparison", costs), ("communication-stations", station_rows)]:
        with (root / (name + ".csv")).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, list(values[0]))
            writer.writeheader()
            writer.writerows(values)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    bottom = [0.0, 0.0, 0.0]
    for key, color in [
        ("pcap_bytes", "#829aa7"),
        ("jsonl_bytes", "#366c94"),
        ("parquet_bytes", "#ce8232"),
        ("other_bytes", "#a5bcb0"),
    ]:
        vals = [r[key] / 1e6 for r in costs]
        axes[0].bar([0, 1, 2], vals, bottom=bottom, color=color, label=key.removesuffix("_bytes"))
        bottom = [a + b for a, b in zip(bottom, vals, strict=True)]
    axes[0].set_xticks([0, 1, 2], list(audits))
    axes[0].set_ylabel("Retained run directory (MB)")
    axes[0].legend()
    axes[1].bar(
        [0, 1, 2], [r["storage_168h_gb"] for r in costs], color=["#829aa7", "#366c94", "#ce8232"]
    )
    axes[1].set_xticks([0, 1, 2], list(audits))
    axes[1].set_ylabel("Linear 168 h estimate (GB)")
    fig.suptitle("Measured storage; V1 has a different normal operational context")
    save(fig, "resource-comparison")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--comparison-folder", default="comparison")
    args = parser.parse_args()
    render(args.root, args.comparison_folder)


if __name__ == "__main__":
    main()
