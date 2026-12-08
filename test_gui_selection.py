"""Focused headless tests for Phase 4 GUI product and strategy selection."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from models import ProductDefinition, TimberLog
from optimization import FurniturePlankStrategy, SawingStrategyType
from ui.main_window import MainWindow


def make_window() -> MainWindow:
    """Create a GUI window with the existing baseline log and product."""
    return MainWindow(
        TimberLog("gui-selection", "pine", 6.0, 0.42, 1.0),
        ProductDefinition.get_product("Construction Timber"),
    )


def select_product(window: MainWindow, product_name: str) -> None:
    """Select a catalog product without duplicating product definitions."""
    index = window.product_selector.findData(product_name)
    assert index >= 0
    window.product_selector.setCurrentIndex(index)


def select_strategy(window: MainWindow, strategy_type: SawingStrategyType) -> None:
    """Select a registered strategy type from the GUI control."""
    index = window.strategy_selector.findData(strategy_type)
    assert index >= 0
    window.strategy_selector.setCurrentIndex(index)


def test_gui_selection_resolution() -> None:
    """Defaults and catalog-backed product/strategy selections reach the engine."""
    app = QApplication.instance() or QApplication([])
    window = make_window()

    assert window.product_selector.currentData() == "Construction Timber"
    assert window.strategy_selector.currentData() is SawingStrategyType.STANDARD_CROSSCUT

    for product_name in ("Furniture Plank", "Tabletop Plank", "Cabinet Board"):
        select_product(window, product_name)
        assert ProductDefinition.get_product(window.product_selector.currentData()).product_type == product_name

    select_product(window, "Furniture Plank")
    select_strategy(window, SawingStrategyType.FURNITURE_PLANK)
    assert window.controller.start(
        product_name=window.product_selector.currentData(),
        strategy_type=window.strategy_selector.currentData(),
    )
    assert window.controller.engine.digital_twin.selected_product.product_type == "Furniture Plank"
    assert isinstance(window.controller.engine.cut_planner.sawing_strategy, FurniturePlankStrategy)
    window.close()
    app.processEvents()


if __name__ == "__main__":
    test_gui_selection_resolution()
    print("GUI SELECTION TEST PASSED")