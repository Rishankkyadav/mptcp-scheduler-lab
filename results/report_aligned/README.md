# Report-aligned simulation extension

Generated with `configs/report_aligned.yaml`: 6 schedulers × 4 scenarios × 5 matched seeds = 120 runs. The earlier mid-semester dataset remains unchanged in `results/pilot/`.

This is a Python discrete-event simulation, not ns-3 and not a Linux kernel scheduler experiment. ECF and BLEST remain inspectable approximations. `olaps_ucb1_proxy` is a simple UCB1-inspired throughput-reward baseline, not a reproduction of the OLAPS paper's full algorithm; do not describe it as a validated OLAPS upper bound.

## Aggregate results

| Scenario | Proposed goodput (Mbit/s) | Round-Robin (Mbit/s) | UCB1 proxy (Mbit/s) | Proposed completion (ms) | Proposed adaptation delay (ms) |
|---|---:|---:|---:|---:|---:|
| Handoff | 20.25 | 9.62 | 11.28 | 856.24 | 34.65 |
| Burst loss | 25.80 | 24.85 | 25.96 | 670.16 | 35.63 |
| Path asymmetry | 23.69 | 24.34 | 23.69 | 729.69 | N/A |
| Progressive congestion | 20.38 | 17.30 | 15.84 | 848.58 | N/A |

Adaptation delay is measured only for abrupt handoff and burst-loss events. It is the elapsed simulated time until a 100-packet rolling Wi-Fi share falls by at least 10 percentage points from the 100-packet pre-event share. A blank value means no measurable shift; static asymmetry and continuously changing congestion have no single event onset under this definition.

## Files and reproduction

- `runs.csv`: all 120 per-run records.
- `summary.csv`: per-scheduler/per-scenario means and approximate 95% confidence intervals.
- `traces/`: packet-level decisions for seed 0.
- `goodput_mbps_mean.png`, `completion_time_ms_mean.png`, and `adaptation_delay_ms_mean.png`: generated from the full matrix.

Reproduce with:

```bash
.venv/bin/mptcp-lab --config configs/report_aligned.yaml --output results/report_aligned
```

The proposed scheduler improves handoff goodput substantially over Round-Robin in this simulation, but does not win every scenario. The UCB1 proxy underperforms it on handoff and progressive congestion; because the proxy is not the full OLAPS algorithm, this result cannot validate the report's expected 85–95% comparison against OLAPS.
