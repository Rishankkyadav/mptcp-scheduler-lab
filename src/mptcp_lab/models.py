from __future__ import annotations

from dataclasses import dataclass, field
from statistics import fmean, pstdev


@dataclass(frozen=True)
class LinkCondition:
    rtt_ms: float
    rate_mbps: float
    loss_probability: float


@dataclass
class PathRuntime:
    name: str
    smoothed_rtt_ms: float
    delivery_rate_mbps: float
    cwnd_bytes: float
    next_available_ms: float = 0.0
    pending_arrivals_ms: list[float] = field(default_factory=list)
    current_window: list[int] = field(default_factory=list)
    loss_windows: list[float] = field(default_factory=list)
    sent_packets: int = 0
    delivered_packets: int = 0
    lost_packets: int = 0

    def drain(self, now_ms: float) -> None:
        self.pending_arrivals_ms = [t for t in self.pending_arrivals_ms if t > now_ms]

    @property
    def bytes_in_flight(self) -> float:
        return float(len(self.pending_arrivals_ms))

    def bytes_in_flight_for(self, packet_size: int) -> float:
        return self.bytes_in_flight * packet_size

    def has_window_space(self, packet_size: int) -> bool:
        return self.bytes_in_flight_for(packet_size) + packet_size <= self.cwnd_bytes

    def record_outcome(self, lost: bool, loss_window: int, volatility_windows: int) -> None:
        self.current_window.append(1 if lost else 0)
        if len(self.current_window) >= loss_window:
            self.loss_windows.append(fmean(self.current_window))
            self.current_window.clear()
            if len(self.loss_windows) > volatility_windows:
                self.loss_windows = self.loss_windows[-volatility_windows:]

    @property
    def recent_loss(self) -> float:
        values = list(self.loss_windows)
        if self.current_window:
            values.append(fmean(self.current_window))
        return fmean(values) if values else 0.0

    @property
    def loss_volatility(self) -> float:
        values = list(self.loss_windows)
        if self.current_window:
            values.append(fmean(self.current_window))
        return pstdev(values) if len(values) >= 2 else 0.0


@dataclass(frozen=True)
class SchedulerParameters:
    lambda_loss: float = 5.0
    gamma_volatility: float = 3.0
    safety_threshold: float = 0.20
    epsilon: float = 1e-9


@dataclass(frozen=True)
class DecisionContext:
    now_ms: float
    packet_size_bytes: int
    conditions: dict[str, LinkCondition]
    paths: dict[str, PathRuntime]
    parameters: SchedulerParameters
