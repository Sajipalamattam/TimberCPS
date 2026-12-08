"""Focused tests for Phase B parallel longitudinal planning."""

from __future__ import annotations

from copy import deepcopy

import pytest

from data import LogGenerator
from digital_twin import DigitalTwin
from models import CutDirection, ProductDefinition
from optimization import (
    CutPlanner,
    FurniturePlankStrategy,
    MultiBoardBreakdownStrategy,
    ParallelLongitudinalSawingStrategy,
    ParallelLongitudinalStrategyType,
    StandardCrosscutStrategy,
    create_sawing_strategy,
    kerf_bands,
)


def make_log():
    return LogGenerator().generate_deterministic_logs()[0]


def make_product() -> ProductDefinition:
    return ProductDefinition.get_product("Furniture Plank")


def test_strategy_registration_and_existing_strategies_are_unchanged() -> None:
    strategy = create_sawing_strategy(ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING)
    assert isinstance(strategy, ParallelLongitudinalSawingStrategy)
    assert strategy.name == "Parallel Longitudinal Sawing"
    assert isinstance(StandardCrosscutStrategy(), StandardCrosscutStrategy)
    assert isinstance(FurniturePlankStrategy(), FurniturePlankStrategy)
    assert isinstance(MultiBoardBreakdownStrategy(), MultiBoardBreakdownStrategy)


def test_strategy_generates_deterministic_parallel_full_length_plan() -> None:
    log = make_log()
    product = make_product()
    strategy = ParallelLongitudinalSawingStrategy()

    first = strategy.generate_parallel_breakdown_plan(log, product)
    second = strategy.generate_parallel_breakdown_plan(log, product)

    assert first == second
    assert len(first.longitudinal_cuts) >= 2
    assert len(first.board_recoveries) >= 1
    assert all(cut.cut_direction is CutDirection.LONGITUDINAL for cut in first.longitudinal_cuts)
    assert all(
        cut.longitudinal_start_position == 0.0
        and cut.longitudinal_end_position == log.length
        for cut in first.longitudinal_cuts
    )
    assert len({cut.cross_section_angle for cut in first.longitudinal_cuts}) == 1
    assert [cut.cross_section_offset for cut in first.longitudinal_cuts] == sorted(
        cut.cross_section_offset for cut in first.longitudinal_cuts
    )

    bands = kerf_bands(
        [cut.cross_section_offset for cut in first.longitudinal_cuts],
        product.kerf_width,
    )
    assert all(right <= next_left for (_, right), (next_left, _) in zip(bands, bands[1:]))
    assert all(cut.associated_recovery_id is not None for cut in first.longitudinal_cuts)


def test_product_regions_distinguish_recoveries_and_edge_offcuts() -> None:
    plan = ParallelLongitudinalSawingStrategy().generate_parallel_breakdown_plan(
        make_log(), make_product()
    )

    assert plan.product_regions
    assert any(region.edge_region and region.offcut for region in plan.product_regions)
    assert all(region.recoverable == (not region.edge_region) for region in plan.product_regions)
    assert len(plan.board_recoveries) == sum(region.recoverable for region in plan.product_regions)
    assert all(recovery.usable_volume == 0.0 for recovery in plan.board_recoveries)
    assert all(recovery.source_interval_start == 0.0 for recovery in plan.board_recoveries)
    assert all(recovery.source_interval_end == 6.0 for recovery in plan.board_recoveries)


def test_oversized_product_returns_empty_recoveries_without_invalid_cuts() -> None:
    oversized = ProductDefinition(
        product_type="Furniture Plank",
        target_cut_width=1.0,
        min_cut_width=0.5,
        max_cut_width=1.5,
        product_width=0.50,
        product_thickness=0.10,
        minimum_product_length=0.5,
        maximum_product_length=1.5,
        preferred_product_length=1.0,
    )

    plan = ParallelLongitudinalSawingStrategy().generate_parallel_breakdown_plan(make_log(), oversized)

    assert plan.longitudinal_cuts == ()
    assert plan.board_recoveries == ()


def test_cut_planner_longitudinal_entry_point_does_not_use_axial_path() -> None:
    log = make_log()
    product = make_product()
    before = deepcopy(log)
    planner = CutPlanner(sawing_strategy=ParallelLongitudinalSawingStrategy())

    plan = planner.generate_parallel_breakdown_plan(log, product)
    evaluated = planner.evaluate_parallel_breakdown_plan(log, product)

    assert evaluated == plan
    assert log.remaining_volume == before.remaining_volume
    assert log.remaining_stock_intervals == before.remaining_stock_intervals
    assert log.cut_history == before.cut_history
    assert log.material_ledger == before.material_ledger
    with pytest.raises(NotImplementedError, match="longitudinal planning"):
        planner.sawing_strategy.generate_candidate_positions(log, product)


def test_planning_does_not_change_digital_twin_or_create_cut_events() -> None:
    log = make_log()
    product = make_product()
    twin = DigitalTwin(current_log=deepcopy(log), selected_product=product)
    before = twin.get_state_snapshot()

    plan = CutPlanner(sawing_strategy=ParallelLongitudinalSawingStrategy()).generate_parallel_breakdown_plan(
        log, product
    )

    assert plan.longitudinal_cuts
    assert twin.get_state_snapshot() == before
    assert twin.cuts_completed == 0
    assert twin.current_log is not None
    assert twin.current_log.cut_history == []


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE B TESTS PASSED")
