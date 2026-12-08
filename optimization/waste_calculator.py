"""Deterministic waste and utilization calculations for timber cuts.

This module intentionally answers a narrow question: given a timber log and a
proposed cut, how much material remains usable and how much becomes waste.

It does not optimize, and it does not perform simulation workflow.
"""

from __future__ import annotations

from dataclasses import dataclass

from config.default_settings import DefaultSettings
from models import DefectRegion, TimberGeometry, TimberLog


@dataclass(frozen=True)
class WasteCalculatorSettings:
    """Configuration values for waste and utilization calculations."""

    saw_kerf_width: float = 0.02
    end_trimming_allowance: float = 0.05
    minimum_usable_piece_size: float = 0.05

    def __post_init__(self) -> None:
        """Validate the machine settings used by the calculator."""
        if self.saw_kerf_width <= 0:
            raise ValueError("saw_kerf_width must be positive")
        if self.end_trimming_allowance < 0:
            raise ValueError("end_trimming_allowance cannot be negative")
        if self.minimum_usable_piece_size <= 0:
            raise ValueError("minimum_usable_piece_size must be positive")


@dataclass(frozen=True)
class WasteCalculationResult:
    """Structured result for one proposed cut on a timber log."""

    total_volume: float
    usable_material_volume: float
    saw_kerf_volume: float
    defect_loss_volume: float
    trimming_loss_volume: float
    total_waste_volume: float
    remaining_usable_volume: float
    waste_percentage: float
    utilization_percentage: float
    cross_section_utilization_percentage: float = 0.0
    offcut_loss_volume: float = 0.0
    total_removed_volume: float = 0.0
    product_length: float = 0.0
    product_width: float = 0.0
    product_thickness: float = 0.0
    product_start_position: float = 0.0
    product_end_position: float = 0.0
    consumed_end_position: float = 0.0


