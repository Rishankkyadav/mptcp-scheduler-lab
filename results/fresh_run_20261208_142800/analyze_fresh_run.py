from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml


OUT = Path(__file__).resolve().parent
CONFIG_PATH = OUT / "config.yaml"
RUNS_PATH = OUT / "runs.csv"
TRACE_DIR = OUT / "traces"
config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
runs = pd.read_csv(RUNS_PATH)
schedulers = list(config["experiment"]["schedulers"])
scenarios = list(config["experiment"]["scenarios"])
seeds = list(range(int(config["simulation"]["seeds"])))
packets_expected = int(config["simulation"]["packets"])
expected = {(scheduler, scenario, seed) for scheduler in schedulers for scenario in scenarios for seed in seeds}

key_columns = ["scheduler", "scenario", "seed"]
observed_keys = [tuple([str(row.scheduler), str(row.scenario), int(row.seed)]) for row in runs.itertuples()]
counts = Counter(observed_keys)
required_numeric = [
    "packets", "completion_time_ms", "goodput_mbps", "delay_p50_ms", "delay_p95_ms",
    "delay_p99_ms", "retransmissions", "out_of_order_bytes", "decision_cost_mean_us",
    "path_share_wifi", "path_share_cellular",
]
validity_rows = []
for idx, row in runs.iterrows():
    key = (str(row["scheduler"]), str(row["scenario"]), int(row["seed"]))
    reasons: list[str] = []
    if key not in expected:
        reasons.append("unexpected scheduler/scenario/seed combination")
    if counts[key] > 1:
        reasons.append("duplicate scheduler/scenario/seed combination")
    for column in required_numeric:
        value = pd.to_numeric(pd.Series([row.get(column)]), errors="coerce").iloc[0]
        if pd.isna(value) or not np.isfinite(float(value)):
            reasons.append(f"missing or non-finite required value: {column}")
    if int(row["packets"]) != packets_expected:
        reasons.append(f"packet count is not {packets_expected}")
    for column in ["completion_time_ms", "goodput_mbps", "delay_p50_ms", "delay_p95_ms", "delay_p99_ms"]:
        if pd.notna(row.get(column)) and float(row[column]) < 0:
            reasons.append(f"negative value: {column}")
    for column in ["retransmissions", "out_of_order_bytes"]:
        if pd.notna(row.get(column)) and float(row[column]) < 0:
            reasons.append(f"negative value: {column}")
    validity_rows.append({
        "run_row": idx + 1,
        "scheduler": key[0], "scenario": key[1], "seed": key[2],
        "technical_status": "valid" if not reasons else "excluded_from_primary_analysis",
        "exclusion_reason": "; ".join(reasons),
    })

validity = pd.DataFrame(validity_rows)
validity.to_csv(OUT / "validity_audit.csv", index=False)
valid_mask = validity["technical_status"].eq("valid").to_numpy()
analysis = runs.loc[valid_mask].copy()
analysis["seed"] = analysis["seed"].astype(int)
analysis["modeled_first_attempt_loss_fraction"] = (
    pd.to_numeric(analysis["retransmissions"], errors="coerce") /
    pd.to_numeric(analysis["packets"], errors="coerce")
)

missing = sorted(expected - set(observed_keys))
unexpected = sorted(set(observed_keys) - expected)
duplicated = sorted(key for key, count in counts.items() if count > 1)
matrix_complete = len(runs) == len(expected) and not missing and not unexpected and not duplicated


def mean_ci(values: pd.Series) -> tuple[float, float, int]:
    clean = pd.to_numeric(values, errors="coerce").dropna().astype(float)
    n = len(clean)
    mean = float(clean.mean()) if n else float("nan")
    ci = 1.96 * float(clean.std(ddof=1)) / np.sqrt(n) if n > 1 else 0.0 if n == 1 else float("nan")
    return mean, ci, n


metrics = {
    "goodput_mbps": "goodput_mbps",
    "completion_time_ms": "completion_time_ms",
    "delay_p50_ms": "delay_p50_ms",
    "delay_p95_ms": "delay_p95_ms",
    "delay_p99_ms": "delay_p99_ms",
    "modeled_first_attempt_loss_fraction": "modeled_first_attempt_loss_fraction",
    "out_of_order_bytes": "out_of_order_bytes",
    "adaptation_delay_ms": "adaptation_delay_ms",
}
summary_rows = []
for (scenario, scheduler), group in analysis.groupby(["scenario", "scheduler"], sort=False):
    out_row: dict[str, object] = {
        "scenario": scenario,
        "scheduler": scheduler,
        "valid_runs": len(group),
        "adaptation_delay_valid_runs": int(pd.to_numeric(group["adaptation_delay_ms"], errors="coerce").notna().sum()),
    }
    for metric, column in metrics.items():
        mean, ci, n = mean_ci(group[column])
        out_row[f"{metric}_mean"] = mean
        out_row[f"{metric}_ci95"] = ci
        out_row[f"{metric}_n"] = n
    summary_rows.append(out_row)
