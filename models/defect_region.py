"""Definition of a defect region inside a virtual timber log."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DefectRegion:
    """Represents a simulated defect such as a knot, crack, or rotten region."""

    defect_id: str
    defect_type: str
    position: float
    size: float
    severity: float
    defect_policy: str = "reject"

    VALID_DEFECT_TYPES = {"knot", "crack", "rotten"}

    def __post_init__(self) -> None:
        """Validate the defect type and basic defect parameters."""
        normalized_type = self.defect_type.lower().strip()
        if normalized_type not in self.VALID_DEFECT_TYPES:
            raise ValueError(
                f"Unsupported defect type '{self.defect_type}'. Supported types: {sorted(self.VALID_DEFECT_TYPES)}"
            )
        self.defect_type = normalized_type

        if self.size < 0:
            raise ValueError("size cannot be negative")
        if self.severity < 0:
            raise ValueError("severity cannot be negative")
        if self.defect_policy not in {"reject", "accept", "downgrade"}:
            raise ValueError("defect_policy must be reject, accept, or downgrade")

    @property
    def start_position(self) -> float:
        """Return the absolute axial start coordinate of the defect."""
        return self.position - self.size / 2.0

    @property
    def end_position(self) -> float:
        """Return the absolute axial end coordinate of the defect."""
        return self.position + self.size / 2.0

    def overlap_length(self, start_position: float, end_position: float) -> float:
        """Return overlap with an absolute axial interval in meters."""
        if end_position < start_position:
            raise ValueError("end_position cannot be before start_position")
        return max(0.0, min(self.end_position, end_position) - max(self.start_position, start_position))

    def intersects_cut(self, cut_position: float, cut_width: float) -> bool:
        """Determine whether a cut region overlaps the defect region."""
        if cut_width <= 0:
            raise ValueError("cut_width must be positive")

        defect_start = self.start_position
        defect_end = self.end_position
        cut_start = cut_position - (cut_width / 2.0)
        cut_end = cut_position + (cut_width / 2.0)

        return max(cut_start, defect_start) <= min(cut_end, defect_end)
