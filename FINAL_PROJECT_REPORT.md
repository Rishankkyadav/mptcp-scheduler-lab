# Adaptive Multipath TCP Packet Scheduling
## Implementation, Simulation Results, and Linux Feasibility Report

**Working project title:** Deterministic Adaptive Packet Scheduling for Multipath TCP  
**Authors / institution / supervisor:** Add the names and details from the team's original report  
**Evidence snapshot:** 4 December 2026  
**Status:** Consolidated prototype report. Simulation results and real-kernel feasibility measurements are deliberately reported separately.

> **Scope note:** This report consolidates the implemented work and evidence currently present in this repository. The proposed scheduler has been integrated into a separately built Linux 6.1 kernel and verified on a real MPTCP connection; this does not establish a faithful OLAPS reproduction, a statistically supported performance improvement, or completion of the full four-scenario Linux experiment.

## Abstract

Multipath TCP (MPTCP) can use multiple network paths in one connection, but packet placement becomes difficult when paths differ in latency, capacity, loss, and congestion. This project implements a deterministic user-space scheduling prototype that scores candidate paths using estimated completion time, bytes in flight, recent loss, and loss volatility. It compares the proposed rule with Round-Robin, MinRTT, and simplified ECF- and BLEST-inspired baselines in a reproducible discrete-event simulator.

The report-aligned simulation contains 120 runs: six schedulers, four scenarios, and five matched random seeds. The proposed scheduler's strongest result is in the simulated handoff case, where mean goodput is 20.25 Mbit/s compared with 9.62 Mbit/s for Round-Robin. It does not win every scenario. A UCB1-inspired throughput-learning scheduler was added as an explicitly labelled OLAPS proxy; it is not the full OLAPS algorithm and cannot validate the source report's expected OLAPS comparison.

A separate Linux testbed used a Debian 12 virtual machine with MPTCP enabled. Three 64 MiB handoff transfers with the stock kernel scheduler verified two active subflows and averaged 4.36 Mbit/s. Because stock Linux 6.1 has no runtime scheduler selector, the proposed score was integrated into a separately built kernel by replacing its built-in send-path choice logic and adding a decision tracepoint. One 16 MiB handoff run per scheduler completed over two active subflows; the proposed trace shifted from 29.3% path-2 decisions before the handoff to 83.7% after it. The two measured goodputs were 8.43 Mbit/s (stock) and 13.43 Mbit/s (proposed), but one run per mode is only a functional demonstration, not evidence of a general performance gain.

**Keywords:** Multipath TCP, MPTCP, packet scheduling, path selection, discrete-event simulation, Linux network namespaces.

## 1. Introduction

### 1.1 Problem

An MPTCP connection can establish subflows over different interfaces or routes. A scheduler chooses which path carries each outgoing packet. Always choosing the lowest-latency path can underuse capacity on another path; distributing packets evenly can send traffic to a path that has become slow or lossy. Delayed arrivals can also increase packet reordering and head-of-line blocking.

The project's engineering question is:

> Can a deterministic path-selection rule that accounts for estimated completion time, outstanding data, recent loss, and loss volatility adapt to changing two-path conditions in a small reproducible simulation?

This is a prototype question, not a claim of production performance or kernel-level improvement.

### 1.2 Objectives

1. Implement a proposed path-scoring rule and transparent baseline schedulers.
2. Exercise the schedulers under handoff, burst loss, static path asymmetry, and progressive congestion.
3. Record run-level measurements and packet-level decisions so that results can be reproduced and inspected.
4. Add an event-response measurement for handoff and burst-loss scenarios.
5. Establish that real MPTCP traffic can run over two paths in an isolated Linux testbed.
6. Clearly identify what the evidence does not establish.

### 1.3 Scope and non-goals

