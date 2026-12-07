# Copilot Task: Build the End-Semester Report Evidence Pack

You are working in the project repository:

```text
/Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab
```

The mid-semester report to use as the report-format and project-plan reference is:

```text
/Users/rishankyadav/Downloads/BTP_GROUP34_REPORT (1).pdf
```

## Mission

Prepare the complete, verified **data and figures package** needed to write the B.Tech Major Project-I end-semester report. Make the graphs yourself from the project’s code, CSVs, traces, logs, and saved Linux evidence. Save every output in the repository and return a clear index of all files created.

This task is for collecting and presenting evidence. **Do not write or rewrite the final end-semester report yet. Do not change the scheduler implementation, experiment code, existing raw results, or existing reports.** Keep the end-semester report similar in organization and visual character to the supplied mid-semester report, while making all claims reflect the work actually completed.

Work through the task without stopping for routine questions. If a fact cannot be verified from the repository or report, mark it as “not verified” or “not available”; do not guess or manufacture it.

## Project identity to preserve

- **Project title:** Deterministic Adaptive Packet Scheduling for Multipath Networks (MPTCP)
- **Department:** Information Technology
- **Institute:** Netaji Subhas University of Technology (NSUT), New Delhi
- **Students:** Rishank (2023UIT3065); Yuvraj Singh (2023UIT3075); Piyush Srivastava (2023UIT3077)
- **Supervisor:** Mr. Satish Kumar Singh
- **Degree/report context:** B.Tech Major Project-I, end-semester report
- Do not invent a submission date, semester number, venue acceptance, publication, or signature.

## Read these sources before deriving anything

Read the PDF and inspect the project, including at least:

```text
FINAL_PROJECT_REPORT.md
LINUX_MPTCP_SCHEDULER_REPORT.md
README.md
linux/README.md
linux/IMPLEMENTATION_CHECKLIST.md
configs/default.yaml
configs/report_aligned.yaml
configs/linux_testbed.yaml
src/mptcp_lab/
linux/mptcp-proposed-6.1.patch
linux/run_experiments.sh
linux/run_scheduler_trial.sh
linux/verify_mptcp_capture.py
results/pilot/
results/report_aligned/
results/linux/20261203-baseline-02/
results/linux_scheduler/
tests/
```

Use this evidence order when sources disagree:

1. Raw per-run CSV/JSON, packet traces, kernel traces, socket captures, qdisc captures, and build logs.
2. Checked-in code, experiment configuration, and the exact commands used to generate outputs.
3. The two focused current reports: `FINAL_PROJECT_REPORT.md` and `LINUX_MPTCP_SCHEDULER_REPORT.md`.
4. The mid-semester PDF as a record of the original plan and report format.
5. General README/context files, which may contain stale status.

There is a known documentation mismatch to investigate: the root `README.md` may still describe Linux scheduler integration as future work. Compare it with the newer reports and raw kernel trial artifacts. Record stale or conflicting statements in the evidence audit; do not repeat them as current facts.

## Important distinction: original plan versus implemented work

The mid-semester report planned an ns-3 evaluation and a true OLAPS upper-bound comparison. The current repository instead contains:

- A Python discrete-event simulator and generated 100-run pilot plus 120-run report-aligned data set.
- A UCB1-inspired scheduler named `olaps_ucb1_proxy`; this is explicitly a proxy, **not a faithful OLAPS implementation**.
- ECF- and BLEST-inspired simulator baselines; do not call them validated reproductions of the published algorithms.
- A Linux MPTCP testbed and a proposed scheduler built into a separate Linux 6.1 kernel, with a decision tracepoint.
- One valid 16 MiB stock-versus-proposed Linux handoff run per mode, plus three separate 64 MiB stock-kernel handoff feasibility runs.

Search the code and evidence to confirm these statements. The final evidence pack must make the transition from the mid-semester plan to the as-built work visible in a concise **planned-versus-implemented table**. Do not claim ns-3 was used unless you find direct repository evidence that it was.

## Non-negotiable integrity rules

