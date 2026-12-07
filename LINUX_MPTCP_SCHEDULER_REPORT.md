# Linux MPTCP Scheduler Integration and Handoff Trial

**Evidence snapshot:** 4 December 2026  
**Project:** Deterministic adaptive packet scheduling for Multipath TCP  
**Status:** Proposed scheduler built into a separate Linux 6.1 kernel and verified on a real two-subflow MPTCP connection. The comparison is a functional demonstration, not a statistically supported performance study.

## 1. Executive summary

The stock Debian 12 Lima guest ran Linux `6.1.0-57-cloud-arm64`, with MPTCP enabled but no runtime scheduler selector. The proposed scheduler was integrated by patching Debian Linux source `6.1.192-3`: the patch replaces the built-in MPTCP send-path selection logic and adds a tracepoint that records selected paths and score inputs.

The custom `6.1.192-mptcp-lab` kernel was built, installed alongside the stock image, booted for the proposed-scheduler trial, and verified to have MPTCP enabled and the scheduler tracepoint available. A 16 MiB handoff transfer completed over two simultaneously established subflows. Both endpoints reported `SO_PROTOCOL=262`, and the trace records path choices on both sides of the handoff.

The stock and proposed runs each transferred 16,777,216 bytes. The observed goodput was 8.431 Mbit/s for stock and 13.430 Mbit/s for proposed. There was one run per scheduler, and `tc netem` loss was not seeded; these measurements demonstrate execution and path decisions but do not establish a general performance advantage.

The stock image remains installed. GRUB is explicitly configured to boot stock by default, a normal reboot to stock was verified after the proposed run, and the custom image remains available for further trials.

## 2. Scope and interpretation

This report documents the Linux kernel integration and handoff comparison only. The Python simulator and its datasets are separate and are not used as Linux measurements.

The proposed kernel logic is built into an alternate kernel; it is not a loadable scheduler and is not selected through a runtime sysctl. Its available TCP inputs are approximations of some simulator metrics. In particular, current `lost_out / packets_out` and `rttvar_us / srtt_us` values do not reproduce the simulator's historical loss-window and volatility calculations.

The three prior 64 MiB Linux handoff runs used the stock scheduler and remain a separate feasibility dataset. Their mean goodput was 4.363 Mbit/s (sample SD 0.401), with mean transfer time 123.731 s (sample SD 10.910). They are not matched repetitions of the 16 MiB comparison.

## 3. Environment

| Component | Configuration |
|---|---|
| Host | macOS on Apple silicon |
| VM | Debian 12 Lima guest, arm64, 2 CPUs, 3 GiB RAM |
| Stock kernel | `6.1.0-57-cloud-arm64`; MPTCP enabled |
| Custom kernel source | Debian Linux `6.1.192-3` |
| Custom kernel release | `6.1.192-mptcp-lab` |
| Test topology | Client, router, server in project-owned Linux network namespaces |
| MPTCP evidence | `SO_PROTOCOL=262` on both endpoints plus raw `ss -Mnti` snapshots |

Docker Desktop's LinuxKit kernel had MPTCP disabled, so the real-kernel test was run inside the isolated Debian guest. The custom build enabled MPTCP, tracing, tracepoints, debugfs, `veth`, and `netem`.

## 4. Scheduler integration

The patch in [`linux/mptcp-proposed-6.1.patch`](linux/mptcp-proposed-6.1.patch) changes Linux 6.1's built-in `mptcp_subflow_get_send()` selection path. Each eligible subflow receives a deterministic score using:

- smoothed RTT plus queued bytes divided by pacing rate;
- a backlog-to-congestion-window factor;
- a loss penalty with coefficients corresponding to `lambda=5` and `gamma=3`;
- a 20% loss safety threshold.

The kernel estimates loss as `lost_out / packets_out` and variability from `rttvar_us / srtt_us`. Those values are kernel-runtime proxies, not exact equivalents of the simulator's historical statistics. The patch preserves the existing MPTCP fallback, backup-subflow handling, timeout updates, and burst accounting while ensuring the score is evaluated at scheduler selection.

