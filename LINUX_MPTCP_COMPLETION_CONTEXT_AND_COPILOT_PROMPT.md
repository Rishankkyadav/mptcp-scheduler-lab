# BTP Linux MPTCP Completion: Full Context and GitHub Copilot Task

This document is the full handoff for completing the current semester’s BTP project. It includes the context available in the chat, the repository state inspected for this task, prior decisions, and a copy-ready execution prompt for GitHub Copilot. No external attachment is needed to understand the task. The project is already open as the VS Code workspace.

## 1. Immediate objective

Finish the current BTP project by bringing up and verifying the real Linux MPTCP testbed, integrating and testing the proposed scheduler in the real MPTCP path if the selected Linux kernel provides a viable implementation route, and producing reproducible evidence for the current semester’s final presentation and report.

This is current-semester work. The student has explicitly redirected the work back to completing the Linux MPTCP testbed now. Do not treat Linux MPTCP as a next-semester proposal. Do not divert into proposing a separate next-semester project.

## 2. Student, university, and presentation context

- Program: B.Tech, Information Technology, Netaji Subhas University of Technology (NSUT), India.
- Team: Rishank (2023UIT3065), Yuvraj (2023UIT3075), Piyush Srivastava (2023UIT3077).
- Supervisor’s name has appeared as both “Satish Kumar Singh” and “Sathish Kumar Singh.” Verify the official spelling before including it in formal output.
- The project has been presented as a 7th-semester BTP mid-semester project and is now being completed for this semester’s final presentation.
- The deck was prepared in Times New Roman, with a visible NSUT logo. The requested speaking duration was about 12–13 minutes. Earlier mid-semester guidance shown to the student stated a 10-minute presentation, 10–15 slides, and a 10–15-page signed report with introduction, literature review, problem/methodology, work/results/discussion, future work, and references. Follow the applicable current department instructions if these differ.
- An existing slide titled “Work Done — Verified Pilot Results” contains charts from the Python simulator. They must not be relabeled as Linux testbed results until Linux measurements have actually been captured.

## 3. Project identity and research question

Project title used to date: **Deterministic Adaptive Packet Scheduling for Multipath Networks**.

Multipath TCP (MPTCP) carries one connection over multiple subflows/paths, for example Wi-Fi and cellular. The sender’s scheduler selects the subflow for each outgoing packet. Paths may differ in round-trip time (RTT), delivery rate, queue/backlog, congestion window, mean packet loss, and loss burstiness. Those conditions may change during a transfer.

The project proposes a deterministic, interpretable multi-signal scheduler. Its aim is to choose a path based on measured state without a model-training phase. The current-semester work now needs to validate the project in a genuine Linux MPTCP environment rather than relying only on user-space simulation.

## 4. Proposed score discussed in the presentation

Displayed formula:

    score(p) = (R_s(p) + B(p) / Ĉ(p))
               × (1 + B(p) / max(cwnd(p), ε))
               × (1 + λ L(p) (1 + γ σ_L(p)))

Definitions used in the presentation:

- p: candidate path/subflow.
- R_s: smoothed RTT.
- B: bytes in flight or backlog.
- Ĉ: estimated delivery rate.
- cwnd: congestion window.
- L: recent mean packet loss.
- σ_L: recent loss volatility/burstiness.
- λ and γ: experiment parameters fixed before a run.
- ε: small positive value to avoid division by zero.
- A lower score means the path is preferred.

The score was explained as an estimated completion term, a backlog/congestion-window pressure factor, and a loss penalty adjusted for volatility. This is a presentation-level description. Copilot must inspect src/mptcp_lab/schedulers.py and compare the exact implementation before claiming the formula was ported exactly. If the Linux kernel cannot expose a signal, document the substitute and how it changes the method. Do not claim identical signals when they are not identical.

## 5. Existing Python simulator and pilot evidence

The repository contains a Python user-space simulator. It is useful project groundwork, but its results are not Linux kernel measurements.

Schedulers represented:

- Round-Robin.
- MinRTT / lowest-RTT.
- ECF-style / completion-time-style.
- BLEST-style / blocking-aware-style.
- Proposed deterministic scheduler.

The “-style” suffix is intentional. Do not describe these as exact reproductions of published ECF/BLEST implementations unless independently verified.

Scenarios represented:

- Handoff / path degradation.
- Burst loss.
- Path asymmetry.
- Progressive congestion.

Recorded pilot settings:

- 1,800 packets per run.
- 1,200 bytes per packet.
- Approximately 0.35 ms between scheduling decisions.
- Five matched random seeds.
- Five schedulers × four scenarios × five seeds = 100 simulation runs.

Recorded parameter values:

    proposed_scheduler:
      lambda_loss: 5.0
      gamma_volatility: 3.0
      loss_window: 10
      volatility_windows: 6
      safety_threshold: 0.20
      epsilon: 1.0e-9

Read the live configuration before relying on these values.

Pilot results previously reported in the chat, from simulation only:

- Handoff: proposed about 20.25 Mbit/s versus Round-Robin about 9.62 Mbit/s; completion about 856.2 ms versus 1,796.2 ms; proposed about 2.8% higher goodput than ECF-style.
- Burst loss: proposed about 25.80 Mbit/s versus Round-Robin about 24.85 Mbit/s.
- Path asymmetry: Round-Robin about 24.34 Mbit/s versus proposed about 23.69 Mbit/s.
- Progressive congestion: ECF/BLEST-style results reported around 21.13 Mbit/s versus proposed around 20.38 Mbit/s; Round-Robin around 17.30 Mbit/s.

These pilot values show trade-offs and do not justify claiming universal superiority. Never mix them with Linux results. Label every result by its source and method.

Simulator artifacts previously described include JSONL packet traces, runs.csv, summary.csv, confidence intervals, and plots. The reported interval formula was 1.96 × sample standard deviation / sqrt(n), n=5. Treat these as approximate pilot intervals, not conclusive statistical evidence.

Six automated tests were previously reported as passing. Rerun them in the actual available environment if relevant code changes; do not say they pass unless you run them and record the output.

## 6. Repository state observed for this handoff

Project location:

    /Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab

This folder has been opened in VS Code. In the latest repository inspection, git status --short reported that the folder is not a Git repository. Do not assume Git history, branches, or a clean worktree exist. Preserve current files. Do not initialize Git unless explicitly requested.

