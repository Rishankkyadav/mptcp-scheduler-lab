from mptcp_lab.models import DecisionContext, LinkCondition, PathRuntime, SchedulerParameters
from mptcp_lab.schedulers import OlapsUcb1Scheduler, ProposedScheduler


def context(paths):
    conditions = {name: LinkCondition(p.smoothed_rtt_ms, p.delivery_rate_mbps, 0.0) for name, p in paths.items()}
    return DecisionContext(0.0, 1200, conditions, paths, SchedulerParameters())


def test_lower_score_is_selected():
    paths = {
        "a": PathRuntime("a", 20, 20, 100_000),
        "b": PathRuntime("b", 60, 10, 100_000),
    }
    assert ProposedScheduler().choose(context(paths)).name == "a"


def test_loss_safety_rule_avoids_bad_path():
    bad = PathRuntime("bad", 10, 30, 100_000, loss_windows=[0.4, 0.5])
    good = PathRuntime("good", 50, 10, 100_000, loss_windows=[0.0, 0.0])
    paths = {"bad": bad, "good": good}
    assert ProposedScheduler().choose(context(paths)).name == "good"


def test_all_unsafe_paths_use_fallback():
    a = PathRuntime("a", 15, 20, 100_000, loss_windows=[0.3, 0.3])
    b = PathRuntime("b", 80, 5, 100_000, loss_windows=[0.4, 0.4])
    paths = {"a": a, "b": b}
    assert ProposedScheduler().choose(context(paths)).name == "a"


def test_volatility_penalty_changes_choice():
    steady = PathRuntime("steady", 30, 15, 100_000, loss_windows=[0.1] * 6)
    bursty = PathRuntime("bursty", 30, 15, 100_000, loss_windows=[0.0, 0.2, 0.0, 0.2, 0.0, 0.2])
    paths = {"steady": steady, "bursty": bursty}
    assert ProposedScheduler().choose(context(paths)).name == "steady"


def test_ucb1_explores_each_path_then_prefers_higher_observed_reward():
    paths = {
        "a": PathRuntime("a", 20, 20, 100_000),
        "b": PathRuntime("b", 60, 10, 100_000),
    }
    scheduler = OlapsUcb1Scheduler()
    ctx = context(paths)

    first = scheduler.choose(ctx)
    assert first.name == "a"
    scheduler.observe(first.name, 1.0)
    second = scheduler.choose(ctx)
    assert second.name == "b"
    scheduler.observe(second.name, 0.0)

    for _ in range(20):
        scheduler.observe("a", 1.0)
        scheduler.observe("b", 0.0)
    assert scheduler.choose(ctx).name == "a"
