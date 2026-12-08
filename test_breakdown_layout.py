"""Focused tests for the Phase 5B cylindrical slot allocator."""

from __future__ import annotations

from models import CrossSectionSlot, TimberLog
from optimization import CrossSectionSlotAllocator


def make_allocator() -> tuple[TimberLog, CrossSectionSlotAllocator]:
    """Create a deterministic 6 m, 0.42 m diameter log allocator."""
    log = TimberLog("layout-test", "pine", 6.0, 0.42, 1.0)
    return log, CrossSectionSlotAllocator(log)


def test_slot_containment_and_rejection() -> None:
    """Small rectangles fit while oversized or corner-outside rectangles do not."""
    _, allocator = make_allocator()
    assert allocator.try_create_slot("small", 0.0, 0.0, 0.20, 0.10) is not None
    assert allocator.try_create_slot("large", 0.0, 0.0, 0.50, 0.10) is None
    assert allocator.try_create_slot("corner-outside", 0.0, 0.0, 0.42, 0.12) is None


def test_slot_overlap_and_non_overlap() -> None:
    """Axis-aligned bounds accept separated slots and reject overlaps."""
    _, allocator = make_allocator()
    first = CrossSectionSlot("first", -0.10, 0.0, 0.10, 0.08)
    second = CrossSectionSlot("second", 0.10, 0.0, 0.10, 0.08)
    overlapping = CrossSectionSlot("overlap", -0.05, 0.0, 0.10, 0.08)

    assert not allocator.slots_overlap(first, second)
    assert allocator.slots_overlap(first, overlapping)


def test_rotated_and_allocated_slots_are_deterministic() -> None:
    """Rotation metadata is honored and allocation order is stable."""
    _, allocator = make_allocator()
    rotated = allocator.try_create_slot("rotated", 0.0, 0.0, 0.16, 0.08, 45.0)
    assert rotated is not None
    assert allocator.slot_fits(rotated)

    first = allocator.allocate_slots(0.08, 0.04, rotation_angle=15.0, max_slots=4)
    second = allocator.allocate_slots(0.08, 0.04, rotation_angle=15.0, max_slots=4)
    assert first == second
    assert len(first) == 4
    assert all(not allocator.slots_overlap(first[i], first[j]) for i in range(len(first)) for j in range(i + 1, len(first)))


def test_empty_allocation_and_input_immutability() -> None:
    """Empty allocation is safe and the source TimberLog remains unchanged."""
    log, allocator = make_allocator()
    intervals_before = log.get_remaining_stock_intervals()
    assert allocator.allocate_slots(0.08, 0.04, max_slots=0) == ()
    assert log.get_remaining_stock_intervals() == intervals_before
    assert log.remaining_volume == log.initial_volume


if __name__ == "__main__":
    test_slot_containment_and_rejection()
    test_slot_overlap_and_non_overlap()
    test_rotated_and_allocated_slots_are_deterministic()
    test_empty_allocation_and_input_immutability()
    print("BREAKDOWN LAYOUT TEST PASSED")
