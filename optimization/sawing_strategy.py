"""Policies for generating axial cut positions from a timber log."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import List

from models import BreakdownPlan, ParallelBreakdownPlan, ProductDefinition, TimberLog


class SawingStrategyType(Enum):
    """Supported sawing-process strategy identifiers."""

    STANDARD_CROSSCUT = "STANDARD_CROSSCUT"
    FURNITURE_PLANK = "FURNITURE_PLANK"
    MULTI_BOARD_BREAKDOWN = "MULTI_BOARD_BREAKDOWN"


class ParallelLongitudinalStrategyType(Enum):
    """Phase A identifier kept separate from executable axial strategies."""

    PARALLEL_LONGITUDINAL_SAWING = "PARALLEL_LONGITUDINAL_SAWING"


SAWING_STRATEGY_CLASSES: dict[Enum, type["SawingStrategy"]] = {}


class SawingStrategy(ABC):
    """Define how a sawing process generates axial cut candidates."""

    strategy_type: SawingStrategyType
    name: str
    description: str

    @abstractmethod
    def generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Return candidate axial cut positions for the supplied log and product."""
        raise NotImplementedError


class BreakdownPlanningStrategy(ABC):
    """Capability for strategies that can produce a multi-board plan."""

    @abstractmethod
    def generate_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> BreakdownPlan:
        """Return a plan without executing or accounting for its cuts."""
        raise NotImplementedError


class LongitudinalPlanningStrategy(ABC):
    """Capability for strategies that plan full-length parallel cuts."""

    @abstractmethod
    def generate_parallel_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> ParallelBreakdownPlan:
        """Return a longitudinal plan without execution or accounting."""
        raise NotImplementedError


class StandardCrosscutStrategy(SawingStrategy):
    """Generate candidates using the existing standard crosscut behavior."""

    strategy_type = SawingStrategyType.STANDARD_CROSSCUT
    name = "Standard Crosscut"
    description = "Existing sequential axial crosscut candidate generation."

    def generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Reproduce the current CutPlanner candidate-generation algorithm."""
        candidates = []
        product_length = product.product_length
        kerf_width = product.kerf_width
        for interval_start, interval_end in timber_log.get_remaining_stock_intervals():
            if interval_end - interval_start < product_length + kerf_width:
                continue
            current_start = interval_start
            while current_start + product_length + kerf_width <= interval_end + 1e-9:
                candidates.append(current_start + product_length / 2.0)
                current_start += product.min_product_length
        return candidates


class FurniturePlankStrategy(SawingStrategy):
    """Generate furniture-oriented candidates from product length requirements."""

    strategy_type = SawingStrategyType.FURNITURE_PLANK
    name = "Furniture Plank"
    description = "Preferred-length, center-aware candidate generation for furniture products."

    def generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Generate deterministic candidates using the product's preferred length.

        This policy only proposes axial positions. CutPlanner remains responsible
        for feasibility, defects, kerf, waste, and scoring evaluation.
        """
        preferred_length = min(
            max(product.product_length, product.min_product_length),
            product.max_product_length,
        )
        kerf_width = product.kerf_width
        candidates: list[float] = []

        for interval_start, interval_end in timber_log.get_remaining_stock_intervals():
            available_length = interval_end - interval_start
            required_length = preferred_length + kerf_width
            if available_length < required_length:
                continue

            interval_center = (interval_start + interval_end) / 2.0
            centered_start = interval_center - required_length / 2.0
            centered_position = centered_start + preferred_length / 2.0
            interval_candidates = [centered_position]

            current_start = interval_start
            while current_start + required_length <= interval_end + 1e-9:
                interval_candidates.append(current_start + preferred_length / 2.0)
                current_start += preferred_length

            for position in interval_candidates:
                if not any(abs(position - existing) <= 1e-9 for existing in candidates):
                    candidates.append(position)

        return candidates


