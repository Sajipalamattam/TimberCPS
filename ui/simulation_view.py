"""Simulation viewport using QGraphicsScene and QGraphicsView."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen, QTransform
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from ui.log_graphics import VisualTimberLog
from ui.longitudinal_graphics import (
    LongitudinalSceneProjection,
    VisualLongitudinalCut,
    VisualLongitudinalCrossSection,
    VisualLongitudinalRegion,
)
from ui.machine_graphics import (
    VisualClamp,
    VisualConveyor,
    VisualCuttingZone,
    VisualBreakdownCrossSection,
    VisualRotator,
    VisualSaw,
)


class SimulationView(QGraphicsView):
    """Graphical viewport for the timber factory simulation.

    Contains a QGraphicsScene with visual components for:
    - Timber log
    - Conveyor
    - Rotator
    - Clamp
    - Saw
    - Cutting zone

    This is a pure visual layer with no simulation logic.
    """

    LOG_SCALE = 50.0
    SAW_X = 350.0
    INITIAL_LOG_X = 25.0

    def __init__(self) -> None:
        """Initialize the simulation viewport."""
        # Create scene
        self.scene_obj = QGraphicsScene()
        self.scene_obj.setBackgroundBrush(QColor(245, 245, 245))  # Light gray background
        self.scene_obj.setSceneRect(-50, -200, 500, 400)

        # Initialize parent view
        super().__init__(self.scene_obj)

        # Configure view - use simpler approach without RenderHint
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(self.Shape.NoFrame)
        self.setSizePolicy(self.sizePolicy())
        self._initial_view_transform = QTransform(self.transform())
        self._initial_scene_center = self.scene_obj.sceneRect().center()

        # Create visual components
        self._create_components()

    def _create_components(self) -> None:
        """Create all visual machine and log components."""
        # Conveyor belt
        self.conveyor = VisualConveyor(x=0, y=50, length=350)
        self.scene_obj.addItem(self.conveyor)

        # Timber log (initially positioned above conveyor)
        self.log = VisualTimberLog(length=6.0, diameter=0.42, x=25, y=20)
        self.scene_obj.addItem(self.log)

        # Rotator (positioned at the log position)
        self.rotator = VisualRotator(x=100, y=0, diameter=50)
        self.scene_obj.addItem(self.rotator)

        # Clamp (positioned above the log)
        self.clamp = VisualClamp(x=100, y=-60)
        self.scene_obj.addItem(self.clamp)

        # Saw (positioned at the cutting end)
        self.saw = VisualSaw(x=350, y=0, blade_diameter=60)
        self.scene_obj.addItem(self.saw)

        # Cutting zone indicator
        self.cutting_zone = VisualCuttingZone(x=0, y=-100, height=200)
        self.cutting_zone.setParentItem(self.log)
        self.cutting_zone.setVisible(False)
        self.completed_cut_markers: dict[int, VisualCuttingZone] = {}
        self.breakdown_planned_markers: dict[int, VisualCuttingZone] = {}
        self.breakdown_cross_section = VisualBreakdownCrossSection()
        self.breakdown_cross_section.setPos(440, -105)
        self.scene_obj.addItem(self.breakdown_cross_section)
        self.longitudinal_projection = LongitudinalSceneProjection(self.LOG_SCALE)
        self.longitudinal_cut_visuals: dict[int, VisualLongitudinalCut] = {}
        self.longitudinal_region_visuals: dict[str, VisualLongitudinalRegion] = {}
        self.longitudinal_cross_section = VisualLongitudinalCrossSection(self.longitudinal_projection)
        self.longitudinal_cross_section.setPos(440, -105)
        self.scene_obj.addItem(self.longitudinal_cross_section)

    def update_log_position(
        self,
        log_position: float,
        y: float,
        cut_position: float | None = None,
    ) -> None:
        """Update the visual position of the log.

        Args:
            log_position: Physical whole-log translation in meters.
            y: New y coordinate in scene space.
            cut_position: Selected backend cut position in meters, if available.
        """
        if self.log:
            x = self.INITIAL_LOG_X + log_position * self.LOG_SCALE
            if cut_position is None:
                self.cutting_zone.setVisible(False)
            else:
                self.cutting_zone.set_cut_position(cut_position * self.LOG_SCALE)
                self.cutting_zone.setVisible(True)
            self.log.update_position(x, y)

    def update_completed_cut_markers(
        self,
        cut_history: list[object],
        marker_color: QColor | None = None,
    ) -> None:
        """Reconcile persistent markers with completed backend cut events."""
        completed_numbers: set[int] = set()
        for cut_event in cut_history:
            cut_number = getattr(cut_event, "cut_number", None)
            cut_position = getattr(cut_event, "cut_plane_position", None)
            if cut_number is None or cut_position is None:
                continue
            completed_numbers.add(cut_number)
            marker = self.completed_cut_markers.get(cut_number)
            if marker is None:
                marker = VisualCuttingZone(
                    x=0,
                    y=-100,
                    height=200,
                    color=QColor(0, 120, 215),
                    z_value=1,
                )
                marker.setParentItem(self.log)
                self.completed_cut_markers[cut_number] = marker
            marker.set_cut_position(cut_position * self.LOG_SCALE)
            if marker_color is not None:
                marker.setPen(QPen(marker_color, 1.5))
            marker.setVisible(True)

        for cut_number in set(self.completed_cut_markers) - completed_numbers:
            marker = self.completed_cut_markers.pop(cut_number)
            marker.setParentItem(None)
            self.scene_obj.removeItem(marker)

    def clear_completed_cut_markers(self) -> None:
        """Remove all persistent completed-cut markers from the scene."""
        self.update_completed_cut_markers([])

    def update_breakdown_cut_visualization(
        self,
        plan: object | None,
        active_cut_position: float | None,
    ) -> None:
        """Render only pending Multi Board cut positions not shown as active."""
        pending: dict[int, float] = {}
        if plan is not None:
            sequence = int(getattr(plan, "current_sequence", 0))
            for cut in tuple(getattr(plan, "breakdown_cuts", ()))[sequence:]:
                cut_sequence = getattr(cut, "sequence", None)
                cut_position = getattr(cut, "cut_position", None)
                if cut_sequence is None or cut_position is None:
                    continue
                if active_cut_position is not None and abs(cut_position - active_cut_position) <= 1e-9:
                    continue
                pending[int(cut_sequence)] = float(cut_position)

        for sequence, cut_position in pending.items():
            marker = self.breakdown_planned_markers.get(sequence)
            if marker is None:
                marker = VisualCuttingZone(
                    x=0,
                    y=-100,
                    height=200,
                    color=QColor(80, 145, 205, 130),
                    z_value=2,
                )
                marker.setParentItem(self.log)
                marker.setPen(QPen(QColor(80, 145, 205, 130), 1.5, Qt.PenStyle.DashLine))
                self.breakdown_planned_markers[sequence] = marker
            marker.set_cut_position(cut_position * self.LOG_SCALE)
            marker.setVisible(True)

        for sequence in set(self.breakdown_planned_markers) - set(pending):
            marker = self.breakdown_planned_markers.pop(sequence)
            marker.setParentItem(None)
            self.scene_obj.removeItem(marker)

    def clear_breakdown_cut_visualization(self) -> None:
        """Remove pending Multi Board markers without affecting axial history."""
        self.update_breakdown_cut_visualization(None, None)

    def update_breakdown_visualization(
        self,
        plan: object | None,
        recovered_products: tuple[object, ...],
        log_diameter: float,
    ) -> None:
        """Render backend-provided breakdown slots and recovery status."""
        slots_by_id: dict[str, object] = {}
        if plan is not None:
            for recovery in getattr(plan, "board_recoveries", ()):
                slot = getattr(recovery, "cross_section_slot", None)
                if slot is not None:
                    slots_by_id[getattr(slot, "slot_id", "")] = slot
        for recovery in recovered_products:
            slot = getattr(recovery, "cross_section_slot", None)
            if slot is not None:
                slots_by_id[getattr(slot, "slot_id", "")] = slot

        active_id = None
        if plan is not None:
            current_cut = plan.next_cut()
            active_id = getattr(current_cut, "board_recovery_id", None) if current_cut else None
        recovered_ids = frozenset(
            getattr(getattr(recovery, "cross_section_slot", None), "slot_id", "")
            for recovery in recovered_products
        )
        self.breakdown_cross_section.update_layout(
            tuple(slots_by_id.values()),
            log_diameter,
            recovered_ids,
            active_id,
        )

    def update_longitudinal_visualization(
        self,
        plan: object | None,
        completed_cuts: tuple[object, ...],
        recovered_products: tuple[object, ...],
        actuator: object | None = None,
    ) -> None:
        """Render backend-provided longitudinal cuts and completed regions."""
        if plan is None:
            self.clear_longitudinal_visualization()
            return

        cuts = tuple(getattr(plan, "longitudinal_cuts", ()))
        completed_sequences = {
            getattr(cut, "sequence", None) for cut in completed_cuts
        }
        active_cut = actuator.get_current_cut() if actuator is not None else None
        actuator_active = actuator is not None and actuator.is_active()
        active_sequence = getattr(active_cut, "sequence", None) if actuator_active else None
        progress = actuator.get_progress() if actuator is not None else 0.0
        log_length = self.log.log_length

        if actuator is not None and (actuator.is_active() or actuator.is_completed()):
            self.saw.setPos(
                self.INITIAL_LOG_X + actuator.get_position() * self.LOG_SCALE,
                self.saw.pos().y(),
            )

        for cut in cuts:
            sequence = getattr(cut, "sequence", None)
            if sequence is None:
                continue
            visual = self.longitudinal_cut_visuals.get(sequence)
            if visual is None:
                visual = VisualLongitudinalCut(self.longitudinal_projection)
                visual.setParentItem(self.log)
                self.longitudinal_cut_visuals[sequence] = visual
            visual.update_from_backend(
                cut,
                log_length,
                sequence in completed_sequences,
                sequence == active_sequence,
                progress if sequence == active_sequence else 0.0,
            )

        planned_sequences = {
            getattr(cut, "sequence", None) for cut in cuts
        }
        for sequence in set(self.longitudinal_cut_visuals) - planned_sequences:
            visual = self.longitudinal_cut_visuals.pop(sequence)
            visual.setParentItem(None)

        regions_by_recovery = {
            getattr(region, "associated_recovery_id", None): region
            for region in getattr(plan, "product_regions", ())
            if getattr(region, "associated_recovery_id", None) is not None
        }
        visible_recovery_ids: set[str] = set()
        for recovery in recovered_products:
            recovery_id = getattr(recovery, "recovery_id", None)
            region = regions_by_recovery.get(recovery_id)
            if recovery_id is None or region is None:
                continue
            visual = self.longitudinal_region_visuals.get(recovery_id)
            if visual is None:
                visual = VisualLongitudinalRegion(self.longitudinal_projection)
                visual.setParentItem(self.log)
                self.longitudinal_region_visuals[recovery_id] = visual
            visual.update_from_backend(region, log_length, recovery_id)
            visible_recovery_ids.add(recovery_id)

        for recovery_id in set(self.longitudinal_region_visuals) - visible_recovery_ids:
            visual = self.longitudinal_region_visuals.pop(recovery_id)
            visual.setParentItem(None)

        self.longitudinal_cross_section.update_from_backend(
            cuts,
            frozenset(completed_sequences),
            float(getattr(self.log, "log_diameter", 0.42)) / 2.0,
        )

    def clear_longitudinal_visualization(self) -> None:
        """Remove all longitudinal plan, cut, and recovery visuals."""
        for visual in self.longitudinal_cut_visuals.values():
            visual.setParentItem(None)
        for visual in self.longitudinal_region_visuals.values():
            visual.setParentItem(None)
        self.longitudinal_cut_visuals.clear()
        self.longitudinal_region_visuals.clear()
        self.longitudinal_cross_section.setVisible(False)
        self.saw.setPos(self.SAW_X, self.saw.pos().y())

    def update_log_rotation(self, angle_degrees: float) -> None:
        """Update the visual rotation of the log.

        Args:
            angle_degrees: Rotation angle in degrees.
        """
        if self.log:
            self.log.update_rotation(angle_degrees)
            # Also update rotator visual
            if self.rotator:
                self.rotator.update_rotation(angle_degrees)

    def update_clamp_state(self, state: float) -> None:
        """Update the clamp visual state.

        Args:
            state: Clamp state from 0.0 (open) to 1.0 (closed).
        """
        if self.clamp:
            self.clamp.set_clamp_state(state)

    def update_saw_rotation(self, angle_degrees: float) -> None:
        """Update the saw blade rotation.

        Args:
            angle_degrees: Rotation angle in degrees.
        """
        if self.saw:
            self.saw.update_blade_rotation(angle_degrees)

    def reset_view(self) -> None:
        """Reset the view to initial state."""
        self.setTransform(QTransform(self._initial_view_transform))
        self.centerOn(self._initial_scene_center)
