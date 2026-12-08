"""Focused validation for the conserved physical material model."""

from __future__ import annotations

from math import isclose, pi

from digital_twin import DigitalTwin
from models import CutEvent, DefectRegion, ProductDefinition, TimberLog
from optimization import WasteCalculator, WasteCalculatorSettings


def assert_close(actual: float, expected: float, tolerance: float = 1e-9) -> None:
    """Assert two material quantities agree within a small tolerance."""
    assert isclose(actual, expected, rel_tol=0.0, abs_tol=tolerance), (actual, expected)


def build_event(log: TimberLog, result: object, cut_number: int) -> CutEvent:
    """Build an explicit transaction from a calculator result."""
    return CutEvent(
        cut_number=cut_number,
        cut_position=(result.product_start_position + result.product_end_position) / 2.0,
        cut_width=result.product_length,
        rotation_angle=0.0,
        usable_volume=result.usable_material_volume,
        waste_volume=result.total_waste_volume,
        timestamp=float(cut_number),
        cut_plane_position=result.product_end_position,
        product_start_position=result.product_start_position,
        product_end_position=result.product_end_position,
        product_length=result.product_length,
        product_width=result.product_width,
        product_thickness=result.product_thickness,
        consumed_end_position=result.consumed_end_position,
        usable_product_volume=result.usable_material_volume,
        defect_loss_volume=result.defect_loss_volume,
        kerf_loss_volume=result.saw_kerf_volume,
        trimming_loss_volume=result.trimming_loss_volume,
        offcut_loss_volume=result.offcut_loss_volume,
    )