Relevant files observed:

    README.md
    configs/default.yaml
    linux/check_mptcp.sh
    linux/setup_namespaces.sh
    linux/teardown_namespaces.sh
    scripts/make_assessment_outputs.py
    scripts/run_pilot.sh
    src/mptcp_lab/__init__.py
    src/mptcp_lab/cli.py
    src/mptcp_lab/experiment.py
    src/mptcp_lab/models.py
    src/mptcp_lab/scenarios.py
    src/mptcp_lab/schedulers.py
    src/mptcp_lab/simulator.py
    tests/test_scheduler.py
    tests/test_simulation.py
    results/pilot/PRE_PPT_ASSESSMENT.md
    results/pilot/README.md
    results/pilot/runs.csv
    results/pilot/summary.csv
    results/pilot/traces/*.jsonl
    results/pilot/*.png

pyproject.toml reports Python >=3.11 and these dependencies: matplotlib >=3.9,<4; numpy >=2.0,<3; pandas >=2.2,<3; PyYAML >=6,<7; pytest >=8.3,<9 for development. Standard-library modules mentioned in source include random, statistics, dataclasses, json, pathlib, argparse, time, and abc.

### Linux scripts, as inspected

linux/check_mptcp.sh:

- Requires Linux.
- Checks for ip, tc, sysctl, and iperf3.
- Prints kernel version, MPTCP sysctl, limits, and endpoints.

linux/setup_namespaces.sh:

- Requires Linux and root.
- Uses namespaces mptcp-client, mptcp-router, and mptcp-server.
- Currently deletes any namespaces with those names before creating them. This is a safety bug. Fix it to detect collisions and refuse to overwrite resources not proven to belong to this project. Do not run this existing version until fixed.
- Creates a three-namespace router topology with four veth pairs and IPv4 subnets 10.10.1.0/24, 10.10.2.0/24, 10.20.1.0/24, and 10.20.2.0/24.
- Enables MPTCP in namespaces and IPv4 forwarding on the router.
- Adds MPTCP limits/endpoints and tc netem settings on router interfaces.
- Suggests iperf3 server/client commands, but does not itself establish and verify two active subflows, capture a complete experiment, prove qdisc effects, or capture scheduler-specific evidence.
- Uses command substitution and awk to bring interfaces up; inspect and make robust rather than assuming it works.

linux/teardown_namespaces.sh:

- Deletes the three namespace names without verifying ownership. Make teardown safe and ownership-aware. It must remove only testbed-created resources and be repeatable.

README.md says the scripts require a Linux VM or machine and lists iproute2, iperf3, and tcpdump. The files being present does not mean the testbed has been verified. No successful Linux namespace setup, two-subflow connection, netem verification, baseline trace, or custom scheduler run was established in the chat context.

## 7. Prior run commands

Python simulator commands used previously:

    cd "/Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab"
    source .venv/bin/activate
    pytest
    ./scripts/run_pilot.sh

If .venv is absent, prior setup:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    pytest
    ./scripts/run_pilot.sh

The code command was not available on the user’s terminal; VS Code has been opened through its GUI. Do not depend on a code CLI command.

## 8. Related topics and literature cautions

Simple-language explanations have already been provided for MPTCP, Wi-Fi/cellular paths, reordering/head-of-line blocking, Round-Robin, MinRTT, earliest-completion, weighted and redundant scheduling, queue-aware/delay-predictive/learning/contextual/cross-layer methods, multi-signal adaptation, matched seeds, fallback/hold-down logic, the score, and pilot graphs. These explanations are not source-code verification.

Five papers were discussed:

- Xing et al. (2023), IEEE/ACM Transactions on Networking, described as a bandit-based MPTCP scheduler.
- Yang et al. (2024), IEEE/ACM Transactions on Networking, described as MAMS/handoff prediction.
- Zeng et al. (2022), Computer Networks, described as completion-time scheduling.
- Yang et al. (2021), IEEE Transactions on Wireless Communications, described as LATS/deterministic loss-aware scheduling.
- Lee & Yoo (2022), Sensors, described as deep-learning video scheduling.

The metadata, claims, numerical results, and relevance of those citations were not verified in the repo inspection. Do not repeat exact claims or use them to establish novelty without checking real sources.

## 9. GitHub Copilot execution prompt

Paste the following into GitHub Copilot Agent mode while this project folder is open in VS Code.

---

You are working on the current semester’s BTP project, “Deterministic Adaptive Packet Scheduling for Multipath Networks.” Your task is to finish and verify the real Linux MPTCP testbed in this repository, including faithful integration of the proposed scheduler into actual Linux MPTCP packet scheduling if the selected kernel supports a viable route. Do not stop at a plan. Do not substitute the Python simulator for Linux. Do not claim success without executed evidence.

Read this entire Markdown file first. Then inspect the actual workspace and current machine. Reconcile the handoff with the live source; if something differs, trust the observed source and record the discrepancy. The user expects you to continue through normal implementation and debugging steps while they are away.

### User’s authorization and safe boundaries

The user authorizes routine implementation choices, repository edits, tests, and work in a dedicated disposable Linux test environment without pausing for ordinary questions. Proceed autonomously as far as the available tools and environment allow.

This does not authorize bypassing operating-system/tool approval controls, guessing passwords, weakening security, installing software from untrusted sources, deleting unrelated data, overwriting unknown namespaces/interfaces, or running broad destructive cleanup. Never remove a namespace, interface, route or qdisc unless you have positively established it belongs to this project run. Do not use broad deletion commands. If an unavoidable privileged action is blocked, finish all safe work first and state the exact one action needed; do not ask repeated general questions.

### Phase A — inspect facts before choosing the Linux route

1. Record the actual OS, architecture, kernel/version when applicable, available Linux VM/container options, available privileges, and versions/availability of ip, tc, sysctl, iperf3, tcpdump, and relevant Python tools.
2. Inspect README.md, linux scripts, configs, simulator/scheduler code, tests, and results. Record the baseline file list and avoid overwriting existing pilot evidence.
3. Establish whether this machine can actually run Linux network namespaces. If it is macOS, do not run ip netns there or pretend it is Linux. Use an already available Linux VM/host if accessible. Otherwise determine a least-invasive local Linux VM route supported by this Mac and available software. Do not silently replace the real testbed with simulation.
4. Inspect the actual kernel’s MPTCP and scheduler capabilities, using runtime evidence and current primary Linux/kernel documentation/source. Determine whether a custom scheduler requires a supported interface, BPF route, kernel patch, or custom kernel build. Do not guess that a plugin/API exists.
5. Write a short factual implementation checklist in the project, then execute it. After ordinary errors, capture the failing command/output, diagnose it, fix it, and rerun.

### Phase B — make namespace setup safe and repeatable

1. Fix linux/setup_namespaces.sh before any run. It currently deletes fixed namespace names before creating them. Change setup to refuse collisions and never overwrite pre-existing resources. Use a clear project-owned resource prefix or ownership marker.
2. Make setup and teardown idempotent only for resources positively identified as created by this project. Teardown must not delete unrelated user resources and must be safe to run twice.
3. Validate interface naming, addressing, route selection, forwarding, MPTCP endpoint configuration, and return routes. Fix anything that prevents distinct active subflows.
4. Make check/setup/run/teardown scripts robust: strict shell options, useful diagnostics, explicit exit codes, checks for root and required commands, no hidden command failures, no unsafe broad cleanup, and cleanup traps where appropriate.
5. Save exact OS/kernel/package versions, topology, addresses, routes, MPTCP settings, qdisc settings, workload, scheduler, repetitions, and impairment seeds/configuration in a versioned manifest.

### Phase C — establish actual MPTCP and verify two subflows

1. Verify MPTCP is enabled on the relevant Linux host and namespaces; inspect configured endpoints and subflow limits.
2. Start an actual TCP application transfer between isolated namespaces using MPTCP.
3. Verify that one connection has two simultaneously active MPTCP subflows using ss -Mnti or an appropriate tool for this kernel. Save the full raw evidence. Configuring an endpoint or starting iperf3 is not proof of two active subflows.
4. Save route tables, interface state/counters, MPTCP endpoint state, connection state, and command logs.

Useful checks, adapted to the actual distro/kernel:

    uname -a
    uname -m
    sysctl net.mptcp.enabled
    ip mptcp endpoint show
    ip mptcp limits show
    ss -Mnti
    tc -s qdisc show
    ip -s link

### Phase D — verify controlled network conditions

Create and validate repeatable profiles for:

- Handoff/path degradation: change one path’s conditions during a transfer.
- Burst loss: apply temporary packet loss to one path.
- Path asymmetry: configure clearly different delay and rate on the paths.
- Progressive congestion: gradually worsen one path’s service.

Use tc netem and appropriate qdiscs/rate controls on the intended interfaces. For every profile, verify both configuration and effect: save tc -s qdisc output, interface counters, observed RTT/throughput/loss evidence, routes, and experiment logs. A successful tc command alone does not prove the intended traffic experienced the impairment.

### Phase E — integrate the proposed scheduler and run comparisons

1. Map the Python formula to the actual scheduler interface discovered in Phase A. Confirm what state is available at the scheduling decision.
2. Implement the closest faithful Linux scheduler that the selected kernel supports. If any signal is inaccessible, document a measurable substitute and explicitly revise the implementation description. Never claim the exact Python formula is used if it is not.
3. Build/load/enable/select the custom scheduler in the isolated environment. Verify it is used by the test connection and show evidence that it changes actual subflow scheduling under a controlled condition. Compilation alone is not runtime verification.
4. Compare against the Linux default scheduler and other scheduler implementations genuinely available in the tested kernel. Do not claim ECF or BLEST were tested in Linux unless you actually implemented or found and verified them.
5. Keep Linux results completely separate from Python simulation results and label every table/plot by source.

### Phase F — experiment quality and self-checking improvement loop

Use this loop until the acceptance checklist passes:

    inspect -> implement -> run focused check -> capture output -> compare to criteria
    -> diagnose failure -> fix -> rerun -> run regression checks -> update docs/results

Do not stop merely because scripts exist, a build succeeds, tests pass, or graphs were generated. Check actual subflows, impairment effects, scheduler selection, routing, run completeness, and result correctness.

For each scenario, compare the genuinely available schedulers using the same workload and comparable path conditions. Repeat runs enough to report variability and explain the sample count. Do not tune parameters using the same runs used for final claims. If exact matched random impairments cannot be achieved on Linux, state the actual reproducibility method; do not call nonmatched runs matched-seed experiments.

Collect only metrics that are genuinely measurable and define how each is measured. Candidate metrics: application goodput, completion time, number of active subflows, per-subflow traffic share, retransmissions, packet loss, out-of-order/reordering indicators if available, and scheduler overhead. Do not infer exact scheduler decisions from indirect metrics.

### Required artifacts

Keep new Linux evidence separate from results/pilot. Adapt directory layout to the repository without overwriting prior work:

    linux/README.md
    linux/setup_namespaces.sh
    linux/check_mptcp.sh
    linux/run_experiments.sh
    linux/teardown_namespaces.sh
    configs/linux_testbed.yaml
    results/linux/<run-id>/manifest.json
    results/linux/<run-id>/logs/
    results/linux/<run-id>/raw/
    results/linux/<run-id>/summary.csv
    results/linux/<run-id>/plots/

Include prerequisites, setup, run, verification, teardown, troubleshooting, and exact reproduction commands. Save raw outputs for subflow verification, qdisc verification, transfers, scheduler selection, and every experiment run. Keep results immutable per run or version them clearly.

### Done means all applicable checks below have evidence

- [ ] Actual OS/kernel and package versions recorded.
- [ ] Safe setup creates only project-owned resources and refuses name collisions.
- [ ] Safe teardown removes only those resources and is repeatable.
- [ ] MPTCP is enabled in the Linux environment.
- [ ] A real MPTCP transfer has two simultaneously active subflows and raw proof is saved.
- [ ] Delay, rate, and loss are applied to the intended paths and their effects observed.
- [ ] Repeatable transfers have been captured for all four scenario profiles, or any missing profile has an exact documented blocker.
- [ ] Baseline Linux MPTCP results are saved and never confused with Python pilot outputs.
- [ ] If custom scheduler integration is claimed, it is selected and shown to affect actual MPTCP subflow scheduling.
- [ ] Raw output, manifests, summaries and plots are reproducible from documentation.
- [ ] Existing automated tests were rerun after relevant changes.
- [ ] README and final report distinguish verified, implemented-but-not-run, failed, and blocked work.

### Final status report

At completion, report:

1. What was implemented.
2. Exact commands run and outcomes.
3. Where logs, manifests, raw traces, summaries, plots, and screenshots were saved.
4. Which acceptance checks passed, with the evidence for each.
5. Any failed or blocked checks, the exact cause, and the smallest action needed.
6. Any difference between the displayed formula and the Linux implementation.
7. The truthful project claim suitable for the final presentation.

Never fabricate passing output, scheduler support, two subflows, screenshots, captures, citations, or performance measurements. If some environment-level operation is unavailable, complete all safe work first, state the concrete blocker, and do not call the blocked feature complete.

Start now with environment and repository inspection, then implement and verify the testbed.

---

## 10. Autonomy and verification note

The student says they will step away from the PC and wants Copilot Agent to make routine implementation choices and continue working without ordinary questions. This authorizes autonomous work inside the project and a dedicated disposable Linux environment. It does not justify bypassing system approvals, guessing credentials, overwriting unknown resources, or claiming an unverified kernel integration. “Fully working” means the runtime acceptance checks above pass with saved evidence.

