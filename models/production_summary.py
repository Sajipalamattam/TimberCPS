"""Aggregated summary information for a production run."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProductionSummary:
    """Summary of final production metrics for the processed log or batch."""

    product_type: str
    initial_length: float
    initial_diameter: float
    initial_volume: float
    number_of_cuts: int
    rotation_angles_used: list[float] = field(default_factory=list)
    total_waste: float = 0.0
    total_usable_product_volume: float = 0.0
    waste_percentage: float = 0.0
    utilization_percentage: float = 0.0
    remaining_timber: float = 0.0
    final_remaining_volume: float = 0.0
    processing_time: float = 0.0
    final_status: str = "completed"

    def __post_init__(self) -> None:
        """Validate the final production summary inputs."""
        if self.initial_length <= 0:
            raise ValueError("initial_length must be positive")
        if self.initial_diameter <= 0:
            raise ValueError("initial_diameter must be positive")
        if self.initial_volume <= 0:
            raise ValueError("initial_volume must be positive")
        if self.number_of_cuts < 0:
            raise ValueError("number_of_cuts cannot be negative")
        if self.total_waste < 0:
            raise ValueError("total_waste cannot be negative")

    def add_rotation_angle(self, rotation_angle: float) -> None:
        """Append a used rotation angle to the stored list."""
        self.rotation_angles_used.append(float(rotation_angle))
