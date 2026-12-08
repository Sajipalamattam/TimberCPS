"""Focused tests for the Phase 5A immutable breakdown planning models."""

from __future__ import annotations

from models import (
    BoardRecovery,
    BreakdownCut,
    BreakdownPlan,
    CrossSectionSlot,
    CutEvent,
    ProductDefinition,
    TimberLog,
)


def make_recovery(sequence: int) -> BoardRecovery:
    """Create a valid plan-level board recovery."""
    return BoardRecovery(
        recovery_id=f"board-{sequence}",
        sequence=sequence,
        product_type="Furniture Plank",
        source_interval_start=float(sequence),
        source_interval_end=float(sequence + 1),
        product_length=1.0,
        product_width=0.18,
        product_thickness=0.04,
        cross_section_slot=CrossSectionSlot("slot-1", 0.0, 0.0, 0.18, 0.04),
        usable_volume=0.01,
        defect_loss_volume=0.001,
    )


def make_cut(sequence: int) -> BreakdownCut:
    """Create a valid planned physical cut."""
    return BreakdownCut(
        sequence=sequence,
        cut_position=sequence + 0.5,
        cut_width=1.0,
        source_interval_start=float(sequence),
        source_interval_end=float(sequence + 1),
        board_recovery_id=f"board-{sequence}",
        rotation_angle=0.0,
    )


def test_breakdown_models_construct_and_order() -> None:
    """Recoveries and cuts are immutable and normalized into sequence order."""
    recovery = make_recovery(1)
    cut = make_cut(1)
    assert recovery.product_type == "Furniture Plank"
    assert recovery.cross_section_slot.width == 0.18
    assert cut.board_recovery_id == "board-1"

    plan = BreakdownPlan(
        strategy_type="MULTI_BOARD_BREAKDOWN",
        product_type="Furniture Plank",
        board_recoveries=(make_recovery(2), make_recovery(1)),
        breakdown_cuts=(make_cut(2), make_cut(1)),
        remaining_intervals=((3.0, 6.0),),
    )

    assert [item.sequence for item in plan.board_recoveries] == [1, 2]
    assert [item.sequence for item in plan.breakdown_cuts] == [1, 2]
    assert plan.next_cut() == plan.breakdown_cuts[0]
    assert plan.has_pending_cuts()


def test_breakdown_plan_navigation_is_immutable() -> None:
    """Marking a cut returns a new plan and advances pending navigation safely."""
    plan = BreakdownPlan(
        strategy_type="MULTI_BOARD_BREAKDOWN",
        product_type="Furniture Plank",
        board_recoveries=(make_recovery(0), make_recovery(1)),
        breakdown_cuts=(make_cut(0), make_cut(1)),
    )

    completed_once = plan.mark_cut_completed()
    completed_twice = completed_once.mark_cut_completed()
    completed_thrice = completed_twice.mark_cut_completed()

    assert plan.current_sequence == 0
    assert completed_once.current_sequence == 1
    assert completed_once.next_cut() == completed_once.breakdown_cuts[1]
    assert completed_twice.current_sequence == 2
    assert not completed_twice.has_pending_cuts()
    assert completed_twice.next_cut() is None
    assert completed_thrice is completed_twice


def test_empty_breakdown_plan_is_safe_and_existing_models_work() -> None:
    """An empty plan is navigable and existing model construction is unaffected."""
    empty = BreakdownPlan(strategy_type="MULTI_BOARD_BREAKDOWN", product_type="Furniture Plank")
    assert empty.next_cut() is None
    assert not empty.has_pending_cuts()
    assert empty.mark_cut_completed() is empty

    product = ProductDefinition.get_product("Construction Timber")
    log = TimberLog("model-regression", "pine", 6.0, 0.42, 1.0)
    event = CutEvent(1, 0.1, 0.05, 0.0, 0.01, 0.01, 0.0)
    assert product.product_type == "Construction Timber"
    assert log.initial_volume > 0
    assert event.cut_position == 0.1


if __name__ == "__main__":
    test_breakdown_models_construct_and_order()
    test_breakdown_plan_navigation_is_immutable()
    test_empty_breakdown_plan_is_safe_and_existing_models_work()
    print("BREAKDOWN MODELS TEST PASSED")
