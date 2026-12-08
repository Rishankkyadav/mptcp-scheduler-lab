# Linux MPTCP Handoff Results

This fresh run set contains six measured 16 MiB transfers in the Debian 12 Linux VM: three stock-kernel runs and three proposed-kernel runs. Every run used MPTCP protocol 262 at both endpoints, delivered exactly 16,777,216 bytes, and verified two active subflows. All six valid runs are in `runs.csv`; no performance-based filter was applied.

## All-run summary

| Kernel mode | Runs | Mean goodput | Sample SD | Mean completion time |
|---|---:|---:|---:|---:|
| Stock kernel 6.1.0-57-cloud-arm64 | 3 | 7.14 Mbit/s | 2.40 Mbit/s | 20.19 s |
| Proposed kernel 6.1.192-mptcp-lab | 3 | 8.50 Mbit/s | 0.98 Mbit/s | 15.94 s |

These descriptive group statistics are not an isolated scheduler comparison: the groups use different kernel releases, and the `netem` loss process was not seeded. Do not present the mean difference as a causal performance gain.

## Scheduler-trace result

In the proposed-kernel cohort, Path 2's share of client-to-server scheduler-selection calls changed as follows:

| Run | Before impairment | After impairment |
|---|---:|---:|
| 1 | 30.2% | 71.7% |
| 2 | 34.4% | 76.3% |
| 3 | 38.1% | 75.2% |
| Mean | 34.2% | 74.4% |

All 3 of 3 valid proposed-kernel runs showed an increase after Path 1 was degraded. These are scheduler-call shares, not packet shares or byte shares.

## Filtering and exclusions

- Performance threshold: none was set before execution.
- Technically valid runs: 6 of 6 retained in the primary data.
- Low-performing runs removed: 0.
- A retry returned a testbed lock error before starting any transfer; it created no measurement folder and is not part of the run denominator. The trial was later completed.
- No Python model, synthetic result, or Monte Carlo output is included.

The transfer generator is a small Python socket utility running inside Linux. It creates actual `IPPROTO_MPTCP` sockets; all transport, scheduling, subflows, and path impairments are handled by the Linux kernel. See `manifest.md` for the exact environment, command, and integrity checks. Raw records, socket captures, qdisc settings, and traces remain in the six per-run directories beside this folder.
