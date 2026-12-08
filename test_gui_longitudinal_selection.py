"""Focused regression tests for normal GUI longitudinal strategy selection."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from models import ProductDefinition, TimberLog
from optimization import ParallelLongitudinalStrategyType, SawingStrategyType
from ui.main_window import MainWindow


def test_gui_exposes_four_strategies_and_runs_longitudinal_selection() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(
        TimberLog("gui-longitudinal-selection", "pine", 6.0, 0.42, 1.0),
        ProductDefinition.get_product("Furniture Plank"),
    )
    strategy_values = [
        window.strategy_selector.itemData(index)
        for index in range(window.strategy_selector.count())
    ]
    assert strategy_values == [
        SawingStrategyType.STANDARD_CROSSCUT,
        SawingStrategyType.FURNITURE_PLANK,
        SawingStrategyType.MULTI_BOARD_BREAKDOWN,
        ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING,
    ]

    longitudinal_index = window.strategy_selector.findData(
        ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING
    )
    window.strategy_selector.setCurrentIndex(longitudinal_index)
    assert window.controller.start(
        product_name="Furniture Plank",
        strategy_type=window.strategy_selector.currentData(),
    )

    engine = window.controller.engine
    while engine.is_parallel_breakdown_active():
        engine.update(6.0)
        window._on_simulation_update(engine.get_status())

    assert engine.is_parallel_breakdown_complete()
    assert len(engine.digital_twin.get_longitudinal_completed_cuts()) == 3
    assert len(engine.digital_twin.get_longitudinal_recoveries()) == 2
    assert len(window.simulation_view.longitudinal_cut_visuals) == 3
    assert len(window.simulation_view.longitudinal_region_visuals) == 2
    assert window.dashboard.label_longitudinal_status.text() == "Status: Completed"
    window.close()
    app.processEvents()
