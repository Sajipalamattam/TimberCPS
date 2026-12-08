"""Focused tests for Phase C longitudinal accounting foundations."""

from __future__ import annotations

from copy import deepcopy

import pytest

from models import (
    LongitudinalAccountingResult,
    LongitudinalMaterialState,
    ParallelProductRegion,
    TimberLog,
)
from optimization import (
    ParallelBreakdownLayout,
    calculate_longitudinal_accounting,
    longitudinal_chord_length,
    longitudinal_cut_length,
    longitudinal_kerf_volume,
    product_region_volume,
)


def make_log() -> TimberLog:
    return TimberLog("phase-c", "pine", 6.0, 0.42, 1.0)


def make_cut(offset: float = 0.0, sequence: int = 0):
    return ParallelBreakdownLayout(radius=0.21, kerf_width=0.02).create_cut(
        sequence=sequence,
        offset=offset,
        longitudinal_start_position=0.0,
        longitudinal_end_position=6.0,
        associated_recovery_id=f"recovery-{sequence}",
    )


def make_region() -> ParallelProductRegion:
    return ParallelBreakdownLayout(radius=0.21, kerf_width=0.02).create_region(
        region_id="region-0",
        sequence=0,
        left_boundary_offset=-0.10,
        right_boundary_offset=0.10,
        product_width=0.18,
        product_thickness=0.04,
        recoverable=True,
    )


def test_chord_and_cut_length_calculations() -> None:
    assert longitudinal_chord_length(0.21, 0.0) == pytest.approx(0.42)
    assert longitudinal_chord_length(0.21, 0.20) == pytest.approx(
        2.0 * (0.21**2 - 0.20**2) ** 0.5
    )
    with pytest.raises(ValueError, match="outside"):
        longitudinal_chord_length(0.21, 0.22)

    assert longitudinal_cut_length(0.0, 6.0) == pytest.approx(6.0)
    assert longitudinal_cut_length(1.0, 2.5) == pytest.approx(1.5)
    with pytest.raises(ValueError, match="start"):
        longitudinal_cut_length(-1.0, 2.0)
    with pytest.raises(ValueError, match="exceed"):
        longitudinal_cut_length(2.0, 2.0)


def test_longitudinal_kerf_volume_uses_one_explicit_formula() -> None:
    assert longitudinal_kerf_volume(0.42, 0.02, 6.0) == pytest.approx(0.0504)
    with pytest.raises(ValueError, match="kerf"):
        longitudinal_kerf_volume(0.42, 0.0, 6.0)
    with pytest.raises(ValueError, match="cut_length"):
        longitudinal_kerf_volume(0.42, 0.02, 0.0)

    result = calculate_longitudinal_accounting(make_cut(), "tx-0")
    assert result.kerf_volume == pytest.approx(0.0504)
    assert result.total_removed_volume == pytest.approx(result.kerf_volume)
    assert result.waste_volume == pytest.approx(result.kerf_volume)


def test_product_region_volume_requires_supported_rectangular_geometry() -> None:
    region = make_region()
    assert product_region_volume(region, 0.18, 0.04, 6.0) == pytest.approx(0.0432)
    with pytest.raises(ValueError, match="clear region"):
        product_region_volume(region, 0.19, 0.04, 6.0)

    outside_region = ParallelBreakdownLayout(radius=0.21, kerf_width=0.02).create_region(
        "edge", 0, 0.10, 0.20, edge_region=True
    )
    with pytest.raises(ValueError, match="circular boundary"):
        product_region_volume(outside_region, 0.08, 0.18, 6.0)


def test_calculation_is_immutable_and_does_not_mutate_log() -> None:
    log = make_log()
    before = deepcopy(log)
    result = calculate_longitudinal_accounting(make_cut(), "tx-immutable")

    assert isinstance(result, LongitudinalAccountingResult)
    assert log.remaining_volume == before.remaining_volume
    assert log.remaining_stock_intervals == before.remaining_stock_intervals
    assert log.cut_history == before.cut_history
    assert log.material_ledger == before.material_ledger


def test_multiple_parallel_cuts_commit_independently_and_exactly_once() -> None:
    state = LongitudinalMaterialState.from_initial_volume(1.0)
    results = tuple(
        calculate_longitudinal_accounting(make_cut(offset, sequence), f"tx-{sequence}")
        for sequence, offset in enumerate((-0.08, 0.0, 0.08))
    )

    committed = state
    for result in results:
        committed = committed.commit(result)

    assert len(committed.committed_transactions) == 3
    assert len(committed.committed_kerf_bands) == 3
    assert committed.committed_total_removed_volume == pytest.approx(
        sum(result.total_removed_volume for result in results)
    )
    with pytest.raises(ValueError, match="already been committed"):
        committed.commit(results[0])


def test_planned_regions_are_not_committed_until_explicit_commit() -> None:
    region = make_region()
    planned = LongitudinalMaterialState.from_initial_volume(1.0, (region,))
    result = calculate_longitudinal_accounting(
        make_cut(),
        "tx-region",
        product_volume=product_region_volume(region, 0.18, 0.04, 6.0),
        region_id=region.region_id,
    )

    assert planned.remaining_volume == 1.0
    assert planned.committed_transactions == ()
    assert planned.remaining_regions == (region,)

    committed = planned.commit(result)
    assert committed.remaining_volume < planned.remaining_volume
    assert committed.committed_region_ids == (region.region_id,)
    assert committed.remaining_regions == ()
    assert committed.committed_product_volume == pytest.approx(0.0432)


def test_conservation_balances_product_waste_and_remaining_material() -> None:
    state = LongitudinalMaterialState.from_initial_volume(1.0)
    result = calculate_longitudinal_accounting(
        make_cut(),
        "tx-conservation",
        product_volume=0.20,
        offcut_volume=0.10,
    )
    committed = state.commit(result)

    assert committed.committed_product_volume == pytest.approx(0.20)
    assert committed.committed_waste_volume == pytest.approx(result.kerf_volume + 0.10)
    assert committed.remaining_volume == pytest.approx(1.0 - result.total_removed_volume)
    assert committed.conservation_balanced()


def test_overlapping_or_duplicate_commits_are_rejected() -> None:
    state = LongitudinalMaterialState.from_initial_volume(1.0)
    first = calculate_longitudinal_accounting(make_cut(0.0, 0), "tx-1")
    overlapping = calculate_longitudinal_accounting(make_cut(0.005, 1), "tx-2")
    committed = state.commit(first)

    with pytest.raises(ValueError, match="overlaps"):
        committed.commit(overlapping)

    duplicate = calculate_longitudinal_accounting(make_cut(0.08, 2), "tx-1")
    with pytest.raises(ValueError, match="already"):
        committed.commit(duplicate)


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE C TESTS PASSED")
