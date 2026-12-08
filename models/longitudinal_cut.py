"""Immutable data for one planned longitudinal saw traversal."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from .cut_direction import CutDirection


@dataclass(frozen=True)
class LongitudinalCut:
    """One parallel cut plane traversing a log along its length."""

    sequence: int
    cross_section_offset: float
    cross_section_angle: float
    longitudinal_start_position: float
    longitudinal_end_position: float
    kerf_width: float
    cross_section_radius: float
    chord_length: float | None = None
    associated_recovery_id: str | None = None
    rotation_angle: float = 0.0
    cut_direction: CutDirection = CutDirection.LONGITUDINAL

    def __post_init__(self) -> None:
        """Validate the longitudinal geometry and derive its chord length."""
        if self.sequence < 0:
            raise ValueError("sequence cannot be negative")
        if self.cut_direction is not CutDirection.LONGITUDINAL:
            raise ValueError("LongitudinalCut direction must be LONGITUDINAL")
        if self.longitudinal_start_position < 0:
            raise ValueError("longitudinal_start_position cannot be negative")
        if self.longitudinal_end_position <= self.longitudinal_start_position:
            raise ValueError("longitudinal_end_position must exceed start position")
        if self.kerf_width <= 0:
            raise ValueError("kerf_width must be positive")
        if self.cross_section_radius <= 0:
            raise ValueError("cross_section_radius must be positive")
        if abs(self.cross_section_offset) + self.kerf_width / 2.0 > self.cross_section_radius + 1e-12:
            raise ValueError("cross_section_offset and kerf width are outside the circular boundary")

        expected_chord = 2.0 * sqrt(
            max(0.0, self.cross_section_radius**2 - self.cross_section_offset**2)
        )
        if self.chord_length is not None and abs(self.chord_length - expected_chord) > 1e-9:
            raise ValueError("chord_length does not match the circular boundary")
        object.__setattr__(self, "chord_length", expected_chord)

        if self.associated_recovery_id is not None and not self.associated_recovery_id:
            raise ValueError("associated_recovery_id cannot be empty")

    def validate_for_log(self, log_length: float) -> None:
        """Validate that this traversal remains within a supplied log length."""
        if log_length <= 0:
            raise ValueError("log_length must be positive")
        if self.longitudinal_end_position > log_length + 1e-12:
            raise ValueError("longitudinal_end_position cannot exceed log length")