class MultiBoardBreakdownStrategy(SawingStrategy, BreakdownPlanningStrategy):
    """Generate a deterministic, planning-only multi-board breakdown plan."""

    strategy_type = SawingStrategyType.MULTI_BOARD_BREAKDOWN
    name = "Multi-Board Breakdown"
    description = "Planning-only multi-board recovery using cylindrical cross-section slots."

    def generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Reject use until multi-board planning behavior is implemented."""
        raise NotImplementedError("Multi-board breakdown uses generate_breakdown_plan")

    def generate_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> BreakdownPlan:
        """Build ordered board recoveries and cuts without mutating the log."""
        from optimization.breakdown_layout import CrossSectionSlotAllocator
        from models import BoardRecovery, BreakdownCut

        product_length = product.product_length
        required_length = product_length + product.kerf_width
        intervals = timber_log.get_remaining_stock_intervals()
        available_board_count = sum(
            max(0, int((interval_end - interval_start + 1e-9) // required_length))
            for interval_start, interval_end in intervals
        )
        if available_board_count == 0:
            return BreakdownPlan(
                strategy_type=self.strategy_type.value,
                product_type=product.product_type,
                remaining_intervals=tuple(intervals),
            )

        slots = CrossSectionSlotAllocator(timber_log).allocate_slots(
            product.product_width,
            product.product_thickness,
            max_slots=available_board_count,
            slot_prefix="breakdown-slot",
        )
        recoveries: list[BoardRecovery] = []
        cuts: list[BreakdownCut] = []
        board_sequence = 0
        for interval_start, interval_end in intervals:
            current_start = interval_start
            while current_start + required_length <= interval_end + 1e-9 and board_sequence < len(slots):
                current_end = current_start + product_length
                cut_position = current_start + product_length / 2.0
                recovery_id = f"breakdown-board-{board_sequence}"
                recoveries.append(
                    BoardRecovery(
                        recovery_id=recovery_id,
                        sequence=board_sequence,
                        product_type=product.product_type,
                        source_interval_start=current_start,
                        source_interval_end=current_end,
                        product_length=product_length,
                        product_width=product.product_width,
                        product_thickness=product.product_thickness,
                        cross_section_slot=slots[board_sequence],
                        usable_volume=0.0,
                        defect_loss_volume=0.0,
                    )
                )
                cuts.append(
                    BreakdownCut(
                        sequence=board_sequence,
                        cut_position=cut_position,
                        cut_width=product_length,
                        source_interval_start=current_start,
                        source_interval_end=current_end,
                        board_recovery_id=recovery_id,
                        rotation_angle=0.0,
                    )
                )
                board_sequence += 1
                current_start += required_length

        return BreakdownPlan(
            strategy_type=self.strategy_type.value,
            product_type=product.product_type,
            board_recoveries=tuple(recoveries),
            breakdown_cuts=tuple(cuts),
            remaining_intervals=tuple(intervals),
        )


class ParallelLongitudinalSawingStrategy(SawingStrategy, LongitudinalPlanningStrategy):
    """Generate deterministic full-length parallel cuts in cross-section space."""

    strategy_type = ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING
    name = "Parallel Longitudinal Sawing"
    description = "Parallel full-length cuts across a circular log cross-section."

    def generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Reject the legacy axial candidate API for longitudinal planning."""
        raise NotImplementedError(
            "Parallel Longitudinal Sawing requires longitudinal planning"
        )

    def generate_parallel_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> ParallelBreakdownPlan:
        """Build a geometry-only parallel breakdown plan without mutating the log."""
        from models import BoardRecovery, CrossSectionSlot
        from optimization.parallel_breakdown_layout import (
            ParallelBreakdownLayout,
            generate_parallel_offsets,
            region_can_fit_product,
        )

        if not isinstance(timber_log, TimberLog):
            raise TypeError("timber_log must be a TimberLog instance")
        if not isinstance(product, ProductDefinition):
            raise TypeError("product must be a ProductDefinition instance")

        radius = timber_log.diameter / 2.0
        product_width = float(product.product_width)
        product_thickness = float(product.product_thickness)
        kerf_width = float(product.kerf_width)
        orientation = 0.0

        layout = ParallelBreakdownLayout(radius, kerf_width, orientation)
        if not region_can_fit_product(
            layout.create_region(
                "center-capacity",
                0,
                -radius + kerf_width / 2.0,
                radius - kerf_width / 2.0,
            ),
            product_width,
            product_thickness,
            orientation,
        ):
            return ParallelBreakdownPlan(self.strategy_type.value, product.product_type)

        spacing = product_width + kerf_width
        usable_offset_span = 2.0 * radius - kerf_width
        max_cuts = int(usable_offset_span // spacing) + 1
        if max_cuts < 2:
            return ParallelBreakdownPlan(self.strategy_type.value, product.product_type)

        total_span = (max_cuts - 1) * spacing
        first_offset = -total_span / 2.0
        offsets = generate_parallel_offsets(
            radius,
            spacing,
            kerf_width,
            max_cuts,
            center_offset=first_offset,
        )

        regions = []
        recoveries = []
        recovery_by_region: dict[str, str] = {}
        boundaries = (-radius, *offsets, radius)
        for region_index, (left, right) in enumerate(zip(boundaries, boundaries[1:])):
            edge_region = region_index == 0 or region_index == len(boundaries) - 2
            region_id = f"parallel-region-{region_index}"
            valid_product = (
                not edge_region
                and region_can_fit_product(
                    layout.create_region(region_id, region_index, left, right),
                    product_width,
                    product_thickness,
                    orientation,
                )
            )
            recovery_id = None
            if valid_product:
                recovery_id = f"parallel-board-{len(recoveries)}"
                recovery_by_region[region_id] = recovery_id
                center_offset = (left + right) / 2.0
                slot = CrossSectionSlot(
                    slot_id=f"parallel-slot-{len(recoveries)}",
                    offset_x=center_offset,
                    offset_y=0.0,
                    width=product_width,
                    thickness=product_thickness,
                    rotation_angle=orientation,
                )
                recoveries.append(
                    BoardRecovery(
                        recovery_id=recovery_id,
                        sequence=len(recoveries),
                        product_type=product.product_type,
                        source_interval_start=0.0,
                        source_interval_end=timber_log.length,
                        product_length=timber_log.length,
                        product_width=product_width,
                        product_thickness=product_thickness,
                        cross_section_slot=slot,
                        usable_volume=0.0,
                        defect_loss_volume=0.0,
                    )
                )
            regions.append(
                layout.create_region(
                    region_id,
                    region_index,
                    left,
                    right,
                    edge_region=edge_region,
                    product_width=product_width if valid_product else None,
                    product_thickness=product_thickness if valid_product else None,
                    rotation_angle=orientation,
                    recoverable=valid_product,
                    offcut=not valid_product,
                    associated_recovery_id=recovery_id,
                )
            )

        if not recoveries:
            return ParallelBreakdownPlan(
                self.strategy_type.value,
                product.product_type,
                product_regions=tuple(regions),
                metadata=(("reason", "no recoverable product region"),),
            )

        cuts = []
        for sequence, offset in enumerate(offsets):
            right_region_id = f"parallel-region-{sequence + 1}"
            left_region_id = f"parallel-region-{sequence}"
            recovery_id = recovery_by_region.get(right_region_id) or recovery_by_region.get(left_region_id)
            cuts.append(
                layout.create_cut(
                    sequence=sequence,
                    offset=offset,
                    longitudinal_start_position=0.0,
                    longitudinal_end_position=timber_log.length,
                    associated_recovery_id=recovery_id,
                )
            )

        return ParallelBreakdownPlan(
            strategy_type=self.strategy_type.value,
            product_type=product.product_type,
            longitudinal_cuts=tuple(cuts),
            product_regions=tuple(regions),
            board_recoveries=tuple(recoveries),
            metadata=(
                ("offset_convention", "saw_centerline"),
                ("cross_section_angle", f"{orientation:g}"),
            ),
        )


SAWING_STRATEGY_CLASSES.update(
    {
        SawingStrategyType.STANDARD_CROSSCUT: StandardCrosscutStrategy,
        SawingStrategyType.FURNITURE_PLANK: FurniturePlankStrategy,
        SawingStrategyType.MULTI_BOARD_BREAKDOWN: MultiBoardBreakdownStrategy,
        ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING: ParallelLongitudinalSawingStrategy,
    }
)


def create_sawing_strategy(strategy_type: SawingStrategyType | ParallelLongitudinalStrategyType) -> SawingStrategy:
    """Create the strategy implementation registered for a strategy type."""
    try:
        return SAWING_STRATEGY_CLASSES[strategy_type]()
    except KeyError as error:
        raise ValueError(f"Unsupported sawing strategy: {strategy_type}") from error
