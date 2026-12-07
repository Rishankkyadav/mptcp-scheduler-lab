# Linux MPTCP testbed

This testbed is separate from the Python pilot in `results/pilot/`. It uses Linux network namespaces, a real MPTCP socket, and `tc netem`; no pilot output is represented as a Linux measurement.

## Status

The host is macOS/arm64. Docker Desktop's LinuxKit 6.12.76 kernel reports `# CONFIG_MPTCP is not set`, so it cannot run this testbed. The isolated Debian 12 Lima guest runs Linux `6.1.0-57-cloud-arm64` with `CONFIG_MPTCP=y` and `net.mptcp.enabled=1`.

Three 64 MiB Linux handoff transfers completed with the stock kernel scheduler. Both endpoints verified `IPPROTO_MPTCP` (`SO_PROTOCOL=262`), and each raw `ss -Mnti` capture showed two established MPTCP TCP subflows. Across those runs, mean goodput was 4.36 Mbit/s (sample SD 0.40; range 4.05–4.82) and mean transfer time was 123.73 s (sample SD 10.91; range 111.49–132.43). This is a focused feasibility result, not the complete four-scenario Linux matrix.

The stock Debian 6.1 kernel has no runtime scheduler selector. A separate `6.1.192-mptcp-lab` kernel was built from Debian 6.1.192-3 with [the proposed scheduler patch](mptcp-proposed-6.1.patch), which replaces the built-in send-path choice logic and adds a decision tracepoint. The stock kernel remains installed, and GRUB is explicitly configured to return to it after a one-time custom-kernel trial.

One 16 MiB handoff trial per scheduler completed over two simultaneously established subflows:

| Scheduler | Kernel | Bytes | Elapsed (s) | Goodput (Mbit/s) | `SO_PROTOCOL` (both ends) | Active subflows |
|---|---|---:|---:|---:|---:|---:|
| Stock | `6.1.0-57-cloud-arm64` | 16,777,216 | 15.919 | 8.431 | 262 | 2 |
| Proposed | `6.1.192-mptcp-lab` | 16,777,216 | 9.994 | 13.430 | 262 | 2 |

The earlier stock attempt in `stock-handoff-16m-01/` is preserved but excluded: its server was bound to only one path, and the raw verifier observed at most one active subflow. The valid stock comparison is `stock-handoff-16m-02/`.

The proposed scheduler's decision trace recorded client-to-server path-1/path-2 choices changing from 551/228 before the handoff to 37/190 after it (path 2: 29.3% to 83.7% of recorded choices). The trace also records one reverse-direction choice. These are scheduler invocations, not packet-byte shares. Each mode has one run only; `tc netem` loss is unseeded, so the observed goodput difference is not a statistically supported performance claim.

The presentation comparison figures in `results/pilot/` are a separate user-space simulation: five schedulers, four scenarios, five matched seeds (100 runs total). Keep those results labelled as simulation.

## Requirements

- Linux kernel with MPTCP enabled (`/proc/sys/net/mptcp/enabled` exists).
- Root in an isolated Linux VM; `iproute2` with MPTCP support, `tc`, `sysctl`, `ss`, `python3`, `stat`, `flock`, `awk`, and `cksum`.
- A disposable guest with no unrelated namespaces or interfaces sharing this testbed.

The transfer tool uses Python's standard library and opens `IPPROTO_MPTCP` directly. It also checks `TCP_IS_MPTCP` on both ends, so a plain-TCP fallback is a failure.

## Setup and safety

On the current Mac, start the prepared guest and enter its shell with:

```bash
limactl start mptcp-testbed
limactl shell mptcp-testbed
```

The project directory is mounted at the same path inside that guest.

## Patched kernel build and one-time boot

The verified source was Debian Linux `6.1.192-3`; the source signature verification record, build config, full build log, and image package are preserved under `results/linux_scheduler/build/`. Apply [mptcp-proposed-6.1.patch](mptcp-proposed-6.1.patch) to the matching source tree, use `config-mptcp-lab` as its `.config`, and build inside the guest:

```bash
make olddefconfig
make -j2 bindeb-pkg
sudo dpkg -i ../linux-image-6.1.192-mptcp-lab_6.1.192-mptcp-lab-1_arm64.deb
```

The package installs alongside `6.1.0-57-cloud-arm64`; it does not replace the stock image. Since GRUB's top-level Debian entry follows the newest kernel, explicitly set the stock default in `/etc/default/grub` and run `sudo update-grub`:

```bash
GRUB_DEFAULT="Advanced options for Debian GNU/Linux>Debian GNU/Linux, with Linux 6.1.0-57-cloud-arm64"
```

Inspect `/boot/grub/grub.cfg` for the custom menu-entry ID, then use `sudo grub-reboot <custom-entry-id>` followed by `sudo reboot` for a one-time boot. Do not use `grub-set-default`. After boot, check `uname -r` is `6.1.192-mptcp-lab`, MPTCP is enabled, and `/sys/kernel/tracing/events/mptcp/mptcp_schedlab_pick/enable` exists. A normal reboot after the trial returns to the stock kernel; this was verified.

