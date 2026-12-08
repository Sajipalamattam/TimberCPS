"""Focused headless GUI tests for Phase 5G breakdown visualization."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from models import BoardRecovery, BreakdownCut, BreakdownPlan, CrossSectionSlot, ProductDefinition, TimberLog
from simulation import ProcessingState
from optimization import SawingStrategyType
from ui.main_window import MainWindow


def make_window() -> MainWindow:
    """Create a window using existing selectors and baseline inputs."""
    return MainWindow(
        TimberLog("gui-breakdown", "pine", 6.0, 0.42, 1.0),
        ProductDefinition.get_product("Construction Timber"),
    )


def make_plan() -> BreakdownPlan:
    """Create a small backend-shaped active plan fixture."""
    slot = CrossSectionSlot("slot-0", 0.0, 0.0, 0.18, 0.04)
    recovery = BoardRecovery(
        recovery_id="breakdown-board-0",
        sequence=0,
        product_type="Furniture Plank",
        source_interval_start=0.0,
        source_interval_end=1.2,
        product_length=1.2,
        product_width=0.18,
        product_thickness=0.04,
        cross_section_slot=slot,
        usable_volume=0.01,
        defect_loss_volume=0.0,
    )
    cut = BreakdownCut(
        sequence=0,
        cut_position=0.6,
        cut_width=1.2,
        source_interval_start=0.0,
        source_interval_end=1.2,
        board_recovery_id=recovery.recovery_id,
        rotation_angle=0.0,
    )
    return BreakdownPlan(
        strategy_type=SawingStrategyType.MULTI_BOARD_BREAKDOWN.value,
        product_type="Furniture Plank",
        board_recoveries=(recovery,),
        breakdown_cuts=(cut,),
    )


def make_multiboard_window() -> MainWindow:
    """Create a fast test-only Multi Board Breakdown GUI session."""
    window = make_window()
    engine = window.get_controller().engine
    engine.conveyor.speed = 10.0
    engine.rotator.rotation_speed = 360.0
    engine.saw.movement_speed = 10.0
    engine.saw.cutting_time = 0.2
    assert window.get_controller().start(
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.MULTI_BOARD_BREAKDOWN,
    )
    return window


def advance_until(window: MainWindow, predicate, limit: int = 500) -> None:
    """Advance the existing controller update path until a predicate is true."""
    controller = window.get_controller()
    for _ in range(limit):
        if predicate():
            return
        controller.update(0.1)
    raise AssertionError("GUI breakdown lifecycle did not reach the requested state")


def test_breakdown_visualization_reads_twin_state_only() -> None:
    """Active plans and recovered products are displayed without GUI invention."""
    app = QApplication.instance() or QApplication([])
    window = make_window()
    controller = window.get_controller()
    twin = controller.get_digital_twin()
    plan = make_plan()
    twin.publish_active_breakdown_plan(plan)
    twin.publish_recovered_product(plan.board_recoveries[0])
    source_plan = twin.get_active_breakdown_plan()

    window._on_simulation_update(controller.get_status())

    assert window.dashboard.label_breakdown_strategy.text().endswith("MULTI_BOARD_BREAKDOWN")
    assert "0 / 1 cuts" in window.dashboard.label_breakdown_progress.text()
    assert "breakdown-board-0" in window.dashboard.label_breakdown_products.text()
    assert window.simulation_view.breakdown_cross_section.isVisible()
    assert len(window.simulation_view.breakdown_cross_section.slots) == 1
    assert twin.get_active_breakdown_plan() == source_plan

    twin.publish_active_breakdown_plan(None)
    window._on_simulation_update(controller.get_status())
    assert "Status: Completed" in window.dashboard.label_breakdown_status.text()
    assert "breakdown-board-0" in window.dashboard.label_breakdown_products.text()

    controller.reset()
    window._on_simulation_update(controller.get_status())
    assert window.dashboard.label_breakdown_status.text() == "Status: Idle"
    assert window.dashboard.label_breakdown_products.text() == "Recovered Products: None"
    assert not window.simulation_view.breakdown_cross_section.isVisible()
    window.close()
    app.processEvents()


def test_existing_selectors_and_standard_default_remain_available() -> None:
    """Phase 5G does not add or alter the existing selection controls."""
    app = QApplication.instance() or QApplication([])
    window = make_window()
    assert window.product_selector.currentData() == "Construction Timber"
    assert window.strategy_selector.currentData() is SawingStrategyType.STANDARD_CROSSCUT
    assert window.strategy_selector.findData(SawingStrategyType.MULTI_BOARD_BREAKDOWN) >= 0
    window.close()
    app.processEvents()


def test_multiboard_cut_visuals_distinguish_pending_and_active_cuts() -> None:
    app = QApplication.instance() or QApplication([])
    window = make_multiboard_window()
    controller = window.get_controller()
    twin = controller.get_digital_twin()

    for _ in range(20):
        controller.update(0.1)
        plan = twin.get_active_breakdown_plan()
        if plan is not None and controller.get_current_cut_plan() is not None:
            break

    plan = twin.get_active_breakdown_plan()
    active = controller.get_current_cut_plan().selected_cut.cut_position
    window.simulation_view.update_breakdown_cut_visualization(plan, active)

    pending_sequences = {
        cut.sequence
        for cut in plan.breakdown_cuts[plan.current_sequence:]
        if abs(cut.cut_position - active) > 1e-9
    }
    assert set(window.simulation_view.breakdown_planned_markers) == pending_sequences
    assert all(
        window.simulation_view.breakdown_planned_markers[sequence].pen().style()
        == Qt.PenStyle.DashLine
        for sequence in pending_sequences
    )
    assert window.dashboard.label_breakdown_legend.text()
    window.close()
    app.processEvents()


def test_multiboard_pause_resume_freezes_and_continues_execution() -> None:
    """Pause freezes breakdown progress and resume continues from the same cut."""
    app = QApplication.instance() or QApplication([])
    window = make_multiboard_window()
    controller = window.get_controller()
    twin = controller.get_digital_twin()
    advance_until(window, lambda: twin.get_active_breakdown_plan() is not None)
    plan = twin.get_active_breakdown_plan()
    sequence = plan.current_sequence
    cuts = twin.cuts_completed
    controller.pause()
    for _ in range(5):
        controller.update(0.1)
    assert twin.get_active_breakdown_plan().current_sequence == sequence
    assert twin.cuts_completed == cuts
    assert len(twin.get_recovered_products()) == cuts

    controller.resume()
    advance_until(window, lambda: twin.cuts_completed > cuts)
    assert twin.get_active_breakdown_plan() is not None
    assert twin.cuts_completed == len(twin.get_recovered_products())
    window.close()
    app.processEvents()


def test_multiboard_reset_clears_gui_breakdown_state() -> None:
    """Reset clears active plan, recovered products, and displayed progress."""
    app = QApplication.instance() or QApplication([])
    window = make_multiboard_window()
    controller = window.get_controller()
    twin = controller.get_digital_twin()
    advance_until(window, lambda: twin.cuts_completed > 0)
    controller.reset()
    window._on_simulation_update(controller.get_status())
    assert twin.get_active_breakdown_plan() is None
    assert twin.get_recovered_products() == ()
    assert window.dashboard.label_breakdown_status.text() == "Status: Idle"
    assert window.dashboard.label_breakdown_products.text() == "Recovered Products: None"
    assert not window.simulation_view.breakdown_cross_section.isVisible()
    window.close()
    app.processEvents()


def test_multiboard_stop_clears_active_plan_preserves_committed_history() -> None:
    """Stop clears active planning state without erasing committed recoveries."""
    app = QApplication.instance() or QApplication([])
    window = make_multiboard_window()
    controller = window.get_controller()
    twin = controller.get_digital_twin()
    advance_until(window, lambda: twin.get_active_breakdown_plan() is not None)
    advance_until(window, lambda: twin.cuts_completed > 0)
    recovered_before_stop = len(twin.get_recovered_products())
    cuts_before_stop = twin.cuts_completed
    assert controller.stop()
    assert twin.get_active_breakdown_plan() is None
    assert len(twin.get_recovered_products()) == recovered_before_stop
    assert twin.cuts_completed == cuts_before_stop
    window.close()
    app.processEvents()


if __name__ == "__main__":
    test_breakdown_visualization_reads_twin_state_only()
    test_existing_selectors_and_standard_default_remain_available()
    test_multiboard_pause_resume_freezes_and_continues_execution()
    test_multiboard_reset_clears_gui_breakdown_state()
    test_multiboard_stop_clears_active_plan_preserves_committed_history()
    print("GUI BREAKDOWN VISUALIZATION TEST PASSED")
