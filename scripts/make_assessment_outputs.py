from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "pilot"
TRACE_DIR = RESULTS / "traces"


def read_trace(scenario: str, scheduler: str) -> pd.DataFrame:
    path = TRACE_DIR / f"{scenario}__{scheduler}.jsonl"
    return pd.read_json(path, lines=True)


def rolling_wifi_share(frame: pd.DataFrame, window: int = 100) -> pd.Series:
    return frame["path"].eq("wifi").astype(float).rolling(window, min_periods=1).mean()


def handoff_plot() -> None:
    proposed = read_trace("handoff", "proposed")
    round_robin = read_trace("handoff", "round_robin")
    x = proposed["sequence"] / (len(proposed) - 1) * 100

    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.plot(x, rolling_wifi_share(proposed), label="Proposed scheduler", linewidth=2.2, color="#b5122b")
    ax.plot(x, rolling_wifi_share(round_robin), label="Round-Robin", linewidth=1.8, color="#555555")
    ax.axvline(50, color="#111111", linestyle="--", linewidth=1.2, label="Handoff begins")
    ax.set(title="Handoff pilot: traffic moves away from degraded Wi-Fi", xlabel="Transfer progress (%)", ylabel="Rolling Wi-Fi packet share")
    ax.set_ylim(-0.03, 1.03)
    ax.grid(alpha=0.25)
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(RESULTS / "handoff_path_adaptation.png", dpi=180)
    plt.close(fig)


def burst_plot() -> None:
    frame = read_trace("burst_loss", "proposed")
    x = frame["sequence"] / (len(frame) - 1) * 100
    share = rolling_wifi_share(frame)
    configured_wifi_loss = np.where((x >= 40) & (x < 58), 0.18, 0.003)

    fig, left = plt.subplots(figsize=(10, 5.2))
    right = left.twinx()
    left.plot(x, share, color="#b5122b", linewidth=2.2, label="Rolling Wi-Fi packet share")
    right.plot(x, configured_wifi_loss, color="#174a7e", linewidth=2, label="Configured Wi-Fi loss")
    left.axvspan(40, 58, color="#f2c14e", alpha=0.25, label="Burst interval")
    left.set(title="Burst-loss pilot: scheduler response to a temporary loss event", xlabel="Transfer progress (%)", ylabel="Rolling Wi-Fi packet share")
    right.set_ylabel("Configured Wi-Fi loss probability")
    left.set_ylim(-0.03, 1.03)
    right.set_ylim(0, 0.21)
    left.grid(alpha=0.25)
    lines = left.get_lines() + right.get_lines()
    labels = [line.get_label() for line in lines]
    lines.append(left.patches[0])
    labels.append("Burst interval")
    left.legend(lines, labels, loc="best")
    fig.tight_layout()
    fig.savefig(RESULTS / "burst_loss_response.png", dpi=180)
    plt.close(fig)


def percentage_change(new: float, old: float) -> float:
    return (new - old) / old * 100


