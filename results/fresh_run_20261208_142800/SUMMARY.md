# Fresh run summary

## What was run

One configured matrix was run: 6 schedulers × 4 scenarios × 5 matched seeds. It produced **120 run records**. Technical audit found **120 valid** and **0 invalid or incomplete** records. Each scheduler/scenario cell contains five runs. All technically valid records are included in the primary analysis; low-performing runs were not removed.

## Filter and target

No run-level performance filter or target threshold was found in this checkout. Therefore no pass/fail rate is reported. The configured 20% recent-loss threshold only affects which path the proposed scheduler considers while making each packet decision; it does not exclude experiment runs.

## Observations

- **Handoff:** proposed goodput was 20.25 (n=5) Mbit/s; Round Robin was 9.62 (n=5) Mbit/s. Proposed completion time was 856.24 (n=5) ms versus 1796.18 (n=5) ms.
- **Burst loss:** the OLAPS UCB1 proxy had the highest mean goodput at 25.96 (n=5) Mbit/s; proposed was 25.80 (n=5) Mbit/s.
- **Path asymmetry:** Round Robin reached 24.34 (n=5) Mbit/s; proposed reached 23.69 (n=5) Mbit/s.
- **Progressive congestion:** BLEST-style reached 21.13 (n=5) Mbit/s; proposed reached 20.38 (n=5) Mbit/s.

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