**Completed:** a Python discrete-event simulation, a 100-run five-scheduler pilot, a 120-run six-scheduler report-aligned extension, automated tests, plotting and aggregation, safe Linux namespace tooling, three verified stock-kernel Linux MPTCP handoff transfers, and a patched-kernel proposed-scheduler demonstration with a one-run stock comparison.

**Not completed:** the full four-scenario Linux experiment matrix, a statistically supported Linux scheduler comparison, a faithful OLAPS implementation, a validated reproduction of the original ECF/BLEST implementations, or an ns-3 implementation. The simulated baselines are not presented as Linux kernel baselines.

## 2. System and scheduler design

### 2.1 Proposed deterministic score

For each eligible path `i`, the simulator estimates:

```text
T_i = SRTT_i + B_i / R_i
score_i = T_i
          * (1 + B_i / cwnd_i)
          * (1 + lambda * L_i * (1 + gamma * V_i))
```

Where:

- `SRTT_i` is the smoothed round-trip time in seconds.
- `B_i` is the modeled number of bytes in flight.
- `R_i` is the estimated path delivery rate in bytes per second.
- `cwnd_i` is the modeled congestion window in bytes.
- `L_i` is recent mean loss.
- `V_i` is the standard deviation of recent loss-window values.
- `lambda` and `gamma` control loss and volatility penalties.

The scheduler selects the path with the lowest score among paths whose recent loss is at or below the safety threshold. If no path is under the threshold, it falls back to considering all eligible paths. A path is eligible when it has modeled congestion-window space; if none has space, all paths are considered. This is a simulator decision rule, not kernel code.

### 2.2 Baselines

| Scheduler | Implemented behavior | Qualification |
|---|---|---|
| Round-Robin | Alternates through eligible paths in name order. | Simple distribution baseline. |
| MinRTT | Selects the path with the lowest modeled smoothed RTT. | Does not directly account for loss or completion time. |
| ECF | Selects the smallest estimated completion time, `RTT + backlog/rate`. | Inspectable ECF-style approximation, not a validated reproduction. |
| BLEST | Adds a blocking penalty to estimated completion time relative to draining a congestion window on the lowest-RTT path. | Inspectable BLEST-style approximation, not a validated reproduction. |
| Proposed | Applies the completion-time, backlog, loss, and volatility score above. | Deterministic user-space prototype. |
| `olaps_ucb1_proxy` | Uses UCB1 path selection with delayed simulated throughput reward. | Proxy only; not a faithful OLAPS implementation. |

The proxy initially explores each eligible path, then selects using:

```text
mean_reward(path) + sqrt(2 * ln(total_observations) / path_observations)
```

Reward is derived from simulated packet goodput, clipped to `[0, 1]`, and delivered to the scheduler when the simulated packet-arrival event occurs. This simplified reward model, its non-stationary behavior, and the absence of the full OLAPS mechanisms are material limitations.

## 3. Experimental method

### 3.1 Simulation model

The simulator processes 1,800 packet-dispatch events per run. Each packet is 1,200 bytes; dispatches are spaced 0.35 ms apart. At each dispatch, it updates path conditions, drains modeled arrivals, updates smoothed RTT and delivery rate, processes any delayed scheduler feedback, selects a path, and schedules service and arrival events.

Path runtime tracks modeled bytes in flight, pending arrival times, recent loss windows, and sent/lost packet counts. The initial congestion window is derived from a bandwidth-delay product with a minimum of ten packets and a factor of 1.25. Simulated RTT and delivery-rate estimates use an exponential update with weights 0.875 for the previous estimate and 0.125 for the current scenario condition.

The simulator is deliberately lightweight. It does not implement the complete TCP/MPTCP protocol, Linux congestion-control algorithms, real ACK processing, or real retransmission timers. A sampled first-attempt loss adds a modeled delay penalty and is counted in the output loss/retransmission field; it is not an actual retransmitted packet on a socket.

### 3.2 Simulation configuration