1. Never invent results, run counts, confidence intervals, measurements, kernel behavior, citations, or reasons for a design change.
2. Never pool simulator results with Linux measurements. They are different methods and must have separate tables, units, captions, and conclusions.
3. Never pool the 100-run pilot and 120-run report-aligned simulation as 220 independent cases. The 120-run data set is six scheduler variants × four scenarios × five seeds; the pilot is a separate five-scheduler data set.
4. Name the learning comparator `olaps_ucb1_proxy` or “UCB1-inspired OLAPS proxy” everywhere. Do not shorten this to “OLAPS.”
5. Label ECF and BLEST as approximations/inspired baselines unless you find implementation validation against the originals.
6. The simulation’s loss/retransmission and out-of-order metrics are model outputs, not packet-capture facts. Label them as simulation proxies.
7. In the Linux scheduler, `lost_out / packets_out` and `rttvar_us / srtt_us` are kernel metric proxies. They do not implement the simulator’s historical loss-window mean and loss-volatility calculation exactly.
8. The Linux comparison has one run per mode, with unseeded `tc netem` loss and different kernel releases (`6.1.0-57-cloud-arm64` versus `6.1.192-mptcp-lab`). Treat the difference as a **single observed case**, not as evidence of a general performance improvement or statistical significance.
9. The valid Linux comparison is `stock-handoff-16m-02` versus `proposed-handoff-16m-01`. Preserve and list `stock-handoff-16m-01` as an excluded one-subflow attempt; do not include it in comparison calculations.
10. The three 64 MiB stock-kernel runs are a separate handoff feasibility set. Do not compare their average directly with the 16 MiB proposed trial.
11. Linux evidence comes from real Linux MPTCP sockets in an isolated Debian VM using namespaces/veth links and `tc netem`. Do not describe it as a physical Wi-Fi/cellular hardware experiment.
12. Do not describe a statistical test, confidence interval, paired test, or causal gain that was not performed. The simulation report uses a normal-approximation 95% margin with only five seeds; identify it as descriptive.

## Safe execution boundaries

- Work only inside this project directory; create a new output directory and never overwrite current evidence.
- It is appropriate to regenerate the Python report-aligned simulation into a **new, empty** output directory so the data and figures are reproducible. Do not overwrite `results/report_aligned/` or `results/pilot/`.
- Do not run `sudo`, namespace setup/teardown, `linux/run_experiments.sh`, a kernel build, GRUB commands, or a VM reboot for this evidence-pack task. Use the saved Linux run records and traces. If a Linux fact cannot be verified from saved files, mark it as report-stated rather than independently verified.
- Do not edit source code, experiment configurations, the original mid-semester PDF, or existing result directories.
- You may add a data-generation/figure-generation script under the new evidence-pack directory, but it must read source evidence and write only into that directory.
- Do not download stock photos. The report needs data plots and technical schematics generated from the actual experiment setup.

## Step 1 — Audit and reproduce the simulation data

Use the existing project environment and report-aligned configuration. If needed, run the command below with a new, unused output path:

```bash
.venv/bin/mptcp-lab \
  --config configs/report_aligned.yaml \
  --output results/endsem_report_assets/data/simulation_regenerated
```

Check that the regenerated files contain 120 per-run records, 24 scheduler/scenario aggregate rows, seeds 0–4, and the expected six scheduler names and four scenario names. Compare regenerated data with `results/report_aligned/`. If values differ, stop and explain the discrepancy before using either set as the end-semester source. Do not silently replace saved numbers.

Collect the exact configured formula and parameters from source/config, not from memory:

- Completion estimate, backlog-to-congestion-window factor, loss penalty, and safety threshold.
- `lambda`, `gamma`, loss-window length, volatility-window history, packet size, packets per run, dispatch interval, and random seeds.
- Exact scenario path values and change points from `src/mptcp_lab/scenarios.py` and the configuration.
- Every metric definition, including adaptation-delay threshold/window, and which scenarios have N/A adaptation delay.

Create clean, report-ready tables in both CSV and Markdown where useful:

1. All 120 per-run simulation observations, including seed and every reported metric.
2. All 24 scheduler/scenario summary cells with mean, sample SD, and descriptive 95% margin where calculable.
3. A concise primary-results table for goodput, completion time, p95/p99 delay, modeled loss events, modeled out-of-order bytes, adaptation delay, decision cost, and path shares.
4. Proposed-scheduler differences from each comparator **within each scenario**, with formulas and direction made clear. Include cases where the proposed method does not lead.
5. A scenario-parameter table and a parameter/metric-definition table.
6. A data dictionary with columns, units, definitions, and provenance.

For the simulation summary, use the project’s stated method if recomputing margins:

```text
descriptive normal-approximation margin = 1.96 × sample SD / sqrt(n)
```

Retain each seed as its own row. Do not declare significance from interval overlap or from the observed differences. If a metric is N/A, preserve N/A; do not replace it with zero. Clearly identify decision-cost values as host-measured scheduler-call time, not network latency.