The patch adds the `mptcp_schedlab_pick` tracepoint. Its records include the selected source and destination addresses, score, RTT, queued bytes, congestion-window bytes, loss estimate, and RTT variability. The selected path is therefore evidenced by kernel decisions, not inferred only from endpoint configuration or throughput.

## 5. Source verification, build, and boot safety

The source `.dsc` was signed by Debian maintainer Salvatore Bonaccorso. The guest initially lacked the maintainer key, so the Debian maintainer keyring was installed and the signature was verified before the locally built image was installed. The verification output is saved in [`results/linux_scheduler/build/source-signature.log`](results/linux_scheduler/build/source-signature.log).

The build used the saved configuration [`results/linux_scheduler/build/config-mptcp-lab`](results/linux_scheduler/build/config-mptcp-lab) and completed with:

```bash
make olddefconfig
make -j2 bindeb-pkg
```

The successful full build log is [`results/linux_scheduler/build/full-kernel.log`](results/linux_scheduler/build/full-kernel.log). The resulting Debian image package is [`results/linux_scheduler/build/linux-image-6.1.192-mptcp-lab_6.1.192-mptcp-lab-1_arm64.deb`](results/linux_scheduler/build/linux-image-6.1.192-mptcp-lab_6.1.192-mptcp-lab-1_arm64.deb). It was installed alongside the stock kernel; the stock image was not removed or overwritten.

Because GRUB's top-level Debian entry selected the newest kernel after installation, the persistent default was set explicitly to the stock submenu entry:

```text
GRUB_DEFAULT="Advanced options for Debian GNU/Linux>Debian GNU/Linux, with Linux 6.1.0-57-cloud-arm64"
```

The proposed trial used the custom kernel's one-time GRUB menu-entry ID. Afterward, a normal reboot returned to `6.1.0-57-cloud-arm64`. The custom image remains installed, and MPTCP was enabled on both kernels. An intermediate check found that GRUB's original `GRUB_DEFAULT=0` would keep selecting the newest image; the persistent setting was corrected to the explicit stock submenu path before the final reboot verification.

## 6. Test scenario and procedure

The two-path topology and handoff parameters came from [`configs/linux_testbed.yaml`](configs/linux_testbed.yaml):

| Period | Path 1 | Path 2 |
|---|---|---|
| Before handoff | 10 ms, 20 Mbit/s, 0.2% loss | 35 ms, 10 Mbit/s, 0.5% loss |
| After 4 s | 120 ms, 5 Mbit/s, 1% loss | 35 ms, 10 Mbit/s, 0.5% loss |

The ownership-aware trial runner [`linux/run_scheduler_trial.sh`](linux/run_scheduler_trial.sh) applies the topology, starts the MPTCP server and client, captures `ss -Mnti` during transfer, applies the handoff, records qdisc state and trace data, and verifies the result. It rejects a run unless:

1. both endpoints report MPTCP protocol 262;
2. the exact requested byte count is transferred;
3. transfer duration spans the handoff;
4. one raw socket snapshot contains the MPTCP parent and two established subflows;
5. proposed mode records scheduler decisions before and after the handoff marker.

The runner also uses the project namespace ownership lock and refuses to overwrite a run directory. The raw output is kept under `results/linux_scheduler/`, separate from simulator data.

## 7. Results

Each scheduler completed one 16 MiB handoff run:

| Scheduler | Run | Kernel | Bytes | Elapsed (s) | Goodput (Mbit/s) | Protocol at both ends | Simultaneously established subflows |
|---|---|---|---:|---:|---:|---:|---:|
| Stock | `stock-handoff-16m-02` | `6.1.0-57-cloud-arm64` | 16,777,216 | 15.919 | 8.431 | 262 | 2 |
| Proposed | `proposed-handoff-16m-01` | `6.1.192-mptcp-lab` | 16,777,216 | 9.994 | 13.430 | 262 | 2 |

The proposed scheduler's client-to-server trace decisions were:

| Handoff phase | Path 1 (`10.10.1.2 → 10.20.1.2`) | Path 2 (`10.10.2.2 → 10.20.2.2`) | Path 2 share |
|---|---:|---:|---:|
| Before handoff marker | 551 | 228 | 29.3% |
| After handoff marker | 37 | 190 | 83.7% |

