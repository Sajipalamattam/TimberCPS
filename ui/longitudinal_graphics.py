"""2D presentation items for backend-provided longitudinal breakdown geometry."""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPen, QPainter
from PySide6.QtWidgets import QGraphicsItem, QGraphicsLineItem, QGraphicsRectItem


class LongitudinalSceneProjection:
    """Project cross-section offsets into the existing log side-view coordinates."""

    def __init__(self, display_scale: float = 50.0) -> None:
        self.display_scale = display_scale

    def offset_to_log_y(self, offset: float) -> float:
        """Map cross-section offset to the log's local scene y-axis."""
        return -offset * self.display_scale

    def region_rect(self, left_offset: float, right_offset: float, log_length: float) -> QRectF:
        """Return a full-length side-view band for a backend region."""
        top = self.offset_to_log_y(right_offset)
        height = abs(right_offset - left_offset) * self.display_scale
        return QRectF(0.0, top, log_length * self.display_scale, height)


class VisualLongitudinalCut(QGraphicsLineItem):
    """One planned/full-length longitudinal plane projected onto the log."""

    def __init__(self, projection: LongitudinalSceneProjection) -> None:
        super().__init__()
        self.projection = projection
        self.sequence: int | None = None
        self.is_completed = False
        self.is_active = False
        self.progress = 0.0
        self.setZValue(12)
        self.setParentItem(None)

    def update_from_backend(self, cut: object, log_length: float, completed: bool, active: bool, progress: float) -> None:
        """Update geometry and styling from one backend LongitudinalCut."""
        self.sequence = getattr(cut, "sequence", None)
        offset = float(getattr(cut, "cross_section_offset", 0.0))
        angle = float(getattr(cut, "cross_section_angle", 0.0))
        self.is_completed = completed
        self.is_active = active
        self.progress = max(0.0, min(1.0, float(progress))) if active else (1.0 if completed else 0.0)
        y = self.projection.offset_to_log_y(offset)
        self.setLine(0.0, y, log_length * self.projection.display_scale, y)
        self.setRotation(-angle)
        if active:
            pen = QPen(QColor(230, 170, 45), 4)
        elif completed:
            pen = QPen(QColor(35, 120, 210), 3)
        else:
            pen = QPen(QColor(120, 120, 120), 2)
            pen.setDashPattern([6.0, 4.0])
        self.setPen(pen)
        self.setVisible(True)


class VisualLongitudinalRegion(QGraphicsRectItem):
    """Recovered product region projected as a full-length side-view band."""

    def __init__(self, projection: LongitudinalSceneProjection) -> None:
        super().__init__()
        self.projection = projection
        self.recovery_id: str | None = None
        self.setZValue(11)
        self.setBrush(QColor(70, 150, 80, 75))
        self.setPen(QPen(QColor(50, 120, 60), 1))
        self.setParentItem(None)

    def update_from_backend(self, region: object, log_length: float, recovery_id: str) -> None:
        """Update the recovered region from backend boundary offsets."""
        self.recovery_id = recovery_id
        left = float(getattr(region, "left_boundary_offset", 0.0))
        right = float(getattr(region, "right_boundary_offset", 0.0))
        angle = float(getattr(region, "rotation_angle", 0.0))
        self.setRect(self.projection.region_rect(left, right, log_length))
        self.setRotation(-angle)
        self.setVisible(True)


class VisualLongitudinalCrossSection(QGraphicsItem):
    """Small 2D end-view inset using backend cut offsets and chord lengths."""

    def __init__(self, projection: LongitudinalSceneProjection) -> None:
        super().__init__()
        self.projection = projection
        self.radius = 0.0
        self.cuts: tuple[object, ...] = ()
        self.completed_sequences: frozenset[int] = frozenset()
        self.setZValue(13)
        self.setVisible(False)

    def update_from_backend(
        self,
        cuts: tuple[object, ...],
        completed_sequences: frozenset[int],
        radius: float,
    ) -> None:
        """Update the inset without deriving new planning geometry."""
        self.cuts = cuts
        self.completed_sequences = completed_sequences
        self.radius = radius * self.projection.display_scale
        self.setVisible(bool(cuts))
        self.update()

    def boundingRect(self) -> QRectF:
        margin = 10.0
        return QRectF(
            -self.radius - margin,
            -self.radius - margin,
            2.0 * (self.radius + margin),
            2.0 * (self.radius + margin),
        )

    def paint(self, painter: QPainter, option, widget) -> None:
        painter.setPen(QPen(QColor(70, 70, 70), 2))
        painter.setBrush(QColor(245, 245, 245))
        painter.drawEllipse(QRectF(-self.radius, -self.radius, 2.0 * self.radius, 2.0 * self.radius))
        for cut in self.cuts:
            offset = float(getattr(cut, "cross_section_offset", 0.0))
            chord = float(getattr(cut, "chord_length", 0.0)) * self.projection.display_scale
            sequence = getattr(cut, "sequence", None)
            angle = float(getattr(cut, "cross_section_angle", 0.0))
            color = QColor(35, 120, 210) if sequence in self.completed_sequences else QColor(230, 170, 45)
            painter.save()
            painter.rotate(angle)
            painter.setPen(QPen(color, 3))
            y = -offset * self.projection.display_scale
            painter.drawLine(-chord / 2.0, y, chord / 2.0, y)
            painter.restore()
