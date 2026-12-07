# Pre-PPT implementation assessment

## Evidence generated

- Eight automated tests pass.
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
- Safe Linux namespace scripts and a real MPTCP transfer tool using network namespaces and `tc netem`.
- A separate six-scheduler/four-scenario/five-seed simulation extension with an explicitly approximate UCB1 baseline and a defined event-response metric.

The report-aligned extension is in `results/report_aligned/`. It does **not** make the simplified UCB1 proxy a faithful OLAPS implementation or satisfy the report's expected OLAPS comparison. Its full scenario results, including cases where the proposed scheduler does not win, are retained and summarized alongside the plots.

## Linux feasibility check (separate from the pilot)

After the simulation pilot, three real 64 MiB MPTCP handoff transfers completed in an isolated Debian 12 guest. All three raw socket captures verified two simultaneous subflows. Mean goodput was 4.36 Mbit/s (sample SD 0.40); mean transfer time was 123.73 s (sample SD 10.91). The tested Linux 6.1 kernel exposes no runtime scheduler selector, so these are measurements of its built-in behavior—not measurements of the proposed scheduler.

The full four-scenario Linux matrix was not run. Do not combine these handoff measurements with the 100 user-space simulation runs or describe the pilot plots as kernel results.

## Pilot observations

- **Handoff:** the proposed scheduler reached 20.25 Mbit/s versus 9.62 for Round-Robin (+110.5%). Its completion time was 856.2 ms versus 1796.2 ms (-52.3%). Against the ECF-style baseline, its goodput difference was +2.8%.
- **Burst loss:** the proposed scheduler achieved 25.80 Mbit/s, close to the best deterministic pilot result, and above Round-Robin's 24.85 Mbit/s.
- **Progressive congestion:** the BLEST-style baseline led at 21.13 Mbit/s; the proposed scheduler reached 20.38 Mbit/s. The proposed rule therefore does not dominate every scenario.
- **Path asymmetry:** Round-Robin reached 24.34 Mbit/s versus 23.69 Mbit/s for the proposed scheduler. This is a useful negative result for parameter tuning and baseline validation.

## Safe statement for the presentation

> We completed an end-to-end user-space feasibility prototype before the mid-semester presentation. It implements the proposed decision rule, four deterministic baselines, four controlled scenarios, packet-level tracing, and a repeatable analysis pipeline. The pilot verifies the implementation workflow and shows adaptive behaviour during handoff, but it is not yet a Linux MPTCP kernel result. Final performance claims will be made only after two-subflow kernel validation and same-testbed experiments.

> **Current update:** A separate Linux 6.1 feasibility check now verifies real MPTCP sockets and two simultaneous subflows in three 64 MiB handoff transfers. This confirms the Linux test path works; it does not run the proposed scheduler. The comparison charts remain user-space simulation results, and a complete four-scenario Linux scheduler comparison is still future work.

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
