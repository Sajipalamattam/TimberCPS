"""Visual representations of machine components (conveyor, rotator, clamp, saw)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPolygonItem, QGraphicsRectItem


class VisualConveyor(QGraphicsRectItem):
    """Visual representation of a conveyor system.

    Shows a horizontal rail/track where the log will sit.
    """

    def __init__(self, x: float = 0.0, y: float = 50.0, length: float = 350.0) -> None:
        """Create a visual conveyor.

        Args:
            x: Starting x position.
            y: Y position (vertical).
            length: Conveyor length in pixels.
        """
        super().__init__(x, y, length, 30)
        self.setPen(QPen(QColor(64, 64, 64), 2))  # Dark gray
        self.setBrush(QBrush(QColor(100, 100, 100)))  # Medium gray
        self.setZValue(1)


class VisualRotator(QGraphicsEllipseItem):
    """Visual representation of a rotator mechanism.

    Shows a circular rotator with orientation indicator.
    """

    def __init__(self, x: float = 100.0, y: float = 0.0, diameter: float = 50.0) -> None:
        """Create a visual rotator.

        Args:
            x: Center x position.
            y: Center y position.
            diameter: Rotator diameter in pixels.
        """
        super().__init__(x - diameter / 2, y - diameter / 2, diameter, diameter)
        self.setPen(QPen(QColor(0, 100, 200), 3))  # Steel blue
        self.setBrush(QBrush(QColor(173, 216, 230)))  # Light blue
        self.setZValue(5)
        self.rotation_angle = 0.0

        # Add an orientation line to show rotation
        self.orientation_line = QGraphicsLineItem(x, y, x + diameter / 2 - 5, y)
        self.orientation_line.setPen(QPen(QColor(255, 0, 0), 2))  # Red
        self.orientation_line.setZValue(6)
        self.center_x = x
        self.center_y = y
        self.radius = diameter / 2

    def update_rotation(self, angle_degrees: float) -> None:
        """Update the visual rotation angle.

        Args:
            angle_degrees: Rotation angle in degrees.
        """
        self.rotation_angle = angle_degrees
        # Update orientation line to point in the direction of rotation
        import math

        angle_rad = math.radians(angle_degrees)
        end_x = self.center_x + (self.radius - 5) * math.cos(angle_rad)
        end_y = self.center_y + (self.radius - 5) * math.sin(angle_rad)
        self.orientation_line.setLine(self.center_x, self.center_y, end_x, end_y)


class VisualClamp(QGraphicsItem):
    """Visual representation of a clamping mechanism.

    Shows jaws that can close around the log.
    """

    def __init__(self, x: float = 100.0, y: float = -40.0) -> None:
        """Create a visual clamp.

        Args:
            x: Clamp center x position.
            y: Clamp center y position.
        """
        super().__init__()
        self.setPos(x, y)
        self.setZValue(8)
        self.clamp_state = 0.0  # 0.0 = open, 1.0 = closed

        # Upper jaw
        self.upper_jaw = QGraphicsRectItem(0, -25, 50, 12)
        self.upper_jaw.setPen(QPen(QColor(50, 50, 50), 2))
        self.upper_jaw.setBrush(QBrush(QColor(100, 100, 100)))
        self.upper_jaw.setParentItem(self)

        # Lower jaw
        self.lower_jaw = QGraphicsRectItem(0, 13, 50, 12)
        self.lower_jaw.setPen(QPen(QColor(50, 50, 50), 2))
        self.lower_jaw.setBrush(QBrush(QColor(100, 100, 100)))
        self.lower_jaw.setParentItem(self)

    def set_clamp_state(self, state: float) -> None:
        """Update clamp state (0=open, 1=closed).

        Args:
            state: Clamp state from 0.0 to 1.0.
        """
        self.clamp_state = max(0.0, min(1.0, state))
        # Visual feedback: reduce gap as clamp closes
        gap = 30 - (self.clamp_state * 20)  # Max 30, min 10
        self.upper_jaw.setRect(0, -12 - gap / 2, 50, 12)
        self.lower_jaw.setRect(0, gap / 2, 50, 12)

    def boundingRect(self):
        """Return the bounding rectangle."""
        return self.upper_jaw.boundingRect().united(self.lower_jaw.boundingRect())

    def paint(self, painter, option, widget):
        """Paint method (child items handle rendering)."""
        pass


class VisualSaw(QGraphicsItem):
    """Visual representation of a saw mechanism.

    Shows a circular blade with motion indicators.
    """

    def __init__(self, x: float = 350.0, y: float = 0.0, blade_diameter: float = 60.0) -> None:
        """Create a visual saw.

        Args:
            x: Saw center x position.
            y: Saw center y position.
            blade_diameter: Blade diameter in pixels.
        """
        super().__init__()
        self.setPos(x, y)
        self.setZValue(7)
        self.blade_diameter = blade_diameter
        self.blade_rotation = 0.0

        # Blade (circle)
        self.blade = QGraphicsEllipseItem(-blade_diameter / 2, -blade_diameter / 2, blade_diameter, blade_diameter)
        self.blade.setPen(QPen(QColor(192, 192, 192), 2))  # Silver
        self.blade.setBrush(QBrush(QColor(220, 220, 220)))
        self.blade.setParentItem(self)

        # Blade teeth (simple triangular representations)
        self._draw_blade_teeth()

        # Saw frame/arm
        self.frame = QGraphicsRectItem(-blade_diameter / 2 - 10, -blade_diameter / 2 - 20, blade_diameter + 20, 20)
        self.frame.setPen(QPen(QColor(50, 50, 50), 2))
        self.frame.setBrush(QBrush(QColor(100, 100, 100)))
        self.frame.setParentItem(self)

    def _draw_blade_teeth(self) -> None:
        """Draw simple blade teeth."""
        # Add some circular lines to represent cutting teeth
        for angle in range(0, 360, 45):
            tooth_line = QGraphicsLineItem(
                0, -self.blade_diameter / 2, 0, -self.blade_diameter / 2 - 5
            )
            tooth_line.setPen(QPen(QColor(50, 50, 50), 1))
            tooth_line.setParentItem(self)
            tooth_line.setRotation(angle)

    def update_blade_rotation(self, angle_degrees: float) -> None:
        """Update blade rotation for visual feedback.

        Args:
            angle_degrees: Rotation angle in degrees.
        """
        self.blade_rotation = angle_degrees
        self.blade.setRotation(angle_degrees)

    def boundingRect(self):
        """Return the bounding rectangle."""
        return self.blade.boundingRect().united(self.frame.boundingRect())

    def paint(self, painter, option, widget):
        """Paint method (child items handle rendering)."""
        pass


class VisualCuttingZone(QGraphicsLineItem):
    """Visual indicator for the cutting zone.

    Shows where cuts occur.
    """

    def __init__(
        self,
        x: float = 350.0,
        y: float = -100.0,
        height: float = 200.0,
        color: QColor | None = None,
        z_value: float = 11.0,
    ) -> None:
        """Create a visual cutting zone indicator.

        Args:
            x: Cutting zone x position.
            y: Starting y position.
            height: Height of the cutting zone line.
        """
        super().__init__(x, y, x, y + height)
        self.setPen(QPen(color or QColor(220, 0, 0), 2))
        self.setZValue(z_value)

    def set_cut_position(self, x: float) -> None:
        """Place the marker at a local scene x-coordinate on the log."""
        self.setLine(x, self.line().y1(), x, self.line().y2())


class VisualBreakdownCrossSection(QGraphicsItem):
    """Lightweight renderer for backend-provided breakdown slots."""

    def __init__(self, display_scale: float = 150.0) -> None:
        super().__init__()
        self.display_scale = display_scale
        self.radius = 0.21 * display_scale
        self.slots: tuple[object, ...] = ()
        self.recovered_ids: frozenset[str] = frozenset()
        self.active_id: str | None = None
        self.setZValue(4)
        self.setVisible(False)

    def update_layout(
        self,
        slots: tuple[object, ...],
        diameter: float,
        recovered_ids: frozenset[str],
        active_id: str | None,
    ) -> None:
        """Accept backend geometry/status and schedule a repaint."""
        self.slots = tuple(slots)
        self.radius = max(0.0, diameter / 2.0 * self.display_scale)
        self.recovered_ids = recovered_ids
        self.active_id = active_id
        self.setVisible(bool(self.slots))
        self.update()

    def boundingRect(self) -> QRectF:
        margin = 8.0
        return QRectF(
            -self.radius - margin,
            -self.radius - margin,
            2.0 * (self.radius + margin),
            2.0 * (self.radius + margin),
        )

    def paint(self, painter: QPainter, option, widget) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(70, 70, 70), 2))
        painter.setBrush(QBrush(QColor(220, 222, 225)))
        painter.drawEllipse(QRectF(-self.radius, -self.radius, 2 * self.radius, 2 * self.radius))

        for slot in self.slots:
            slot_id = getattr(slot, "slot_id", "")
            width = getattr(slot, "width", 0.0) * self.display_scale
            thickness = getattr(slot, "thickness", 0.0) * self.display_scale
            offset_x = getattr(slot, "offset_x", 0.0) * self.display_scale
            offset_y = getattr(slot, "offset_y", 0.0) * self.display_scale
            rotation = getattr(slot, "rotation_angle", 0.0)
            if slot_id in self.recovered_ids:
                color = QColor(70, 150, 80)
            elif slot_id == self.active_id:
                color = QColor(230, 170, 45)
            else:
                color = QColor(125, 165, 200)
            painter.save()
            painter.translate(offset_x, offset_y)
            painter.rotate(rotation)
            boundary_pen = QPen(color.darker(130), 1)
            if slot_id not in self.recovered_ids and slot_id != self.active_id:
                boundary_pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(boundary_pen)
            painter.setBrush(QBrush(color if slot_id in self.recovered_ids or slot_id == self.active_id else QColor(125, 165, 200, 90)))
            painter.drawRect(QRectF(-width / 2.0, -thickness / 2.0, width, thickness))
            painter.restore()
