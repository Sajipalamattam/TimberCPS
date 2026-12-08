"""Visual representation of a timber log using QGraphicsItem."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsRectItem


class VisualTimberLog(QGraphicsItem):
    """Graphical representation of a cylindrical timber log.

    Supports visual scaling, rotation, and future animation.
    This is a pure visual component with no simulation logic.
    """

    def __init__(self, length: float = 6.0, diameter: float = 0.42, x: float = 0.0, y: float = 0.0) -> None:
        """Create a visual timber log.

        Args:
            length: Log length in meters (will be scaled for display).
            diameter: Log diameter in meters (will be scaled for display).
            x: Initial x position in scene coordinates.
            y: Initial y position in scene coordinates.
        """
        super().__init__()
        self.log_length = length
        self.log_diameter = diameter
        self.scale_factor = 50.0  # pixels per meter

        # Display dimensions
        self.display_length = length * self.scale_factor
        self.display_diameter = diameter * self.scale_factor

        # Position
        self.setPos(x, y)
        self.setZValue(10)

        # Enable transformations
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)

        self._create_geometry()

    def _create_geometry(self) -> None:
        """Build the visual geometry for the log."""
        # Create a rectangle to represent the log length and a circle for the cross-section
        self.log_body = QGraphicsRectItem(0, -self.display_diameter / 2, self.display_length, self.display_diameter)
        self.log_body.setPen(QPen(QColor(139, 69, 19), 2))  # Saddle brown outline
        self.log_body.setBrush(QBrush(QColor(210, 180, 140)))  # Tan fill
        self.log_body.setParentItem(self)

        # Circle at the front to show cross-section
        front_circle = QGraphicsEllipseItem(0, -self.display_diameter / 2, self.display_diameter, self.display_diameter)
        front_circle.setPen(QPen(QColor(139, 69, 19), 2))
        front_circle.setBrush(QBrush(QColor(210, 180, 140)))
        front_circle.setParentItem(self)

        # Circle at the back
        back_circle = QGraphicsEllipseItem(
            self.display_length - self.display_diameter,
            -self.display_diameter / 2,
            self.display_diameter,
            self.display_diameter,
        )
        back_circle.setPen(QPen(QColor(139, 69, 19), 2))
        back_circle.setBrush(QBrush(QColor(210, 180, 140)))
        back_circle.setParentItem(self)

    def update_position(self, x: float, y: float) -> None:
        """Update the visual position of the log.

        Args:
            x: New x position in scene coordinates.
            y: New y position in scene coordinates.
        """
        self.setPos(x, y)

    def update_rotation(self, angle_degrees: float) -> None:
        """Update the visual rotation of the log.

        Args:
            angle_degrees: Rotation angle in degrees.
        """
        self.setRotation(angle_degrees)

    def boundingRect(self):
        """Return the bounding rectangle for this item."""
        return self.log_body.boundingRect() if self.log_body else super().boundingRect()

    def paint(self, painter, option, widget):
        """Paint method (mostly handled by child items)."""
        pass