From the project directory in the Linux guest:

```bash
./linux/check_mptcp.sh
sudo ./linux/setup_namespaces.sh
```

Setup uses namespace names derived from the canonical project path and invoking user ID. It refuses collisions without its root-only ownership state, stores each created namespace's inode under `/run/mptcp-scheduler-lab/`, and removes only namespaces it created if setup fails. All veths and qdiscs live inside those namespaces. A repeated setup succeeds only when all three inodes match the recorded ownership state.

Inspect the configured topology:

```bash
sudo ip netns list
sudo ip netns exec "$(ip netns list | awk '/-client$/ {print $1}')" ip -br address
sudo ip netns exec "$(ip netns list | awk '/-client$/ {print $1}')" ip route
```

Run the four configured impairment scenarios and three repetitions using the ownership-checked runner:

```bash
sudo ./linux/run_experiments.sh
```

The runner reads [configs/linux_testbed.yaml](../configs/linux_testbed.yaml) (JSON syntax, valid YAML 1.2, parsed with Python's standard library), writes each run to a unique directory, and captures `ss -Mnti` during each transfer. It confirms both socket endpoints use `IPPROTO_MPTCP` and refuses to record a successful run unless one capture snapshot contains an established MPTCP parent and at least two established `tcp-ulp-mptcp` child sockets. This counts active child sockets directly instead of relying on the kernel's `subflows:` parent field, which did not match the visible child count in the observed 6.1 captures. On kernels that implement `TCP_IS_MPTCP`, it records that check; otherwise it records `SO_PROTOCOL` alongside the `ss` evidence. `raw/runs.csv` contains individual measurements; `summary.csv` contains scenario means and sample standard deviations. `tc netem` loss realizations are not seeded or matched between runs, so these are repeated baseline observations, not matched-randomness comparisons. Review the raw subflow and qdisc captures before interpreting the measurements.

After a run, use the project's Python environment to generate plots from its measured summary (the script refuses to overwrite existing plots):

```bash
.venv/bin/python linux/plot_results.py results/linux/<run-id>
```

Do not delete namespaces manually by name. Teardown validates all existing namespace inodes before deleting any:

```bash
sudo ./linux/teardown_namespaces.sh
sudo ./linux/teardown_namespaces.sh
```

If state is missing, malformed, or does not match all namespaces, teardown refuses to remove anything. Inspect that guest manually; do not use broad namespace or qdisc cleanup.

## Method and evidence

The initial topology has two routed paths. Router egress qdiscs apply delay, rate, and loss separately on both sides of each path. The endpoint and route configuration is only setup evidence; it does not prove a connection used two subflows.

For each claimed transfer, retain:

- Raw `ss -Mnti` output captured during the transfer, showing the connection and simultaneous subflows.
- `ip mptcp endpoint/limits`, routes, interface counters, and `tc -s qdisc` output.
- Client/server transfer JSON, logs, experiment manifest, and a per-run summary.
- Exact kernel/tool versions and the selected scheduler.

Linux 6.12 documents a per-network-namespace scheduler selector and `available_schedulers` list, but the [Linux 6.1 sysctl documentation](https://docs.kernel.org/6.1/networking/mptcp-sysctl.html) used by the Debian guest does not expose either control. The proposed scheduler was instead integrated by replacing the built-in send-path choice logic in a separate patched Linux 6.1 kernel; it is not a loadable scheduler or a runtime-selected module. ECF/BLEST-style simulator schedulers are not Linux baselines unless independently implemented and verified in the Linux kernel.

The kernel score uses available TCP metrics: `lost_out / packets_out` as a current loss proxy and `rttvar_us / srtt_us` as a variability proxy. Those are not equivalent to the simulator's historical loss-window estimates. The `mptcp_schedlab_pick` tracepoint records chosen addresses and score inputs. Keep the one-run comparison labelled exploratory; do not infer general performance from it.

Run fresh trials from the project directory in the guest, using unique run IDs:

```bash
sudo ./linux/run_scheduler_trial.sh stock-handoff-16m-next stock 16777216
sudo ./linux/run_scheduler_trial.sh proposed-handoff-16m-next proposed 16777216
```

The runner refuses to overwrite results, holds the namespace ownership lock, verifies MPTCP protocol 262 at both endpoints and two active subflows in one raw socket snapshot, and for proposed mode requires path-choice trace records on both sides of the handoff marker.

## Troubleshooting

- Missing `/proc/sys/net/mptcp/enabled`: the running kernel lacks MPTCP; use an MPTCP-enabled Linux guest rather than trying to enable it with a sysctl.
- `Operation not permitted` during namespace setup: confirm the guest itself permits `CAP_SYS_ADMIN` and `CAP_NET_ADMIN`; do not weaken host security controls.
- One subflow only: inspect both endpoint lists, limits, routes, MPTCP connection state, and address advertisement. Endpoint configuration alone is not proof.
- No qdisc counters or no observed impairment: verify the specific router egress interface and packet counters before interpreting application metrics.
- Plain TCP or socket creation failure: the transfer tool exits with an explicit error and does not report a successful MPTCP run.