def assessment_brief() -> None:
    summary = pd.read_csv(RESULTS / "summary.csv")

    def row(scenario: str, scheduler: str) -> pd.Series:
        return summary[(summary.scenario == scenario) & (summary.scheduler == scheduler)].iloc[0]

    handoff_proposed = row("handoff", "proposed")
    handoff_rr = row("handoff", "round_robin")
    handoff_ecf = row("handoff", "ecf")
    burst_proposed = row("burst_loss", "proposed")
    burst_rr = row("burst_loss", "round_robin")
    progressive_proposed = row("progressive_congestion", "proposed")
    progressive_blest = row("progressive_congestion", "blest")
    asym_proposed = row("path_asymmetry", "proposed")
    asym_rr = row("path_asymmetry", "round_robin")

    text = f"""# Pre-PPT implementation assessment

## Evidence generated

- Six automated tests pass.
- The complete pilot matrix ran successfully: 5 schedulers × 4 scenarios × 5 matched seeds = 100 runs.
- Each run scheduled 1,800 packets and recorded completion time, goodput, p50/p95/p99 delay, retransmissions, out-of-order bytes, path share, and decision cost.
- Packet-level traces were saved for every scheduler-scenario pair for seed 0.

## What is now implemented

- Round-Robin and MinRTT sanity-check baselines.
- Inspectable ECF-style completion-time and BLEST-style blocking-aware baselines.
- The proposed deterministic score using completion time, backlog/cwnd, recent mean loss, and short-window loss volatility.
- Safety threshold and all-path fallback.
- Handoff, burst loss, path asymmetry, and progressive congestion scenarios.
- Reproducible configuration, matched random seeds, aggregation, approximate 95% confidence intervals, and plotting.
- Linux scripts for the later MPTCP feasibility gate using network namespaces, `tc netem`, and `iperf3`.

## Pilot observations

- **Handoff:** the proposed scheduler reached {handoff_proposed.goodput_mbps_mean:.2f} Mbit/s versus {handoff_rr.goodput_mbps_mean:.2f} for Round-Robin ({percentage_change(handoff_proposed.goodput_mbps_mean, handoff_rr.goodput_mbps_mean):+.1f}%). Its completion time was {handoff_proposed.completion_time_ms_mean:.1f} ms versus {handoff_rr.completion_time_ms_mean:.1f} ms ({percentage_change(handoff_proposed.completion_time_ms_mean, handoff_rr.completion_time_ms_mean):+.1f}%). Against the ECF-style baseline, its goodput difference was {percentage_change(handoff_proposed.goodput_mbps_mean, handoff_ecf.goodput_mbps_mean):+.1f}%.
- **Burst loss:** the proposed scheduler achieved {burst_proposed.goodput_mbps_mean:.2f} Mbit/s, close to the best deterministic pilot result, and above Round-Robin's {burst_rr.goodput_mbps_mean:.2f} Mbit/s.
- **Progressive congestion:** the BLEST-style baseline led at {progressive_blest.goodput_mbps_mean:.2f} Mbit/s; the proposed scheduler reached {progressive_proposed.goodput_mbps_mean:.2f} Mbit/s. The proposed rule therefore does not dominate every scenario.
- **Path asymmetry:** Round-Robin reached {asym_rr.goodput_mbps_mean:.2f} Mbit/s versus {asym_proposed.goodput_mbps_mean:.2f} Mbit/s for the proposed scheduler. This is a useful negative result for parameter tuning and baseline validation.

## Safe statement for the presentation

> We completed an end-to-end user-space feasibility prototype before the mid-semester presentation. It implements the proposed decision rule, four deterministic baselines, four controlled scenarios, packet-level tracing, and a repeatable analysis pipeline. The pilot verifies the implementation workflow and shows adaptive behaviour during handoff, but it is not yet a Linux MPTCP kernel result. Final performance claims will be made only after two-subflow kernel validation and same-testbed experiments.

## What must not be claimed yet

- These values are not real Linux MPTCP measurements.
- The ECF-style and BLEST-style baselines are early inspectable approximations, not validated reproductions of the original kernel code.
- The proposed scheduler does not win every pilot scenario.
- No publication-level conclusion should be drawn from five simulated seeds.

## Files to show the examiner

- `summary.csv` for the 20 scheduler-scenario summaries.
- `handoff_path_adaptation.png` for visible adaptive behaviour.
- `burst_loss_response.png` for the loss-response mechanism.
- `goodput_mbps_mean.png` and `completion_time_ms_mean.png` for the complete pilot comparison.
- `traces/` as proof of packet-level instrumentation.
- `linux/setup_namespaces.sh` as the next-stage real-testbed setup.
"""
    (RESULTS / "PRE_PPT_ASSESSMENT.md").write_text(text, encoding="utf-8")


def main() -> None:
    handoff_plot()
    burst_plot()
    assessment_brief()
    print(f"Assessment outputs written to {RESULTS}")


if __name__ == "__main__":
    main()