Counts are scheduler invocations, not packet or byte shares. One reverse-direction choice was also recorded after the handoff and is retained in the raw trace; it is not included in the client-to-server counts above. The increased Path 2 selection after Path 1 degradation is the decision-level evidence that the proposed scheduler responded to the changing path condition.

The full comparison table is preserved in [`results/linux_scheduler/comparison.csv`](results/linux_scheduler/comparison.csv). Each run's transfer JSON, raw socket snapshots, endpoint configuration, qdisc captures, trace, and metadata are in:

- [`results/linux_scheduler/stock-handoff-16m-02/`](results/linux_scheduler/stock-handoff-16m-02/)
- [`results/linux_scheduler/proposed-handoff-16m-01/`](results/linux_scheduler/proposed-handoff-16m-01/)

## 8. Failed attempt and correction

The first 16 MiB stock attempt, [`results/linux_scheduler/stock-handoff-16m-01/`](results/linux_scheduler/stock-handoff-16m-01/), transferred the requested bytes but its raw `ss -Mnti` verifier observed at most one active subflow. Inspection found the server listener was bound only to Path 1. That run is preserved and excluded from the comparison. The listener was corrected to accept both paths; the subsequent stock run passed with two simultaneously established subflows and is the stock row in the comparison.

The kernel-source signature verification also initially failed because the maintainer key was absent from the archive keyring. Installing Debian's maintainer keyring resolved the issue; the valid signature record is saved before the custom image package was installed.

## 9. Limitations and remaining work

- One run per scheduler is insufficient for statistical inference. Do not claim a general real-kernel performance improvement from the observed goodput difference.
- `tc netem` loss realizations are unseeded and were not matched between the stock and proposed runs.
- The kernel loss and variability inputs are approximations of simulator quantities.
- Only the handoff scenario was run for this focused kernel comparison. The full four-scenario Linux matrix remains incomplete.
- The stock 6.1 kernel has no runtime scheduler selector. This implementation changes the built-in scheduler in an alternate kernel and is not a loadable or dynamically selected scheduler.
- `TCP_IS_MPTCP` returned `EOPNOTSUPP` on the observed Linux 6.1 kernel; protocol verification used `SO_PROTOCOL=262` at both endpoints plus raw socket captures.
- The initial invalid one-subflow stock attempt remains preserved separately; it is not part of the comparison data.

Recommended next work is to run multiple repetitions per scheduler, preserve all outcomes, and account for unseeded qdisc loss before making performance claims. The other impairment scenarios should be added only with the same raw socket, qdisc, protocol, and path-decision evidence.

## 10. Evidence index

| Evidence | Location |
|---|---|
| Kernel integration patch | [`linux/mptcp-proposed-6.1.patch`](linux/mptcp-proposed-6.1.patch) |
| Guarded trial runner | [`linux/run_scheduler_trial.sh`](linux/run_scheduler_trial.sh) |
| Trial configuration | [`configs/linux_testbed.yaml`](configs/linux_testbed.yaml) |
| Numeric comparison | [`results/linux_scheduler/comparison.csv`](results/linux_scheduler/comparison.csv) |
| Valid stock raw evidence | [`results/linux_scheduler/stock-handoff-16m-02/`](results/linux_scheduler/stock-handoff-16m-02/) |
| Proposed raw trace and transfer evidence | [`results/linux_scheduler/proposed-handoff-16m-01/`](results/linux_scheduler/proposed-handoff-16m-01/) |
| Preserved invalid one-subflow attempt | [`results/linux_scheduler/stock-handoff-16m-01/`](results/linux_scheduler/stock-handoff-16m-01/) |
| Earlier three-run stock feasibility dataset | [`results/linux/20261203-baseline-02/`](results/linux/20261203-baseline-02/) |
| Build config, logs, signature record, and image package | [`results/linux_scheduler/build/`](results/linux_scheduler/build/) |
| Testbed setup, safety, and reproduction instructions | [`linux/README.md`](linux/README.md) |
| Consolidated project report | [`FINAL_PROJECT_REPORT.md`](FINAL_PROJECT_REPORT.md) |
