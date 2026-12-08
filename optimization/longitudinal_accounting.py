"""Pure accounting helpers for completed longitudinal saw operations."""

from __future__ import annotations

from math import sqrt

from models import LongitudinalAccountingResult, LongitudinalCut, ParallelProductRegion

from .parallel_breakdown_layout import rectangular_product_fits


def longitudinal_cut_length(start_position: float, end_position: float) -> float:
    """Return and validate the physical travel length of a longitudinal cut."""
    if start_position < 0:
        raise ValueError("longitudinal start position cannot be negative")
    if end_position <= start_position:
        raise ValueError("longitudinal end position must exceed start position")
    return end_position - start_position


def longitudinal_chord_length(radius: float, offset: float) -> float:
    """Return the circular chord length for a longitudinal saw plane."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    if abs(offset) > radius + 1e-12:
        raise ValueError("offset is outside the circular boundary")
    return 2.0 * sqrt(max(0.0, radius**2 - offset**2))


def longitudinal_kerf_volume(
    chord: float,
    kerf_width: float,
    cut_length: float,
) -> float:
    """Calculate one longitudinal kerf volume without any implicit subtraction."""
    if chord <= 0:
        raise ValueError("chord must be positive")
    if kerf_width <= 0:
        raise ValueError("kerf_width must be positive")
    if cut_length <= 0:
        raise ValueError("cut_length must be positive")
    return chord * kerf_width * cut_length


def product_region_volume(
    region: ParallelProductRegion,
    product_width: float,
    product_thickness: float,
    cut_length: float,
    rotation_angle: float = 0.0,
) -> float:
    """Calculate a rectangular product volume after containment validation."""
    if cut_length <= 0:
        raise ValueError("cut_length must be positive")
    if product_width <= 0 or product_thickness <= 0:
        raise ValueError("product dimensions must be positive")
    if product_width > region.clear_width + 1e-12:
        raise ValueError("product width exceeds the clear region width")
    center_offset = (region.left_boundary_offset + region.right_boundary_offset) / 2.0
    if not rectangular_product_fits(
        region.cross_section_radius,
        center_offset,
        product_width,
        product_thickness,
        rotation_angle,
    ):
        raise ValueError("product rectangle does not fit the circular boundary")
    return product_width * product_thickness * cut_length


def calculate_longitudinal_accounting(
    cut: LongitudinalCut,
    transaction_id: str,
    product_volume: float = 0.0,
    offcut_volume: float = 0.0,
    region_id: str | None = None,
) -> LongitudinalAccountingResult:
    """Calculate one immutable longitudinal transaction without committing it."""
    cut_length = longitudinal_cut_length(
        cut.longitudinal_start_position,
        cut.longitudinal_end_position,
    )
    kerf_volume = longitudinal_kerf_volume(
        float(cut.chord_length),
        cut.kerf_width,
        cut_length,
    )
    return LongitudinalAccountingResult(
        transaction_id=transaction_id,
        cut=cut,
        kerf_volume=kerf_volume,
        product_volume=product_volume,
        offcut_volume=offcut_volume,
        region_id=region_id,
        associated_recovery_id=cut.associated_recovery_id,
    )