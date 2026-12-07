# Deterministic Adaptive Packet Scheduling Lab

This repository contains a reproducible user-space prototype and a separately verified Linux MPTCP testbed workflow. The Python pilot and Linux measurements are kept distinct.

## What is implemented

- Round-Robin, MinRTT, completion-time (ECF-style), blocking-aware (BLEST-style), and proposed schedulers.
- The report's proposed score:

  `score = (SRTT + backlog/rate) × (1 + backlog/cwnd) × (1 + λ × mean_loss × (1 + γ × loss_volatility))`

- Ten-observation recent-loss windows, volatility across consecutive windows, the safety threshold, and all-path fallback.
- Handoff, burst loss, path asymmetry, and progressive congestion scenarios.
- Matched random seeds, packet-level JSONL traces, run-level CSV metrics, 95% confidence intervals, and plots.
- A six-scheduler report-aligned Python simulation matrix with a clearly labelled UCB1-inspired OLAPS proxy and event adaptation-delay metric.
- Ownership-checked Linux scripts that create an isolated two-path namespace topology using `ip` and `tc netem`.
- A standard-library transfer tool that opens MPTCP sockets directly and rejects plain-TCP fallback.
- A Linux experiment runner that saves manifests, raw socket/qdisc evidence, and per-transfer metrics.

The simulator is a feasibility prototype, not a claim about real kernel performance. ECF and BLEST are inspectable approximations for early verification; final results require validated kernel implementations on the common Linux testbed.

## Run in VS Code

Open this folder in VS Code, then use its integrated terminal:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
pytest
./scripts/run_pilot.sh
```

Generated evidence appears in `results/pilot/`:

- `runs.csv`: one row per scheduler, scenario, and seed.
- `summary.csv`: means and 95% confidence-interval margins.
- `traces/*.jsonl`: packet decisions and observed state for seed 0.
- `goodput_mbps_mean.png` and `completion_time_ms_mean.png`: presentation-ready pilot plots.

`results/report_aligned/` preserves that mid-semester dataset and adds a six-scheduler, four-scenario, five-seed Python simulation matrix. Its UCB1-inspired scheduler is a proxy, not a faithful OLAPS implementation; the scope and limitations are documented in [results/report_aligned/README.md](results/report_aligned/README.md).

## Real Linux MPTCP testbed

Run these only in a disposable Linux VM or machine with MPTCP enabled and network namespaces available. The setup refuses namespace-name collisions and teardown removes only namespaces whose recorded inodes match this project's ownership state.

```bash
sudo apt update
sudo apt install -y iproute2 python3
./linux/check_mptcp.sh
sudo ./linux/setup_namespaces.sh
sudo ./linux/run_experiments.sh
```

The runner stores a fresh run under `results/linux/<run-id>/`. Review each raw `*-subflows.txt` capture and the qdisc timeline before claiming that two subflows were simultaneously active. It records the kernel-selected scheduler; it does not currently claim that the proposed Python scheduler is integrated into the Linux kernel. See [linux/README.md](linux/README.md) for safety, evidence, and troubleshooting details.

## End-semester report and viva notes

- [End-semester BTP report (PDF)](reports/endsemester_btp/ENDSEM_BTP_REPORT.pdf)
- [Viva preparation guide (PDF)](reports/endsemester_btp/VIVA_PREPARATION_GUIDE.pdf)
- [Report and guide sources, figures, and derived data](reports/endsemester_btp/)

Clean up the owned namespaces after preserving the evidence:

```bash
sudo ./linux/teardown_namespaces.sh
```

Do not present simulator outputs as Linux MPTCP measurements. The ECF/BLEST-style simulator schedulers are not verified Linux implementations, and the proposed score must not be claimed as a kernel scheduler without runtime and decision-level evidence.
