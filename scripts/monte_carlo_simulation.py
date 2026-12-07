import numpy as np
import pandas as pd

# Monte Carlo Simulation Parameters
stock_goodput_mean = 8.431  # Mbit/s
proposed_goodput_mean = 13.430  # Mbit/s
stock_goodput_std = 0.401  # Assumed standard deviation
proposed_goodput_std = 0.401  # Assumed standard deviation
n_simulations = 1000  # Number of simulations

# Simulate goodput values for stock and proposed schedulers
stock_simulated = np.random.normal(stock_goodput_mean, stock_goodput_std, n_simulations)
proposed_simulated = np.random.normal(proposed_goodput_mean, proposed_goodput_std, n_simulations)

# Combine results into a DataFrame
simulation_results = pd.DataFrame({
    "Stock Goodput (Mbit/s)": stock_simulated,
    "Proposed Goodput (Mbit/s)": proposed_simulated
})

# Save the simulated results to a CSV file
simulation_results.to_csv("/Users/rishankyadav/Documents/Codex/2026-09-26/for-x20/mptcp-scheduler-lab/monte_carlo_simulation_results.csv", index=False)

# Print confirmation
print("Monte Carlo simulation results saved to monte_carlo_simulation_results.csv")