class WasteCalculator:
    """Calculates expected waste and utilization for a proposed timber cut."""

    def __init__(self, settings: WasteCalculatorSettings | None = None) -> None:
        """Create a calculator with configuration values."""
        self.settings = settings or WasteCalculatorSettings(
            saw_kerf_width=DefaultSettings().saw_kerf_width,
            end_trimming_allowance=DefaultSettings().end_trimming_allowance,
            minimum_usable_piece_size=DefaultSettings().minimum_usable_piece_size,
        )

    @staticmethod
    def _cylindrical_volume_from_diameter(length: float, diameter: float) -> float:
        """Return the cylindrical volume of a log segment."""
        radius = diameter / 2.0
        return 3.141592653589793 * radius * radius * length

    def evaluate_cut(
        self,
        timber_log: TimberLog,
        cut_position: float,
        cut_width: float,
        rotation_angle: float | None = None,
        product_length: float | None = None,
        product_width: float | None = None,
        product_thickness: float | None = None,
        kerf_width: float | None = None,
        trimming_length: float = 0.0,
    ) -> WasteCalculationResult:
        """Evaluate a proposed cut on a timber log and return measurable outcomes.

        Parameters:
            timber_log: Current log state.
            cut_position: Position of the cut along the log length.
            cut_width: Compatibility alias for the axial product length.
            rotation_angle: Included for compatibility with future optimization calls.
        """
        if not isinstance(timber_log, TimberLog):
            raise TypeError("timber_log must be a TimberLog instance")
        product_length = cut_width if product_length is None else product_length
        legacy_full_cross_section = product_width is None and product_thickness is None
        product_width = timber_log.diameter if product_width is None else product_width
        product_thickness = timber_log.diameter if product_thickness is None else product_thickness
        kerf_width = self.settings.saw_kerf_width if kerf_width is None else kerf_width
        if product_length <= 0:
            raise ValueError("product_length must be positive")
        if product_width <= 0 or product_thickness <= 0:
            raise ValueError("product cross-section dimensions must be positive")
        if kerf_width < 0 or trimming_length < 0:
            raise ValueError("kerf_width and trimming_length cannot be negative")

        product_start = cut_position - product_length / 2.0
        product_end = cut_position + product_length / 2.0
        consumed_end = product_end + kerf_width + trimming_length
        if product_start < 0 or consumed_end > timber_log.length:
            raise ValueError("cut_position must be within the log length")

        log_area = self._cross_section_area(timber_log.diameter)
        product_area = log_area if legacy_full_cross_section else product_width * product_thickness
        if product_area > log_area + 1e-9:
            raise ValueError("product cross-section exceeds log cross-section")

        selected_product_volume = product_area * product_length
        defect_loss_volume = self._sum_defect_loss(
            timber_log, product_start, product_end, product_area
        )
        usable_material_volume = max(0.0, selected_product_volume - defect_loss_volume)
        offcut_loss_volume = max(0.0, (log_area - product_area) * product_length)
        saw_kerf_volume = log_area * kerf_width
        trimming_loss_volume = log_area * trimming_length
        total_waste_volume = (
            defect_loss_volume
            + offcut_loss_volume
            + saw_kerf_volume
            + trimming_loss_volume
        )
        total_volume = usable_material_volume + total_waste_volume

        if total_volume <= 0:
            waste_percentage = 0.0
            utilization_percentage = 100.0
        else:
            waste_percentage = (total_waste_volume / total_volume) * 100.0
            utilization_percentage = (usable_material_volume / total_volume) * 100.0

        remaining_usable_volume = max(0.0, timber_log.remaining_volume - total_volume)

        # Calculate cross-sectional geometry utilization if rotation angle provided
        cross_section_util_pct = 0.0
        if rotation_angle is not None:
            try:
                geometry = TimberGeometry(timber_log.diameter)
                layout = geometry.get_cross_section_layout(rotation_angle, product_width)
                cross_section_util_pct = geometry.get_cross_section_utilization(layout)
            except Exception:
                cross_section_util_pct = 0.0

        return WasteCalculationResult(
            total_volume=total_volume,
            usable_material_volume=usable_material_volume,
            saw_kerf_volume=saw_kerf_volume,
            defect_loss_volume=defect_loss_volume,
            trimming_loss_volume=trimming_loss_volume,
            total_waste_volume=total_waste_volume,
            remaining_usable_volume=remaining_usable_volume,
            waste_percentage=max(0.0, min(100.0, waste_percentage)),
            utilization_percentage=max(0.0, min(100.0, utilization_percentage)),
            cross_section_utilization_percentage=cross_section_util_pct,
            offcut_loss_volume=offcut_loss_volume,
            total_removed_volume=total_volume,
            product_length=product_length,
            product_width=product_width,
            product_thickness=product_thickness,
            product_start_position=product_start,
            product_end_position=product_end,
            consumed_end_position=consumed_end,
        )

    @staticmethod
    def _cross_section_area(diameter: float) -> float:
        """Return the circular log cross-sectional area in square meters."""
        return 3.141592653589793 * (diameter / 2.0) ** 2

    def _saw_kerf_volume(self, timber_log: TimberLog, cut_width: float) -> float:
        """Return the material removed by the saw kerf for a cut."""
        kerf_width = self.settings.saw_kerf_width
        if kerf_width <= 0 or cut_width <= 0:
            return 0.0
        return self._cross_section_area(timber_log.diameter) * kerf_width

    def _trimming_loss_volume(self, timber_log: TimberLog, cut_width: float) -> float:
        """Return trimming and end losses for the cut using the log cross-section."""
        trimming_allowance = self.settings.end_trimming_allowance
        if trimming_allowance <= 0 or cut_width <= 0:
            return 0.0
        cross_section_area = self._cross_section_area(timber_log.diameter)
        return cross_section_area * trimming_allowance

    def _cut_usable_material(self, timber_log: TimberLog, cut_width: float) -> float:
        """Estimate the raw material volume associated with the proposed cut segment."""
        usable_piece_length = max(0.0, cut_width)
        usable_piece_diameter = timber_log.diameter
        return self._cylindrical_volume_from_diameter(usable_piece_length, usable_piece_diameter)

    def _sum_defect_loss(
        self,
        timber_log: TimberLog,
        product_start: float,
        product_end: float,
        product_area: float,
    ) -> float:
        """Sum the defect-related loss for all defects overlapping the cut region."""
        breakpoints = {product_start, product_end}
        relevant = []
        for defect in timber_log.defects:
            overlap_start = max(product_start, defect.start_position)
            overlap_end = min(product_end, defect.end_position)
            if overlap_end > overlap_start and defect.defect_policy == "reject":
                relevant.append((overlap_start, overlap_end, min(1.0, defect.severity)))
                breakpoints.update((overlap_start, overlap_end))
        ordered = sorted(breakpoints)
        loss_length = 0.0
        for start, end in zip(ordered, ordered[1:]):
            midpoint = (start + end) / 2.0
            severity = max(
                (value for left, right, value in relevant if left <= midpoint <= right),
                default=0.0,
            )
            loss_length += (end - start) * severity
        return product_area * loss_length

    def _defect_volume_loss(self, timber_log: TimberLog, defect: DefectRegion, cut_position: float, cut_width: float) -> float:
        """Estimate material loss caused by a defect intersecting the cut region."""
        overlap = self._defect_overlap_length(defect, cut_position, cut_width)
        if overlap <= 0.0:
            return 0.0

        overlap_fraction = overlap / max(defect.size, 1e-9)
        segment_volume = self._cut_usable_material(timber_log, cut_width)
        return segment_volume * min(1.0, defect.severity) * overlap_fraction

    def _is_defect_relevant(self, defect: DefectRegion, cut_position: float, cut_width: float) -> bool:
        """Return whether the defect overlaps the proposed cut region."""
        return self._defect_overlap_length(defect, cut_position, cut_width) > 0.0

    def _defect_overlap_length(self, defect: DefectRegion, cut_position: float, cut_width: float) -> float:
        """Compute the overlap length between a defect and the proposed cut region."""
        defect_start = defect.position - (defect.size / 2.0)
        defect_end = defect.position + (defect.size / 2.0)
        cut_start = cut_position - (cut_width / 2.0)
        cut_end = cut_position + (cut_width / 2.0)
        return max(0.0, min(cut_end, defect_end) - max(cut_start, defect_start))

    @staticmethod
    def validate_material_balance(total_volume: float, usable_volume: float, waste_volume: float, tol: float = 1e-6) -> bool:
        """Check whether the material partitioning balances to the total volume."""
        return abs(total_volume - (usable_volume + waste_volume)) <= tol

    @staticmethod
    def validate_percentage_balance(waste_percentage: float, utilization_percentage: float, tol: float = 1e-6) -> bool:
        """Check whether waste and utilization percentages sum to approximately 100%."""
        return abs((waste_percentage + utilization_percentage) - 100.0) <= tol
