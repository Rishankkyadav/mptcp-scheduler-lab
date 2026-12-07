from __future__ import annotations

from dataclasses import dataclass

from .models import LinkCondition


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str

    def conditions(self, progress: float) -> dict[str, LinkCondition]:
        progress = min(1.0, max(0.0, progress))
        if self.name == "handoff":
            if progress < 0.5:
                return {
                    "wifi": LinkCondition(22, 22, 0.003),
                    "cellular": LinkCondition(65, 10, 0.008),
                }
            return {
                "wifi": LinkCondition(125, 2.5, 0.08),
                "cellular": LinkCondition(38, 18, 0.005),
            }
        if self.name == "burst_loss":
            wifi_loss = 0.18 if 0.40 <= progress < 0.58 else 0.003
            return {
                "wifi": LinkCondition(24, 20, wifi_loss),
                "cellular": LinkCondition(48, 12, 0.006),
            }
        if self.name == "path_asymmetry":
            return {
                "wifi": LinkCondition(18, 5, 0.002),
                "cellular": LinkCondition(82, 26, 0.006),
            }
        if self.name == "progressive_congestion":
            return {
                "wifi": LinkCondition(
                    20 + 95 * progress,
                    22 - 18 * progress,
                    0.002 + 0.045 * progress,
                ),
                "cellular": LinkCondition(52, 13, 0.006),
            }
        raise ValueError(f"Unknown scenario: {self.name}")


SCENARIOS = {
    "handoff": Scenario("handoff", "Wi-Fi degrades while cellular improves halfway through."),
    "burst_loss": Scenario("burst_loss", "A short, severe loss burst affects the low-RTT path."),
    "path_asymmetry": Scenario("path_asymmetry", "Low RTT and high capacity are on different paths."),
    "progressive_congestion": Scenario("progressive_congestion", "One path gradually loses capacity and gains delay/loss."),
}
