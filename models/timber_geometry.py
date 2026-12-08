"""Lightweight geometric model for timber cutting across the cross-section.

This module provides simplified 2D circular cross-section geometry to represent
how different rotation angles affect the feasibility of cutting layouts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List


@dataclass
class BoardPiece:
    """Represents one board that can be cut from a cross-section."""

    piece_number: int
    center_position: float  # Position from log center (m)
    feasible_width: float  # Actual feasible width at this position (m)
    target_width: float  # Requested cut width (m)
    cross_section_area: float  # Area of this piece in cross-section (m²)
    geometry_notes: str = ""


@dataclass
class CrossSectionLayout:
    """Represents the cutting layout for a cross-section at a given rotation."""

    rotation_angle: float
    log_diameter: float
    product_cut_width: float
    pieces_per_cross_section: int
    total_cross_section_area: float
    material_in_pieces: float  # Cross-sectional area occupied by pieces
    waste_area_cross_section: float  # Unused circular area
    pieces: List[BoardPiece] = field(default_factory=list)


class TimberGeometry:
    """Geometric calculations for timber cutting at different rotations.

    Models a simplified circular cross-section where rotation affects
    how many pieces can be cut and their positioning.
    """

    def __init__(self, diameter: float) -> None:
        """Initialize geometry with log diameter.

        Args:
            diameter: Log diameter in meters.
        """
        if diameter <= 0:
            raise ValueError("Diameter must be positive")
        self.diameter = diameter
        self.radius = diameter / 2.0

    def get_cross_section_layout(
        self,
        rotation_angle: float,
        product_cut_width: float,
    ) -> CrossSectionLayout:
        """Calculate the cutting layout for a specific rotation and cut width.

        Args:
            rotation_angle: Rotation in degrees (0, 45, 90, 135, 180).
            product_cut_width: Desired cut width in meters.

        Returns:
            A CrossSectionLayout describing feasible pieces and material usage.
        """
        if product_cut_width <= 0:
            raise ValueError("Cut width must be positive")

        pieces = self._calculate_feasible_pieces(rotation_angle, product_cut_width)
        total_area = math.pi * self.radius**2
        material_area = sum(p.cross_section_area for p in pieces)
        waste_area = max(0.0, total_area - material_area)

        return CrossSectionLayout(
            rotation_angle=rotation_angle,
            log_diameter=self.diameter,
            product_cut_width=product_cut_width,
            pieces_per_cross_section=len(pieces),
            total_cross_section_area=total_area,
            material_in_pieces=material_area,
            waste_area_cross_section=waste_area,
            pieces=pieces,
        )

    def _calculate_feasible_pieces(
        self,
        rotation_angle: float,
        product_cut_width: float,
    ) -> List[BoardPiece]:
        """Calculate how many pieces fit across the circular cross-section.

        For a circular cross-section, the available width varies with
        position from the center. Different rotations affect which positions
        are feasible due to the circular geometry.

        Args:
            rotation_angle: Rotation in degrees.
            product_cut_width: Desired cut width.

        Returns:
            List of feasible BoardPiece objects.
        """
        pieces = []

        # Normalize rotation to 0-90 (circular symmetry repeats every 90°)
        norm_rotation = rotation_angle % 90.0

        # Base number of pieces that might fit in diameter
        max_possible_pieces = int(self.diameter / product_cut_width) + 1

        # Generate candidate positions across the diameter
        # For a circular cross-section at the center, we have full diameter
        # Toward edges, the available width decreases
        center_offset = -self.diameter / 2.0 + product_cut_width / 2.0

        for i in range(max_possible_pieces):
            piece_center = center_offset + i * product_cut_width

            # Skip if beyond the radius
            if abs(piece_center) > self.radius:
                break

            # Calculate feasible width at this position in the circle
            feasible_width = self._get_feasible_width(piece_center, norm_rotation)

            # Check if the piece is feasible (need at least 80% of target width)
            feasibility_threshold = 0.80
            if feasible_width >= product_cut_width * feasibility_threshold:
                # Compute cross-sectional area for this piece
                area = self._compute_piece_area(piece_center, product_cut_width, feasible_width)

                if area > 0:
                    pieces.append(
                        BoardPiece(
                            piece_number=i,
                            center_position=piece_center,
                            feasible_width=feasible_width,
                            target_width=product_cut_width,
                            cross_section_area=area,
                            geometry_notes=f"Position {piece_center:.3f}m from center, feasible width {feasible_width:.3f}m",
                        )
                    )

        return pieces

    def _get_feasible_width(self, position_from_center: float, norm_rotation: float) -> float:
        """Get the available width at a position in the circular cross-section.

        For a circle, the width available at distance pos_from_center from the
        center is determined by circular geometry: 2 * sqrt(r^2 - pos^2).

        Different rotations affect how this width is measured and available
        for cutting due to the orientation of the saw relative to the grain.

        Args:
            position_from_center: Distance from center (m).
            norm_rotation: Normalized rotation (0-90°).

        Returns:
            Available width (m).
        """
        # Ensure position is within bounds
        if abs(position_from_center) >= self.radius:
            return 0.0

        # Basic circular geometry: width at distance from center
        width = 2.0 * math.sqrt(self.radius**2 - position_from_center**2)

        # Rotation affects how the cutting orientation interacts with grain
        # At different angles (0°, 45°, 90°), the geometric constraints differ
        # 0°/90°: principal axes, maximum clarity
        # 45°: diagonal orientation, slightly reduced effective width
        rotation_factor = self._get_rotation_factor(norm_rotation, abs(position_from_center))

        return width * rotation_factor

    def _get_rotation_factor(self, norm_rotation: float, abs_position: float) -> float:
        """Get a factor that adjusts feasible width based on rotation and position.

        This creates orientation-dependent geometry that can distinguish between
        different rotation angles while remaining physically plausible.

        Args:
            norm_rotation: Rotation normalized to 0-90°.
            abs_position: Absolute distance from center.

        Returns:
            Factor (0.85-1.0) to apply to geometric width.
        """
        # Base factor: distance-dependent (pieces near edge have less material)
        position_factor = 1.0 - (abs_position / self.radius) * 0.15

        # Rotation factor: angle-dependent variation
        # At 0°: factor = 1.0 (principal axis)
        # At 45°: factor = 0.92 (diagonal, slightly constrained)
        # At 90°: factor = 1.0 (perpendicular principal axis)
        rotation_variation = abs(norm_rotation - 45.0) / 45.0  # 0 at 45°, 1.0 at 0° or 90°
        rotation_factor = 0.92 + rotation_variation * 0.08

        # Combined factor, ensuring it's in reasonable range
        combined = position_factor * rotation_factor
        return max(0.7, min(1.0, combined))

    def _compute_piece_area(
        self,
        position_from_center: float,
        target_width: float,
        feasible_width: float,
    ) -> float:
        """Compute the cross-sectional area for one piece.

        The area is approximated as the product of:
        - The feasible width at this position
        - The thickness (proportional to the radial depth available)
        - A geometric efficiency factor accounting for circular shape

        Args:
            position_from_center: Distance from center.
            target_width: Requested cut width.
            feasible_width: Actual available width.

        Returns:
            Cross-sectional area in m².
        """
        # Use the feasible width as the primary dimension
        actual_width = min(feasible_width, target_width)

        # For circular cross-section, pieces near center have more depth
        # Approximate the radial depth using circular segment geometry
        depth_factor = math.sqrt(1.0 - (position_from_center / self.radius) ** 2)

        # Compute area: width × effective depth
        # The effective depth accounts for the circular shape
        effective_depth = self.radius * depth_factor * 0.9  # 0.9 accounts for circular taper

        area = actual_width * effective_depth

        return max(0.0, area)

    def get_cross_section_utilization(
        self,
        layout: CrossSectionLayout,
    ) -> float:
        """Get the material utilization percentage for a layout.

        Args:
            layout: A CrossSectionLayout result.

        Returns:
            Utilization as a percentage (0-100).
        """
        if layout.total_cross_section_area <= 0:
            return 0.0

        utilization = (layout.material_in_pieces / layout.total_cross_section_area) * 100.0
        return min(100.0, max(0.0, utilization))

    def get_cross_section_waste(
        self,
        layout: CrossSectionLayout,
    ) -> float:
        """Get the material waste percentage for a layout.

        Args:
            layout: A CrossSectionLayout result.

        Returns:
            Waste as a percentage (0-100).
        """
        return 100.0 - self.get_cross_section_utilization(layout)
