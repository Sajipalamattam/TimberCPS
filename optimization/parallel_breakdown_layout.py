"""Pure geometry helpers for parallel cuts in a circular log section."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from models import LongitudinalCut, ParallelProductRegion


def validate_cross_section_offset(
    radius: float,
    offset: float,
    kerf_width: float = 0.0,
) -> None:
    """Validate a cut-plane offset and its optional kerf band."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    if kerf_width < 0:
        raise ValueError("kerf_width cannot be negative")
    if abs(offset) + kerf_width / 2.0 > radius + 1e-12:
        raise ValueError("cross-section offset is outside the circular boundary")


def chord_length(radius: float, offset: float) -> float:
    """Return the chord length cut by an offset plane in a circle."""
    validate_cross_section_offset(radius, offset)
    return 2.0 * sqrt(max(0.0, radius**2 - offset**2))


def kerf_bands(
    offsets: tuple[float, ...] | list[float],
    kerf_width: float,
) -> tuple[tuple[float, float], ...]:
    """Return ordered cross-section bands occupied by each saw kerf."""
    if kerf_width <= 0:
        raise ValueError("kerf_width must be positive")
    ordered = tuple(offsets)
    if tuple(sorted(ordered)) != ordered:
        raise ValueError("parallel cut offsets must be ordered")
    if len(set(ordered)) != len(ordered):
        raise ValueError("parallel cut offsets must be unique")
    bands = tuple((offset - kerf_width / 2.0, offset + kerf_width / 2.0) for offset in ordered)
    if any(right > next_left + 1e-12 for (_, right), (next_left, _) in zip(bands, bands[1:])):
        raise ValueError("parallel kerf bands overlap")
    return bands


def validate_parallel_offsets(
    radius: float,
    offsets: tuple[float, ...] | list[float],
    kerf_width: float,
) -> tuple[float, ...]:
    """Validate ordered, non-overlapping parallel kerf centerlines."""
    if kerf_width <= 0:
        raise ValueError("kerf_width must be positive")
    ordered = tuple(offsets)
    if tuple(sorted(ordered)) != ordered:
        raise ValueError("parallel cut offsets must be ordered")
    if len(set(ordered)) != len(ordered):
        raise ValueError("parallel cut offsets must be unique")
    for offset in ordered:
        validate_cross_section_offset(radius, offset, kerf_width)
    bands = kerf_bands(ordered, kerf_width)
    if any(right > next_left + 1e-12 for (_, right), (next_left, _) in zip(bands, bands[1:])):
        raise ValueError("parallel kerf bands overlap")
    return ordered


def generate_parallel_offsets(
    radius: float,
    spacing: float,
    kerf_width: float,
    max_cuts: int,
    center_offset: float = 0.0,
) -> tuple[float, ...]:
    """Generate deterministic, ordered, equally spaced parallel cut offsets."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    if spacing <= 0:
        raise ValueError("spacing must be positive")
    if kerf_width <= 0:
        raise ValueError("kerf_width must be positive")
    if max_cuts < 0:
        raise ValueError("max_cuts cannot be negative")
    if max_cuts == 0:
        return ()

    step = max(spacing, kerf_width)
    offsets = tuple(center_offset + index * step for index in range(max_cuts))
    validate_parallel_offsets(radius, offsets, kerf_width)
    return offsets


@dataclass(frozen=True)
class ParallelBreakdownLayout:
    """Deterministic geometry context for one circular cross-section."""

    radius: float
    kerf_width: float
    cross_section_angle: float = 0.0

    def __post_init__(self) -> None:
        if self.radius <= 0:
            raise ValueError("radius must be positive")
        if self.kerf_width <= 0:
            raise ValueError("kerf_width must be positive")

    def chord_length(self, offset: float) -> float:
        """Return the chord for an offset in this circular section."""
        return chord_length(self.radius, offset)

    def create_cut(
        self,
        sequence: int,
        offset: float,
        longitudinal_start_position: float,
        longitudinal_end_position: float,
        associated_recovery_id: str | None = None,
        rotation_angle: float = 0.0,
    ) -> LongitudinalCut:
        """Create a validated longitudinal cut in this layout."""
        return LongitudinalCut(
            sequence=sequence,
            cross_section_offset=offset,
            cross_section_angle=self.cross_section_angle,
            longitudinal_start_position=longitudinal_start_position,
            longitudinal_end_position=longitudinal_end_position,
            kerf_width=self.kerf_width,
            cross_section_radius=self.radius,
            chord_length=self.chord_length(offset),
            associated_recovery_id=associated_recovery_id,
            rotation_angle=rotation_angle,
        )

    def create_region(
        self,
        region_id: str,
        sequence: int,
        left_boundary_offset: float,
        right_boundary_offset: float,
        edge_region: bool = False,
        product_width: float | None = None,
        product_thickness: float | None = None,
        rotation_angle: float = 0.0,
        recoverable: bool = False,
        offcut: bool = False,
        associated_recovery_id: str | None = None,
    ) -> ParallelProductRegion:
        """Create a validated region between parallel cut boundaries."""
        return ParallelProductRegion(
            region_id=region_id,
            sequence=sequence,
            left_boundary_offset=left_boundary_offset,
            right_boundary_offset=right_boundary_offset,
            cross_section_radius=self.radius,
            kerf_width=self.kerf_width,
            edge_region=edge_region,
            product_width=product_width,
            product_thickness=product_thickness,
            rotation_angle=rotation_angle,
            recoverable=recoverable,
            offcut=offcut,
            associated_recovery_id=associated_recovery_id,
        )


def rectangular_product_fits(
    radius: float,
    center_offset: float,
    product_width: float,
    product_thickness: float,
    rotation_angle: float = 0.0,
) -> bool:
    """Return whether a rotated rectangular product fits in the circle."""
    if radius <= 0 or product_width <= 0 or product_thickness <= 0:
        raise ValueError("radius and product dimensions must be positive")
    import math

    angle = math.radians(rotation_angle)
    cosine = math.cos(angle)
    sine = math.sin(angle)
    half_width = product_width / 2.0
    half_thickness = product_thickness / 2.0
    corners = (
        (-half_width, -half_thickness),
        (-half_width, half_thickness),
        (half_width, -half_thickness),
        (half_width, half_thickness),
    )
    return all(
        (center_offset + local_x * cosine - local_y * sine) ** 2
        + (local_x * sine + local_y * cosine) ** 2
        <= radius**2 + 1e-12
        for local_x, local_y in corners
    )


def region_can_fit_product(
    region: ParallelProductRegion,
    product_width: float,
    product_thickness: float,
    rotation_angle: float = 0.0,
) -> bool:
    """Check both region width and circular containment for a product."""
    if product_width <= 0 or product_thickness <= 0:
        raise ValueError("product dimensions must be positive")
    if product_width > region.clear_width + 1e-12:
        return False
    center_offset = (region.left_boundary_offset + region.right_boundary_offset) / 2.0
    return rectangular_product_fits(
        region.cross_section_radius,
        center_offset,
        product_width,
        product_thickness,
        rotation_angle,
    )