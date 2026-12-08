"""Planning component responsible for producing cut plans."""

from __future__ import annotations

from dataclasses import dataclass, field
from dataclasses import replace
from typing import List

from config.default_settings import DefaultSettings
from models import BoardRecovery, BreakdownPlan, ParallelBreakdownPlan, ProductDefinition, TimberLog

from .sawing_strategy import (
    BreakdownPlanningStrategy,
    LongitudinalPlanningStrategy,
    SawingStrategy,
    StandardCrosscutStrategy,
)
from .strategy_candidate import StrategyCandidate
from .waste_calculator import WasteCalculator, WasteCalculatorSettings


@dataclass
class CutCandidate:
    """Represents one candidate cut position for evaluation."""

    cut_position: float
    cut_width: float
    rotation_angle: float
    usable_volume: float
    waste_volume: float
    utilization_percentage: float
    waste_percentage: float
    score: float
    defect_intersections: List[str] = field(default_factory=list)
    feasible: bool = True
    rejection_reason: str = ""
    notes: str = ""
    product_start_position: float = 0.0
    product_end_position: float = 0.0
    product_length: float = 0.0
    product_width: float = 0.0
    product_thickness: float = 0.0
    offcut_volume: float = 0.0
    defect_loss_volume: float = 0.0
    kerf_loss_volume: float = 0.0
    trimming_loss_volume: float = 0.0
    total_removed_volume: float = 0.0


@dataclass
class CutPlan:
    """Complete cut plan with the selected cut and all evaluated candidates."""

    selected_cut: CutCandidate
    candidates_evaluated: List[CutCandidate] = field(default_factory=list)
    total_candidates_generated: int = 0
    rotation_angle: float = 0.0
    product_type: str = ""
    notes: str = ""


