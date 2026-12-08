"""Immutable plan models for parallel longitudinal breakdown."""

from __future__ import annotations

from dataclasses import dataclass

from .breakdown_plan import BoardRecovery
from .longitudinal_cut import LongitudinalCut


@dataclass(frozen=True)
class ParallelProductRegion:
    """A cross-section region between neighboring parallel cut planes."""

    region_id: str
    sequence: int
    left_boundary_offset: float
    right_boundary_offset: float
    cross_section_radius: float
    kerf_width: float
    edge_region: bool = False
    product_width: float | None = None
    product_thickness: float | None = None
    rotation_angle: float = 0.0
    recoverable: bool = False
    offcut: bool = False
    associated_recovery_id: str | None = None

    def __post_init__(self) -> None:
        """Validate region boundaries without performing accounting."""
        if not self.region_id:
            raise ValueError("region_id cannot be empty")
        if self.sequence < 0:
            raise ValueError("sequence cannot be negative")
        if self.cross_section_radius <= 0:
            raise ValueError("cross_section_radius must be positive")
        if self.kerf_width <= 0:
            raise ValueError("kerf_width must be positive")
        if self.right_boundary_offset <= self.left_boundary_offset:
            raise ValueError("right boundary must exceed left boundary")
        if self.left_boundary_offset < -self.cross_section_radius - 1e-12:
            raise ValueError("left boundary is outside the circular section")
        if self.right_boundary_offset > self.cross_section_radius + 1e-12:
            raise ValueError("right boundary is outside the circular section")
        if self.product_width is not None and self.product_width <= 0:
            raise ValueError("product_width must be positive")
        if self.product_thickness is not None and self.product_thickness <= 0:
            raise ValueError("product_thickness must be positive")
        if self.associated_recovery_id is not None and not self.associated_recovery_id:
            raise ValueError("associated_recovery_id cannot be empty")

    @property
    def nominal_width(self) -> float:
        """Return the distance between the boundary centerlines."""
        return self.right_boundary_offset - self.left_boundary_offset

    @property
    def clear_width(self) -> float:
        """Return material width after one kerf band at each boundary."""
        kerf_clearance = self.kerf_width if not self.edge_region else self.kerf_width / 2.0
        return max(0.0, self.nominal_width - kerf_clearance)

    def contains_offset(self, offset: float) -> bool:
        """Return whether an offset lies within this region's boundaries."""
        return self.left_boundary_offset <= offset <= self.right_boundary_offset

    @property
    def required_cut_offsets(self) -> tuple[float, ...]:
        """Return the physical cut boundaries required for this region."""
        tolerance = 1e-9
        if not self.edge_region:
            return self.left_boundary_offset, self.right_boundary_offset
        left_is_circle = abs(self.left_boundary_offset + self.cross_section_radius) <= tolerance
        right_is_circle = abs(self.right_boundary_offset - self.cross_section_radius) <= tolerance
        if left_is_circle and not right_is_circle:
            return (self.right_boundary_offset,)
        if right_is_circle and not left_is_circle:
            return (self.left_boundary_offset,)
        raise ValueError("edge region must touch exactly one circular boundary")

    def is_bounded_by(self, completed_offsets: tuple[float, ...] | list[float]) -> bool:
        """Return whether all required physical boundaries have completed."""
        return all(
            any(abs(offset - completed) <= 1e-9 for completed in completed_offsets)
            for offset in self.required_cut_offsets
        )


@dataclass(frozen=True)
class ParallelBreakdownPlan:
    """Immutable ordered plan for parallel longitudinal cuts."""

    strategy_type: str
    product_type: str
    longitudinal_cuts: tuple[LongitudinalCut, ...] = ()
    product_regions: tuple[ParallelProductRegion, ...] = ()
    board_recoveries: tuple[BoardRecovery, ...] = ()
    current_sequence: int = 0
    metadata: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        """Normalize cut and region order and validate navigation state."""
        if not self.strategy_type:
            raise ValueError("strategy_type cannot be empty")
        if not self.product_type:
            raise ValueError("product_type cannot be empty")
        if self.current_sequence < 0 or self.current_sequence > len(self.longitudinal_cuts):
            raise ValueError("current_sequence is outside the longitudinal cut range")
        object.__setattr__(
            self,
            "longitudinal_cuts",
            tuple(sorted(self.longitudinal_cuts, key=lambda cut: cut.sequence)),
        )
        object.__setattr__(
            self,
            "product_regions",
            tuple(sorted(self.product_regions, key=lambda region: region.sequence)),
        )
        object.__setattr__(
            self,
            "board_recoveries",
            tuple(sorted(self.board_recoveries, key=lambda recovery: recovery.sequence)),
        )
        object.__setattr__(self, "metadata", tuple(tuple(item) for item in self.metadata))

    def next_cut(self) -> LongitudinalCut | None:
        """Return the next pending longitudinal cut."""
        if not self.has_pending_cuts():
            return None
        return self.longitudinal_cuts[self.current_sequence]

    def has_pending_cuts(self) -> bool:
        """Return whether a longitudinal cut remains pending."""
        return self.current_sequence < len(self.longitudinal_cuts)

    def mark_cut_completed(self) -> "ParallelBreakdownPlan":
        """Return a new plan with the next cut marked complete."""
        if not self.has_pending_cuts():
            return self
        return ParallelBreakdownPlan(
            strategy_type=self.strategy_type,
            product_type=self.product_type,
            longitudinal_cuts=self.longitudinal_cuts,
            product_regions=self.product_regions,
            board_recoveries=self.board_recoveries,
            current_sequence=self.current_sequence + 1,
            metadata=self.metadata,
        )