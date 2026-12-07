from __future__ import annotations

from abc import ABC, abstractmethod
from math import log, sqrt

from .models import DecisionContext, PathRuntime


def _eligible(ctx: DecisionContext) -> list[PathRuntime]:
    open_paths = [p for p in ctx.paths.values() if p.has_window_space(ctx.packet_size_bytes)]
    return open_paths or list(ctx.paths.values())


def completion_time_seconds(path: PathRuntime, ctx: DecisionContext) -> float:
    backlog = path.bytes_in_flight_for(ctx.packet_size_bytes)
    rate_bytes_per_second = max(path.delivery_rate_mbps * 1_000_000 / 8, ctx.parameters.epsilon)
    return path.smoothed_rtt_ms / 1000 + backlog / rate_bytes_per_second


class Scheduler(ABC):
    name: str

    @abstractmethod
    def choose(self, ctx: DecisionContext) -> PathRuntime:
        raise NotImplementedError

    def observe(self, path_name: str, reward: float) -> None:
        pass


class RoundRobinScheduler(Scheduler):
    name = "round_robin"

    def __init__(self) -> None:
        self.index = 0

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        paths = sorted(_eligible(ctx), key=lambda p: p.name)
        selected = paths[self.index % len(paths)]
        self.index += 1
        return selected


class MinRttScheduler(Scheduler):
    name = "min_rtt"

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        return min(_eligible(ctx), key=lambda p: (p.smoothed_rtt_ms, p.name))


class EcfScheduler(Scheduler):
    """Inspectible completion-time baseline inspired by ECF."""

    name = "ecf"

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        return min(_eligible(ctx), key=lambda p: (completion_time_seconds(p, ctx), p.name))


class BlestScheduler(Scheduler):
    """Blocking-aware deterministic baseline.

    The implementation estimates whether a packet on a candidate path would arrive
    after one congestion window can be drained on the fastest-RTT path.
    """

    name = "blest"

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        candidates = _eligible(ctx)
        fastest = min(candidates, key=lambda p: (p.smoothed_rtt_ms, p.name))
        fast_rate = max(fastest.delivery_rate_mbps * 1_000_000 / 8, ctx.parameters.epsilon)
        fast_drain = fastest.smoothed_rtt_ms / 1000 + fastest.cwnd_bytes / fast_rate

        def score(path: PathRuntime) -> tuple[float, str]:
            base = completion_time_seconds(path, ctx)
            blocking = max(0.0, base - fast_drain)
            return base + 2.0 * blocking, path.name

        return min(candidates, key=score)


class ProposedScheduler(Scheduler):
    name = "proposed"

    @staticmethod
    def score(path: PathRuntime, ctx: DecisionContext) -> float:
        base = completion_time_seconds(path, ctx)
        backlog = path.bytes_in_flight_for(ctx.packet_size_bytes)
        backlog_penalty = 1 + backlog / max(path.cwnd_bytes, ctx.parameters.epsilon)
        loss_penalty = 1 + ctx.parameters.lambda_loss * path.recent_loss * (
            1 + ctx.parameters.gamma_volatility * path.loss_volatility
        )
        return base * backlog_penalty * loss_penalty

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        candidates = _eligible(ctx)
        safe = [p for p in candidates if p.recent_loss <= ctx.parameters.safety_threshold]
        considered = safe or candidates
        return min(considered, key=lambda p: (self.score(p, ctx), p.name))


class OlapsUcb1Scheduler(Scheduler):
    """UCB1-inspired throughput-learning baseline, not a reproduction of OLAPS."""

    name = "olaps_ucb1_proxy"

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.mean_rewards: dict[str, float] = {}

    def choose(self, ctx: DecisionContext) -> PathRuntime:
        candidates = sorted(_eligible(ctx), key=lambda path: path.name)
        for path in candidates:
            if self.counts.get(path.name, 0) == 0:
                return path

        total = sum(self.counts.values())
        best_path = candidates[0]
        best_score = float("-inf")
        for path in candidates:
            count = self.counts[path.name]
            score = self.mean_rewards[path.name] + sqrt(2 * log(total) / count)
            if score > best_score:
                best_path = path
                best_score = score
        return best_path

    def observe(self, path_name: str, reward: float) -> None:
        if not 0.0 <= reward <= 1.0:
            raise ValueError("UCB1 reward must be in the range [0, 1].")
        count = self.counts.get(path_name, 0) + 1
        previous_mean = self.mean_rewards.get(path_name, 0.0)
        self.counts[path_name] = count
        self.mean_rewards[path_name] = previous_mean + (reward - previous_mean) / count


SCHEDULERS = {
    "round_robin": RoundRobinScheduler,
    "min_rtt": MinRttScheduler,
    "ecf": EcfScheduler,
    "blest": BlestScheduler,
    "proposed": ProposedScheduler,
    "olaps_ucb1_proxy": OlapsUcb1Scheduler,
}


def make_scheduler(name: str) -> Scheduler:
    try:
        return SCHEDULERS[name]()
    except KeyError as exc:
        raise ValueError(f"Unknown scheduler: {name}") from exc