| Setting | Value |
|---|---:|
| Packets per run | 1,800 |
| Packet size | 1,200 bytes |
| Dispatch interval | 0.35 ms |
| Random seeds | 0 through 4 |
| Scheduler/scenario combinations | 6 × 4 |
| Total report-aligned runs | 120 |
| Proposed loss-window length | 10 outcomes |
| Loss-volatility history | Up to 6 windows |
| Proposed safety threshold | 0.20 recent loss |
| `lambda` | 5.0 |
| `gamma` | 3.0 |

The five-scheduler pilot contains 100 runs. The report-aligned 120-run matrix includes those five scheduler groups plus 20 runs for the UCB1 proxy. The pilot and extension should not be added together and described as 220 independent scheduler/scenario/seed cases.

### 3.3 Scenario definitions

Rates are in Mbit/s, RTTs in milliseconds, and loss values are probabilities.

| Scenario | Wi-Fi-like path | Cellular-like path | Change |
|---|---|---|---|
| Handoff | Before midpoint: 22 ms, 22 Mbit/s, 0.003 loss. After midpoint: 125 ms, 2.5 Mbit/s, 0.08 loss. | Before midpoint: 65 ms, 10 Mbit/s, 0.008 loss. After midpoint: 38 ms, 18 Mbit/s, 0.005 loss. | Abrupt reciprocal change at 50% of packet progress. |
| Burst loss | 24 ms, 20 Mbit/s; loss is 0.18 from 40% to 58% progress and 0.003 otherwise. | 48 ms, 12 Mbit/s, 0.006 loss. | Temporary loss burst on the low-RTT path. |
| Path asymmetry | 18 ms, 5 Mbit/s, 0.002 loss. | 82 ms, 26 Mbit/s, 0.006 loss. | Static case where low latency and high capacity are on different paths. |
| Progressive congestion | RTT = `20 + 95p` ms; rate = `22 - 18p` Mbit/s; loss = `0.002 + 0.045p`. | 52 ms, 13 Mbit/s, 0.006 loss. | Wi-Fi-like path degrades continuously as progress `p` moves from 0 to 1. |

### 3.4 Measurements

- **Goodput:** total simulated application bytes divided by modeled transfer completion time.
- **Completion time:** time of the last modeled packet arrival.
- **p95 delay:** 95th percentile of modeled arrival time minus packet dispatch time.
- **Loss/retransmission count:** number of sampled first-attempt losses; it is a simulation proxy, not a packet capture of retransmissions.
- **Out-of-order bytes:** modeled packet size multiplied by the number of arrivals observed while the next expected sequence number was missing. This is a simplified ordering measure, not a TCP receiver-buffer measurement.
- **Adaptation delay:** for handoff and burst loss only, time from the configured event index until a subsequent 100-packet window has at least a 10-percentage-point reduction in Wi-Fi path share relative to the preceding 100-packet pre-event window. Static asymmetry and continuous congestion do not have a single event onset under this definition; their values are blank/N/A.
- **Decision cost:** measured host execution time for scheduler choice. It is included in run-level data but is sensitive to the host and is not used as a network-performance claim.

Per-run measurements are in `results/report_aligned/runs.csv`. The summary reports means and a normal-approximation 95% confidence-interval margin:

```text
margin = 1.96 * sample_standard_deviation / sqrt(5)
```

There are only five seeds per cell. These intervals are descriptive, are not t-distribution intervals, and do not establish statistical significance.

## 4. Simulation results

The following table contains all 24 scheduler/scenario aggregate rows. Goodput and completion time are reported as mean `+/-` 95% confidence-interval margin. Other columns are means. Out-of-order values are bytes as defined by the simulator proxy.

