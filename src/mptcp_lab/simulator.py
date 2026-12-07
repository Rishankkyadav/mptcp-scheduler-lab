from __future__ import annotations

import heapq
from dataclasses import dataclass
from math import ceil
from random import Random
from time import perf_counter_ns

import numpy as np

from .models import DecisionContext, PathRuntime, SchedulerParameters
from .scenarios import Scenario
from .schedulers import Scheduler


@dataclass(frozen=True)
class SimulationConfig:
    packets: int = 1800
    packet_size_bytes: int = 1200
    dispatch_interval_ms: float = 0.35
    loss_window: int = 10
    volatility_windows: int = 6


@dataclass
class SimulationResult:
    metrics: dict[str, float | int | str | None]
    trace: list[dict[str, float | int | str | bool]]


def _initial_runtime(name: str, rtt_ms: float, rate_mbps: float, packet_size: int) -> PathRuntime:
    bdp = rate_mbps * 1_000_000 / 8 * (rtt_ms / 1000)
    cwnd = max(10 * packet_size, 1.25 * bdp)
    return PathRuntime(name, rtt_ms, rate_mbps, cwnd)


def simulate(
    scheduler: Scheduler,
    scenario: Scenario,
    seed: int,
    config: SimulationConfig,
    parameters: SchedulerParameters,
) -> SimulationResult:
    rng = Random(seed)
    initial = scenario.conditions(0.0)
    paths = {
        name: _initial_runtime(name, cond.rtt_ms, cond.rate_mbps, config.packet_size_bytes)
        for name, cond in initial.items()
    }
    trace: list[dict[str, float | int | str | bool]] = []
    arrivals: list[tuple[float, int, str]] = []
    feedback_events: list[tuple[float, int, str, float]] = []
    decision_costs_ns: list[int] = []
    now_ms = 0.0

    for sequence in range(config.packets):
        progress = sequence / max(config.packets - 1, 1)
        conditions = scenario.conditions(progress)
        for name, path in paths.items():
            cond = conditions[name]
            path.drain(now_ms)
            path.smoothed_rtt_ms = 0.875 * path.smoothed_rtt_ms + 0.125 * cond.rtt_ms
            path.delivery_rate_mbps = 0.875 * path.delivery_rate_mbps + 0.125 * cond.rate_mbps
            bdp = cond.rate_mbps * 1_000_000 / 8 * (cond.rtt_ms / 1000)
            path.cwnd_bytes = max(10 * config.packet_size_bytes, 1.25 * bdp)

        while feedback_events and feedback_events[0][0] <= now_ms:
            _, _, path_name, reward = heapq.heappop(feedback_events)
            scheduler.observe(path_name, reward)

        ctx = DecisionContext(now_ms, config.packet_size_bytes, conditions, paths, parameters)
        started = perf_counter_ns()
        selected = scheduler.choose(ctx)
        decision_costs_ns.append(perf_counter_ns() - started)
        cond = conditions[selected.name]
        service_ms = config.packet_size_bytes * 8 / (cond.rate_mbps * 1_000_000) * 1000
        start_ms = max(now_ms, selected.next_available_ms)
        selected.next_available_ms = start_ms + service_ms
        lost = rng.random() < cond.loss_probability
        arrival_ms = selected.next_available_ms + cond.rtt_ms / 2
        if lost:
            arrival_ms += cond.rtt_ms + service_ms
            selected.lost_packets += 1
        completion_delay_ms = max(arrival_ms - now_ms, parameters.epsilon)
        observed_goodput_mbps = (
            config.packet_size_bytes * 8 / (completion_delay_ms * 1000)
        )
        reward = min(1.0, observed_goodput_mbps)
        heapq.heappush(feedback_events, (arrival_ms, sequence, selected.name, reward))
        selected.pending_arrivals_ms.append(arrival_ms)
        selected.sent_packets += 1
        selected.delivered_packets += 1
        selected.record_outcome(lost, config.loss_window, config.volatility_windows)
        arrivals.append((arrival_ms, sequence, selected.name))
        trace.append({
            "sequence": sequence,
            "dispatch_ms": round(now_ms, 6),
            "arrival_ms": round(arrival_ms, 6),
            "path": selected.name,
            "lost_first_attempt": lost,
            "rtt_ms": round(cond.rtt_ms, 6),
            "rate_mbps": round(cond.rate_mbps, 6),
            "configured_loss": round(cond.loss_probability, 6),
            "measured_loss": round(selected.recent_loss, 6),
            "loss_volatility": round(selected.loss_volatility, 6),
            "bytes_in_flight": int(selected.bytes_in_flight_for(config.packet_size_bytes)),
        })
        now_ms += config.dispatch_interval_ms

    arrivals.sort()
    expected = 0
    waiting: set[int] = set()
    out_of_order_packets = 0
    delays = []
    for arrival_ms, sequence, _ in arrivals:
        delays.append(arrival_ms - sequence * config.dispatch_interval_ms)
        if sequence != expected:
            out_of_order_packets += 1
            waiting.add(sequence)
        else:
            expected += 1
            while expected in waiting:
                waiting.remove(expected)
                expected += 1

    completion_ms = max(a[0] for a in arrivals)
    total_bytes = config.packets * config.packet_size_bytes
    path_counts = {name: p.sent_packets for name, p in paths.items()}
    adaptation_delay = adaptation_delay_ms(trace, scenario.name)
    metrics: dict[str, float | int | str | None] = {
        "scheduler": scheduler.name,
        "scenario": scenario.name,
        "seed": seed,
        "packets": config.packets,
        "completion_time_ms": round(completion_ms, 6),
        "goodput_mbps": round(total_bytes * 8 / (completion_ms / 1000) / 1_000_000, 6),
        "delay_p50_ms": round(float(np.percentile(delays, 50)), 6),
        "delay_p95_ms": round(float(np.percentile(delays, 95)), 6),
        "delay_p99_ms": round(float(np.percentile(delays, 99)), 6),
        "retransmissions": sum(p.lost_packets for p in paths.values()),
        "out_of_order_bytes": out_of_order_packets * config.packet_size_bytes,
        "decision_cost_mean_us": round(float(np.mean(decision_costs_ns)) / 1000, 6),
        "adaptation_delay_ms": adaptation_delay,
    }
    for name, count in path_counts.items():
        metrics[f"path_share_{name}"] = round(count / config.packets, 6)
    return SimulationResult(metrics, trace)


def adaptation_delay_ms(
    trace: list[dict[str, float | int | str | bool]],
    scenario_name: str,
    window_size: int = 100,
) -> float | None:
    event_progress = {"handoff": 0.5, "burst_loss": 0.40}.get(scenario_name)
    if event_progress is None or len(trace) < window_size * 2:
        return None

    event_index = ceil(event_progress * (len(trace) - 1))
    if event_index < window_size:
        return None
    before = trace[event_index - window_size : event_index]
    degraded_share_before = sum(row["path"] == "wifi" for row in before) / window_size
    target_share = degraded_share_before - 0.10
    if target_share < 0:
        return None

    for window_end in range(event_index + window_size, len(trace) + 1):
        recent = trace[window_end - window_size : window_end]
        degraded_share_after = sum(row["path"] == "wifi" for row in recent) / window_size
        if degraded_share_after <= target_share:
            dispatch_time = float(trace[window_end - 1]["dispatch_ms"])
            event_time = float(trace[event_index]["dispatch_ms"])
            return round(max(0.0, dispatch_time - event_time), 6)
    return None
