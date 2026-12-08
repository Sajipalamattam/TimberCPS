"""Definition of a virtual timber log used in the simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import pi
from typing import Any, List

from .cut_event import CutEvent
from .defect_region import DefectRegion


@dataclass
class TimberLog:
    """Represents a single virtual timber log in the production process.

    The class is intentionally focused on state and validation. It does not own
    optimization logic or workflow orchestration.
    """

    timber_id: str
    wood_type: str
    length: float
    diameter: float
    quality: float
    defects: List[DefectRegion] = field(default_factory=list)
    remaining_length: float = field(init=False)
    remaining_volume: float = field(init=False)
    initial_volume: float = field(init=False)
    cut_history: List[CutEvent] = field(default_factory=list)
    remaining_stock_intervals: list[tuple[float, float]] = field(init=False)
    material_ledger: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate log dimensions and initialize derived state."""
        if self.length <= 0:
            raise ValueError("length must be positive")
        if self.diameter <= 0:
            raise ValueError("diameter must be positive")
        if self.quality < 0:
            raise ValueError("quality cannot be negative")

        self.initial_volume = self.calculate_cylindrical_volume()
        self.initialize_remaining_volume()

    @staticmethod
    def compute_cylindrical_volume(length: float, diameter: float) -> float:
        """Calculate the cylindrical volume of the log using its length and diameter."""
        radius = diameter / 2.0
        return pi * radius * radius * length

    def calculate_cylindrical_volume(self) -> float:
        """Calculate the current log volume from its dimensions."""
        return self.compute_cylindrical_volume(self.length, self.diameter)

    def initialize_remaining_volume(self) -> None:
        """Set the remaining material to the original log volume and length."""
        self.remaining_length = self.length
        self.remaining_volume = self.initial_volume
        self.remaining_stock_intervals = [(0.0, self.length)]

    def update_remaining_material(self, consumed_length: float, consumed_volume: float) -> None:
        """Update remaining length and volume after a cut or loss event."""
        if consumed_length < 0:
            raise ValueError("consumed_length cannot be negative")
        if consumed_volume < 0:
            raise ValueError("consumed_volume cannot be negative")

        if consumed_length > self.remaining_length + 1e-9:
            raise ValueError("consumed_length exceeds remaining timber")
        if consumed_volume > self.remaining_volume + 1e-9:
            raise ValueError("consumed_volume exceeds remaining timber volume")
        self.remaining_length -= consumed_length
        self.remaining_volume -= consumed_volume

    def get_remaining_stock_intervals(self) -> list[tuple[float, float]]:
        """Return a copy of unconsumed axial stock intervals."""
        return list(self.remaining_stock_intervals)

    def get_available_volume(self) -> float:
        """Return the authoritative remaining material volume."""
        return self.remaining_volume

    def consume_stock_interval(
        self,
        start_position: float,
        end_position: float,
        removed_volume: float,
        ledger_entry: dict[str, Any] | None = None,
    ) -> None:
        """Consume one available axial interval as an atomic ledger transaction."""
        if start_position < 0 or end_position <= start_position or end_position > self.length:
            raise ValueError("consumed interval must be within the original log")
        if removed_volume < 0 or removed_volume > self.remaining_volume + 1e-9:
            raise ValueError("removed material exceeds remaining timber volume")

        interval_index = next(
            (
                index
                for index, (interval_start, interval_end) in enumerate(self.remaining_stock_intervals)
                if start_position >= interval_start - 1e-9 and end_position <= interval_end + 1e-9
            ),
            None,
        )
        if interval_index is None:
            raise ValueError("consumed interval overlaps unavailable timber")

        interval_start, interval_end = self.remaining_stock_intervals[interval_index]
        replacement: list[tuple[float, float]] = []
        if start_position - interval_start > 1e-9:
            replacement.append((interval_start, start_position))
        if interval_end - end_position > 1e-9:
            replacement.append((end_position, interval_end))
        self.remaining_stock_intervals[interval_index : interval_index + 1] = replacement
        self.remaining_length = sum(end - start for start, end in self.remaining_stock_intervals)
        self.remaining_volume -= removed_volume
        if abs(self.remaining_volume) < 1e-9:
            self.remaining_volume = 0.0
        if ledger_entry is not None:
            self.material_ledger.append(dict(ledger_entry))

    def register_cut(self, cut_event: CutEvent) -> None:
        """Register a completed cut and update remaining material."""
        start_position = getattr(cut_event, "product_start_position", None)
        end_position = getattr(cut_event, "product_end_position", None)
        if start_position is None or end_position is None:
            start_position = cut_event.cut_position - cut_event.cut_width / 2.0
            end_position = cut_event.cut_position + cut_event.cut_width / 2.0
        consumed_end = getattr(cut_event, "consumed_end_position", None) or end_position
        self.consume_stock_interval(
            start_position,
            consumed_end,
            cut_event.total_material_removed,
            {
                "cut_number": cut_event.cut_number,
                "removed_volume": cut_event.total_material_removed,
                "usable_product_volume": cut_event.usable_product_volume,
                "waste_volume": cut_event.waste_volume,
            },
        )
        self.cut_history.append(cut_event)

    def has_remaining_material(self) -> bool:
        """Return whether the log still contains usable material."""
        return self.remaining_length > 0 and self.remaining_volume > 0

    def snapshot(self) -> dict[str, object]:
        """Return a data snapshot of the current log state."""
        return {
            "timber_id": self.timber_id,
            "wood_type": self.wood_type,
            "length": self.length,
            "diameter": self.diameter,
            "quality": self.quality,
            "defects": list(self.defects),
            "remaining_length": self.remaining_length,
            "remaining_volume": self.remaining_volume,
            "initial_volume": self.initial_volume,
            "cut_history": list(self.cut_history),
            "remaining_stock_intervals": list(self.remaining_stock_intervals),
            "material_ledger": [dict(entry) for entry in self.material_ledger],
        }
