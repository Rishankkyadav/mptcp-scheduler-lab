# Fresh Linux MPTCP Handoff Run Set

- Run date: 2026-12-08 (UTC)
- Project revision at run time: `cca26e48efb35759073acab3d28970500b4bd1be`
- Environment: Debian GNU/Linux 12 (Bookworm), Lima VM, aarch64
- Tested kernels: stock `6.1.0-57-cloud-arm64`; proposed `6.1.192-mptcp-lab`
- Scenario: one 16 MiB MPTCP transfer; path 1 starts at 10 ms / 20 Mbit/s / 0.2% netem loss, then changes after 4 seconds to 120 ms / 5 Mbit/s / 1% loss. Path 2 remains at 35 ms / 10 Mbit/s / 0.5% loss.
- Trials: three stock-kernel and three proposed-kernel transfers. Every row is in `runs.csv`.
- Command: `sudo ./linux/run_scheduler_trial.sh <run-id> stock|proposed 16777216` inside the VM.
- Configuration: `linux_testbed.yaml` is the exact copied configuration used by the runner; the CLI transfer-size argument set the workload to 16,777,216 bytes. The committed config's default workload is 64 MiB.
- Integrity checks: client and server each reported `SO_PROTOCOL=262`; exactly 16,777,216 bytes were sent and received; socket snapshots reported two active subflows; handoff evidence is saved in the per-run folder. Proposed runs also contain `mptcp_schedlab_pick` trace decisions before and after handoff.
- Inclusion rule: include a transfer only if MPTCP protocol, exact byte count, two active subflows, and the required handoff/trace evidence are verified. All six completed transfers pass these checks.
- Performance filter: none. No goodput threshold was set before the runs, so no technically valid transfer was removed based on its result.
- Retry note: one proposed-run retry returned a project lock error before the transfer started and created no run folder or measurement. The retry was later completed as `...-03`.
- Analysis: descriptive only. The stock and proposed groups ran on different kernel releases, and netem's random loss was not seeded. This set cannot isolate a scheduler-only causal effect.
- Scope: these are Linux-kernel MPTCP testbed measurements. No Python-model or Monte Carlo output is used in the report. The transfer harness opens real MPTCP sockets in the Linux VM; it is not a simulated transport.

Raw records and trace evidence remain in sibling directories:

- `../vm-stock-handoff-16m-20261208-01` through `-03`
- `../vm-proposed-handoff-16m-20261208-01` through `-03`
