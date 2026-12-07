from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def read_summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as summary_file:
        rows = list(csv.DictReader(summary_file))
    if not rows:
        raise ValueError(f"No experiment summary rows found in {path}.")
    required = {
        "scenario",
        "mean_goodput_mbps",
        "stdev_goodput_mbps",
        "mean_elapsed_seconds",
        "stdev_elapsed_seconds",
    }
    if not required.issubset(rows[0]):
        raise ValueError(f"Summary is missing required columns: {sorted(required - set(rows[0]))}")
    return rows


def plot_metric(
    rows: list[dict[str, str]],
    output: Path,
    value_column: str,
    error_column: str,
    title: str,
    ylabel: str,
) -> None:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing plot: {output}")
    labels = [row["scenario"].replace("_", " ") for row in rows]
    values = [float(row[value_column]) for row in rows]
    errors = [float(row[error_column]) for row in rows]

    figure, axis = plt.subplots(figsize=(9, 5))
    axis.bar(labels, values, yerr=errors, capsize=4, color="#4472C4")
    axis.set_title(title)
    axis.set_ylabel(ylabel)
    axis.set_xlabel("Scenario")
    axis.grid(axis="y", alpha=0.25)
    figure.tight_layout()
    figure.savefig(output, dpi=160)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot measured Linux MPTCP experiment summaries.")
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args()

    summary_path = args.run_directory / "summary.csv"
    plots_directory = args.run_directory / "plots"
    if not summary_path.is_file():
        parser.error(f"Missing summary file: {summary_path}")
    rows = read_summary(summary_path)
    plots_directory.mkdir(exist_ok=True)
    plot_metric(
        rows,
        plots_directory / "goodput_mbps.png",
        "mean_goodput_mbps",
        "stdev_goodput_mbps",
        "Linux MPTCP baseline goodput (mean ± sample SD)",
        "Goodput (Mbit/s)",
    )
    plot_metric(
        rows,
        plots_directory / "completion_time_seconds.png",
        "mean_elapsed_seconds",
        "stdev_elapsed_seconds",
        "Linux MPTCP baseline transfer time (mean ± sample SD)",
        "Transfer time (seconds)",
    )


if __name__ == "__main__":
    main()
