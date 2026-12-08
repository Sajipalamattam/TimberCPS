"""Focused tests for Phase F DigitalTwin longitudinal state."""

from __future__ import annotations

from copy import deepcopy

import pytest

from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import CutPlanner, OptimizationEngine, ParallelLongitudinalSawingStrategy
from simulation.simulation_engine import SimulationEngine


def make_log() -> TimberLog:
    return TimberLog("phase-f", "pine", 6.0, 0.42, 1.0)


def make_plan(log: TimberLog):
    return CutPlanner(
        sawing_strategy=ParallelLongitudinalSawingStrategy()
    ).generate_parallel_breakdown_plan(
        log,
        ProductDefinition.get_product("Furniture Plank"),
    )


def make_engine(log: TimberLog | None = None) -> SimulationEngine:
    source_log = log or make_log()
    product = ProductDefinition.get_product("Furniture Plank")
    return SimulationEngine(
        digital_twin=DigitalTwin(current_log=source_log, selected_product=product),
        optimizer=OptimizationEngine(),
        timber_log=source_log,
        product=product,
    )


def test_plan_registration_is_separate_from_axial_state() -> None:
    log = make_log()
    product = ProductDefinition.get_product("Furniture Plank")
    twin = DigitalTwin(current_log=log, selected_product=product)
    before = deepcopy(log)
    plan = make_plan(log)

    twin.register_parallel_breakdown_plan(plan)

    assert twin.get_active_parallel_breakdown_plan() == plan
    assert twin.longitudinal_status == "active"
    assert twin.get_longitudinal_completed_cuts() == ()
    assert twin.get_longitudinal_material_state().initial_volume == log.initial_volume
    assert log.snapshot() == before.snapshot()
    assert log.cut_history == []


def test_engine_completion_is_reflected_without_second_commit() -> None:
    log = make_log()
    engine = make_engine(log)
    plan = make_plan(log)
    engine.execute_parallel_breakdown(plan)

    engine.update(6.0)
    twin = engine.digital_twin
    assert len(twin.get_longitudinal_completed_cuts()) == 1
    assert len(twin.longitudinal_accounting_results) == 1
    assert twin.get_longitudinal_material_state() == engine.get_longitudinal_material_state()
    assert twin.get_longitudinal_material_state().committed_total_removed_volume > 0.0
    assert twin.get_longitudinal_material_state().committed_waste_volume > 0.0
    assert twin.cuts_completed == 0
    assert log.cut_history == []

    for _ in plan.longitudinal_cuts[1:]:
        engine.update(6.0)
    committed_results = twin.get_state_snapshot()["longitudinal_accounting_results"]
    engine.update(100.0)
    assert twin.get_state_snapshot()["longitudinal_accounting_results"] == committed_results


def test_duplicate_longitudinal_registration_is_rejected() -> None:
    log = make_log()
    engine = make_engine(log)
    plan = make_plan(log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)

    twin = engine.digital_twin
    result = engine.get_longitudinal_material_state().committed_transactions[0]
    cut = result.cut
    committed_state = engine.get_longitudinal_material_state()
    completed_plan = engine.get_parallel_breakdown_plan()

    with pytest.raises(ValueError, match="already been registered"):
        twin.register_longitudinal_cut(cut, result, committed_state, completed_plan)


def test_completed_regions_publish_recoveries_without_duplicate_accounting() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    for _ in plan.longitudinal_cuts:
        engine.update(6.0)

    twin = engine.digital_twin
    recoveries = twin.get_longitudinal_recoveries()
    assert [item.recovery_id for item in recoveries] == [
        item.recovery_id for item in plan.board_recoveries
    ]
    assert len({item.recovery_id for item in recoveries}) == len(recoveries)
    assert twin.longitudinal_status == "completed"
    assert len(twin.get_longitudinal_completed_cuts()) == len(plan.longitudinal_cuts)
    assert twin.get_active_parallel_breakdown_plan().current_sequence == len(plan.longitudinal_cuts)
    assert twin.longitudinal_conservation_valid()
    assert twin.get_longitudinal_material_state().committed_product_volume == 0.0


def test_stop_preserves_completed_cuts_and_marks_plan_stopped() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)
    engine.update(2.0)
    engine.stop()

    twin = engine.digital_twin
    assert len(twin.get_longitudinal_completed_cuts()) == 1
    assert twin.longitudinal_status == "stopped"
    assert twin.get_longitudinal_material_state().conservation_balanced()


def test_reset_clears_longitudinal_state_but_preserves_axial_reset_contract() -> None:
    engine = make_engine()
    engine.execute_parallel_breakdown(make_plan(engine._configured_log))
    engine.update(2.0)
    engine.reset()

    twin = engine.digital_twin
    assert twin.get_active_parallel_breakdown_plan() is None
    assert twin.get_longitudinal_material_state() is None
    assert twin.get_longitudinal_completed_cuts() == ()
    assert twin.get_longitudinal_recoveries() == ()
    assert twin.longitudinal_status == "idle"
    assert twin.cuts_completed == 0
    assert twin.current_log is not None
    assert twin.current_log.cut_history == []


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE F TESTS PASSED")
