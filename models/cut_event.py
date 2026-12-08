"""Data describing a completed or planned cut event."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CutEvent:
    """Transaction record for one completed physical cut."""

    cut_number: int
    cut_position: float
    cut_width: float
    rotation_angle: float
    usable_volume: float
    waste_volume: float
    timestamp: float
    cut_plane_position: float | None = None
    product_start_position: float | None = None
    product_end_position: float | None = None
    product_length: float | None = None
    product_width: float | None = None
    product_thickness: float | None = None
    consumed_end_position: float | None = None
    usable_product_volume: float | None = None
    defect_loss_volume: float = 0.0
    kerf_loss_volume: float = 0.0
    trimming_loss_volume: float = 0.0
    offcut_loss_volume: float = 0.0
    other_waste_volume: float = 0.0

    def __post_init__(self) -> None:
        """Validate the cut event data."""
        if self.cut_number < 0:
            raise ValueError("cut_number cannot be negative")
        if self.cut_width <= 0:
            raise ValueError("cut_width must be positive")
        if self.usable_volume < 0:
            raise ValueError("usable_volume cannot be negative")
        if self.waste_volume < 0:
            raise ValueError("waste_volume cannot be negative")
        if self.cut_plane_position is None:
            self.cut_plane_position = self.cut_position
        if self.product_length is None:
            self.product_length = self.cut_width
        if self.product_start_position is None:
            self.product_start_position = self.cut_position - self.product_length / 2.0
        if self.product_end_position is None:
            self.product_end_position = self.product_start_position + self.product_length
        if self.product_end_position <= self.product_start_position:
            raise ValueError("product_end_position must exceed product_start_position")
        if self.consumed_end_position is None:
            self.consumed_end_position = self.product_end_position
        if self.consumed_end_position < self.product_end_position:
            raise ValueError("consumed_end_position cannot precede product_end_position")
        if self.usable_product_volume is None:
            self.usable_product_volume = self.usable_volume
        if self.usable_product_volume < 0:
            raise ValueError("usable_product_volume cannot be negative")
        waste_categories = (
            self.defect_loss_volume,
            self.kerf_loss_volume,
            self.trimming_loss_volume,
            self.offcut_loss_volume,
            self.other_waste_volume,
        )
        if any(value < 0 for value in waste_categories):
            raise ValueError("waste category volumes cannot be negative")
        if not any(waste_categories):
            self.other_waste_volume = self.waste_volume
        elif abs(sum(waste_categories) - self.waste_volume) > 1e-9:
            raise ValueError("waste categories must sum to waste_volume")
        if abs(self.usable_product_volume - self.usable_volume) > 1e-9:
            raise ValueError("usable_product_volume must match usable_volume")

    @property
    def total_material_removed(self) -> float:
        """Return the combined usable and waste volume removed by this cut."""
        return self.usable_volume + self.waste_volume

    @property
    def total_removed_volume(self) -> float:
        """Return the explicit total volume removed by this transaction."""
        return self.total_material_removed
