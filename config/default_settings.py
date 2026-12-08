"""Default configuration values for the simulation and optimization workflow.

This file is deliberately a placeholder for application settings. Configuration
values are not yet implemented beyond a minimal schema.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DefaultSettings:
    """Default configuration snapshot for selected product and machine behavior."""

    candidate_rotations: list[float] = field(default_factory=lambda: [0.0, 45.0, 90.0, 135.0, 180.0])
    saw_kerf_width: float = 0.02
    end_trimming_allowance: float = 0.05
    minimum_usable_piece_size: float = 0.0001
    optimization_weights: dict[str, float] = field(default_factory=lambda: {
        "waste": 0.5,
        "utilization": 0.4,
        "defect_avoidance": 0.1,
    })
    simulation_tick_seconds: float = 0.1
