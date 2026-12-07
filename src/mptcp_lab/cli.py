from __future__ import annotations

import argparse
from pathlib import Path

from .experiment import run_experiments


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the deterministic multipath scheduler experiment matrix.")
    parser.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    parser.add_argument("--output", type=Path, default=Path("results/pilot"))
    args = parser.parse_args()
    runs, summary = run_experiments(args.config, args.output)
    print(f"Completed {len(runs)} runs. Results: {args.output.resolve()}")
    print(summary[["scenario", "scheduler", "goodput_mbps_mean", "completion_time_ms_mean"]].to_string(index=False))


if __name__ == "__main__":
    main()
