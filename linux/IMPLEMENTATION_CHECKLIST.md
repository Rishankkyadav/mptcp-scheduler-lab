# Linux MPTCP completion checklist

Status updated from host and guest runtime evidence. Keep the simulator pilot separate from Linux measurements.

- [x] Record host OS, architecture, kernel, and available VM/container tools.
- [x] Confirm the original namespace scripts could delete unowned namespaces and replace unrelated qdiscs.
- [x] Make namespace setup collision-safe and teardown ownership-aware.
- [x] Boot Debian 12 in an isolated Lima VM; record Linux `6.1.0-57-cloud-arm64`, `CONFIG_MPTCP=y`, MPTCP enabled, iproute2 6.1.0, and Python 3.11.2.
- [x] Configure the isolated two-path topology and verify routes, endpoints, and qdisc settings.
- [x] Capture a real MPTCP transfer and prove two simultaneously active subflows: three 64 MiB handoff runs; each raw capture passed the active-subflow verifier.
- [x] Patch Debian Linux 6.1.192's built-in MPTCP send-path selection with the proposed score and a decision tracepoint; verify the source signature, build and boot the alternate kernel while preserving the stock kernel/default.
- [x] Compare one 16 MiB stock and one proposed handoff transfer. Both endpoints reported `SO_PROTOCOL=262`, both raw captures showed two established subflows in one snapshot, and the proposed trace recorded choices before and after the handoff.
- [ ] Run and save all four Linux impairment scenarios. The efficient Linux demonstration is intentionally limited to the handoff case; do not present it as a complete matrix.
- [x] Confirm the stock 6.1 kernel has no runtime scheduler selector; use a separate patched built-in scheduler rather than claiming runtime selection.
- [x] Rerun the Python regression suite: the latest report records 10 tests passed.
- [x] Update status and preserve scope/limitations in the Linux README.

Docker Desktop's LinuxKit 6.12.76 kernel has `# CONFIG_MPTCP is not set`. A standalone Debian guest is used instead. The original three 64 MiB stock-kernel runs are in `results/linux/20261203-baseline-02/`. The focused 16 MiB comparison is summarized in `results/linux_scheduler/comparison.csv`; raw evidence is preserved separately in `results/linux_scheduler/stock-handoff-16m-02/` and `results/linux_scheduler/proposed-handoff-16m-01/`. It is one run per scheduler, not a statistically meaningful performance study. The existing 100-run, five-seed simulator pilot remains in `results/pilot/` and is not Linux kernel evidence.
