from mptcp_lab.models import SchedulerParameters
from mptcp_lab.scenarios import SCENARIOS
from mptcp_lab.schedulers import make_scheduler
from mptcp_lab.simulator import SimulationConfig, adaptation_delay_ms, simulate


def test_simulation_is_reproducible():
    config = SimulationConfig(packets=100)
    first = simulate(make_scheduler("proposed"), SCENARIOS["burst_loss"], 7, config, SchedulerParameters())
    second = simulate(make_scheduler("proposed"), SCENARIOS["burst_loss"], 7, config, SchedulerParameters())
    stable_keys = [k for k in first.metrics if k != "decision_cost_mean_us"]
    assert {k: first.metrics[k] for k in stable_keys} == {k: second.metrics[k] for k in stable_keys}
    assert len(first.trace) == 100


def test_every_scheduler_runs_every_scenario():
    config = SimulationConfig(packets=40)
    for scenario in SCENARIOS.values():
        for name in [
            "round_robin",
            "min_rtt",
            "ecf",
            "blest",
            "proposed",
            "olaps_ucb1_proxy",
        ]:
            result = simulate(make_scheduler(name), scenario, 0, config, SchedulerParameters())
            assert result.metrics["goodput_mbps"] > 0
            assert result.metrics["packets"] == 40


def test_handoff_adaptation_delay_requires_a_measurable_path_share_shift():
    shifted_trace = [
        {
            "path": "wifi" if index < 150 else "cellular",
            "dispatch_ms": float(index),
        }
        for index in range(300)
    ]
    assert adaptation_delay_ms(shifted_trace, "handoff") == 99.0

    unchanged_trace = [
        {"path": "wifi", "dispatch_ms": float(index)}
        for index in range(300)
    ]
    assert adaptation_delay_ms(unchanged_trace, "handoff") is None