## Step 2 — Audit and extract the Linux evidence

Use the saved raw records as the source of truth. Recalculate the numbers independently from the relevant raw CSV/JSON and trace files, then compare with both Linux reports.

Extract and tabulate at least:

### A. Three 64 MiB stock-kernel handoff feasibility runs

- Each run’s bytes, elapsed seconds, goodput, protocol check, and simultaneous subflow verification.
- Mean, sample SD, and range, recalculated from `results/linux/20261203-baseline-02/raw/runs.csv`.
- Keep this data set separate from the 16 MiB scheduler comparison.

### B. Focused 16 MiB stock-versus-proposed handoff case

- Valid stock row: `results/linux_scheduler/stock-handoff-16m-02/`.
- Proposed row: `results/linux_scheduler/proposed-handoff-16m-01/`.
- Preserve exact bytes, elapsed time, observed goodput, running kernel, `SO_PROTOCOL` result at both endpoints, and subflow count.
- Record the kernel versions and note the one-run-per-mode and unseeded-loss limits alongside the numbers.
- Preserve the excluded `stock-handoff-16m-01/` attempt and its reason for exclusion in the audit index, not in the valid comparison calculation.

### C. Proposed-kernel path-choice response

- Parse `path-choice-trace.txt` around the `HANDOFF_PROFILE_APPLIED` trace marker; do not copy counts from prose without recalculation.
- Count client-to-server decisions for Path 1 and Path 2 before and after the marker. Exclude reverse-direction records from these client-to-server shares and list them separately.
- Report both counts and percentages. State clearly that these are scheduler invocations, not packet-byte shares.
- Extract baseline and degraded qdisc settings/counters, endpoints, subflow-verification output, transfer JSON, run metadata, and the kernel build package/log/signature evidence.

Audit claims about the custom kernel as follows:

- It is a built-in scheduler change in a separate kernel image, not a loadable module or runtime scheduler selector.
- The patch adds `mptcp_schedlab_pick` and replaces Linux’s built-in send-path choice logic.
- The trial runner captures path decisions and rejects runs without the expected protocol, transfer size, handoff span, and two-subflow evidence.
- The kernel score uses available TCP metric proxies and is not mathematically identical to the simulator’s historical loss-volatility calculation.
- Check the patch against any report statement that it “preserves burst behavior/accounting.” The old last-subflow burst-reuse check appears to be removed while `last_snd`/`snd_burst` are still assigned. Record this as a code-review item for the project team; do not silently assert that the behavior is unchanged or modify the patch.
- The reports say the stock-kernel default was restored after the custom-kernel run. Look for saved post-trial boot evidence; if none is present, label this as documented in the report but not independently confirmed by a saved capture.

## Step 3 — Generate the graphs yourself

Write a reproducible Python plotting script inside the new evidence-pack directory. Every plot must be made from the raw or derived project data above, have readable labels/units/legend, and be saved as high-resolution PNG (300 dpi) plus vector PDF and SVG. Use the report’s restrained academic style: white background, serif text, black/dark-red accents, uncluttered gridlines, legible at A4 print size. Use a consistent scheduler order and scenario order across figures.

Create these core figures, adding a figure caption and a one-sentence “what this supports / does not support” note for each:

### Simulation figures

1. **Experiment/scenario overview:** a clean schematic of the two-path simulation and the four scenario changes. Do not present it as a packet-level network capture.
2. **Goodput by scenario and scheduler:** mean with the descriptive 95% margins; show all six scheduler variants and label the UCB1 comparator as `olaps_ucb1_proxy`.
3. **Completion time by scenario and scheduler:** mean with descriptive margins, with lower values visually identified as better.
4. **Tail delay:** p95 and p99 delay by scenario/scheduler, preferably a legible multi-panel chart rather than an overcrowded plot.
5. **Modeled loss events and out-of-order bytes:** separate panels or figures with explicit “simulation proxy” labels.
6. **Adaptation delay:** handoff and burst-loss only; preserve N/A cases and include the exact 100-packet / 10-percentage-point definition in the caption or note.
7. **Path-share response over progress:** handoff and burst-loss traces from seed 0, using a clearly stated rolling-window method if smoothing is used. Label this as an illustrative seed-0 trace, not a five-seed mean.
8. **Scheduler decision cost:** show measured host call time by scheduler and scenario only if the values can be interpreted legibly; caption it as implementation overhead measured on this host, not a network metric.

### Linux figures