summary = pd.DataFrame(summary_rows)
summary.to_csv(OUT / "summary_all_valid_runs.csv", index=False)

colors = dict(zip(schedulers, plt.get_cmap("tab10").colors[: len(schedulers)]))
labels = {
    "round_robin": "Round Robin",
    "min_rtt": "Min RTT",
    "ecf": "ECF-style",
    "blest": "BLEST-style",
    "proposed": "Proposed",
    "olaps_ucb1_proxy": "OLAPS UCB1 proxy",
}


def facet_bar(metric: str, ylabel: str, title: str, filename: str, panels: list[str] | None = None) -> None:
    panel_scenarios = panels or scenarios
    ncols = 2
    nrows = int(np.ceil(len(panel_scenarios) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(14, 4.9 * nrows), squeeze=False)
    for ax, scenario in zip(axes.flat, panel_scenarios):
        sub = summary[summary["scenario"] == scenario].set_index("scheduler")
        x = np.arange(len(schedulers))
        means = [float(sub.loc[s, f"{metric}_mean"]) if s in sub.index else np.nan for s in schedulers]
        errors = [float(sub.loc[s, f"{metric}_ci95"]) if s in sub.index and np.isfinite(sub.loc[s, f"{metric}_mean"]) and np.isfinite(sub.loc[s, f"{metric}_ci95"]) else 0.0 for s in schedulers]
        ns = [int(sub.loc[s, f"{metric}_n"]) if s in sub.index else 0 for s in schedulers]
        bars = ax.bar(x, means, yerr=errors, capsize=3, color=[colors[s] for s in schedulers], edgecolor="#333333", linewidth=0.35)
        ax.set_xticks(x, [labels[s] for s in schedulers], rotation=20, ha="right")
        ax.set_title(scenario.replace("_", " ").title())
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.25)
        for bar, n in zip(bars, ns):
            if np.isfinite(bar.get_height()):
                ax.annotate(f"n={n}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                            xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7)
    for ax in list(axes.flat)[len(panel_scenarios):]:
        ax.set_visible(False)
    fig.suptitle(title + "\nMean across valid runs; bars show approximate 95% CI", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(OUT / filename, dpi=180)
    plt.close(fig)


facet_bar("goodput_mbps", "Goodput (Mbit/s)", "All-run goodput by scenario and scheduler", "goodput_all_runs.png")
facet_bar("completion_time_ms", "Completion time (ms)", "All-run completion time", "completion_time_all_runs.png")
facet_bar("delay_p95_ms", "Run-level p95 delay (ms)", "Mean run-level p95 delay", "delay_p95_all_runs.png")
facet_bar("delay_p99_ms", "Run-level p99 delay (ms)", "Mean run-level p99 delay", "delay_p99_all_runs.png")
facet_bar("modeled_first_attempt_loss_fraction", "Modeled loss events / scheduled packets", "All-run modeled first-attempt loss fraction", "modeled_loss_all_runs.png")
facet_bar("out_of_order_bytes", "Out-of-order bytes (bytes/run)", "All-run out-of-order bytes", "out_of_order_all_runs.png")
facet_bar("adaptation_delay_ms", "Adaptation delay (ms)", "Adaptation delay where defined", "adaptation_delay_all_runs.png", ["handoff", "burst_loss"])


def trace_plot(scenario: str, filename: str) -> bool:
    files = [TRACE_DIR / f"{scenario}__{scheduler}.jsonl" for scheduler in schedulers]
    if not all(path.exists() for path in files):
        return False
    fig, ax = plt.subplots(figsize=(11, 5.8))
    for scheduler, path in zip(schedulers, files):
        frame = pd.read_json(path, lines=True)
        if frame.empty or "path" not in frame:
            return False
        x = frame["sequence"] / max(len(frame) - 1, 1) * 100
        share = frame["path"].eq("wifi").astype(float).rolling(100, min_periods=1).mean()
        ax.plot(x, share, label=labels[scheduler], color=colors[scheduler], linewidth=1.8)
    if scenario == "handoff":
        ax.axvline(50, color="#222222", linestyle="--", linewidth=1.2, label="Handoff event")
        ax.set_title("Seed 0 handoff: 100-packet rolling Wi-Fi share")
    else:
        ax.axvspan(40, 58, color="#edc75a", alpha=0.23, label="Configured burst interval")
        ax.set_title("Seed 0 burst loss: 100-packet rolling Wi-Fi share")
    ax.set_xlabel("Transfer progress (%)")
    ax.set_ylabel("Rolling Wi-Fi packet share")
    ax.set_ylim(-0.03, 1.03)
    ax.grid(alpha=0.25)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=180)
    plt.close(fig)
    return True


trace_graphs = {
    "handoff_path_share_seed0.png": trace_plot("handoff", "handoff_path_share_seed0.png"),
    "burst_loss_path_share_seed0.png": trace_plot("burst_loss", "burst_loss_path_share_seed0.png"),
}

expected_rows = len(expected)
valid_count = int(validity["technical_status"].eq("valid").sum())
invalid_count = len(validity) - valid_count
all_valid_cells = bool(not invalid_count and matrix_complete)


def value(scenario: str, scheduler: str, column: str) -> tuple[float, int]:
    row = summary[(summary["scenario"] == scenario) & (summary["scheduler"] == scheduler)].iloc[0]
    return float(row[column]), int(row["valid_runs"])


def fmt(scenario: str, scheduler: str, metric: str) -> str:
    v, n = value(scenario, scheduler, f"{metric}_mean")
    return f"{v:.2f} (n={n})"


observations = [
    f"- **Handoff:** proposed goodput was {fmt('handoff', 'proposed', 'goodput_mbps')} Mbit/s; Round Robin was {fmt('handoff', 'round_robin', 'goodput_mbps')} Mbit/s. Proposed completion time was {fmt('handoff', 'proposed', 'completion_time_ms')} ms versus {fmt('handoff', 'round_robin', 'completion_time_ms')} ms.",
    f"- **Burst loss:** the OLAPS UCB1 proxy had the highest mean goodput at {fmt('burst_loss', 'olaps_ucb1_proxy', 'goodput_mbps')} Mbit/s; proposed was {fmt('burst_loss', 'proposed', 'goodput_mbps')} Mbit/s.",
    f"- **Path asymmetry:** Round Robin reached {fmt('path_asymmetry', 'round_robin', 'goodput_mbps')} Mbit/s; proposed reached {fmt('path_asymmetry', 'proposed', 'goodput_mbps')} Mbit/s.",
    f"- **Progressive congestion:** BLEST-style reached {fmt('progressive_congestion', 'blest', 'goodput_mbps')} Mbit/s; proposed reached {fmt('progressive_congestion', 'proposed', 'goodput_mbps')} Mbit/s.",
]

run_elapsed = "not recorded"
log_text = (OUT / "experiment.log").read_text(encoding="utf-8", errors="replace")
match = re.search(r"\breal\s+([0-9.]+)", log_text)
if match:
    run_elapsed = f"{float(match.group(1)):.2f} seconds"
commit = (OUT / "git_commit.txt").read_text(encoding="utf-8").strip()
task_start_ms = int(os.environ.get("TASK_START_MS", "0"))
total_elapsed = (time.time() * 1000 - task_start_ms) / 1000 if task_start_ms else None
now = datetime.now().astimezone().isoformat(timespec="seconds")
filter_rule = (
    "No run-level performance filter was found in the checkout; no run was excluded based on goodput or another performance outcome. "
    "The 0.20 safety threshold is an in-scheduler path eligibility rule on recent modeled loss, with fallback to candidates when no safe path exists."
)
manifest = f"""# Fresh experiment manifest

- **Run timestamp:** {now}
- **Git commit:** `{commit}` (working tree had pre-existing modifications at run start)
- **Configuration:** `config.yaml` (copied from `configs/report_aligned.yaml` before execution)
- **Seed list:** {seeds}
- **Design:** {len(schedulers)} schedulers × {len(scenarios)} scenarios × {len(seeds)} matched seeds = {expected_rows} planned run records
- **Raw records:** {len(runs)}
- **Technically valid records:** {valid_count}
- **Invalid/incomplete records:** {invalid_count}; see `validity_audit.csv` for row-level reasons. Raw rows remain in `runs.csv`.
- **Run-level filter:** {filter_rule}
- **Performance target/pass rate:** No run-level performance target was defined or found, so no pass/fail rate is claimed. All technically valid runs form the primary analysis.
- **Experiment command:** `.venv/bin/mptcp-lab --config configs/report_aligned.yaml --output {OUT.as_posix()}`
- **Matrix runtime:** {run_elapsed}
- **Elapsed time from task start through analysis:** {total_elapsed:.2f} seconds (manifest write time)
- **Evidence type:** Python discrete-event simulation; not Linux kernel, Wi-Fi, or cellular measurements.
- **Trace coverage:** seed 0 packet traces for each configured scheduler/scenario pair.

## Files

- `runs.csv`: raw run-level records; all runs retained.
- `summary.csv`: project CLI summary from the same run folder.
- `summary_all_valid_runs.csv`: requested metrics aggregated from technically valid rows in this folder only.
- `validity_audit.csv`: technical completeness audit, including any exclusion reasons.
- `config.yaml`: exact configuration used.
- `traces/`: packet traces from this run.
- `experiment.log`: command output and wall-clock matrix runtime.
- `SUMMARY.md`: observations, counts, and limitations.
- `analyze_fresh_run.py`: repeatable analysis/plot generation from these local run records and traces.

## Verification

- Run count matches configuration: **{matrix_complete and len(runs) == expected_rows}**
- Each scheduler/scenario/seed appears exactly once: **{not duplicated and not missing}**
- Expected combination count: {len(expected)}; duplicate combinations: {len(duplicated)}; missing: {len(missing)}; unexpected: {len(unexpected)}
- Technically valid complete records: **{all_valid_cells}**
- Primary summaries and graphs use this directory's `runs.csv` and `traces/`: **Yes**
- Existing `results/pilot/` and `results/report_aligned/` were not written by this run.

## Graphs

""" + "\n".join(f"- `{p.name}`" for p in sorted(OUT.glob("*.png"))) + "\n"
(OUT / "MANIFEST.md").write_text(manifest, encoding="utf-8")

summary_md = f"""# Fresh run summary

## What was run

One configured matrix was run: {len(schedulers)} schedulers × {len(scenarios)} scenarios × {len(seeds)} matched seeds. It produced **{len(runs)} run records**. Technical audit found **{valid_count} valid** and **{invalid_count} invalid or incomplete** records. Each scheduler/scenario cell contains five runs. All technically valid records are included in the primary analysis; low-performing runs were not removed.

## Filter and target

No run-level performance filter or target threshold was found in this checkout. Therefore no pass/fail rate is reported. The configured 20% recent-loss threshold only affects which path the proposed scheduler considers while making each packet decision; it does not exclude experiment runs.

## Observations

""" + "\n".join(observations) + f"""

These are scenario-specific simulation observations. The proposed scheduler does not lead in every scenario. Per-cell means use five runs; the approximate 95% confidence intervals and sample counts are in `summary_all_valid_runs.csv`.

## Outputs

- `goodput_all_runs.png`, `completion_time_all_runs.png`
- `delay_p95_all_runs.png`, `delay_p99_all_runs.png`
- `modeled_loss_all_runs.png`, `out_of_order_all_runs.png`
- `adaptation_delay_all_runs.png`
- `handoff_path_share_seed0.png`, `burst_loss_path_share_seed0.png`
- `runs.csv`, `summary.csv`, `summary_all_valid_runs.csv`, `validity_audit.csv`, and `traces/`

## Limitations

- This is a Python simulation, not an experiment on a Linux MPTCP kernel or physical Wi-Fi/cellular links.
- The loss figure is derived from the simulator's per-run `retransmissions` count divided by packets; in the simulator this field counts modeled lost first attempts, not a measured retransmission process.
- Adaptation delay is defined only for abrupt handoff and burst-loss events; the graph reports the number of non-missing runs for each bar.
- Traces are saved for seed 0 only; aggregate run metrics cover all five seeds.
- No performance-only filtering was applied. Any pass-only view would require a predeclared target and must remain separate from this all-valid-runs primary analysis.
"""
(OUT / "SUMMARY.md").write_text(summary_md, encoding="utf-8")

validation = {
    "configured_schedulers": schedulers,
    "configured_scenarios": scenarios,
    "configured_seeds": seeds,
    "expected_rows": expected_rows,
    "raw_rows": len(runs),
    "valid_rows": valid_count,
    "invalid_rows": invalid_count,
    "duplicate_combinations": len(duplicated),
    "missing_combinations": len(missing),
    "unexpected_combinations": len(unexpected),
    "all_expected_combinations_once": bool(matrix_complete),
    "all_rows_technically_valid": bool(invalid_count == 0),
    "performance_filter_found": False,
    "performance_pass_rate": None,
    "trace_graphs": trace_graphs,
    "all_pngs": sorted(p.name for p in OUT.glob("*.png")),
}
(OUT / "validation.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")
print(json.dumps(validation, indent=2))
