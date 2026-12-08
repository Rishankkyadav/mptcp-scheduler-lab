#!/usr/bin/env python3
"""Generate report figures and derived tables from the project evidence.

Inputs are read-only. Outputs are written only below reports/endsemester_btp/.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "reports" / "endsemester_btp"
FIG = OUT / "figures"
DATA = OUT / "data"
# Pin this report build to the newly completed, audited dataset. Changing this
# path is an explicit decision so older run folders cannot silently reappear.
SIM_DIR = ROOT / "results" / "fresh_run_20261208_142800"
LINUX_DIR = ROOT / "results" / "linux_scheduler"
BASELINE_DIR = ROOT / "results" / "linux" / "20261203-baseline-02"

SCENARIOS = ["handoff", "burst_loss", "path_asymmetry", "progressive_congestion"]
SCHEDULERS = [
    "round_robin",
    "min_rtt",
    "ecf",
    "blest",
    "proposed",
    "olaps_ucb1_proxy",
]
SCHEDULER_LABELS = {
    "round_robin": "Round-Robin",
    "min_rtt": "MinRTT",
    "ecf": "ECF-inspired",
    "blest": "BLEST-inspired",
    "proposed": "Proposed",
    "olaps_ucb1_proxy": "UCB1 OLAPS proxy",
}
SCENARIO_LABELS = {
    "handoff": "Handoff",
    "burst_loss": "Burst loss",
    "path_asymmetry": "Path asymmetry",
    "progressive_congestion": "Progressive congestion",
}
COLORS = {
    "round_robin": "#666666",
    "min_rtt": "#2878B5",
    "ecf": "#2A9D8F",
    "blest": "#8064A2",
    "proposed": "#C6283D",
    "olaps_ucb1_proxy": "#E68A00",
}
METRICS = [
    "goodput_mbps",
    "completion_time_ms",
    "delay_p50_ms",
    "delay_p95_ms",
    "delay_p99_ms",
    "retransmissions",
    "out_of_order_bytes",
    "decision_cost_mean_us",
    "adaptation_delay_ms",
    "path_share_wifi",
    "path_share_cellular",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def mean_sd_margin(values: list[float]) -> tuple[float | None, float | None, float | None, int]:
    values = [v for v in values if math.isfinite(v)]
    n = len(values)
    if not n:
        return None, None, None, 0
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if n > 1 else None
    margin = 1.96 * sd / math.sqrt(n) if sd is not None else None
    return mean, sd, margin, n


def load_simulation() -> tuple[list[dict[str, str]], dict[tuple[str, str], dict[str, float | int | None]]]:
    rows = read_csv(SIM_DIR / "runs.csv")
    assert len(rows) == 120, f"Expected 120 canonical simulation records, found {len(rows)}"
    assert set(r["scenario"] for r in rows) == set(SCENARIOS)
    assert set(r["scheduler"] for r in rows) == set(SCHEDULERS)
    assert set(int(r["seed"]) for r in rows) == {0, 1, 2, 3, 4}
    counts = Counter((r["scenario"], r["scheduler"]) for r in rows)
    assert len(counts) == 24 and set(counts.values()) == {5}

    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[(row["scenario"], row["scheduler"])].append(row)
    summary: dict[tuple[str, str], dict[str, float | int | None]] = {}
    summary_rows: list[dict[str, object]] = []
    for scenario in SCENARIOS:
        for scheduler in SCHEDULERS:
            group = grouped[(scenario, scheduler)]
            derived: dict[str, float | int | None] = {"runs": len(group)}
            for metric in METRICS:
                vals = []
                for row in group:
                    raw = row.get(metric, "")
                    if raw not in ("", "nan", "NaN", "None"):
                        vals.append(float(raw))
                mean, sd, margin, n = mean_sd_margin(vals)
                derived[f"{metric}_mean"] = mean
                derived[f"{metric}_sd"] = sd
                derived[f"{metric}_ci95"] = margin
                derived[f"{metric}_n"] = n
            summary[(scenario, scheduler)] = derived
            out: dict[str, object] = {
                "scenario": scenario,
                "scheduler": scheduler,
                "runs": len(group),
            }
            out.update(derived)
            summary_rows.append(out)

    # Check the report-aligned source summary for its six published measures.
    source_summary = {
        (r["scenario"], r["scheduler"]): r
        for r in read_csv(SIM_DIR / "summary.csv")
    }
    assert len(source_summary) == 24
    for key, derived in summary.items():
        src = source_summary[key]
        for metric in [
            "goodput_mbps",
            "completion_time_ms",
            "delay_p95_ms",
            "retransmissions",
            "out_of_order_bytes",
            "adaptation_delay_ms",
        ]:
            expected = src[f"{metric}_mean"]
            observed = derived[f"{metric}_mean"]
            if expected in ("", "nan", "NaN") and observed is None:
                continue
            assert abs(float(expected) - float(observed)) < 1e-4, (key, metric, expected, observed)
    write_csv(DATA / "simulation_summary_derived.csv", summary_rows)
    write_csv(DATA / "simulation_runs_used.csv", rows)
    return rows, summary


def linux_evidence() -> dict[str, object]:
    baseline_rows = read_csv(BASELINE_DIR / "raw" / "runs.csv")
    assert len(baseline_rows) == 3
    elapsed = [float(r["elapsed_seconds"]) for r in baseline_rows]
    goodput = [float(r["goodput_mbps"]) for r in baseline_rows]
    for row in baseline_rows:
        assert int(row["bytes"]) == 67108864
        assert row["socket_protocol"] == "262"
        assert int(row["active_subflows"]) == 2
    elapsed_stats = mean_sd_margin(elapsed)
    goodput_stats = mean_sd_margin(goodput)
    write_csv(DATA / "linux_64m_stock_runs.csv", baseline_rows)

    comparison = read_csv(LINUX_DIR / "comparison.csv")
    assert len(comparison) == 2
    assert {r["run_id"] for r in comparison} == {
        "stock-handoff-16m-02",
        "proposed-handoff-16m-01",
    }
    valid = {}
    for row in comparison:
        assert int(row["transfer_bytes"]) == 16777216
        assert row["socket_protocol"] == "262"
        assert int(row["active_subflows"]) == 2
        run_dir = LINUX_DIR / row["run_id"]
        client = json.loads((run_dir / "client.log").read_text(encoding="utf-8").strip())
        server = json.loads((run_dir / "server.log").read_text(encoding="utf-8").strip())
        assert client["socket_protocol"] == server["socket_protocol"] == 262
        assert client["bytes_sent"] == server["bytes_received"] == 16777216
        assert abs(float(client["elapsed_seconds"]) - float(row["elapsed_seconds"])) < 1e-6
        valid[row["scheduler"]] = row
    write_csv(DATA / "linux_16m_valid_comparison.csv", comparison)

    trace_path = LINUX_DIR / "proposed-handoff-16m-01" / "path-choice-trace.txt"
    trace_lines = trace_path.read_text(encoding="utf-8").splitlines()
    markers = [i for i, line in enumerate(trace_lines) if "HANDOFF_PROFILE_APPLIED" in line]
    assert len(markers) == 1, f"Expected one handoff trace marker; found {len(markers)}"
    marker = markers[0]
    pattern = re.compile(r"mptcp_schedlab_pick: saddr=(\S+) daddr=(\S+)")
    directions: dict[str, Counter[str]] = {
        "before_client_to_server": Counter(),
        "after_client_to_server": Counter(),
        "before_reverse": Counter(),
        "after_reverse": Counter(),
    }
    for i, line in enumerate(trace_lines):
        match = pattern.search(line)
        if not match:
            continue
        src, dst = match.groups()
        phase = "before" if i < marker else "after"
        if src.startswith("10.10.") and dst.startswith("10.20."):
            direction = "client_to_server"
        elif src.startswith("10.20.") and dst.startswith("10.10."):
            direction = "reverse"
        else:
            continue
        key = f"{phase}_{direction}"
        directions[key]["Path 1" if src.endswith(".1.2") and dst.endswith(".1.2") else "Path 2"] += 1
    expected = json.loads(
        (LINUX_DIR / "proposed-handoff-16m-01" / "path-choice-summary.json").read_text(encoding="utf-8")
    )
    for phase in ("before", "after"):
        for path, label in [
            ("10.10.1.2->10.20.1.2", "Path 1"),
            ("10.10.2.2->10.20.2.2", "Path 2"),
        ]:
            assert directions[f"{phase}_client_to_server"][label] == expected[f"{phase}_handoff"][path]
    path_choice = {}
    choice_rows = []
    for phase in ("before", "after"):
        c = directions[f"{phase}_client_to_server"]
        total = sum(c.values())
        path_choice[phase] = {
            "path1_count": c["Path 1"],
            "path2_count": c["Path 2"],
            "total_client_to_server": total,
            "path1_share_percent": 100 * c["Path 1"] / total if total else None,
            "path2_share_percent": 100 * c["Path 2"] / total if total else None,
            "reverse_direction": dict(directions[f"{phase}_reverse"]),
        }
        choice_rows.append({
            "phase": phase,
            **path_choice[phase],
        })
    write_csv(DATA / "linux_path_choice_counts.csv", choice_rows)
    write_csv(DATA / "linux_64m_summary.csv", [{
        "runs": len(baseline_rows),
        "elapsed_mean_s": elapsed_stats[0],
        "elapsed_sample_sd_s": elapsed_stats[1],
        "elapsed_min_s": min(elapsed),
        "elapsed_max_s": max(elapsed),
        "goodput_mean_mbps": goodput_stats[0],
        "goodput_sample_sd_mbps": goodput_stats[1],
        "goodput_min_mbps": min(goodput),
        "goodput_max_mbps": max(goodput),
    }])
    return {
        "baseline_64m": {
            "rows": baseline_rows,
            "elapsed_mean_s": elapsed_stats[0],
            "elapsed_sd_s": elapsed_stats[1],
            "elapsed_min_s": min(elapsed),
            "elapsed_max_s": max(elapsed),
            "goodput_mean_mbps": goodput_stats[0],
            "goodput_sd_mbps": goodput_stats[1],
            "goodput_min_mbps": min(goodput),
            "goodput_max_mbps": max(goodput),
        },
        "comparison_16m": valid,
        "path_choice": path_choice,
    }


def style() -> None:
    plt.rcParams.update({
        "font.family": "Times New Roman",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "figure.titlesize": 13,
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.8,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
    })


def save_figure(fig: plt.Figure, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_architecture() -> None:
    fig, ax = plt.subplots(figsize=(10.8, 5.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.axis("off")
    def box(x: float, y: float, w: float, h: float, text: str, edge: str = "#333333",
            face: str = "white", fontsize: int = 10, weight: str = "normal") -> None:
        patch = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.08",
            linewidth=1.2, edgecolor=edge, facecolor=face,
        )
        ax.add_patch(patch)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fontsize, fontweight=weight, wrap=True)
    def arrow(x1: float, y1: float, x2: float, y2: float, color: str) -> None:
        ax.add_patch(FancyArrowPatch(
            (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13,
            linewidth=1.5, color=color, connectionstyle="arc3,rad=0.0",
        ))
    box(0.35, 2.0, 2.0, 1.0, "Sender application\nordered byte stream", "#333333", "#f8f8f8", 10)
    box(3.1, 2.0, 2.2, 1.0, "MPTCP scheduler\nscore eligible paths", "#C6283D", "#fff5f6", 10, "bold")
    box(7.45, 3.15, 2.0, 0.9, "Receiver\nreassembles stream", "#333333", "#f8f8f8", 10)
    box(5.7, 3.75, 1.35, 0.72, "Wi-Fi-like\nPath 1", "#2878B5", "#eef6fc", 9)
    box(5.7, 1.05, 1.35, 0.72, "Cellular-like\nPath 2", "#2A9D8F", "#eefaf6", 9)
    arrow(2.35, 2.5, 3.1, 2.5, "#333333")
    arrow(5.3, 2.65, 5.7, 4.05, "#2878B5")
    arrow(5.3, 2.3, 5.7, 1.42, "#2A9D8F")
    arrow(7.05, 4.1, 7.45, 3.72, "#2878B5")
    arrow(7.05, 1.42, 7.45, 3.45, "#2A9D8F")
    ax.text(5.0, 4.72, "Decision uses current path state: RTT, delivery rate, backlog, loss and loss variation",
            ha="center", va="center", color="#333333", fontsize=9)
    ax.text(5.0, 0.42, "Four modeled conditions: handoff  •  burst loss  •  path asymmetry  •  progressive congestion",
            ha="center", va="center", color="#6a1b2a", fontsize=9, fontweight="bold")
    fig.suptitle("Project system and evaluation scenarios", y=0.98, fontweight="bold")
    fig.tight_layout()
    save_figure(fig, "fig01_project_architecture")


def get_metric(summary: dict, scenario: str, scheduler: str, metric: str) -> tuple[float, float]:
    row = summary[(scenario, scheduler)]
    mean = row[f"{metric}_mean"]
    error = row[f"{metric}_ci95"]
    if mean is None:
        return float("nan"), 0.0
    return float(mean), float(error or 0.0)


def plot_scenario_metric(summary: dict, metric: str, ylabel: str, filename: str,
                         lower_better: bool = False) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12.0, 7.4), sharex=False)
    width = 0.12
    x = np.arange(len(SCHEDULERS))
    for ax, scenario in zip(axes.flat, SCENARIOS):
        means, errs = zip(*(get_metric(summary, scenario, s, metric) for s in SCHEDULERS))
        bars = ax.bar(
            x, means, width=0.72, color=[COLORS[s] for s in SCHEDULERS],
            edgecolor="white", linewidth=0.5,
            yerr=errs, capsize=2.5, error_kw={"elinewidth": 0.8, "capthick": 0.8},
        )
        ax.set_xticks(x, [SCHEDULER_LABELS[s] for s in SCHEDULERS], rotation=24, ha="right")
        ax.set_title(SCENARIO_LABELS[scenario], fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.24)
        ax.set_axisbelow(True)
        if lower_better:
            best_i = int(np.nanargmin(means))
        else:
            best_i = int(np.nanargmax(means))
        bars[best_i].set_edgecolor("#111111")
        bars[best_i].set_linewidth(1.2)
    fig.suptitle(
        f"{ylabel} across the fresh Python simulation runs",
        y=0.99, fontweight="bold",
    )
    fig.text(
        0.5, 0.01,
        "Bars show the mean of five matched-seed runs; whiskers show descriptive 95% normal-approximation margins.",
        ha="center", fontsize=8,
    )
    fig.tight_layout(rect=[0.01, 0.05, 0.99, 0.95])
    save_figure(fig, filename)


def plot_tail_delay(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8))
    x = np.arange(len(SCENARIOS))
    width = 0.12
    for ax, metric, title in [
        (axes[0], "delay_p95_ms", "95th-percentile delay"),
        (axes[1], "delay_p99_ms", "99th-percentile delay"),
    ]:
        for j, scheduler in enumerate(SCHEDULERS):
            means = [get_metric(summary, scenario, scheduler, metric)[0] for scenario in SCENARIOS]
            ax.bar(
                x + (j - (len(SCHEDULERS) - 1) / 2) * width, means,
                width=width, color=COLORS[scheduler], label=SCHEDULER_LABELS[scheduler],
                edgecolor="white", linewidth=0.4,
            )
        ax.set_xticks(x, [SCENARIO_LABELS[s] for s in SCENARIOS], rotation=19, ha="right")
        ax.set_title(title, fontweight="bold")
        ax.set_ylabel("Modeled delay (ms)")
        ax.grid(axis="y", alpha=0.22)
        ax.set_axisbelow(True)
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.01), frameon=False)
    fig.suptitle("Simulated tail delay by scenario and scheduler", y=1.01, fontweight="bold")
    fig.tight_layout(rect=[0, 0.1, 1, 0.95])
    save_figure(fig, "fig04_sim_tail_delay")


def plot_proxy_metrics(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.9))
    x = np.arange(len(SCENARIOS))
    width = 0.12
    for ax, metric, title, ylabel, divisor in [
        (axes[0], "retransmissions", "Modeled first-attempt loss events", "Events per run", 1.0),
        (axes[1], "out_of_order_bytes", "Modeled out-of-order bytes", "MB per run (decimal)", 1_000_000.0),
    ]:
        for j, scheduler in enumerate(SCHEDULERS):
            values = [
                get_metric(summary, scenario, scheduler, metric)[0] / divisor
                for scenario in SCENARIOS
            ]
            ax.bar(
                x + (j - (len(SCHEDULERS) - 1) / 2) * width, values,
                width=width, color=COLORS[scheduler], label=SCHEDULER_LABELS[scheduler],
                edgecolor="white", linewidth=0.4,
            )
        ax.set_xticks(x, [SCENARIO_LABELS[s] for s in SCENARIOS], rotation=19, ha="right")
        ax.set_title(title, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.22)
        ax.set_axisbelow(True)
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.01), frameon=False)
    fig.suptitle("Model-generated loss and ordering indicators", y=1.01, fontweight="bold")
    fig.text(
        0.5, -0.05,
        "Both panels are simulator proxies; they are not packet-capture retransmissions or TCP receiver-buffer measurements.",
        ha="center", fontsize=8,
    )
    fig.tight_layout(rect=[0, 0.12, 1, 0.94])
    save_figure(fig, "fig05_sim_proxy_metrics")


def plot_adaptation(summary: dict) -> None:
    fig, ax = plt.subplots(figsize=(8.9, 4.6))
    scenarios = ["handoff", "burst_loss"]
    x = np.arange(len(scenarios))
    width = 0.12
    for j, scheduler in enumerate(SCHEDULERS):
        vals = [get_metric(summary, s, scheduler, "adaptation_delay_ms")[0] for s in scenarios]
        errs = [get_metric(summary, s, scheduler, "adaptation_delay_ms")[1] for s in scenarios]
        ax.bar(
            x + (j - (len(SCHEDULERS) - 1) / 2) * width,
            vals, width=width, color=COLORS[scheduler], label=SCHEDULER_LABELS[scheduler],
            yerr=errs, capsize=2, edgecolor="white", linewidth=0.4,
        )
    ax.set_xticks(x, [SCENARIO_LABELS[s] for s in scenarios])
    ax.set_ylabel("Adaptation delay (ms)")
    ax.set_title("Time to a defined path-share response", fontweight="bold")
    ax.grid(axis="y", alpha=0.22)
    ax.set_axisbelow(True)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12), frameon=False)
    fig.text(
        0.5, -0.13,
        "Definition: first 100-packet window with at least a 10-point Wi-Fi-share reduction from the 100-packet pre-event window.",
        ha="center", fontsize=8,
    )
    fig.tight_layout(rect=[0, 0.19, 1, 0.98])
    save_figure(fig, "fig06_sim_adaptation")


def load_trace(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def plot_seed0_path_share() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.5), sharey=True)
    for ax, scenario, events in [
        (axes[0], "handoff", [(50, "handoff")]),
        (axes[1], "burst_loss", [(40, "burst starts"), (58, "burst ends")]),
    ]:
        for scheduler in ["round_robin", "proposed"]:
            trace = load_trace(SIM_DIR / "traces" / f"{scenario}__{scheduler}.jsonl")
            seq = np.asarray([int(r["sequence"]) for r in trace])
            wifi = np.asarray([1.0 if r["path"] == "wifi" else 0.0 for r in trace])
            window = 100
            if len(wifi) >= window:
                shares = np.convolve(wifi, np.ones(window) / window, mode="valid")
                centers = (np.arange(len(shares)) + (window - 1) / 2) / max(len(wifi) - 1, 1) * 100
                ax.plot(
                    centers, shares, color=COLORS[scheduler], linewidth=1.7,
                    label=SCHEDULER_LABELS[scheduler],
                )
        for progress, label in events:
            ax.axvline(progress, color="#333333", linestyle="--", linewidth=1.0)
            ax.text(progress + 1, 0.96, label, rotation=90, va="top", fontsize=7, color="#333333")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 1.02)
        ax.set_xlabel("Transfer progress (%)")
        ax.set_title(SCENARIO_LABELS[scenario], fontweight="bold")
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Wi-Fi packet share (rolling 100 packets)")
    axes[1].legend(loc="lower left", frameon=True)
    fig.suptitle("Illustrative seed-0 path decisions", y=1.01, fontweight="bold")
    fig.text(0.5, -0.04, "A single trace illustrates behavior; this is not a five-seed average.", ha="center", fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 0.95])
    save_figure(fig, "fig07_seed0_path_share")


def plot_linux_topology() -> None:
    fig, ax = plt.subplots(figsize=(10.8, 5.0))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.axis("off")
    def box(x, y, w, h, text, color, fill):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.08",
                           linewidth=1.3, edgecolor=color, facecolor=fill)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9, wrap=True)
    def arrow(p1, p2, color, style="-"):
        ax.annotate("", xy=p2, xytext=p1, arrowprops={"arrowstyle":"<->","lw":1.5,"color":color,"linestyle":style})
    box(0.45, 2.3, 2.3, 1.35, "Client namespace\nMPTCP socket\n10.10.1.2 / 10.10.2.2", "#333333", "#f5f5f5")
    box(4.85, 2.3, 2.3, 1.35, "Router namespace\nip forwarding\nqdisc impairment point", "#333333", "#fffaf0")
    box(9.2, 2.3, 2.3, 1.35, "Server namespace\nMPTCP socket\n10.20.1.2 / 10.20.2.2", "#333333", "#f5f5f5")
    arrow((2.75, 3.25), (4.85, 3.25), "#2878B5")
    arrow((7.15, 3.25), (9.2, 3.25), "#2878B5")
    arrow((2.75, 2.68), (4.85, 2.68), "#2A9D8F")
    arrow((7.15, 2.68), (9.2, 2.68), "#2A9D8F")
    ax.text(3.8, 3.75, "Path 1 • 10 ms • 20 Mbit/s • 0.2% loss", ha="center", color="#1f5c8a", fontsize=8)
    ax.text(8.2, 3.75, "Path 1 • same routed veth path", ha="center", color="#1f5c8a", fontsize=8)
    ax.text(3.8, 2.13, "Path 2 • 35 ms • 10 Mbit/s • 0.5% loss", ha="center", color="#247b6a", fontsize=8)
    ax.text(8.2, 2.13, "Path 2 • separate routed veth path", ha="center", color="#247b6a", fontsize=8)
    ax.text(6.0, 5.1, "Isolated Debian 12 Linux VM • network namespaces • veth links • tc netem", ha="center",
            fontsize=10, fontweight="bold")
    ax.text(6.0, 1.0, "At 4 s, Path 1 changes to 120 ms, 5 Mbit/s and 1% loss.\nThis models an impairment; it is not a physical Wi-Fi/cellular radio test.",
            ha="center", va="center", fontsize=9, color="#6a1b2a")
    fig.suptitle("Linux MPTCP testbed topology", y=0.98, fontweight="bold")
    fig.tight_layout()
    save_figure(fig, "fig08_linux_testbed_topology")


def plot_linux_path_choice(linux: dict) -> None:
    phases = ["before", "after"]
    p1 = [linux["path_choice"][p]["path1_count"] for p in phases]
    p2 = [linux["path_choice"][p]["path2_count"] for p in phases]
    shares1 = [linux["path_choice"][p]["path1_share_percent"] for p in phases]
    shares2 = [linux["path_choice"][p]["path2_share_percent"] for p in phases]
    x = np.arange(2)
    fig, ax = plt.subplots(figsize=(7.8, 4.6))
    ax.bar(x, p1, color="#2878B5", label="Path 1")
    ax.bar(x, p2, bottom=p1, color="#2A9D8F", label="Path 2")
    for i in range(2):
        ax.text(x[i], p1[i] / 2, f"Path 1\n{p1[i]} ({shares1[i]:.1f}%)",
                ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        ax.text(x[i], p1[i] + p2[i] / 2, f"Path 2\n{p2[i]} ({shares2[i]:.1f}%)",
                ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    ax.set_xticks(x, ["Before handoff", "After handoff"])
    ax.set_ylabel("Client-to-server scheduler invocations")
    ax.set_title("Proposed-kernel path choices around the handoff", fontweight="bold")
    ax.legend(loc="upper center", ncol=2, frameon=False)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    fig.text(0.5, -0.02, "Reverse-direction trace records are excluded; counts are scheduler decisions, not packet or byte shares.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    save_figure(fig, "fig09_linux_path_choice")


def plot_linux_comparison(linux: dict) -> None:
    rows = linux["comparison_16m"]
    keys = ["stock", "proposed"]
    labels = [
        "Stock\n6.1.0-57-cloud-arm64",
        "Proposed\n6.1.192-mptcp-lab",
    ]
    colors = ["#2878B5", "#C6283D"]
    elapsed = [float(rows[k]["elapsed_seconds"]) for k in keys]
    goodput = [float(rows[k]["goodput_mbps"]) for k in keys]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.6))
    for ax, vals, ylabel, title in [
        (axes[0], elapsed, "Elapsed time (s)", "16 MiB handoff transfer time"),
        (axes[1], goodput, "Goodput (Mbit/s)", "16 MiB handoff goodput"),
    ]:
        bars = ax.bar(np.arange(2), vals, color=colors, width=0.58)
        ax.set_xticks(np.arange(2), labels, fontsize=7.5)
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontweight="bold")
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
        for bar, value in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                    f"{value:.2f}", ha="center", va="bottom", fontsize=9)
    fig.suptitle("One verified Linux handoff observation per mode (n=1)", y=1.01, fontweight="bold")
    fig.text(0.5, -0.04,
             "The run used different kernel releases and unseeded netem loss; the observed difference is descriptive only.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=[0, 0.06, 1, 0.95])
    save_figure(fig, "fig10_linux_16m_observation")


def plot_linux_baseline(linux: dict) -> None:
    rows = linux["baseline_64m"]["rows"]
    elapsed = [float(r["elapsed_seconds"]) for r in rows]
    goodput = [float(r["goodput_mbps"]) for r in rows]
    metrics = [
        (elapsed, linux["baseline_64m"]["elapsed_mean_s"], linux["baseline_64m"]["elapsed_sd_s"],
         "Elapsed time (s)", "Three 64 MiB stock-kernel handoff feasibility runs"),
        (goodput, linux["baseline_64m"]["goodput_mean_mbps"], linux["baseline_64m"]["goodput_sd_mbps"],
         "Goodput (Mbit/s)", "Three 64 MiB stock-kernel handoff feasibility runs"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.5))
    for ax, (vals, mean, sd, ylabel, title) in zip(axes, metrics):
        x = np.arange(1, len(vals) + 1)
        ax.scatter(x, vals, s=52, color="#2878B5", zorder=3, label="Observed run")
        ax.axhline(mean, color="#C6283D", linewidth=1.5, label=f"Mean {mean:.2f}")
        if sd is not None:
            ax.axhspan(mean - sd, mean + sd, color="#C6283D", alpha=0.12, label="±1 sample SD")
        ax.set_xticks(x, [f"Run {i}" for i in x])
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontweight="bold", fontsize=9)
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=7)
    fig.suptitle("Stock Linux 64 MiB feasibility set (kept separate from 16 MiB trial)", y=1.01, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    save_figure(fig, "fig11_linux_64m_feasibility")


def plot_linux_dashboard(linux: dict) -> None:
    """Compact view of all measured Linux evidence used in the report."""
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.6))
    ax = axes[0, 0]
    phases = ["before", "after"]
    p1 = [linux["path_choice"][p]["path1_count"] for p in phases]
    p2 = [linux["path_choice"][p]["path2_count"] for p in phases]
    bars1 = ax.bar(phases, p1, color="#2878B5", label="Path 1")
    bars2 = ax.bar(phases, p2, bottom=p1, color="#2A9D8F", label="Path 2")
    for i, phase in enumerate(phases):
        c = linux["path_choice"][phase]
        ax.text(i, p1[i] / 2, f"{p1[i]}  ({c['path1_share_percent']:.1f}%)",
                ha="center", va="center", color="white", fontsize=11, fontweight="bold")
        ax.text(i, p1[i] + p2[i] / 2, f"{p2[i]}  ({c['path2_share_percent']:.1f}%)",
                ha="center", va="center", color="white", fontsize=11, fontweight="bold")
    ax.set_title("Proposed-kernel choices around handoff", fontsize=14, fontweight="bold")
    ax.set_ylabel("Scheduler invocations", fontsize=12)
    ax.legend(handles=[bars1, bars2], frameon=False, fontsize=10)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    ax = axes[0, 1]
    compare = linux["comparison_16m"]
    goodput = [float(compare[k]["goodput_mbps"]) for k in ["stock", "proposed"]]
    elapsed = [float(compare[k]["elapsed_seconds"]) for k in ["stock", "proposed"]]
    bars = ax.bar(["Stock\n6.1.0-57", "Proposed\n6.1.192-lab"], goodput,
                  color=["#2878B5", "#C6283D"], width=0.58)
    for bar, value, seconds in zip(bars, goodput, elapsed):
        ax.text(bar.get_x() + bar.get_width()/2, value + 0.2,
                f"{value:.2f} Mbit/s\n{seconds:.2f} s",
                ha="center", va="bottom", fontsize=10)
    ax.set_ylim(0, max(goodput) * 1.35)
    ax.set_ylabel("Goodput", fontsize=12)
    ax.set_title("One verified 16 MiB transfer per mode", fontsize=14, fontweight="bold")
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    baseline = linux["baseline_64m"]
    rows = baseline["rows"]
    x = np.arange(1, len(rows) + 1)
    ax = axes[1, 0]
    vals = [float(r["goodput_mbps"]) for r in rows]
    ax.scatter(x, vals, s=70, color="#2878B5", zorder=3)
    ax.axhline(baseline["goodput_mean_mbps"], color="#C6283D", linewidth=2,
               label=f"Mean {baseline['goodput_mean_mbps']:.2f}")
    ax.axhspan(baseline["goodput_mean_mbps"] - baseline["goodput_sd_mbps"],
               baseline["goodput_mean_mbps"] + baseline["goodput_sd_mbps"],
               color="#C6283D", alpha=0.12, label="±1 sample SD")
    ax.set_xticks(x, [f"Run {i}" for i in x])
    ax.set_ylabel("Goodput (Mbit/s)", fontsize=12)
    ax.set_title("Three stock-kernel 64 MiB transfers", fontsize=14, fontweight="bold")
    ax.legend(frameon=False, fontsize=10)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    ax = axes[1, 1]
    vals = [float(r["elapsed_seconds"]) for r in rows]
    ax.scatter(x, vals, s=70, color="#2A9D8F", zorder=3)
    ax.axhline(baseline["elapsed_mean_s"], color="#C6283D", linewidth=2,
               label=f"Mean {baseline['elapsed_mean_s']:.2f}")
    ax.axhspan(baseline["elapsed_mean_s"] - baseline["elapsed_sd_s"],
               baseline["elapsed_mean_s"] + baseline["elapsed_sd_s"],
               color="#C6283D", alpha=0.12, label="±1 sample SD")
    ax.set_xticks(x, [f"Run {i}" for i in x])
    ax.set_ylabel("Elapsed time (s)", fontsize=12)
    ax.set_title("Same three stock-kernel transfers", fontsize=14, fontweight="bold")
    ax.legend(frameon=False, fontsize=10)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    fig.suptitle("Linux MPTCP testbed observations", fontsize=18, fontweight="bold", y=0.99)
    fig.text(
        0.5, 0.01,
        "Different kernels and unseeded netem loss in the 16 MiB pair: descriptive only. "
        "Path values count scheduler calls, not packets or bytes.",
        ha="center", fontsize=10,
    )
    fig.tight_layout(rect=[0.02, 0.055, 0.98, 0.94], h_pad=2.0, w_pad=1.8)
    save_figure(fig, "fig12_linux_evidence_dashboard")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    style()
    _, sim_summary = load_simulation()
    linux = linux_evidence()
    (DATA / "linux_evidence_summary.json").write_text(
        json.dumps(linux, indent=2, default=str) + "\n", encoding="utf-8"
    )
    plot_architecture()
    plot_scenario_metric(sim_summary, "goodput_mbps", "Goodput (Mbit/s)", "fig02_sim_goodput")
    plot_scenario_metric(sim_summary, "completion_time_ms", "Completion time (ms)",
                         "fig03_sim_completion_time", lower_better=True)
    plot_tail_delay(sim_summary)
    plot_proxy_metrics(sim_summary)
    plot_adaptation(sim_summary)
    plot_seed0_path_share()
    plot_linux_topology()
    plot_linux_path_choice(linux)
    plot_linux_comparison(linux)
    plot_linux_baseline(linux)
    plot_linux_dashboard(linux)
    print(f"Generated report assets in {OUT}")
    print(f"Python simulation evidence: {len(read_csv(SIM_DIR / 'runs.csv'))} runs from {SIM_DIR}.")
    print("Linux trace-derived path choices:")
    print(json.dumps(linux["path_choice"], indent=2))


if __name__ == "__main__":
    main()
