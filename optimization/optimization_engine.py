"""Optimization engine that chooses the best cutting strategy.

This module evaluates rotation candidates and selects the best cutting strategy
based on a configurable scoring function that considers utilization, waste,
defect avoidance, and product requirements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from config.default_settings import DefaultSettings
from models import ProductDefinition, TimberLog

from .strategy_candidate import StrategyCandidate
from .waste_calculator import WasteCalculator, WasteCalculatorSettings


@dataclass(frozen=True)
class ScoringWeights:
    """Configurable weights for the multi-objective scoring function."""

    utilization_weight: float = 0.4
    waste_weight: float = 0.25
    defect_avoidance_weight: float = 0.2
    product_suitability_weight: float = 0.15


class OptimizationEngine:
    """Owns decision-making for selecting the best operational strategy.

    This class intentionally contains no PySide6 logic and no rendering code.
    It evaluates multiple rotation candidates and selects the best strategy
    based on a configurable scoring function.
    """

    def __init__(
        self,
        candidate_rotations: list[float] | None = None,
        weights: ScoringWeights | None = None,
        waste_calculator: WasteCalculator | None = None,
    ) -> None:
        """Create an optimization engine with configuration.

        Args:
            candidate_rotations: List of rotation angles to evaluate (default: 0, 45, 90, 135, 180).
            weights: Scoring weights for the multi-objective function.
            waste_calculator: Calculator for waste and utilization metrics.
        """
        self.candidate_rotations: list[float] = candidate_rotations or [0.0, 45.0, 90.0, 135.0, 180.0]
        self.weights = weights or ScoringWeights()
        self.waste_calculator = waste_calculator or WasteCalculator(WasteCalculatorSettings())

    def optimize(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> StrategyCandidate:
        """Return the best strategy for the provided timber and product.

        Args:
            timber_log: The current timber log state.
            product: The target product specification.

        Returns:
            The highest-scoring candidate strategy.
        """
        candidates = self.evaluate_candidates(timber_log, product)
        if not candidates:
            raise ValueError("No feasible candidates available for optimization")
        return max(candidates, key=lambda c: c.score)

    def evaluate_candidates(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
    ) -> List[StrategyCandidate]:
        """Generate and score all candidate strategies for the log and product.

        Args:
            timber_log: The current timber log state.
            product: The target product specification.

        Returns:
            List of scored candidate strategies.
        """
        candidates = []
        for rotation in self.candidate_rotations:
            candidate = self._evaluate_rotation_candidate(
                timber_log,
                product,
                rotation,
            )
            if candidate is not None:
                candidates.append(candidate)
        return candidates

    def _evaluate_rotation_candidate(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
        rotation: float,
    ) -> StrategyCandidate | None:
        """Evaluate a single rotation candidate.

        Args:
            timber_log: The current timber log state.
            product: The target product specification.
            rotation: The rotation angle in degrees.

        Returns:
            A scored StrategyCandidate, or None if infeasible.
        """
        cut_width = product.target_cut_width

        if not product.is_cut_width_within_range(cut_width):
            return None

        try:
            waste_result = self.waste_calculator.evaluate_cut(
                timber_log,
                cut_position=timber_log.length / 2.0,
                cut_width=cut_width,
                rotation_angle=rotation,
                product_length=product.product_length,
                product_width=product.product_width,
                product_thickness=product.product_thickness,
                kerf_width=product.kerf_width,
                trimming_length=0.0,
            )
        except Exception:
            return None

        if waste_result.usable_material_volume <= 0:
            return None

        score = self._compute_score(
            timber_log,
            product,
            rotation,
            cut_width,
            waste_result,
        )

        candidate = StrategyCandidate(
            rotation_angle=rotation,
            cut_width=cut_width,
            expected_waste=waste_result.waste_percentage,
            expected_utilization=waste_result.utilization_percentage,
            score=score,
            notes=f"Rotation {rotation}° evaluated for {product.product_type}",
            details={
                "rotation_angle": rotation,
                "usable_material": waste_result.usable_material_volume,
                "saw_kerf": waste_result.saw_kerf_volume,
                "defect_loss": waste_result.defect_loss_volume,
                "trimming_loss": waste_result.trimming_loss_volume,
                "total_waste": waste_result.total_waste_volume,
                "waste_percentage": waste_result.waste_percentage,
                "utilization_percentage": waste_result.utilization_percentage,
                "cross_section_utilization_percentage": waste_result.cross_section_utilization_percentage,
            },
        )
        return candidate

    def _compute_score(
        self,
        timber_log: TimberLog,
        product: ProductDefinition,
        rotation: float,
        cut_width: float,
        waste_result: object,
    ) -> float:
        """Compute a multi-objective score for a candidate strategy.

        The score considers:
        - Utilization achievement
        - Waste minimization
        - Defect avoidance
        - Product suitability
        - Cross-sectional geometry utilization

        Args:
            timber_log: The current timber log state.
            product: The target product specification.
            rotation: The rotation angle in degrees.
            cut_width: The proposed cut width.
            waste_result: The WasteCalculationResult.

        Returns:
            A numerical score (higher is better).
        """
        utilization_score = self._compute_utilization_score(waste_result)
        waste_score = self._compute_waste_score(waste_result)
        defect_score = self._compute_defect_score(timber_log, rotation)
        suitability_score = self._compute_product_suitability_score(timber_log, product, cut_width)
        
        # Add geometry-based scoring: different rotations can have different cross-section utilization
        geometry_score = self._compute_geometry_score(waste_result)

        total_score = (
            self.weights.utilization_weight * utilization_score
            + self.weights.waste_weight * waste_score
            + self.weights.defect_avoidance_weight * defect_score
            + self.weights.product_suitability_weight * suitability_score
            + 0.05 * geometry_score  # 5% weight for geometry optimization
        )
        return max(0.0, min(100.0, total_score))

    @staticmethod
    def _compute_utilization_score(waste_result: object) -> float:
        """Score based on utilization percentage.

        Higher utilization is better.
        """
        utilization = getattr(waste_result, "utilization_percentage", 0.0)
        return min(100.0, utilization)

    @staticmethod
    def _compute_waste_score(waste_result: object) -> float:
        """Score based on waste percentage.

        Lower waste is better, so we invert the waste percentage.
        """
        waste_percent = getattr(waste_result, "waste_percentage", 100.0)
        return max(0.0, 100.0 - waste_percent)

    @staticmethod
    def _compute_geometry_score(waste_result: object) -> float:
        """Score based on cross-sectional geometry utilization.

        Different rotations can have different geometric constraints.
        Higher cross-section utilization is better.
        """
        cross_section_util = getattr(waste_result, "cross_section_utilization_percentage", 50.0)
        return min(100.0, cross_section_util)

    @staticmethod
    def _compute_defect_score(timber_log: TimberLog, rotation: float) -> float:
        """Score based on defect exposure at the rotation angle.

        For now, use a simple model: more defects reduce the score.
        Future enhancement: rotation-aware defect exposure calculation.
        """
        if not timber_log.defects:
            return 100.0

        total_severity = sum(defect.severity for defect in timber_log.defects)
        defect_penalty = min(100.0, total_severity * 100.0)
        return max(0.0, 100.0 - defect_penalty)

    @staticmethod
    def _compute_product_suitability_score(timber_log: TimberLog, product: ProductDefinition, cut_width: float) -> float:
        """Score based on product suitability.

        Considers cut width fit and quality requirements.
        """
        score = 100.0

        if not product.is_cut_width_within_range(cut_width):
            return 0.0

        if cut_width < product.min_cut_width or cut_width > product.max_cut_width:
            score -= 10.0

        if not product.quality_requirement_met(timber_log.quality):
            score -= 30.0

        return max(0.0, score)
