"""Focused GUI tests for Phase G2 longitudinal visualization."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from data import LogGenerator
from models import ProductDefinition
from optimization import CutPlanner, ParallelLongitudinalSawingStrategy
from simulation.actuators import LongitudinalSawActuator
from ui.simulation_view import SimulationView


def make_plan():
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Furniture Plank")
    return log, CutPlanner(
        sawing_strategy=ParallelLongitudinalSawingStrategy()
    ).generate_parallel_breakdown_plan(log, product)


def test_plan_visualization_uses_backend_parallel_cut_offsets() -> None:
    app = QApplication.instance() or QApplication([])
    log, plan = make_plan()
    view = SimulationView()

    view.update_longitudinal_visualization(plan, (), (), None)

    assert len(view.longitudinal_cut_visuals) == len(plan.longitudinal_cuts)
    for cut in plan.longitudinal_cuts:
        visual = view.longitudinal_cut_visuals[cut.sequence]
        assert visual.line().y1() == -cut.cross_section_offset * view.LOG_SCALE
        assert visual.line().x2() == log.length * view.LOG_SCALE
        assert not visual.is_completed
    view.close()
    app.processEvents()


def test_active_progress_and_completed_cuts_follow_backend_actuator() -> None:
    app = QApplication.instance() or QApplication([])
    log, plan = make_plan()
    view = SimulationView()
    actuator = LongitudinalSawActuator(cutting_speed=1.0)
    first_cut = plan.longitudinal_cuts[0]
    actuator.start(first_cut)
    actuator.update(3.0)

    view.update_longitudinal_visualization(plan, (), (), actuator)
    active_visual = view.longitudinal_cut_visuals[first_cut.sequence]
    assert active_visual.is_active
    assert active_visual.progress == 0.5
    assert active_visual.is_completed is False

    actuator.update(3.0)
    view.update_longitudinal_visualization(plan, (first_cut,), (), actuator)
    assert view.longitudinal_cut_visuals[first_cut.sequence].is_completed
    assert view.longitudinal_cut_visuals[first_cut.sequence].progress == 1.0
    assert len(view.longitudinal_cut_visuals) == len(plan.longitudinal_cuts)
    view.close()
    app.processEvents()


def test_repeated_refresh_does_not_duplicate_cut_visuals() -> None:
    app = QApplication.instance() or QApplication([])
    _, plan = make_plan()
    view = SimulationView()

    for _ in range(3):
        view.update_longitudinal_visualization(plan, (), (), None)

    assert len(view.longitudinal_cut_visuals) == len(plan.longitudinal_cuts)
    assert len({id(item) for item in view.longitudinal_cut_visuals.values()}) == len(plan.longitudinal_cuts)
    view.close()
    app.processEvents()


def test_recovered_region_visual_is_created_only_from_backend_recovery() -> None:
    app = QApplication.instance() or QApplication([])
    _, plan = make_plan()
    view = SimulationView()
    recovery = plan.board_recoveries[0]

    view.update_longitudinal_visualization(plan, (), (), None)
    assert view.longitudinal_region_visuals == {}

    view.update_longitudinal_visualization(plan, plan.longitudinal_cuts[:2], (recovery,), None)
    assert list(view.longitudinal_region_visuals) == [recovery.recovery_id]
    region = next(
        item for item in plan.product_regions
        if item.associated_recovery_id == recovery.recovery_id
    )
    visual = view.longitudinal_region_visuals[recovery.recovery_id]
    assert visual.rect().height() == abs(region.right_boundary_offset - region.left_boundary_offset) * view.LOG_SCALE

    view.update_longitudinal_visualization(plan, plan.longitudinal_cuts[:2], (recovery,), None)
    assert len(view.longitudinal_region_visuals) == 1
    view.close()
    app.processEvents()


def test_reset_clears_longitudinal_visuals_and_progress_freezes_without_backend_update() -> None:
    app = QApplication.instance() or QApplication([])
    _, plan = make_plan()
    view = SimulationView()
    actuator = LongitudinalSawActuator(cutting_speed=1.0)
    actuator.start(plan.longitudinal_cuts[0])
    actuator.update(2.0)
    view.update_longitudinal_visualization(plan, (), (), actuator)
    progress = view.longitudinal_cut_visuals[0].progress

    view.update_longitudinal_visualization(plan, (), (), actuator)
    assert view.longitudinal_cut_visuals[0].progress == progress
    view.clear_longitudinal_visualization()
    assert view.longitudinal_cut_visuals == {}
    assert view.longitudinal_region_visuals == {}
    view.close()
    app.processEvents()


def test_longitudinal_saw_traverses_without_moving_the_log() -> None:
    app = QApplication.instance() or QApplication([])
    _, plan = make_plan()
    view = SimulationView()
    actuator = LongitudinalSawActuator(cutting_speed=1.0)
    actuator.start(plan.longitudinal_cuts[0])
    initial_log_x = view.log.pos().x()

    view.update_longitudinal_visualization(plan, (), (), actuator)
    start_x = view.saw.pos().x()
    actuator.update(3.0)
    view.update_longitudinal_visualization(plan, (), (), actuator)
    middle_x = view.saw.pos().x()
    actuator.update(3.0)
    view.update_longitudinal_visualization(plan, (plan.longitudinal_cuts[0],), (), actuator)
    end_x = view.saw.pos().x()

    assert start_x < middle_x < end_x
    assert view.log.pos().x() == initial_log_x
    assert view.longitudinal_cross_section.isVisible()
    view.clear_longitudinal_visualization()
    assert view.saw.pos().x() == view.SAW_X
    view.close()
    app.processEvents()


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE G2 TESTS PASSED")
