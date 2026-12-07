from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from .models import SchedulerParameters
from .scenarios import SCENARIOS
from .schedulers import make_scheduler
from .simulator import SimulationConfig, simulate


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _confidence_summary(frame: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "goodput_mbps",
        "completion_time_ms",
        "delay_p95_ms",
        "retransmissions",
        "out_of_order_bytes",
        "adaptation_delay_ms",
    ]
    rows = []
    for (scenario, scheduler), group in frame.groupby(["scenario", "scheduler"], sort=True):
        row: dict[str, float | str | int] = {"scenario": scenario, "scheduler": scheduler, "runs": len(group)}
        for metric in metrics:
            values = pd.to_numeric(group[metric], errors="coerce").dropna().to_numpy()
            if not len(values):
                row[f"{metric}_mean"] = float("nan")
                row[f"{metric}_ci95"] = float("nan")
                continue
            mean = float(np.mean(values))
            margin = 1.96 * float(np.std(values, ddof=1)) / np.sqrt(len(values)) if len(values) > 1 else 0.0
            row[f"{metric}_mean"] = mean
            row[f"{metric}_ci95"] = margin
        rows.append(row)
    return pd.DataFrame(rows)


def _write_plots(summary: pd.DataFrame, output_dir: Path) -> None:
    for metric, label in [
        ("goodput_mbps_mean", "Goodput (Mbit/s)"),
        ("completion_time_ms_mean", "Completion time (ms)"),
    ]:
        pivot = summary.pivot(index="scenario", columns="scheduler", values=metric)
        ax = pivot.plot(kind="bar", figsize=(11, 5.5), rot=15)
        ax.set_ylabel(label)
        ax.set_xlabel("Scenario")
        ax.grid(axis="y", alpha=0.25)
        ax.figure.tight_layout()
        ax.figure.savefig(output_dir / f"{metric}.png", dpi=180)
        plt.close(ax.figure)

    adaptation = summary[summary["scenario"].isin(["handoff", "burst_loss"])]
    if adaptation["adaptation_delay_ms_mean"].notna().any():
        means = adaptation.pivot(
            index="scenario",
            columns="scheduler",
            values="adaptation_delay_ms_mean",
        )
        errors = adaptation.pivot(
            index="scenario",
            columns="scheduler",
            values="adaptation_delay_ms_ci95",
        ).reindex(columns=means.columns)
        ax = means.plot(kind="bar", yerr=errors, figsize=(11, 5.5), rot=15, capsize=3)
        ax.set_ylabel("Adaptation delay (ms)")
        ax.set_xlabel("Scenario")
        ax.set_title("Time to a 10-point path-share shift (100-packet window)")
        ax.grid(axis="y", alpha=0.25)
        ax.figure.tight_layout()
        ax.figure.savefig(output_dir / "adaptation_delay_ms_mean.png", dpi=180)
        plt.close(ax.figure)


def run_experiments(config_path: Path, output_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = load_config(config_path)
    sim = raw["simulation"]
    proposed = raw["proposed_scheduler"]
    exp = raw["experiment"]
    sim_config = SimulationConfig(
        packets=int(sim["packets"]),
        packet_size_bytes=int(sim["packet_size_bytes"]),
        dispatch_interval_ms=float(sim["dispatch_interval_ms"]),
        loss_window=int(proposed["loss_window"]),
        volatility_windows=int(proposed["volatility_windows"]),
    )
    params = SchedulerParameters(
        lambda_loss=float(proposed["lambda_loss"]),
        gamma_volatility=float(proposed["gamma_volatility"]),
        safety_threshold=float(proposed["safety_threshold"]),
        epsilon=float(proposed["epsilon"]),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    trace_dir = output_dir / "traces"
    if exp.get("save_packet_traces", True):
        trace_dir.mkdir(exist_ok=True)

    records = []
    for seed in range(int(sim["seeds"])):
        for scenario_name in exp["scenarios"]:
            scenario = SCENARIOS[scenario_name]
            for scheduler_name in exp["schedulers"]:
                result = simulate(make_scheduler(scheduler_name), scenario, seed, sim_config, params)
                records.append(result.metrics)
                if exp.get("save_packet_traces", True) and seed == 0:
                    trace_path = trace_dir / f"{scenario_name}__{scheduler_name}.jsonl"
                    with trace_path.open("w", encoding="utf-8") as handle:
                        for row in result.trace:
                            handle.write(json.dumps(row, sort_keys=True) + "\n")

    frame = pd.DataFrame(records)
    frame.to_csv(output_dir / "runs.csv", index=False)
    summary = _confidence_summary(frame)
    summary.to_csv(output_dir / "summary.csv", index=False)
    _write_plots(summary, output_dir)
    return frame, summary