| Scenario | Scheduler | Goodput +/- CI95 (Mbit/s) | Completion +/- CI95 (ms) | p95 delay (ms) | Loss events | Out-of-order (bytes) | Adapt delay (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| burst_loss | blest | 25.81 +/- 0.63 | 669.94 +/- 16.92 | 29.74 | 45.6 | 1161360 | 48.47 |
| burst_loss | ecf | 25.81 +/- 0.63 | 669.94 +/- 16.92 | 29.74 | 45.6 | 1161360 | 48.47 |
| burst_loss | min_rtt | 25.81 +/- 0.63 | 669.94 +/- 16.92 | 29.74 | 45.6 | 1160880 | 48.47 |
| burst_loss | olaps_ucb1_proxy | 25.96 +/- 0.35 | 665.86 +/- 9.13 | 53.71 | 48.8 | 1399920 | 34.65 |
| burst_loss | proposed | 25.80 +/- 0.52 | 670.16 +/- 13.51 | 47.77 | 34.4 | 1655280 | 35.63 |
| burst_loss | round_robin | 24.85 +/- 0.31 | 695.36 +/- 8.71 | 59.84 | 41.4 | 1449120 | N/A |
| handoff | blest | 19.71 +/- 0.44 | 877.14 +/- 19.07 | 134.32 | 16.0 | 1714800 | 34.65 |
| handoff | ecf | 19.71 +/- 0.44 | 877.14 +/- 19.07 | 134.32 | 16.0 | 1714800 | 34.65 |
| handoff | min_rtt | 19.71 +/- 0.44 | 877.14 +/- 19.07 | 134.32 | 16.0 | 1714800 | 34.65 |
| handoff | olaps_ucb1_proxy | 11.28 +/- 0.15 | 1532.19 +/- 20.05 | 557.04 | 28.0 | 1929360 | 34.65 |
| handoff | proposed | 20.25 +/- 1.22 | 856.24 +/- 48.47 | 131.62 | 15.8 | 1887840 | 34.65 |
| handoff | round_robin | 9.62 +/- 0.12 | 1796.18 +/- 22.49 | 821.89 | 34.8 | 1798320 | 40.95 |
| path_asymmetry | blest | 23.69 +/- 0.48 | 729.69 +/- 14.77 | 41.45 | 11.4 | 1710240 | N/A |
| path_asymmetry | ecf | 23.69 +/- 0.48 | 729.69 +/- 14.77 | 41.45 | 11.4 | 1710240 | N/A |
| path_asymmetry | min_rtt | 23.69 +/- 0.48 | 729.69 +/- 14.77 | 41.45 | 11.4 | 1710240 | N/A |
| path_asymmetry | olaps_ucb1_proxy | 23.69 +/- 0.48 | 729.69 +/- 14.76 | 42.12 | 11.2 | 1708560 | N/A |
| path_asymmetry | proposed | 23.69 +/- 0.48 | 729.69 +/- 14.77 | 41.45 | 11.4 | 1710240 | N/A |
| path_asymmetry | round_robin | 24.34 +/- 0.81 | 710.64 +/- 23.13 | 41.45 | 10.4 | 1659840 | N/A |
| progressive_congestion | blest | 21.13 +/- 0.43 | 818.01 +/- 16.51 | 130.16 | 23.0 | 1780560 | N/A |
| progressive_congestion | ecf | 21.13 +/- 0.43 | 818.01 +/- 16.51 | 130.16 | 23.0 | 1780560 | N/A |
| progressive_congestion | min_rtt | 20.65 +/- 0.36 | 836.94 +/- 14.54 | 146.15 | 27.0 | 1712400 | N/A |
| progressive_congestion | olaps_ucb1_proxy | 15.84 +/- 0.31 | 1091.68 +/- 21.20 | 233.21 | 28.4 | 1764720 | N/A |
| progressive_congestion | proposed | 20.38 +/- 0.56 | 848.58 +/- 23.15 | 130.79 | 25.2 | 1918080 | N/A |
| progressive_congestion | round_robin | 17.30 +/- 0.50 | 999.77 +/- 29.29 | 176.79 | 27.6 | 1863840 | N/A |

### 4.1 Interpretation

- **Handoff:** proposed goodput is 20.25 Mbit/s versus 9.62 Mbit/s for Round-Robin, approximately 110.5% higher in this simulation. Proposed completion time is 856.24 ms versus 1796.18 ms, approximately 52.3% lower. Proposed p95 delay is also much lower than Round-Robin's. This is the clearest favorable result.
- **Burst loss:** proposed goodput is 25.80 Mbit/s, close to the deterministic baselines and below the proxy's 25.96 Mbit/s. Proposed loss-event count is lower than those baselines, but its modeled out-of-order-byte count is higher. The scheduler therefore shows a tradeoff rather than an unqualified win.
- **Path asymmetry:** Round-Robin has the highest goodput at 24.34 Mbit/s. Proposed, MinRTT, ECF, and BLEST produce approximately 23.69 Mbit/s. The proposed rule does not dominate the static case.
- **Progressive congestion:** BLEST/ECF lead at 21.13 Mbit/s; proposed reaches 20.38 Mbit/s. The UCB1 proxy is substantially lower at 15.84 Mbit/s.
- **Adaptation:** proposed reaches the defined path-share threshold in 34.65 ms for handoff and 35.63 ms for burst loss. This is a simulator metric under the stated 100-packet definition, not an observed device or kernel reaction time.
- **OLAPS comparison:** the UCB1 proxy is not OLAPS. Its poor handoff and progressive-congestion performance is preserved rather than tuned away or omitted. The source report's expected 85-95% relationship to OLAPS cannot be verified from this proxy.

These are evidence from a small simulator and five seeds. The results are useful for implementation checks and hypothesis generation, not broad performance conclusions.

## 5. Real Linux MPTCP feasibility experiment

### 5.1 Environment and topology

The host is macOS on Apple silicon. Docker Desktop's LinuxKit 6.12.76 kernel had MPTCP disabled. The testbed was therefore run in an isolated Debian 12 Lima virtual machine using Linux `6.1.0-57-cloud-arm64` with `CONFIG_MPTCP=y` and MPTCP enabled.

The namespace topology contains a client, a router, and a server. Two routed paths are configured through the router. Baseline path settings were:

| Path | Delay | Rate | Loss |
|---|---:|---:|---:|
| Path 1 | 10 ms | 20 Mbit/s | 0.2% |
| Path 2 | 35 ms | 10 Mbit/s | 0.5% |

The handoff impairment began four seconds into the transfer and degraded Path 1 to 120 ms delay, 5 Mbit/s, and 1% loss. The three original 64 MiB feasibility runs used the stock kernel scheduler. The separate 16 MiB proposed-scheduler comparison is described in Section 5.3.

### 5.2 Results and verification

Three 64 MiB transfers completed in the handoff scenario. Every run transferred 67,108,864 bytes; client and server reported socket protocol 262 (`SO_PROTOCOL`), and the verifier found two established MPTCP TCP child sockets in the captured state.

| Run | Elapsed time (s) | Goodput (Mbit/s) | MPTCP protocol check | Active subflows |
|---:|---:|---:|---|---:|
| 1 | 127.278 | 4.218 | Passed at both endpoints | 2 |
| 2 | 132.426 | 4.054 | Passed at both endpoints | 2 |
| 3 | 111.489 | 4.815 | Passed at both endpoints | 2 |
| **Mean** | **123.731** | **4.363** | **All runs passed** | **2** |

Sample standard deviation was 10.910 seconds for elapsed time and 0.401 Mbit/s for goodput. These three measurements establish a focused MPTCP handoff test path; they are not a full scenario comparison and must not be mixed with the simulator table.

### 5.3 Patched-kernel scheduler demonstration

The stock Debian `6.1.0-57-cloud-arm64` kernel exposes no runtime scheduler selector. The proposed logic was therefore integrated into Debian Linux source `6.1.192-3` by replacing the built-in MPTCP send-path selection function and adding the `mptcp_schedlab_pick` tracepoint. The resulting `6.1.192-mptcp-lab` image was installed alongside the stock image and selected for the proposed run through a one-time GRUB entry. GRUB was explicitly configured to keep the stock kernel as its persistent default, and a normal reboot to stock was verified after the trial. The Debian source signature was verified with the Debian maintainer keyring before installing the locally built image.

The kernel score uses RTT plus queued bytes divided by pacing rate, a backlog-to-cwnd factor, and a loss penalty. Kernel-only estimates use `lost_out / packets_out` as current loss and `rttvar_us / srtt_us` as variability; these are approximations, not the simulator's historical loss-window estimates. The patch and build evidence are indexed in Section 10.

One 16 MiB handoff run per mode completed. Both endpoints reported `SO_PROTOCOL=262`, and the raw `ss -Mnti` verifier found two simultaneously established subflows in one snapshot for each run.

| Scheduler | Kernel | Elapsed time (s) | Goodput (Mbit/s) | Bytes transferred | Active subflows |
|---|---|---:|---:|---:|---:|
| Stock | `6.1.0-57-cloud-arm64` | 15.919 | 8.431 | 16,777,216 | 2 |
| Proposed | `6.1.192-mptcp-lab` | 9.994 | 13.430 | 16,777,216 | 2 |

An earlier stock attempt is preserved but excluded because its raw capture showed at most one active subflow; the comparison uses the corrected run with two simultaneously established subflows.

The proposed decision trace recorded client-to-server Path 1/Path 2 choices of 551/228 before the handoff and 37/190 after the handoff marker. Path 2 therefore accounted for 29.3% and 83.7% of the respective recorded choices. These counts are scheduler invocations, not packet or byte shares; a reverse-direction trace record is preserved separately. The observed goodput difference is descriptive only: this is one run per scheduler, with unseeded `tc netem` loss, and does not establish a performance advantage.

### 5.4 Linux test limitations

- The stock Debian 6.1 kernel has no runtime scheduler selector or scheduler list. The proposed logic is built into a separate patched kernel, not selectable at runtime.
- The proposed score's loss and variability inputs are Linux TCP metric proxies and are not equivalent to the simulator's historical statistics.
- `TCP_IS_MPTCP` returned `EOPNOTSUPP` on this kernel. Verification used `SO_PROTOCOL=262` at both endpoints plus raw `ss -Mnti` evidence.
- The `subflows:` field on the parent socket did not match the visible established child count in the observed captures. The verifier therefore checks an established MPTCP parent and at least two established `tcp-ulp-mptcp` child sockets in the same capture.
- Only one 16 MiB run per scheduler was made; this is a functional comparison, not a statistically meaningful study. The full four-scenario Linux matrix remains unrun.
- Linux qdisc loss realizations are not seeded or matched between runs; repeated comparisons should account for this.

## 6. Problems encountered and how they were addressed

| Problem | Evidence / impact | Resolution |
|---|---|---|
| Docker's Linux kernel could not run MPTCP. | LinuxKit reported `CONFIG_MPTCP` unset. | Used an isolated Debian 12 Lima VM with an MPTCP-enabled Linux 6.1 kernel. |
| Full real-kernel experiments were slow. | A single 64 MiB transfer took roughly two minutes. | Completed and retained three handoff transfers as a feasibility check; explicitly left the other three Linux scenarios unrun. |
| Initial 16 MiB stock attempt used only one active path. | The raw `ss -Mnti` verifier observed at most one active subflow. | Corrected the server listener to accept both paths, preserved the invalid attempt separately, and used only the verified two-subflow run in the comparison. |
| Kernel did not support the expected TCP MPTCP socket option. | `TCP_IS_MPTCP` returned `EOPNOTSUPP`. | Verified protocol 262 through `SO_PROTOCOL` on both endpoints and corroborated it with raw `ss` captures. |
| Parent socket subflow field was inconsistent with visible child sockets. | Parent `subflows:` count did not match established child sockets in observed Linux 6.1 captures. | Changed verification to count at least two established MPTCP TCP children alongside an established MPTCP parent in one snapshot. |
| Linux 6.1 did not expose a scheduler selector. | No runtime sysctl or available-scheduler list was found in the guest. | Patched the built-in send-path selection in a separate Linux 6.1.192 kernel, kept the stock kernel/default intact, and verified decisions with a new tracepoint. |
| Kernel source signature initially lacked a local verification key. | `gpgv` could not find the Debian maintainer key in the archive keyring. | Installed Debian's maintainer keyring, verified the source `.dsc`, and saved the verification output before installing the custom image. |
| The initial simulation lacked a report-aligned OLAPS comparator and adaptation metric. | The original pilot had five schedulers and no event-response measure. | Added a six-scheduler extension and an explicitly approximate UCB1 proxy plus a defined adaptation-delay metric. Kept the proxy's weak scenarios visible and documented that it is not OLAPS. |
| Namespace setup/teardown needed safety guarantees. | Broad namespace or qdisc cleanup could affect unrelated resources. | Added project ownership state and inode checks; setup refuses unowned name collisions, and teardown validates ownership before deleting project namespaces. |
| Some scenarios do not support the same adaptation-delay interpretation. | Static asymmetry and continuous congestion have no single event onset; some schedulers do not cross the chosen share threshold. | Store blank/N/A values rather than inventing a delay or substituting a success-shaped value. |

## 7. Reproducibility and commands

### 7.1 Python simulation

From the project root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/pytest -q
.venv/bin/mptcp-lab --config configs/report_aligned.yaml --output results/report_aligned
```

The latest focused test suite passed **10 tests**. To regenerate the original five-scheduler pilot:

```bash
.venv/bin/mptcp-lab --config configs/default.yaml --output results/pilot
```

The report-aligned command writes `runs.csv`, `summary.csv`, packet traces for seed 0, and the goodput, completion-time, and adaptation-delay plots.

### 7.2 Linux feasibility testbed

The Linux experiment scripts must be run only in the isolated MPTCP-enabled Linux guest. The typical workflow is:

```bash
./linux/check_mptcp.sh
sudo ./linux/setup_namespaces.sh
sudo ./linux/run_experiments.sh
sudo ./linux/teardown_namespaces.sh
```

The original 64 MiB stock-kernel dataset is `results/linux/20261203-baseline-02/`; its manifest marks the four-scenario execution as partial. The separate 16 MiB scheduler comparison is summarized in `results/linux_scheduler/comparison.csv`, with raw stock and proposed evidence in the corresponding run directories. The patched-kernel build and signature-verification records are under `results/linux_scheduler/build/`. See `linux/README.md` for the focused runner and safe boot workflow. Teardown must use the provided ownership-aware script; do not delete namespaces by broad name patterns.

## 8. Limitations and threats to validity

1. **Simulation fidelity:** path service, loss penalties, congestion windows, arrivals, and reordering are abstractions. The simulator is not a full MPTCP/TCP implementation.
2. **Algorithm fidelity:** ECF, BLEST, and OLAPS are not validated reproductions. The OLAPS-labelled scheduler is explicitly a UCB1 proxy.
3. **Kernel score approximation:** the proposed rule runs in the patched Linux 6.1 send path, but kernel loss and variability inputs are proxies for the simulator's historical statistics.
4. **Small Linux sample count:** the scheduler comparison has one 16 MiB run per mode. It is suitable to demonstrate execution and path decisions, not publication-grade performance inference.
5. **Confidence intervals:** simulation intervals are normal-approximation margins at 95%, not formal small-sample t intervals. Overlap or non-overlap alone should not be treated as a significance test.
6. **Matched randomness:** simulation seeds are matched, but scheduler decisions can consume the same random stream under different path outcomes; this is a practical controlled comparison, not a guarantee of identical path-level loss events.
7. **Linux impairment randomness:** `tc netem` loss realizations were not seeded and matched.
8. **Workload scope:** the real-kernel evidence covers handoff only, not the full four-scenario matrix.
9. **Adaptation metric:** the 10-point, 100-packet threshold is a project-defined metric. It should not be described as a standard handoff metric or directly compared with another study unless the same definition is used.
10. **Out-of-order and retransmission metrics:** both are simulation proxies as defined above, not wire-level TCP measurements.

## 9. Conclusion and next work

The project now has a reproducible user-space scheduler prototype, complete five-scheduler pilot evidence, a report-aligned six-scheduler extension, transparent negative results, and a patched Linux 6.1 kernel that demonstrably runs the proposed send-path score on a real two-subflow MPTCP connection. Its decision trace shows path-choice changes across the handoff. The single Linux comparison is only a functional demonstration and cannot establish a real-kernel performance advantage. The UCB1 proxy cannot stand in for OLAPS.

Recommended next steps, in order:

1. Implement and test the exact OLAPS algorithm from the cited paper, including its reward, feedback, and adaptation mechanisms; compare it in the same simulator configuration.
2. Add independent protocol-model validation or port the experiment to the simulation platform specified by the original report.
3. Repeat the Linux comparison with multiple runs per scheduler and account for unseeded qdisc loss before making performance claims.
4. Run all four Linux scenarios with adequately matched repetitions and preserve raw qdisc, socket, and transfer evidence.
5. Increase seed and run counts, report uncertainty consistently, and retain unfavorable as well as favorable outcomes.

## 10. Evidence index

All paths below are relative to the repository root.

| Evidence | Path |
|---|---|
| This consolidated report | `FINAL_PROJECT_REPORT.md` |
| Simulation configuration for the 120-run matrix | `configs/report_aligned.yaml` |
| Full report-aligned per-run metrics | `results/report_aligned/runs.csv` |
| Report-aligned aggregate metrics and confidence margins | `results/report_aligned/summary.csv` |
| Report-aligned plots | `results/report_aligned/goodput_mbps_mean.png`, `completion_time_ms_mean.png`, `adaptation_delay_ms_mean.png` |
| Seed-0 packet-level decisions | `results/report_aligned/traces/` |
| Original five-scheduler pilot | `results/pilot/` |
| Linux handoff transfer records | `results/linux/20261203-baseline-02/raw/runs.csv` |
| Linux execution manifest | `results/linux/20261203-baseline-02/manifest.json` |
| Focused Linux scheduler comparison | `results/linux_scheduler/comparison.csv` |
| Stock trial raw evidence | `results/linux_scheduler/stock-handoff-16m-02/` |
| Proposed trial raw evidence and path decisions | `results/linux_scheduler/proposed-handoff-16m-01/` |
| Linux 6.1 scheduler patch | `linux/mptcp-proposed-6.1.patch` |
| Custom kernel build log, source verification, and image package | `results/linux_scheduler/build/` |
| Linux testbed usage and safety | `linux/README.md` |
| Scheduler implementations | `src/mptcp_lab/schedulers.py` |
| Simulation model and adaptation metric | `src/mptcp_lab/simulator.py` |
| Scenario definitions | `src/mptcp_lab/scenarios.py` |
| Automated tests | `tests/` |

## References and attribution

1. The team's user-supplied **BTP Group 34 report** is the project-specific source for the intended scheduler comparison and target claims. Insert its complete bibliographic details in the final submission.
2. The MPTCP protocol is specified in **RFC 8684, TCP Extensions for Multipath Operation with Multiple Addresses**: <https://www.rfc-editor.org/rfc/rfc8684.html>.
3. Linux MPTCP implementation and configuration documentation: <https://docs.kernel.org/networking/mptcp.html>.
4. Add the complete bibliographic entries for the original OLAPS, ECF, and BLEST publications used by the team. This prototype does not claim faithful reproduction of those algorithms.
