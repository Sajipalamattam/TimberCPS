"""Candidate strategy produced by the optimization engine."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StrategyCandidate:
    """Represents one candidate cutting strategy for evaluation."""

    rotation_angle: float
    cut_width: float
    expected_waste: float
    expected_utilization: float
    score: float = 0.0
    notes: str = ""
    details: dict[str, float] = field(default_factory=dict)

    def evaluate(self) -> float:
        """Return the current score for the strategy candidate."""
        raise NotImplementedError
