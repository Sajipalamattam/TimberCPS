"""Focused tests for planning-only multi-board breakdown generation."""

from __future__ import annotations

from copy import deepcopy

from data import LogGenerator
from models import ProductDefinition, TimberLog
from optimization import (
    CrossSectionSlotAllocator,
    FurniturePlankStrategy,
    MultiBoardBreakdownStrategy,
    StandardCrosscutStrategy,
)


def test_multiboard_plan_contains_deterministic_recoveries_and_cuts() -> None:
    """A valid product produces multiple ordered, slotted board recoveries."""
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Furniture Plank")
    strategy = MultiBoardBreakdownStrategy()

    first = strategy.generate_breakdown_plan(log, product)
    second = strategy.generate_breakdown_plan(log, product)

    assert len(first.board_recoveries) > 1
    assert len(first.board_recoveries) == len(first.breakdown_cuts)
    assert first == second
    assert [item.sequence for item in first.board_recoveries] == list(range(len(first.board_recoveries)))
    assert [item.sequence for item in first.breakdown_cuts] == list(range(len(first.breakdown_cuts)))
    assert len({item.recovery_id for item in first.board_recoveries}) == len(first.board_recoveries)
    assert all(item.cross_section_slot is not None for item in first.board_recoveries)
    assert all(item.usable_volume == 0.0 and item.defect_loss_volume == 0.0 for item in first.board_recoveries)

    for recovery, cut in zip(first.board_recoveries, first.breakdown_cuts):
        assert recovery.recovery_id == cut.board_recovery_id
        assert recovery.source_interval_start <= cut.cut_position <= recovery.source_interval_end


def test_multiboard_slots_fit_and_do_not_overlap() -> None:
    """The strategy delegates slot validity and overlap handling to the allocator."""
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Furniture Plank")
    plan = MultiBoardBreakdownStrategy().generate_breakdown_plan(log, product)
    slots = [recovery.cross_section_slot for recovery in plan.board_recoveries]
    allocator = CrossSectionSlotAllocator(log)

    assert all(slot is not None and allocator.slot_fits(slot) for slot in slots)
    assert all(
        not allocator.slots_overlap(slots[first], slots[second])
        for first in range(len(slots))
        for second in range(first + 1, len(slots))
    )


def test_multiboard_rejects_product_that_cannot_fit() -> None:
    """A product wider than the log cross-section produces no recoveries."""
    log = LogGenerator().generate_deterministic_logs()[0]
    oversized = ProductDefinition(
        product_type="Furniture Plank",
        target_cut_width=0.1,
        min_cut_width=0.1,
        max_cut_width=0.1,
        product_width=0.50,
        product_thickness=0.10,
        preferred_product_length=0.1,
    )

    plan = MultiBoardBreakdownStrategy().generate_breakdown_plan(log, oversized)

    assert plan.board_recoveries == ()
    assert plan.breakdown_cuts == ()
    assert not plan.has_pending_cuts()


def test_multiboard_does_not_modify_log_or_existing_strategies() -> None:
    """Planning leaves log state untouched and existing strategies remain callable."""
    log = LogGenerator().generate_deterministic_logs()[0]
    before = deepcopy(log)
    product = ProductDefinition.get_product("Furniture Plank")
    MultiBoardBreakdownStrategy().generate_breakdown_plan(log, product)

    assert log.remaining_volume == before.remaining_volume
    assert log.remaining_stock_intervals == before.remaining_stock_intervals
    assert log.cut_history == before.cut_history
    assert FurniturePlankStrategy().generate_candidate_positions(log, product)
    assert StandardCrosscutStrategy().generate_candidate_positions(log, product)


if __name__ == "__main__":
    test_multiboard_plan_contains_deterministic_recoveries_and_cuts()
    test_multiboard_slots_fit_and_do_not_overlap()
    test_multiboard_rejects_product_that_cannot_fit()
    test_multiboard_does_not_modify_log_or_existing_strategies()
    print("MULTIBOARD BREAKDOWN STRATEGY TEST PASSED")
