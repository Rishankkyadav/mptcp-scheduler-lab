import subprocess
import os
from datetime import datetime

# Generate a timestamped directory for fresh run results
def create_fresh_run_directory(base_path="results"):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fresh_run_dir = os.path.join(base_path, f"fresh_run_{timestamp}")
    os.makedirs(fresh_run_dir, exist_ok=True)
    return fresh_run_dir

# Run the experiment
if __name__ == "__main__":
    fresh_run_dir = create_fresh_run_directory()
    config_path = "configs/report_aligned.yaml"
    command = [
        ".venv/bin/mptcp-lab",
        "--config", config_path,
        "--output", fresh_run_dir
    ]

    try:
        print(f"Running experiment with configuration: {config_path}")
        subprocess.run(command, check=True)
        print(f"Experiment completed. Results saved to: {fresh_run_dir}")
    except subprocess.CalledProcessError as e:
        print(f"Experiment failed with error: {e}")