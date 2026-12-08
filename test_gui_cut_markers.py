"""Focused GUI regression tests for persistent completed-cut markers."""

from __future__ import annotations

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from data import LogGenerator
from models import CutEvent
from models import ProductDefinition
from simulation import ProcessingState
from ui.main_window import MainWindow
from ui.simulation_view import SimulationView


def make_cut_event(cut_number: int, cut_position: float) -> CutEvent:
    """Create a valid completed cut event for the visual test."""
    return CutEvent(
        cut_number=cut_number,
        cut_position=cut_position,
        cut_width=0.05,
        rotation_angle=0.0,
        usable_volume=0.01,
        waste_volume=0.01,
        timestamp=float(cut_number),
    )


def test_completed_cut_markers() -> None:
    """Completed history creates stable, log-attached markers and resets cleanly."""
    app = QApplication.instance() or QApplication([])
    view = SimulationView()
    events = [make_cut_event(number, number * 0.1) for number in range(1, 4)]

    view.update_completed_cut_markers([])
    assert len(view.completed_cut_markers) == 0

    view.update_completed_cut_markers(events[:1])
    assert len(view.completed_cut_markers) == 1

    view.update_completed_cut_markers(events)
    assert len(view.completed_cut_markers) == 3
    view.update_completed_cut_markers(events)
    assert len(view.completed_cut_markers) == 3
    assert all(marker.parentItem() is view.log for marker in view.completed_cut_markers.values())

    view.update_log_position(0.0, 20.0, 0.1)
    marker = view.completed_cut_markers[1]
    initial_marker_x = marker.mapToScene(QPointF(5.0, 0.0)).x()
    view.update_log_position(0.2, 20.0, 0.1)
    assert marker.mapToScene(QPointF(5.0, 0.0)).x() != initial_marker_x

    view.clear_completed_cut_markers()
    assert len(view.completed_cut_markers) == 0
    app.processEvents()


def test_physical_log_position_sequence() -> None:
    """Verify first-cut alignment and reverse movement through the real GUI path."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow(
        LogGenerator().generate_deterministic_logs()[0],
        ProductDefinition.get_product("Firewood"),
    )
    view = window.simulation_view
    controller = window.controller

    assert view.log.pos().x() == 25.0
    assert controller.start()
    for _ in range(3):
        controller.update(0.1)

    first_cut = controller.get_current_cut_plan().selected_cut.cut_position
    assert first_cut == 0.09
    assert controller.engine.conveyor.current_log_position == 0.0
    assert abs(controller.engine.conveyor.target_log_position - 6.41) < 1e-9
    assert view.log.pos().x() == 25.0

    controller.update(0.05)
    assert abs(controller.engine.conveyor.current_position - 0.025) < 1e-9
    assert abs(controller.engine.conveyor.current_log_position - 0.025) < 1e-9
    assert abs(view.log.pos().x() - 26.25) < 1e-9
    assert controller.engine.conveyor.is_moving()
    while controller.get_current_state() != ProcessingState.CUTTING:
        controller.update(0.05)
    assert abs(view.log.pos().x() - 345.5) < 1e-9

    while controller.get_current_cut_plan().selected_cut.cut_position == first_cut:
        controller.update(0.1)
    next_cut = controller.get_current_cut_plan().selected_cut.cut_position
    assert next_cut == 0.29
    assert controller.engine.conveyor.target_log_position < 6.41
    while controller.get_current_state() != ProcessingState.CUTTING:
        controller.update(0.1)
    assert abs(controller.engine.conveyor.current_log_position - 6.21) < 1e-9
    assert view.log.pos().x() < 345.5

    controller.reset()
    assert controller.engine.digital_twin.log_position == 0.0
    assert view.log.pos().x() == 25.0
    assert not view.cutting_zone.isVisible()
    window.close()
    app.processEvents()


if __name__ == "__main__":
    test_completed_cut_markers()
    test_physical_log_position_sequence()
    print("GUI CUT MARKER TEST PASSED")
