"""Focused Phase 5F Digital Twin breakdown-state tests."""

from __future__ import annotations

from copy import deepcopy

from digital_twin import DigitalTwin
from models import BoardRecovery, BreakdownPlan, CrossSectionSlot, CutEvent, ProductDefinition, TimberLog


def make_recovery() -> BoardRecovery:
    """Create a committed-recovery snapshot fixture."""
    return BoardRecovery(
        recovery_id="board-0",
        sequence=0,
        product_type="Furniture Plank",
        source_interval_start=0.0,
        source_interval_end=1.2,
        product_length=1.2,
        product_width=0.18,
        product_thickness=0.04,
        cross_section_slot=CrossSectionSlot("slot-0", 0.0, 0.0, 0.18, 0.04),
        usable_volume=0.0,
        defect_loss_volume=0.0,
    )


def make_plan() -> BreakdownPlan:
    """Create a minimal immutable plan fixture."""
    return BreakdownPlan(strategy_type="MULTI_BOARD_BREAKDOWN", product_type="Furniture Plank")


def test_plan_publication_is_copy_safe_and_accounting_free() -> None:
    """Publishing a plan exposes state without changing accounting."""
    twin = DigitalTwin()
    before = (twin.cuts_completed, twin.total_usable_product_volume, twin.waste)
    plan = make_plan()
    twin.publish_active_breakdown_plan(plan)

    assert twin.get_active_breakdown_plan() == plan
    assert twin.get_active_breakdown_plan() is not plan
    assert (twin.cuts_completed, twin.total_usable_product_volume, twin.waste) == before
    assert twin.get_recovered_products() == ()


def test_recovered_products_publish_only_after_commit_and_deduplicate() -> None:
    """Recovery snapshots are separate from and gated by CutEvent commitment."""
    log = TimberLog("twin-breakdown", "pine", 6.0, 0.42, 1.0)
    product = ProductDefinition.get_product("Construction Timber")
    twin = DigitalTwin(current_log=log, selected_product=product)
    recovery = make_recovery()

    assert twin.get_recovered_products() == ()

    before_volume = twin.total_usable_product_volume
    event = CutEvent(1, 0.1, 0.05, 0.0, 0.01, 0.01, 0.0)
    twin.register_cut(event)
    assert twin.cuts_completed == 1
    assert twin.total_usable_product_volume > before_volume
    twin.publish_recovered_product(recovery)
    twin.publish_recovered_product(recovery)
    assert len(twin.get_recovered_products()) == 1


def test_reset_clears_breakdown_observations_without_special_accounting() -> None:
    """Reset clears active plan and recovery snapshots through normal Twin reset."""
    twin = DigitalTwin()
    twin.publish_active_breakdown_plan(make_plan())
    twin.publish_recovered_product(make_recovery())
    twin.reset()

    assert twin.get_active_breakdown_plan() is None
    assert twin.get_recovered_products() == ()
    assert twin.cuts_completed == 0
    assert twin.waste == 0.0
    assert twin.total_usable_product_volume == 0.0


if __name__ == "__main__":
    test_plan_publication_is_copy_safe_and_accounting_free()
    test_recovered_products_publish_only_after_commit_and_deduplicate()
    test_reset_clears_breakdown_observations_without_special_accounting()
    print("DIGITAL TWIN BREAKDOWN TEST PASSED")
