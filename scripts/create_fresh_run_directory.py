import os
from datetime import datetime

# Generate a timestamped directory for fresh run results
def create_fresh_run_directory(base_path="results"):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fresh_run_dir = os.path.join(base_path, f"fresh_run_{timestamp}")
    os.makedirs(fresh_run_dir, exist_ok=True)
    return fresh_run_dir

# Example usage
if __name__ == "__main__":
    fresh_run_dir = create_fresh_run_directory()
    print(f"Fresh run directory created: {fresh_run_dir}")