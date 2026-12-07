# Pilot evidence

Generated on macOS from the user-space scheduling simulator.

- 5 schedulers × 4 scenarios × 5 matched seeds = 100 runs.
- Each run schedules 1,800 packets.
- `runs.csv` contains raw run metrics.
- `summary.csv` contains means and approximate 95% confidence-interval margins.
- `traces/` contains packet-level state and decisions for seed 0.
- The PNG files compare goodput and completion time.

These outputs verify that the decision rules, scenario changes, tracing, aggregation, and plotting pipeline run end to end. They are not Linux MPTCP kernel measurements and should be labelled **user-space pilot simulation** in the presentation.

Before reporting final experimental results, run the Linux feasibility gate in `linux/`, confirm two MPTCP subflows, validate each baseline against trace cases, and repeat the experiment matrix on the common kernel testbed.
