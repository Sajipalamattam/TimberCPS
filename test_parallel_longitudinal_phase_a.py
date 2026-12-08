"""Focused tests for Phase A parallel longitudinal models and geometry."""

from __future__ import annotations

import pytest

from data import LogGenerator
from models import (
    CutDirection,
    LongitudinalCut,
    ParallelBreakdownPlan,
    TimberLog,
)
from optimization import (
    FurniturePlankStrategy,
    MultiBoardBreakdownStrategy,
    ParallelBreakdownLayout,
    ParallelLongitudinalSawingStrategy,
    ParallelLongitudinalStrategyType,
    StandardCrosscutStrategy,
    chord_length,
    generate_parallel_offsets,
    kerf_bands,
    region_can_fit_product,
    validate_cross_section_offset,
)


def make_log() -> TimberLog:
    return TimberLog("parallel-phase-a", "pine", 6.0, 0.42, 1.0)


def make_cut(sequence: int = 0, offset: float = 0.0) -> LongitudinalCut:
    return LongitudinalCut(
        sequence=sequence,
        cross_section_offset=offset,
        cross_section_angle=0.0,
        longitudinal_start_position=0.0,
        longitudinal_end_position=6.0,
        kerf_width=0.02,
        cross_section_radius=0.21,
    )


def test_longitudinal_cut_validates_direction_geometry_and_log_length() -> None:
    cut = make_cut()

    assert cut.cut_direction is CutDirection.LONGITUDINAL
    assert cut.chord_length == pytest.approx(0.42)
    cut.validate_for_log(6.0)

    with pytest.raises(ValueError, match="sequence"):
        make_cut(sequence=-1)
    with pytest.raises(ValueError, match="longitudinal_end_position"):
        LongitudinalCut(0, 0.0, 0.0, 1.0, 1.0, 0.02, 0.21)
    with pytest.raises(ValueError, match="kerf"):
        LongitudinalCut(0, 0.0, 0.0, 0.0, 6.0, 0.0, 0.21)
    with pytest.raises(ValueError, match="outside"):
        LongitudinalCut(0, 0.22, 0.0, 0.0, 6.0, 0.02, 0.21)
    with pytest.raises(ValueError, match="log length"):
        LongitudinalCut(0, 0.0, 0.0, 0.0, 6.1, 0.02, 0.21).validate_for_log(6.0)


def test_parallel_geometry_is_deterministic_and_respects_kerf_clearance() -> None:
    radius = 0.21
    assert chord_length(radius, 0.0) == pytest.approx(0.42)
    assert chord_length(radius, 0.20) == pytest.approx(2.0 * (radius**2 - 0.20**2) ** 0.5)

    with pytest.raises(ValueError, match="outside"):
        validate_cross_section_offset(radius, 0.22)

    first = generate_parallel_offsets(radius, 0.08, 0.02, 4, center_offset=-0.12)
    second = generate_parallel_offsets(radius, 0.08, 0.02, 4, center_offset=-0.12)
    assert first == second
    assert first == tuple(sorted(first))
    bands = kerf_bands(first, 0.02)
    assert all(right <= next_left for (_, right), (next_left, _) in zip(bands, bands[1:]))

    with pytest.raises(ValueError, match="overlap"):
        kerf_bands((0.0, 0.01), 0.02)


def test_parallel_layout_creates_full_length_cuts_and_regions() -> None:
    layout = ParallelBreakdownLayout(radius=0.21, kerf_width=0.02)
    cuts = tuple(
        layout.create_cut(index, offset, 0.0, 6.0)
        for index, offset in enumerate((-0.08, 0.0, 0.08))
    )
    assert all(cut.cut_direction is CutDirection.LONGITUDINAL for cut in cuts)
    assert all(cut.longitudinal_end_position == 6.0 for cut in cuts)
    assert len({cut.cross_section_angle for cut in cuts}) == 1

    region = layout.create_region("region-0", 0, -0.08, 0.08, product_width=0.10, product_thickness=0.04)
    assert region.nominal_width == pytest.approx(0.16)
    assert region.clear_width == pytest.approx(0.14)
    assert region_can_fit_product(region, 0.10, 0.04)
    assert not region_can_fit_product(region, 0.15, 0.04)

    edge = layout.create_region("edge", 1, -0.21, -0.08, edge_region=True)
    assert edge.edge_region
    assert not region_can_fit_product(edge, 0.20, 0.20)


def test_parallel_breakdown_plan_is_immutable_and_ordered() -> None:
    plan = ParallelBreakdownPlan(
        strategy_type="PARALLEL_LONGITUDINAL_SAWING",
        product_type="Furniture Plank",
        longitudinal_cuts=(make_cut(1, 0.08), make_cut(0, -0.08)),
    )

    assert [cut.sequence for cut in plan.longitudinal_cuts] == [0, 1]
    assert plan.next_cut() == plan.longitudinal_cuts[0]
    completed = plan.mark_cut_completed()
    assert plan.current_sequence == 0
    assert completed.current_sequence == 1
    assert completed.next_cut() == completed.longitudinal_cuts[1]
    assert completed.mark_cut_completed().next_cut() is None
    finished = completed.mark_cut_completed()
    assert finished.mark_cut_completed() is finished

    empty = ParallelBreakdownPlan("PARALLEL_LONGITUDINAL_SAWING", "Furniture Plank")
    assert empty.next_cut() is None
    assert not empty.has_pending_cuts()
    assert empty.mark_cut_completed() is empty


def test_existing_strategies_and_axial_breakdown_remain_available() -> None:
    log = LogGenerator().generate_deterministic_logs()[0]
    product = __import__("models", fromlist=["ProductDefinition"]).ProductDefinition.get_product("Furniture Plank")

    assert StandardCrosscutStrategy().generate_candidate_positions(log, product)
    assert FurniturePlankStrategy().generate_candidate_positions(log, product)
    existing_plan = MultiBoardBreakdownStrategy().generate_breakdown_plan(log, product)
    assert existing_plan.strategy_type == "MULTI_BOARD_BREAKDOWN"

    strategy = ParallelLongitudinalSawingStrategy()
    assert strategy.strategy_type is ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING
    assert strategy.name == "Parallel Longitudinal Sawing"
    with pytest.raises(NotImplementedError, match="longitudinal planning"):
        strategy.generate_candidate_positions(log, product)