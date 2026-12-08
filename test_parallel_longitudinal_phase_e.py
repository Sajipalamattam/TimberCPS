"""Focused tests for Phase E longitudinal runtime integration."""

from __future__ import annotations

from copy import deepcopy

import pytest

from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import (
    CutPlanner,
    ParallelLongitudinalSawingStrategy,
)
from simulation.actuators import LongitudinalSawState
from simulation.simulation_engine import SimulationEngine
from optimization import OptimizationEngine


def make_log() -> TimberLog:
    return TimberLog("phase-e", "pine", 6.0, 0.42, 1.0)


def make_engine(log: TimberLog | None = None) -> SimulationEngine:
    source_log = log or make_log()
    return SimulationEngine(
        digital_twin=DigitalTwin(),
        optimizer=OptimizationEngine(),
        timber_log=source_log,
        product=ProductDefinition.get_product("Furniture Plank"),
    )


def make_plan(log: TimberLog | None = None):
    source_log = log or make_log()
    return CutPlanner(
        sawing_strategy=ParallelLongitudinalSawingStrategy()
    ).generate_parallel_breakdown_plan(
        source_log,
        ProductDefinition.get_product("Furniture Plank"),
    )


def advance_one_cut(engine: SimulationEngine) -> None:
    """Advance exactly one default-speed full-log cut to completion."""
    engine.update(6.0)


def test_execute_valid_plan_starts_explicit_longitudinal_path() -> None:
    engine = make_engine()
    plan = make_plan()

    assert engine.execute_parallel_breakdown(plan)
    assert engine.is_parallel_breakdown_active()
    assert not engine.is_parallel_breakdown_complete()
    assert engine.get_active_longitudinal_cut() == plan.longitudinal_cuts[0]
    assert engine.get_longitudinal_saw().get_state() is LongitudinalSawState.TRAVERSING
    assert engine.get_longitudinal_material_state().committed_transactions == ()


def test_cuts_execute_sequentially_and_commit_only_after_completion() -> None:
    engine = make_engine()
    plan = make_plan()
    engine.execute_parallel_breakdown(plan)

    engine.update(5.0)
    state_before = engine.get_longitudinal_material_state()
    assert state_before.committed_transactions == ()
    assert engine.get_active_longitudinal_cut() == plan.longitudinal_cuts[0]

    engine.update(1.0)
    state_after = engine.get_longitudinal_material_state()
    assert len(state_after.committed_transactions) == 1
    assert engine.get_active_longitudinal_cut() == plan.longitudinal_cuts[1]
    assert engine.is_parallel_breakdown_active()


def test_completion_is_exactly_once_and_conservation_holds() -> None:
    engine = make_engine()
    plan = make_plan()
    engine.execute_parallel_breakdown(plan)

    for _ in plan.longitudinal_cuts:
        advance_one_cut(engine)

    state = engine.get_longitudinal_material_state()
    assert engine.is_parallel_breakdown_complete()
    assert not engine.is_parallel_breakdown_active()
    assert len(state.committed_transactions) == len(plan.longitudinal_cuts)
    assert state.conservation_balanced()
    snapshot = state

    engine.update(100.0)
    assert engine.get_longitudinal_material_state() == snapshot
    assert len(engine.get_longitudinal_material_state().committed_transactions) == len(plan.longitudinal_cuts)


def test_pause_and_resume_freeze_longitudinal_progress() -> None:
    engine = make_engine()
    engine.execute_parallel_breakdown(make_plan())
    engine.update(2.0)
    actuator = engine.get_longitudinal_saw()
    progress = actuator.get_progress()
    remaining = engine.get_longitudinal_material_state().remaining_volume

    engine.pause()
    engine.update(10.0)
    assert actuator.get_progress() == pytest.approx(progress)
    assert engine.get_longitudinal_material_state().remaining_volume == pytest.approx(remaining)

    engine.resume()
    engine.update(4.0)
    assert len(engine.get_longitudinal_material_state().committed_transactions) == 1


def test_stop_discards_incomplete_cut_without_accounting() -> None:
    engine = make_engine()
    engine.execute_parallel_breakdown(make_plan())
    engine.update(2.0)
    engine.stop()

    assert not engine.is_parallel_breakdown_active()
    assert not engine.is_parallel_breakdown_complete()
    assert engine.get_parallel_breakdown_plan() is None
    assert engine.get_longitudinal_saw().get_state() is LongitudinalSawState.IDLE
    assert engine.get_longitudinal_material_state().committed_transactions == ()


def test_reset_clears_longitudinal_state_and_allows_new_execution() -> None:
    engine = make_engine()
    plan = make_plan()
    engine.execute_parallel_breakdown(plan)
    engine.update(2.0)
    engine.reset()

    assert not engine.is_parallel_breakdown_active()
    assert not engine.is_parallel_breakdown_complete()
    assert engine.get_parallel_breakdown_plan() is None
    assert engine.get_longitudinal_material_state() is None
    assert engine.get_longitudinal_saw().get_state() is LongitudinalSawState.IDLE

    assert engine.execute_parallel_breakdown(make_plan())
    assert engine.is_parallel_breakdown_active()


def test_full_length_execution_does_not_use_axial_log_accounting() -> None:
    log = make_log()
    before = deepcopy(log)
    engine = make_engine(log)
    plan = make_plan(log)
    assert all(
        cut.longitudinal_start_position == 0.0
        and cut.longitudinal_end_position == log.length
        for cut in plan.longitudinal_cuts
    )

    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)

    assert log.remaining_volume == before.remaining_volume
    assert log.remaining_stock_intervals == before.remaining_stock_intervals
    assert log.cut_history == before.cut_history
    assert log.material_ledger == before.material_ledger


def test_invalid_plan_is_rejected_before_runtime_state_changes() -> None:
    engine = make_engine()
    with pytest.raises(ValueError, match="contain"):
        engine.execute_parallel_breakdown(
            type(make_plan())("PARALLEL_LONGITUDINAL_SAWING", "Furniture Plank")
        )
    assert not engine.is_parallel_breakdown_active()
    assert engine.get_longitudinal_material_state() is None


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE E TESTS PASSED")