def main() -> None:
    """Run conservation and aggregation checks."""
    diameter = 0.40
    length = 6.0
    area = pi * (diameter / 2.0) ** 2
    log = TimberLog("MATERIAL-001", "Spruce", length, diameter, 0.85)
    assert_close(log.initial_volume, area * length)
    assert log.get_remaining_stock_intervals() == [(0.0, length)]

    product = ProductDefinition(
        product_type="Beam",
        target_cut_width=0.8,
        min_cut_width=0.8,
        max_cut_width=1.0,
        product_width=0.10,
        product_thickness=0.05,
        minimum_product_length=0.8,
        maximum_product_length=1.0,
        preferred_product_length=0.8,
        kerf_width=0.005,
    )
    calculator = WasteCalculator(WasteCalculatorSettings(saw_kerf_width=0.005, end_trimming_allowance=0.0))
    result = calculator.evaluate_cut(
        log,
        cut_position=0.4,
        cut_width=product.product_length,
        product_length=product.product_length,
        product_width=product.product_width,
        product_thickness=product.product_thickness,
        kerf_width=product.kerf_width,
        trimming_length=0.0,
    )

    expected_product = product.product_width * product.product_thickness * product.product_length
    expected_kerf = area * product.kerf_width
    expected_offcut = (area - product.product_width * product.product_thickness) * product.product_length
    assert_close(result.usable_material_volume, expected_product)
    assert_close(result.saw_kerf_volume, expected_kerf)
    assert_close(result.offcut_loss_volume, expected_offcut)
    assert_close(result.total_removed_volume, result.usable_material_volume + result.total_waste_volume)
    assert_close(result.waste_percentage + result.utilization_percentage, 100.0)

    event = build_event(log, result, 1)
    previous_volume = log.remaining_volume
    log.register_cut(event)
    assert_close(previous_volume, event.usable_product_volume + event.waste_volume + log.remaining_volume)
    assert log.get_remaining_stock_intervals() == [(result.consumed_end_position, length)]
    assert log.cut_history == [event]
    assert len(log.material_ledger) == 1

    # A second cut consumes a disjoint absolute interval.
    second = calculator.evaluate_cut(
        log,
        cut_position=1.21,
        cut_width=product.product_length,
        product_length=product.product_length,
        product_width=product.product_width,
        product_thickness=product.product_thickness,
        kerf_width=product.kerf_width,
        trimming_length=0.0,
    )
    second_event = build_event(log, second, 2)
    previous_volume = log.remaining_volume
    log.register_cut(second_event)
    assert_close(previous_volume, second_event.total_removed_volume + log.remaining_volume)
    intervals = log.get_remaining_stock_intervals()
    assert len(intervals) == 2
    assert_close(intervals[0][0], 0.805)
    assert_close(intervals[0][1], 0.81)
    assert_close(intervals[1][0], 1.615)
    assert_close(intervals[1][1], 6.0)

    # Overlapping or over-consuming transactions are rejected without mutation.
    intervals_before = log.get_remaining_stock_intervals()
    volume_before = log.remaining_volume
    try:
        log.consume_stock_interval(0.0, 0.1, 0.001)
    except ValueError:
        pass
    else:
        raise AssertionError("overlapping stock transaction was accepted")
    assert log.get_remaining_stock_intervals() == intervals_before
    assert_close(log.remaining_volume, volume_before)

    try:
        log.consume_stock_interval(intervals_before[0][0], intervals_before[0][1], volume_before + 1.0)
    except ValueError:
        pass
    else:
        raise AssertionError("overconsuming transaction was accepted")
    assert_close(log.remaining_volume, volume_before)

    # Overlapping defects use the union with maximum severity, not a sum.
    defect_log = TimberLog(
        "MATERIAL-DEFECT-001",
        "Spruce",
        2.0,
        0.40,
        0.85,
        defects=[
            DefectRegion("D1", "knot", 0.5, 0.4, 0.5),
            DefectRegion("D2", "crack", 0.6, 0.4, 0.8),
        ],
    )
    defect_result = calculator.evaluate_cut(
        defect_log,
        cut_position=0.6,
        cut_width=0.8,
        product_length=0.8,
        product_width=0.10,
        product_thickness=0.05,
        kerf_width=0.005,
        trimming_length=0.0,
    )
    assert defect_result.defect_loss_volume > 0.0
    assert defect_result.defect_loss_volume < 0.8 * 0.10 * 0.05

    # DigitalTwin aggregates committed event values and can produce a summary.
    twin_log = TimberLog("MATERIAL-TWIN-001", "Spruce", 2.0, 0.40, 0.85)
    twin = DigitalTwin(current_log=twin_log, selected_product=product)
    twin.register_cut(build_event(twin_log, result, 1))
    assert_close(twin.total_usable_product_volume, result.usable_material_volume)
    assert_close(twin.waste, result.total_waste_volume)
    assert_close(twin.utilization, result.usable_material_volume / twin_log.initial_volume * 100.0)
    summary = twin.create_production_summary("completed")
    assert summary is not None
    assert summary.number_of_cuts == 1
    assert_close(summary.total_usable_product_volume, twin.total_usable_product_volume)
    assert_close(summary.final_remaining_volume, twin_log.remaining_volume)

    total_usable = log.material_ledger[0]["usable_product_volume"] + log.material_ledger[1]["usable_product_volume"]
    total_waste = log.material_ledger[0]["waste_volume"] + log.material_ledger[1]["waste_volume"]
    assert_close(log.initial_volume, total_usable + total_waste + log.remaining_volume)
    utilization = total_usable / log.initial_volume * 100.0
    waste_percentage = total_waste / log.initial_volume * 100.0
    remaining_percentage = log.remaining_volume / log.initial_volume * 100.0
    assert_close(utilization + waste_percentage + remaining_percentage, 100.0)

    print("MATERIAL ACCOUNTING VALIDATION PASSED")
    print(f"Initial volume: {log.initial_volume:.9f} m^3")
    print(f"Usable product volume: {total_usable:.9f} m^3")
    print(f"Total waste volume: {total_waste:.9f} m^3")
    print(f"Final remaining volume: {log.remaining_volume:.9f} m^3")
    print(f"Utilization: {utilization:.3f}%")
    print(f"Waste: {waste_percentage:.3f}%")
    print(f"Remaining: {remaining_percentage:.3f}%")
    print("Conservation: initial = usable + waste + remaining")
    print("Overconsumption rejection: PASS")
    print("Overlapping defect union handling: PASS")
    print("DigitalTwin aggregation: PASS")


if __name__ == "__main__":
    main()
