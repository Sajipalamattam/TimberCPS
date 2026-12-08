"""Focused tests for planner-side Multi-Board Breakdown evaluation."""

from __future__ import annotations
from copy import deepcopy

from data import LogGenerator
from models import DefectRegion, ProductDefinition, TimberLog
from optimization import (
    CutPlanner,
    FurniturePlankStrategy,
    MultiBoardBreakdownStrategy,
    OptimizationEngine,
    StandardCrosscutStrategy,
    WasteCalculator,
)


class RecordingWasteCalculator(WasteCalculator):
    """Confirm planner evaluation uses the existing WasteCalculator path."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def evaluate_cut(self, *args, **kwargs):
        self.calls += 1
        return super().evaluate_cut(*args, **kwargs)


def make_log() -> TimberLog:
    """Create a deterministic log with one defect for evaluation coverage."""
    return TimberLog(
        "breakdown-planner",
        "pine",
        6.0,
        0.42,
        1.0,
        [DefectRegion("KNOT-1", "knot", 2.0, 0.05, 0.4)],
    )


def test_valid_breakdown_plan_is_evaluated_without_mutation() -> None:
    """Valid plans receive per-board and aggregate calculated values."""
    log = make_log()
    product = ProductDefinition.get_product("Furniture Plank")
    calculator = RecordingWasteCalculator()
    planner = CutPlanner(
        waste_calculator=calculator,
        sawing_strategy=MultiBoardBreakdownStrategy(),
    )
    before = deepcopy(log)

    evaluated = planner.evaluate_breakdown_plan(log, product)

    assert evaluated.board_recoveries
    assert len(evaluated.board_recoveries) == len(evaluated.breakdown_cuts)
    assert all(recovery.usable_volume > 0.0 for recovery in evaluated.board_recoveries)
    assert evaluated.planned_kerf_volume > 0.0
    assert evaluated.planned_offcut_volume > 0.0
    assert evaluated.planned_defect_loss_volume >= 0.0
    assert evaluated.planned_trimming_volume == 0.0
    assert calculator.calls == len(evaluated.breakdown_cuts)
    assert log.remaining_volume == before.remaining_volume
    assert log.remaining_stock_intervals == before.remaining_stock_intervals
    assert log.cut_history == before.cut_history
    assert log.material_ledger == before.material_ledger


def test_breakdown_evaluation_is_deterministic_and_unsupported_is_clear() -> None:
    """Repeated evaluation is stable and ordinary strategies fail explicitly."""
    product = ProductDefinition.get_product("Furniture Plank")
    first = CutPlanner(sawing_strategy=MultiBoardBreakdownStrategy()).evaluate_breakdown_plan(
        make_log(), product
    )
    second = CutPlanner(sawing_strategy=MultiBoardBreakdownStrategy()).evaluate_breakdown_plan(
        make_log(), product
    )
    assert first == second

    try:
        CutPlanner(sawing_strategy=StandardCrosscutStrategy()).evaluate_breakdown_plan(
            make_log(), product
        )
    except TypeError as error:
        assert "does not support breakdown planning" in str(error)
    else:
        raise AssertionError("unsupported breakdown strategy was not rejected")


def test_single_cut_planner_path_remains_available() -> None:
    """The existing single-cut planner API remains separate and usable."""
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Construction Timber")
    selected = OptimizationEngine().optimize(log, product)
    plan = CutPlanner().generate_next_cut(log, product, selected)
    assert plan.selected_cut.feasible
    assert plan.selected_cut.cut_position >= 0.0


if __name__ == "__main__":
    test_valid_breakdown_plan_is_evaluated_without_mutation()
    test_breakdown_evaluation_is_deterministic_and_unsupported_is_clear()
    test_single_cut_planner_path_remains_available()
    print("BREAKDOWN PLANNER TEST PASSED")
