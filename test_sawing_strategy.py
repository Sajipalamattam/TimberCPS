"""Phase 1 parity tests for the sawing-strategy abstraction."""

from __future__ import annotations

from data import LogGenerator
from models import ProductDefinition
from optimization import (
    CutPlanner,
    FurniturePlankStrategy,
    MultiBoardBreakdownStrategy,
    SawingStrategyType,
    StandardCrosscutStrategy,
)
from optimization.optimization_engine import OptimizationEngine


def test_standard_crosscut_candidate_parity() -> None:
    """The standard strategy preserves the existing planner candidate sequence."""
    timber_log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Construction Timber")
    planner = CutPlanner()

    expected_positions = []
    product_length = product.product_length
    kerf_width = product.kerf_width
    for interval_start, interval_end in timber_log.get_remaining_stock_intervals():
        if interval_end - interval_start < product_length + kerf_width:
            continue
        current_start = interval_start
        while current_start + product_length + kerf_width <= interval_end + 1e-9:
            expected_positions.append(current_start + product_length / 2.0)
            current_start += product.min_product_length

    strategy_positions = StandardCrosscutStrategy().generate_candidate_positions(timber_log, product)
    default_planner_positions = planner._generate_candidate_positions(timber_log, product)

    assert strategy_positions == expected_positions
    assert default_planner_positions == expected_positions
    assert StandardCrosscutStrategy.strategy_type is SawingStrategyType.STANDARD_CROSSCUT


def test_cut_planner_accepts_standard_strategy() -> None:
    """An explicitly supplied standard strategy preserves the default planner path."""
    timber_log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Construction Timber")
    default_planner = CutPlanner()
    explicit_planner = CutPlanner(sawing_strategy=StandardCrosscutStrategy())

    assert isinstance(default_planner.sawing_strategy, StandardCrosscutStrategy)
    assert explicit_planner._generate_candidate_positions(timber_log, product) == (
        default_planner._generate_candidate_positions(timber_log, product)
    )


def test_future_strategies_are_explicit_placeholders() -> None:
    """The multi-board strategy remains an explicit future placeholder."""
    timber_log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Construction Timber")

    strategy = MultiBoardBreakdownStrategy()
    try:
        strategy.generate_candidate_positions(timber_log, product)
    except NotImplementedError:
        return
    raise AssertionError(f"{strategy.name} unexpectedly implemented planning behavior")


def test_furniture_strategy_supports_catalog_products() -> None:
    """Furniture candidates are product-driven, deterministic, and interval-bounded."""
    timber_log = LogGenerator().generate_deterministic_logs()[0]
    furniture_strategy = FurniturePlankStrategy()
    standard_strategy = StandardCrosscutStrategy()

    for product_name in ("Furniture Plank", "Tabletop Plank", "Cabinet Board"):
        product = ProductDefinition.get_product(product_name)
        first = furniture_strategy.generate_candidate_positions(timber_log, product)
        second = furniture_strategy.generate_candidate_positions(timber_log, product)

        assert first == second
        assert first
        assert len(first) == len(set(first))
        for position in first:
            assert any(
                interval_start <= position <= interval_end
                for interval_start, interval_end in timber_log.get_remaining_stock_intervals()
            )

    furniture_product = ProductDefinition.get_product("Furniture Plank")
    assert furniture_strategy.generate_candidate_positions(timber_log, furniture_product) != (
        standard_strategy.generate_candidate_positions(timber_log, furniture_product)
    )


def test_furniture_strategy_integrates_with_cut_planner() -> None:
    """CutPlanner evaluates a furniture strategy through its existing pipeline."""
    timber_log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Furniture Plank")
    selected_strategy = OptimizationEngine().optimize(timber_log, product)
    planner = CutPlanner(sawing_strategy=FurniturePlankStrategy())

    cut_plan = planner.generate_next_cut(timber_log, product, selected_strategy)

    assert cut_plan.candidates_evaluated
    assert cut_plan.selected_cut.feasible
    assert product.min_product_length <= cut_plan.selected_cut.product_length <= product.max_product_length


if __name__ == "__main__":
    test_standard_crosscut_candidate_parity()
    test_cut_planner_accepts_standard_strategy()
    test_future_strategies_are_explicit_placeholders()
    test_furniture_strategy_supports_catalog_products()
    test_furniture_strategy_integrates_with_cut_planner()
    print("SAWING STRATEGY PARITY TEST PASSED")
