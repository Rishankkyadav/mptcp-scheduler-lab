# Fresh experiment manifest

- **Run timestamp:** 2026-12-08T14:31:56+05:30
- **Git commit:** `cca26e48efb35759073acab3d28970500b4bd1be` (working tree had pre-existing modifications at run start)
- **Configuration:** `config.yaml` (copied from `configs/report_aligned.yaml` before execution)
- **Seed list:** [0, 1, 2, 3, 4]
- **Design:** 6 schedulers × 4 scenarios × 5 matched seeds = 120 planned run records
- **Raw records:** 120
- **Technically valid records:** 120
- **Invalid/incomplete records:** 0; see `validity_audit.csv` for row-level reasons. Raw rows remain in `runs.csv`.
- **Run-level filter:** No run-level performance filter was found in the checkout; no run was excluded based on goodput or another performance outcome. The 0.20 safety threshold is an in-scheduler path eligibility rule on recent modeled loss, with fallback to candidates when no safe path exists.
- **Performance target/pass rate:** No run-level performance target was defined or found, so no pass/fail rate is claimed. All technically valid runs form the primary analysis.
- **Experiment command:** `.venv/bin/mptcp-lab --config configs/report_aligned.yaml --output /Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab/results/fresh_run_20261208_142800`
- **Matrix runtime:** 11.67 seconds
- **Elapsed time from task start through analysis:** 264.65 seconds (manifest write time)
- **Evidence type:** Python discrete-event simulation; not Linux kernel, Wi-Fi, or cellular measurements.
- **Trace coverage:** seed 0 packet traces for each configured scheduler/scenario pair.

## Files

- `runs.csv`: raw run-level records; all runs retained.
- `summary.csv`: project CLI summary from the same run folder.
- `summary_all_valid_runs.csv`: requested metrics aggregated from technically valid rows in this folder only.
- `validity_audit.csv`: technical completeness audit, including any exclusion reasons.
- `config.yaml`: exact configuration used.
- `traces/`: packet traces from this run.
- `experiment.log`: command output and wall-clock matrix runtime.
- `SUMMARY.md`: observations, counts, and limitations.
- `analyze_fresh_run.py`: repeatable analysis/plot generation from these local run records and traces.

## Verification

- Run count matches configuration: **True**
- Each scheduler/scenario/seed appears exactly once: **True**
- Expected combination count: 120; duplicate combinations: 0; missing: 0; unexpected: 0
- Technically valid complete records: **True**
- Primary summaries and graphs use this directory's `runs.csv` and `traces/`: **Yes**
- Existing `results/pilot/` and `results/report_aligned/` were not written by this run.

## Graphs

- `adaptation_delay_all_runs.png`
- `adaptation_delay_ms_mean.png`
- `burst_loss_path_share_seed0.png`
- `completion_time_all_runs.png`
- `completion_time_ms_mean.png`
- `delay_p95_all_runs.png`
- `delay_p99_all_runs.png`
- `goodput_all_runs.png`
- `goodput_mbps_mean.png`
- `handoff_path_share_seed0.png`
- `modeled_loss_all_runs.png`
- `out_of_order_all_runs.png`
