# End-Semester BTP Report

The submission report is 17 pages:

- `ENDSEM_BTP_REPORT.pdf` - compiled report
- `ENDSEM_BTP_REPORT.tex` - editable source
- `ENDSEM_BTP_REPORT_FINAL.pdf` and `.tex` - matching final-copy files

The report uses six Linux VM MPTCP handoff transfers recorded on 2026-12-08. All six technically valid runs are retained; no performance threshold or performance-based filter was used. The traffic utility is written in Python, but it opens real Linux `IPPROTO_MPTCP` sockets. The reported transfer results are Linux-kernel measurements, not Python-model or Monte Carlo results.

The report includes three measurement graphs: goodput, completion time, and Path 2 scheduler-call share before and after the handoff. It also includes an MPTCP overview diagram and the Linux testbed topology. See `FIGURE_INDEX.md` for their sources.

## Measurement files

- `../../results/linux_scheduler/fresh_handoff_20261208/runs.csv` - all six run records
- `../../results/linux_scheduler/fresh_handoff_20261208/summary.md` - all-run summary
- `../../results/linux_scheduler/fresh_handoff_20261208/manifest.md` - environment, command, configuration, and checks
- `../../results/linux_scheduler/vm-stock-handoff-16m-20261208-01/` through `-03/` - raw stock-kernel evidence
- `../../results/linux_scheduler/vm-proposed-handoff-16m-20261208-01/` through `-03/` - raw proposed-kernel evidence

## Interpretation

The stock and proposed groups used different kernel releases, and `tc netem` loss was not seeded. Their mean goodput values are descriptive and do not establish a scheduler-only performance effect. All three proposed-kernel traces show increased Path 2 scheduler-call share after Path 1 was degraded; these call shares do not measure packet or byte distribution.

Build the PDF from this directory with `tectonic ENDSEM_BTP_REPORT.tex`. The mixed-model report is preserved in `archive/mixed_model_20261208/`. Legacy simulation assets remain in the repository but are not used by this submission report.