class CutPlanner:
    """Builds a concrete cutting plan from a timber log and optimization strategy."""

    def __init__(
        self,
        waste_calculator: WasteCalculator | None = None,
        sawing_strategy: SawingStrategy | None = None,
    ) -> None:
        """Initialize the planner with its candidate-generation strategy."""
        self.waste_calculator = waste_calculator or WasteCalculator(WasteCalculatorSettings())
        self.settings = DefaultSettings()
        self.sawing_strategy = sawing_strategy or StandardCrosscutStrategy()

    def generate_next_cut(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
        selected_strategy: StrategyCandidate,
    ) -> CutPlan:
        """Generate the next feasible cut plan from current timber and strategy.

        Args:
            timber_log: Current state of the timber log.
            product: Target product specification.
            selected_strategy: Best rotation strategy from optimization engine.

        Returns:
            A CutPlan containing the selected cut and candidate evaluation.
        """
        if not isinstance(timber_log, TimberLog):
            raise TypeError("timber_log must be a TimberLog instance")
        if not isinstance(product, ProductDefinition):
            raise TypeError("product must be a ProductDefinition instance")
        if not isinstance(selected_strategy, StrategyCandidate):
            raise TypeError("selected_strategy must be a StrategyCandidate instance")

        if not timber_log.has_remaining_material():
            raise ValueError("No remaining material in timber log")

        # Generate candidate cut positions
        candidate_positions = self._generate_candidate_positions(
            timber_log,
            product,
        )

        # Evaluate each candidate
        candidates = []
        for position in candidate_positions:
            candidate = self._evaluate_cut_candidate(
                timber_log,
                product,
                selected_strategy,
                position,
            )
            if candidate is not None:
                candidates.append(candidate)

        if not candidates:
            raise ValueError("No feasible cut candidates generated")

        # Select the best candidate
        selected = max(candidates, key=lambda c: c.score if c.feasible else -1)

        return CutPlan(
            selected_cut=selected,
            candidates_evaluated=candidates,
            total_candidates_generated=len(candidate_positions),
            rotation_angle=selected_strategy.rotation_angle,
            product_type=product.product_type,
            notes=f"Cut plan for {product.product_type} at rotation {selected_strategy.rotation_angle}°",
        )

    def _generate_candidate_positions(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[float]:
        """Generate candidate cut positions along the remaining timber.

        Args:
            timber_log: Current timber state.
            product: Product specification.

        Returns:
            List of candidate cut positions.
        """
        return self.sawing_strategy.generate_candidate_positions(timber_log, product)

    def evaluate_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> BreakdownPlan:
        """Evaluate a proposed breakdown plan without mutating runtime state."""
        if not isinstance(timber_log, TimberLog):
            raise TypeError("timber_log must be a TimberLog instance")
        if not isinstance(product, ProductDefinition):
            raise TypeError("product must be a ProductDefinition instance")
        if not isinstance(self.sawing_strategy, BreakdownPlanningStrategy):
            raise TypeError(
                "configured sawing strategy does not support breakdown planning"
            )

        plan = self.sawing_strategy.generate_breakdown_plan(timber_log, product)
        recoveries_by_id = {recovery.recovery_id: recovery for recovery in plan.board_recoveries}
        evaluated_recoveries: list[BoardRecovery] = []
        planned_defect_loss = 0.0
        planned_kerf = 0.0
        planned_trimming = 0.0
        planned_offcut = 0.0
        evaluated_ids: set[str] = set()

        for breakdown_cut in plan.breakdown_cuts:
            recovery = recoveries_by_id.get(breakdown_cut.board_recovery_id)
            if recovery is None or recovery.recovery_id in evaluated_ids:
                raise ValueError("breakdown cut does not reference a unique board recovery")
            if not self._source_interval_is_available(
                timber_log,
                breakdown_cut.source_interval_start,
                breakdown_cut.source_interval_end,
            ):
                raise ValueError("breakdown cut source interval is unavailable")

            selected_strategy = StrategyCandidate(
                rotation_angle=breakdown_cut.rotation_angle,
                cut_width=breakdown_cut.cut_width,
                expected_waste=0.0,
                expected_utilization=0.0,
            )
            candidate = self._evaluate_cut_candidate(
                timber_log,
                product,
                selected_strategy,
                breakdown_cut.cut_position,
            )
            if candidate is None or not candidate.feasible:
                reason = candidate.rejection_reason if candidate is not None else "invalid candidate"
                raise ValueError(f"breakdown cut {breakdown_cut.sequence} is infeasible: {reason}")

            evaluated_recoveries.append(
                replace(
                    recovery,
                    product_length=candidate.product_length,
                    product_width=candidate.product_width,
                    product_thickness=candidate.product_thickness,
                    usable_volume=candidate.usable_volume,
                    defect_loss_volume=candidate.defect_loss_volume,
                )
            )
            evaluated_ids.add(recovery.recovery_id)
            planned_defect_loss += candidate.defect_loss_volume
            planned_kerf += candidate.kerf_loss_volume
            planned_trimming += candidate.trimming_loss_volume
            planned_offcut += candidate.offcut_volume

        if len(evaluated_recoveries) != len(recoveries_by_id):
            raise ValueError("breakdown plan contains recoveries without corresponding cuts")

        return replace(
            plan,
            board_recoveries=tuple(evaluated_recoveries),
            planned_defect_loss_volume=planned_defect_loss,
            planned_kerf_volume=planned_kerf,
            planned_trimming_volume=planned_trimming,
            planned_offcut_volume=planned_offcut,
        )

    def generate_parallel_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> ParallelBreakdownPlan:
        """Generate a geometry-only full-length parallel breakdown plan."""
        if not isinstance(timber_log, TimberLog):
            raise TypeError("timber_log must be a TimberLog instance")
        if not isinstance(product, ProductDefinition):
            raise TypeError("product must be a ProductDefinition instance")
        if not isinstance(self.sawing_strategy, LongitudinalPlanningStrategy):
            raise TypeError(
                "configured sawing strategy does not support longitudinal planning"
            )
        plan = self.sawing_strategy.generate_parallel_breakdown_plan(timber_log, product)
        for cut in plan.longitudinal_cuts:
            cut.validate_for_log(timber_log.length)
        return plan

    def evaluate_parallel_breakdown_plan(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> ParallelBreakdownPlan:
        """Validate a geometry-only parallel plan without accounting or mutation."""
        return self.generate_parallel_breakdown_plan(timber_log, product)

    @staticmethod
    def _source_interval_is_available(
        timber_log: TimberLog,
        start_position: float,
        end_position: float,
    ) -> bool:
        """Check source bounds without consuming or modifying timber."""
        return any(
            start_position >= interval_start - 1e-9
            and end_position <= interval_end + 1e-9
            for interval_start, interval_end in timber_log.get_remaining_stock_intervals()
        )

    def _evaluate_cut_candidate(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
        selected_strategy: StrategyCandidate,
        cut_position: float,
    ) -> CutCandidate | None:
        """Evaluate a candidate cut position."""
        cut_width = selected_strategy.cut_width
        product_length = selected_strategy.cut_width
        product_width = product.product_width
        product_thickness = product.product_thickness
        kerf_width = product.kerf_width

        # Validate cut width against product constraints
        if not product.min_product_length <= product_length <= product.max_product_length:
            return None

        # Validate cut position and width fit in remaining timber
        cut_start = cut_position - (product_length / 2.0)
        cut_end = cut_position + (product_length / 2.0)
        containing_interval = next(
            (
                (interval_start, interval_end)
                for interval_start, interval_end in timber_log.get_remaining_stock_intervals()
                if cut_start >= interval_start - 1e-9
                and cut_end + kerf_width <= interval_end + 1e-9
            ),
            None,
        )

        if containing_interval is None:
            return CutCandidate(
                cut_position=cut_position,
                cut_width=cut_width,
                rotation_angle=selected_strategy.rotation_angle,
                usable_volume=0.0,
                waste_volume=0.0,
                utilization_percentage=0.0,
                waste_percentage=0.0,
                score=0.0,
                feasible=False,
                rejection_reason="Cut position outside remaining timber bounds",
                product_start_position=cut_start,
                product_end_position=cut_end,
                product_length=product_length,
                product_width=product_width,
                product_thickness=product_thickness,
            )

        # Evaluate waste and utilization
        try:
            waste_result = self.waste_calculator.evaluate_cut(
                timber_log,
                cut_position=cut_position,
                cut_width=cut_width,
                rotation_angle=selected_strategy.rotation_angle,
                product_length=product_length,
                product_width=product_width,
                product_thickness=product_thickness,
                kerf_width=kerf_width,
                trimming_length=0.0,
            )
        except Exception as e:
            return CutCandidate(
                cut_position=cut_position,
                cut_width=cut_width,
                rotation_angle=selected_strategy.rotation_angle,
                usable_volume=0.0,
                waste_volume=0.0,
                utilization_percentage=0.0,
                waste_percentage=0.0,
                score=0.0,
                feasible=False,
                rejection_reason=f"Waste calculation failed: {str(e)}",
                product_start_position=cut_start,
                product_end_position=cut_end,
                product_length=product_length,
                product_width=product_width,
                product_thickness=product_thickness,
            )

        # Check minimum usable piece size
        min_piece = self.settings.minimum_usable_piece_size
        if waste_result.usable_material_volume < min_piece:
            return CutCandidate(
                cut_position=cut_position,
                cut_width=cut_width,
                rotation_angle=selected_strategy.rotation_angle,
                usable_volume=waste_result.usable_material_volume,
                waste_volume=waste_result.total_waste_volume,
                utilization_percentage=waste_result.utilization_percentage,
                waste_percentage=waste_result.waste_percentage,
                score=0.0,
                feasible=False,
                rejection_reason=f"Usable volume {waste_result.usable_material_volume:.6f} below minimum {min_piece}",
                product_start_position=cut_start,
                product_end_position=cut_end,
                product_length=product_length,
                product_width=product_width,
                product_thickness=product_thickness,
            )

        # Check defect intersections
        defect_intersections = self._check_defect_intersections(
            timber_log,
            cut_position,
            cut_width,
        )

        # Score the feasible candidate
        score = self._score_cut_candidate(
            waste_result,
            defect_intersections,
            len(defect_intersections) > 0,
        )
        return CutCandidate(
            cut_position=cut_position,
            cut_width=cut_width,
            rotation_angle=selected_strategy.rotation_angle,
            usable_volume=waste_result.usable_material_volume,
            waste_volume=waste_result.total_waste_volume,
            utilization_percentage=waste_result.utilization_percentage,
            waste_percentage=waste_result.waste_percentage,
            score=score,
            defect_intersections=defect_intersections,
            feasible=True,
            notes=f"Position {cut_position:.3f}, Utilization {waste_result.utilization_percentage:.1f}%",
            product_start_position=waste_result.product_start_position,
            product_end_position=waste_result.product_end_position,
            product_length=waste_result.product_length,
            product_width=waste_result.product_width,
            product_thickness=waste_result.product_thickness,
            offcut_volume=waste_result.offcut_loss_volume,
            defect_loss_volume=waste_result.defect_loss_volume,
            kerf_loss_volume=waste_result.saw_kerf_volume,
            trimming_loss_volume=waste_result.trimming_loss_volume,
            total_removed_volume=waste_result.total_removed_volume,
        )

    def _check_defect_intersections(
        self,
        timber_log: TimberLog,
        cut_position: float,
        cut_width: float,
    ) -> List[str]:
        """Check which defects intersect the proposed cut region.

        Args:
            timber_log: Current timber state.
            cut_position: The cut position.
            cut_width: The cut width.

        Returns:
            List of defect IDs that intersect the cut.
        """
        intersecting = []
        for defect in timber_log.defects:
            if defect.intersects_cut(cut_position, cut_width):
                intersecting.append(f"{defect.defect_id} ({defect.defect_type}, severity {defect.severity})")
        return intersecting

    @staticmethod
    def _score_cut_candidate(
        waste_result: object,
        defect_intersections: List[str],
        has_defect_intersection: bool,
    ) -> float:
        """Score a feasible cut candidate.

        Args:
            waste_result: The waste calculation result.
            defect_intersections: List of intersecting defects.
            has_defect_intersection: Whether any defect is intersected.

        Returns:
            A score (higher is better).
        """
        utilization = getattr(waste_result, "utilization_percentage", 0.0)
        waste_pct = getattr(waste_result, "waste_percentage", 100.0)

        # Base score from utilization
        base_score = utilization * 0.6 + (100.0 - waste_pct) * 0.4

        # Penalty for defect intersection
        defect_penalty = 0.0
        if has_defect_intersection:
            # Reduce score by up to 20 points if defects are intersected
            defect_penalty = 10.0

        return max(0.0, min(100.0, base_score - defect_penalty))
