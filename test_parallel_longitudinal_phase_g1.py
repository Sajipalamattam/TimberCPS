"""Focused tests for Phase G1 longitudinal recovery completion semantics."""

from __future__ import annotations

from dataclasses import replace

import pytest

from digital_twin import DigitalTwin
from models import (
    BoardRecovery,
    CrossSectionSlot,
    LongitudinalCut,
    ParallelBreakdownPlan,
    ParallelProductRegion,
    ProductDefinition,
    TimberLog,
)
from optimization import CutPlanner, OptimizationEngine, ParallelBreakdownLayout, ParallelLongitudinalSawingStrategy
from simulation.simulation_engine import SimulationEngine


def make_log() -> TimberLog:
    return TimberLog("phase-g1", "pine", 6.0, 0.42, 1.0)


def make_product() -> ProductDefinition:
    return ProductDefinition.get_product("Furniture Plank")


def make_plan(log: TimberLog):
    return CutPlanner(
        sawing_strategy=ParallelLongitudinalSawingStrategy()
    ).generate_parallel_breakdown_plan(log, make_product())


def make_engine(log: TimberLog | None = None) -> SimulationEngine:
    source_log = log or make_log()
    product = make_product()
    return SimulationEngine(
        digital_twin=DigitalTwin(current_log=source_log, selected_product=product),
        optimizer=OptimizationEngine(),
        timber_log=source_log,
        product=product,
    )


def make_edge_plan(log: TimberLog) -> ParallelBreakdownPlan:
    layout = ParallelBreakdownLayout(radius=log.diameter / 2.0, kerf_width=0.02)
    recovery_id = "edge-recovery"
    region = layout.create_region(
        "edge-region",
        0,
        0.10,
        0.21,
        edge_region=True,
        product_width=0.04,
        product_thickness=0.02,
        recoverable=True,
        associated_recovery_id=recovery_id,
    )
    recovery = BoardRecovery(
        recovery_id=recovery_id,
        sequence=0,
        product_type="Furniture Plank",
        source_interval_start=0.0,
        source_interval_end=log.length,
        product_length=log.length,
        product_width=0.04,
        product_thickness=0.02,
        cross_section_slot=CrossSectionSlot("edge-slot", 0.155, 0.0, 0.04, 0.02),
        usable_volume=0.0,
        defect_loss_volume=0.0,
    )
    cut = layout.create_cut(0, 0.10, 0.0, log.length, associated_recovery_id=recovery_id)
    return ParallelBreakdownPlan(
        strategy_type="PARALLEL_LONGITUDINAL_SAWING",
        product_type="Furniture Plank",
        longitudinal_cuts=(cut,),
        product_regions=(region,),
        board_recoveries=(recovery,),
    )


def test_interior_region_waits_for_both_boundaries() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)

    engine.update(6.0)
    assert len(engine.digital_twin.get_longitudinal_completed_cuts()) == 1
    assert engine.digital_twin.get_longitudinal_recoveries() == ()

    engine.update(6.0)
    assert len(engine.digital_twin.get_longitudinal_recoveries()) == 1


def test_completed_interior_recovery_is_published_once_with_correct_identity() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)
    engine.update(6.0)

    recoveries = engine.digital_twin.get_longitudinal_recoveries()
    assert len(recoveries) == 1
    assert recoveries[0].recovery_id == plan.board_recoveries[0].recovery_id
    assert recoveries[0].product_width == plan.board_recoveries[0].product_width
    assert recoveries[0].product_thickness == plan.board_recoveries[0].product_thickness
    assert recoveries[0].product_length == engine._configured_log.length
    assert recoveries[0].usable_volume == pytest.approx(
        recoveries[0].product_width * recoveries[0].product_thickness * recoveries[0].product_length
    )

    engine.update(100.0)
    recovery_ids = [item.recovery_id for item in engine.digital_twin.get_longitudinal_recoveries()]
    assert recovery_ids.count(plan.board_recoveries[0].recovery_id) == 1


def test_edge_region_needs_only_one_physical_boundary() -> None:
    log = make_log()
    engine = make_engine(log)
    plan = make_edge_plan(log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)

    recoveries = engine.digital_twin.get_longitudinal_recoveries()
    assert len(recoveries) == 1
    assert recoveries[0].recovery_id == "edge-recovery"
    assert len(engine.digital_twin.get_longitudinal_completed_cuts()) == 1


def test_multiple_regions_publish_each_recovery_once() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    for _ in plan.longitudinal_cuts:
        engine.update(6.0)

    recoveries = engine.digital_twin.get_longitudinal_recoveries()
    assert [item.recovery_id for item in recoveries] == [
        item.recovery_id for item in plan.board_recoveries
    ]
    assert len({item.recovery_id for item in recoveries}) == len(recoveries)


def test_duplicate_recovery_publication_is_ignored() -> None:
    engine = make_engine()
    plan = make_edge_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)
    recovery = engine.digital_twin.get_longitudinal_recoveries()[0]

    engine.digital_twin.publish_longitudinal_recovery(recovery)
    assert len(engine.digital_twin.get_longitudinal_recoveries()) == 1


def test_stop_midway_does_not_publish_incomplete_interior_recovery() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    engine.update(6.0)
    engine.update(1.0)
    engine.stop()

    assert len(engine.digital_twin.get_longitudinal_completed_cuts()) == 1
    assert engine.digital_twin.get_longitudinal_recoveries() == ()
    assert engine.digital_twin.longitudinal_status == "stopped"


def test_reset_clears_recovery_tracking_and_allows_second_publication() -> None:
    engine = make_engine()
    plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(plan)
    for _ in plan.longitudinal_cuts:
        engine.update(6.0)
    first_ids = [item.recovery_id for item in engine.digital_twin.get_longitudinal_recoveries()]

    engine.reset()
    assert engine.digital_twin.get_longitudinal_recoveries() == ()
    assert engine.digital_twin.get_longitudinal_completed_cuts() == ()

    second_plan = make_plan(engine._configured_log)
    engine.execute_parallel_breakdown(second_plan)
    for _ in second_plan.longitudinal_cuts:
        engine.update(6.0)
    second_ids = [item.recovery_id for item in engine.digital_twin.get_longitudinal_recoveries()]
    assert second_ids == first_ids


def test_recovery_publication_does_not_change_axial_history_or_conservation() -> None:
    log = make_log()
    engine = make_engine(log)
    before_history = list(log.cut_history)
    plan = make_plan(log)
    engine.execute_parallel_breakdown(plan)
    for _ in plan.longitudinal_cuts:
        engine.update(6.0)

    assert log.cut_history == before_history
    assert engine.digital_twin.cuts_completed == 0
    assert engine.digital_twin.longitudinal_conservation_valid()
    assert engine.get_longitudinal_material_state().committed_product_volume == 0.0


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE G1 TESTS PASSED")
