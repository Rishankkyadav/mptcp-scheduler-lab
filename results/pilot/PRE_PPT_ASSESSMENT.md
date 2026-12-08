# Pre-PPT implementation assessment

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

- **Handoff:** the proposed scheduler reached 20.25 Mbit/s versus 9.62 for Round-Robin (+110.5%). Its completion time was 856.2 ms versus 1796.2 ms (-52.3%). Against the ECF-style baseline, its goodput difference was +2.8%.
- **Burst loss:** the proposed scheduler achieved 25.80 Mbit/s, close to the best deterministic pilot result, and above Round-Robin's 24.85 Mbit/s.
- **Progressive congestion:** the BLEST-style baseline led at 21.13 Mbit/s; the proposed scheduler reached 20.38 Mbit/s. The proposed rule therefore does not dominate every scenario.
- **Path asymmetry:** Round-Robin reached 24.34 Mbit/s versus 23.69 Mbit/s for the proposed scheduler. This is a useful negative result for parameter tuning and baseline validation.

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
