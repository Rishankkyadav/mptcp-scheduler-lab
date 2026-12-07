# MPTCP Scheduler Lab: Detailed Summary and Documentation

## Overview
This document provides a comprehensive summary of the work done so far in the MPTCP Scheduler Lab project. It includes details about the implemented scripts, methodologies, results, and instructions for further learning and linking to the project directory.

## Project Directory Structure
The project is organized as follows:

```
/Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab/
├── scripts/
│   └── make_assessment_outputs.py
├── results/
│   ├── pilot/
│   │   ├── traces/
│   │   ├── summary.csv
│   │   ├── handoff_path_adaptation.png
│   │   ├── burst_loss_response.png
│   │   ├── goodput_mbps_mean.png
│   │   └── completion_time_ms_mean.png
│   └── PRE_PPT_ASSESSMENT.md
└── linux/
    └── setup_namespaces.sh
```

## Implemented Scripts

### `make_assessment_outputs.py`
This script generates assessment outputs for the MPTCP Scheduler Lab project. It includes the following key functions:

1. **`read_trace(scenario: str, scheduler: str) -> pd.DataFrame`**
   - Reads packet-level traces for a given scenario and scheduler from JSONL files.

2. **`rolling_wifi_share(frame: pd.DataFrame, window: int = 100) -> pd.Series`**
   - Computes the rolling Wi-Fi packet share over a specified window size.

3. **`handoff_plot()`**
   - Generates a plot showing traffic adaptation during a handoff scenario.
   - Saves the plot as `handoff_path_adaptation.png`.

4. **`burst_plot()`**
   - Generates a plot showing the scheduler's response to burst loss events.
   - Saves the plot as `burst_loss_response.png`.

5. **`percentage_change(new: float, old: float) -> float`**
   - Calculates the percentage change between two values.

6. **`assessment_brief()`**
   - Generates a detailed Markdown report summarizing the pilot results.
   - Saves the report as `PRE_PPT_ASSESSMENT.md`.

7. **`main()`**
   - Executes the above functions to generate all outputs and prints the results directory path.

## Methodology

### Scenarios and Schedulers
The project evaluates the performance of different schedulers across various scenarios:
- **Schedulers:** Proposed, Round-Robin, ECF-style, BLEST-style.
- **Scenarios:** Handoff, Burst Loss, Path Asymmetry, Progressive Congestion.

### Metrics
Each run records the following metrics:
- Completion time
- Goodput
- Delay (p50, p95, p99)
- Retransmissions
- Out-of-order bytes
- Path share
- Decision cost

### Pilot Matrix
The pilot matrix consists of:
- 5 schedulers × 4 scenarios × 5 matched seeds = 100 runs.

### Outputs
- Packet-level traces for every scheduler-scenario pair.
- Summary statistics in `summary.csv`.
- Plots for key scenarios and metrics.

## Results

### Key Observations
1. **Handoff:**
   - Proposed scheduler achieved higher goodput and lower completion time compared to Round-Robin.
   - Adaptive behavior during handoff is visible in `handoff_path_adaptation.png`.

2. **Burst Loss:**
   - Proposed scheduler performed close to the best deterministic pilot result.
   - Loss-response mechanism is illustrated in `burst_loss_response.png`.

3. **Progressive Congestion:**
   - BLEST-style baseline outperformed the proposed scheduler in this scenario.

4. **Path Asymmetry:**
   - Round-Robin achieved higher goodput, highlighting areas for parameter tuning.

### Safe Statement for Presentation
> We completed an end-to-end user-space feasibility prototype before the mid-semester presentation. It implements the proposed decision rule, four deterministic baselines, four controlled scenarios, packet-level tracing, and a repeatable analysis pipeline. The pilot verifies the implementation workflow and shows adaptive behavior during handoff, but it is not yet a Linux MPTCP kernel result. Final performance claims will be made only after two-subflow kernel validation and same-testbed experiments.

## Instructions for Further Learning

1. **Linking to the Directory**
   - Ensure the project directory is located at `/Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab/`.
   - Use relative paths within the scripts to access files and directories.

2. **Exploring the Code**
   - Open `make_assessment_outputs.py` to understand the implementation details.
   - Modify or extend the functions as needed for additional scenarios or metrics.

3. **Analyzing Results**
   - Review the generated plots and `summary.csv` for insights.
   - Use the `PRE_PPT_ASSESSMENT.md` report for a detailed summary of the pilot results.

4. **Next Steps**
   - Implement Linux kernel-level MPTCP validation using `setup_namespaces.sh`.
   - Conduct same-testbed experiments for final performance claims.

## References
- [Matplotlib Documentation](https://matplotlib.org/stable/contents.html)
- [Pandas Documentation](https://pandas.pydata.org/docs/)
- [NumPy Documentation](https://numpy.org/doc/)

---

This document serves as a reference for the current state of the project and provides guidance for future development.