9. **Linux testbed topology:** client, router, server, two routed namespace/veth paths, baseline impairments, and the path-1 handoff impairment. Mark that this is an isolated Linux virtual testbed.
10. **Linux proposed-kernel path-choice shift:** before/after handoff counts or shares reconstructed from the raw trace; exclude the reverse-direction choice from the client-to-server percentage and disclose the denominator.
11. **Focused 16 MiB Linux observation:** show transfer time and goodput for the valid stock and proposed runs in separate, clearly labeled panels. Label `n=1` for each and print the different kernel versions in the legend/caption. Do not add inferential error bars.
12. **Three-run 64 MiB stock feasibility set:** show each run as a point and the mean/sample SD separately. Do not place the 16 MiB proposed result on this chart.

If a figure would mislead, is redundant, or cannot be computed from saved data, omit it and explain why in the figure index. Do not generate a graph from placeholder/synthetic values merely to satisfy the list.

## Step 4 — Create the end-semester evidence-pack directory

Create this new directory without overwriting anything:

```text
results/endsem_report_assets/
  README.md
  data/
    source/
    tables/
    simulation_regenerated/
    linux/
  figures/
    png/
    pdf/
    svg/
    FIGURE_INDEX.md
  scripts/
    generate_figures.py
    derive_tables.py
  audit/
    EVIDENCE_AUDIT.md
    PLANNED_VS_IMPLEMENTED.md
    CLAIMS_AND_LIMITATIONS.md
```

Include or copy the key source data needed to make the pack understandable outside the project folder. Where raw files are too large or duplication would be wasteful, include a relative path to the original plus file size and SHA-256 checksum. Never alter the original evidence.

`README.md` must tell the student:

- What each file is and which report section it supports.
- Which files are raw, derived, regenerated, illustrative, or report-stated only.
- How to reproduce the simulation and graphs using local commands.
- Which results must remain separate (pilot vs report-aligned simulation; Linux 64 MiB feasibility vs 16 MiB scheduler trial).
- The most important limitations, stated briefly and accurately.

`EVIDENCE_AUDIT.md` must map each major report-ready claim to its exact source path and, for generated values, the calculation used. Include a status label: `verified from raw data`, `supported by code/config`, `report-stated only`, `not done`, or `needs human decision`.

`PLANNED_VS_IMPLEMENTED.md` must compare the mid-semester objectives with the final as-built evidence, especially ns-3 versus the actual Python simulator/Linux kernel work, the real OLAPS target versus the UCB1 proxy, the four-scenario simulation versus handoff-only Linux comparison, and the completed Linux scheduler integration.

`CLAIMS_AND_LIMITATIONS.md` must give report-safe wording for key outcomes and explicitly prohibit unsupported claims. Present the completed implementation positively: a deterministic simulator was evaluated across four scenarios, and the proposed logic was integrated into a separate Linux kernel and showed a trace-confirmed response to handoff in the Linux testbed. Keep the one-run performance comparison descriptive.

## Step 5 — Self-check before returning

Run a final audit on the new pack:

- All files are inside `results/endsem_report_assets/`; existing files are unchanged.
- Reproduced simulation has the expected row counts and the numbers reconcile with the chosen source data.
- Derived summaries reproduce from the raw per-run records, with correct sample sizes, units, missing values, and confidence-margin formula.
- Linux path-choice counts reconcile with the raw trace and marker.
- Every graph’s source CSV, script, units, sample size, and caption are recorded in `FIGURE_INDEX.md`.
- PNGs have no clipped labels, collisions, unreadable legends, or tiny type; vector PDFs/SVGs open successfully.
- Figure titles/captions distinguish simulation from Linux and distinguish proxies from measured TCP facts.
- No figure implies that the UCB1 proxy is OLAPS, that kernel proxies equal simulator loss volatility, or that one Linux run proves general performance gain.
- Search generated files for `TODO`, fake numbers, stale status, and unsupported claims. Keep genuine unknown fields labelled unknown rather than filling them with guesses.

## Return to the student

When finished, provide:

1. The exact path to the evidence-pack `README.md`.
2. A list of all generated figures with one-line descriptions.
3. A list of the main data tables and regenerated raw files.
4. The commands executed and their outcomes.
5. Any conflicts, unavailable data, or human decisions that remain.
6. A short distinction between what the collected evidence demonstrates and what it does not demonstrate.

Do not simply paste a summary into chat while leaving the generated graphs or data unsaved. Save the complete evidence pack first, then return its paths.
