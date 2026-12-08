"""Immutable planning models for future multi-board breakdown processing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CrossSectionSlot:
    """Immutable lightweight rectangular slot in a log cross-section."""

    slot_id: str
    offset_x: float
    offset_y: float
    width: float
    thickness: float
    rotation_angle: float = 0.0

    def __post_init__(self) -> None:
        """Validate slot metadata without performing geometry calculations."""
        if not self.slot_id:
            raise ValueError("slot_id cannot be empty")
        if self.width <= 0 or self.thickness <= 0:
            raise ValueError("slot dimensions must be positive")


@dataclass(frozen=True)
class BoardRecovery:
    """Plan-level estimate for one recovered board or product."""

    recovery_id: str
    sequence: int
    product_type: str
    source_interval_start: float
    source_interval_end: float
    product_length: float
    product_width: float
    product_thickness: float
    cross_section_slot: CrossSectionSlot | None
    usable_volume: float
    defect_loss_volume: float

    def __post_init__(self) -> None:
        """Validate plan data without performing accounting or geometry work."""
        if not self.recovery_id:
            raise ValueError("recovery_id cannot be empty")
        if self.sequence < 0:
            raise ValueError("sequence cannot be negative")
        if not self.product_type:
            raise ValueError("product_type cannot be empty")
        if self.source_interval_end <= self.source_interval_start:
            raise ValueError("source interval must have positive length")
        if self.product_length <= 0 or self.product_width <= 0 or self.product_thickness <= 0:
            raise ValueError("product dimensions must be positive")
        if self.usable_volume < 0 or self.defect_loss_volume < 0:
            raise ValueError("planned volume values cannot be negative")
        if self.cross_section_slot is not None and not isinstance(self.cross_section_slot, CrossSectionSlot):
            raise ValueError("cross_section_slot must be a CrossSectionSlot")


@dataclass(frozen=True)
class BreakdownCut:
    """Plan-level description of one physical saw operation."""

    sequence: int
    cut_position: float
    cut_width: float
    source_interval_start: float
    source_interval_end: float
    board_recovery_id: str
    rotation_angle: float

    def __post_init__(self) -> None:
        """Validate the physical operation description."""
        if self.sequence < 0:
            raise ValueError("sequence cannot be negative")
        if self.cut_width <= 0:
            raise ValueError("cut_width must be positive")
        if self.source_interval_end <= self.source_interval_start:
            raise ValueError("source interval must have positive length")
        if not self.source_interval_start <= self.cut_position <= self.source_interval_end:
            raise ValueError("cut_position must be within the source interval")
        if not self.board_recovery_id:
            raise ValueError("board_recovery_id cannot be empty")


@dataclass(frozen=True)
class BreakdownPlan:
    """Immutable ordered plan for a future multi-board breakdown operation."""

    strategy_type: str
    product_type: str
    board_recoveries: tuple[BoardRecovery, ...] = ()
    breakdown_cuts: tuple[BreakdownCut, ...] = ()
    planned_offcut_volume: float = 0.0
    planned_defect_loss_volume: float = 0.0
    planned_kerf_volume: float = 0.0
    planned_trimming_volume: float = 0.0
    remaining_intervals: tuple[tuple[float, float], ...] = ()
    current_sequence: int = 0

    def __post_init__(self) -> None:
        """Normalize ordered collections and validate plan-only values."""
        if not self.strategy_type:
            raise ValueError("strategy_type cannot be empty")
        if not self.product_type:
            raise ValueError("product_type cannot be empty")
        if any(
            volume < 0
            for volume in (
                self.planned_offcut_volume,
                self.planned_defect_loss_volume,
                self.planned_kerf_volume,
                self.planned_trimming_volume,
            )
        ):
            raise ValueError("planned loss values cannot be negative")
        if self.current_sequence < 0 or self.current_sequence > len(self.breakdown_cuts):
            raise ValueError("current_sequence is outside the breakdown cut range")
        if any(end <= start for start, end in self.remaining_intervals):
            raise ValueError("remaining intervals must have positive length")

        object.__setattr__(
            self,
            "board_recoveries",
            tuple(sorted(self.board_recoveries, key=lambda recovery: recovery.sequence)),
        )
        object.__setattr__(
            self,
            "breakdown_cuts",
            tuple(sorted(self.breakdown_cuts, key=lambda breakdown_cut: breakdown_cut.sequence)),
        )
        object.__setattr__(
            self,
            "remaining_intervals",
            tuple(tuple(interval) for interval in self.remaining_intervals),
        )

    def next_cut(self) -> BreakdownCut | None:
        """Return the next pending cut without changing the plan."""
        if not self.has_pending_cuts():
            return None
        return self.breakdown_cuts[self.current_sequence]

    def has_pending_cuts(self) -> bool:
        """Return whether at least one planned cut remains pending."""
        return self.current_sequence < len(self.breakdown_cuts)

    def mark_cut_completed(self) -> BreakdownPlan:
        """Return a new plan with the next cut marked complete."""
        if not self.has_pending_cuts():
            return self
        return BreakdownPlan(
            strategy_type=self.strategy_type,
            product_type=self.product_type,
            board_recoveries=self.board_recoveries,
            breakdown_cuts=self.breakdown_cuts,
            planned_offcut_volume=self.planned_offcut_volume,
            planned_defect_loss_volume=self.planned_defect_loss_volume,
            planned_kerf_volume=self.planned_kerf_volume,
            planned_trimming_volume=self.planned_trimming_volume,
            remaining_intervals=self.remaining_intervals,
            current_sequence=self.current_sequence + 1,
        )
