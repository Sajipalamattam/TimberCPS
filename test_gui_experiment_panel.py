from __future__ import annotations

from PySide6.QtWidgets import QApplication

from experiments.experiment_study import ControlledExperimentStudy
from models import ProductDefinition, TimberLog
from ui.main_window import MainWindow
from ui.dashboard import Dashboard


def test_experiment_dashboard_accepts_real_study_data() -> None:
    app = QApplication.instance() or QApplication([])
    dashboard = Dashboard()
    study = ControlledExperimentStudy().run()

    dashboard.set_experiment_data(study)

    assert dashboard.experiment_table.rowCount() > 0
    assert dashboard.experiment_table.columnCount() == len(Dashboard.EXPERIMENT_COLUMNS)
    assert [
        dashboard.experiment_table.horizontalHeaderItem(index).text()
        for index in range(dashboard.experiment_table.columnCount())
    ] == Dashboard.EXPERIMENT_COLUMNS
    assert dashboard.baseline_label.text().startswith("BASELINE:")
    assert "Standard Crosscut" in dashboard.baseline_label.text()
    assert dashboard.strategy_summary_label.text() != ""
    assert dashboard.chart_canvas is not None
    app.processEvents()


def test_experiment_table_preserves_columns_and_data_when_resized() -> None:
    app = QApplication.instance() or QApplication([])
    dashboard = Dashboard()
    study = ControlledExperimentStudy().run()

    dashboard.set_experiment_data(study)
    first_row = [
        dashboard.experiment_table.item(0, index).text()
        for index in range(dashboard.experiment_table.columnCount())
    ]

    dashboard.resize(420, 900)
    dashboard.show()
    app.processEvents()
    dashboard.resize(1100, 900)
    app.processEvents()

    assert dashboard.experiment_table.columnCount() == len(Dashboard.EXPERIMENT_COLUMNS)
    assert dashboard.experiment_table.rowCount() == len(study["results"])
    assert [
        dashboard.experiment_table.item(0, index).text()
        for index in range(dashboard.experiment_table.columnCount())
    ] == first_row
    dashboard.close()


def test_experiment_dashboard_handles_empty_data() -> None:
    app = QApplication.instance() or QApplication([])
    dashboard = Dashboard()

    dashboard.set_experiment_data({})

    assert dashboard.experiment_table.rowCount() == 0
    assert "No experiment data" in dashboard.experiment_empty_state.text()
    assert dashboard.chart_canvas is None
    app.processEvents()


def test_gui_reset_restores_initial_view_transform_without_scaling_log() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(
        TimberLog("reset-view", "pine", 6.0, 0.42, 1.0),
        ProductDefinition.get_product("Construction Timber"),
    )
    window.show()
    app.processEvents()

    view = window.simulation_view
    initial_transform = view.transform()
    initial_log_transform = view.log.transform()
    initial_log_scale = view.log.scale()

    assert window.controller.start()
    for _ in range(10):
        window.controller.update(0.1)

    window._on_reset_clicked()
    app.processEvents()
    assert view.transform() == initial_transform
    assert view.log.transform() == initial_log_transform
    assert view.log.scale() == initial_log_scale

    window._on_reset_clicked()
    app.processEvents()
    assert view.transform() == initial_transform
    assert view.log.transform() == initial_log_transform
    assert view.log.scale() == initial_log_scale

    window.close()


def test_experiment_dashboard_marks_multiboard_recovery_without_adding_material() -> None:
    app = QApplication.instance() or QApplication([])
    dashboard = Dashboard()
    study = ControlledExperimentStudy().run()

    dashboard.set_experiment_data(study)

    assert "Recovered" in dashboard.multiboard_summary_label.text() or "Multi-Board" in dashboard.multiboard_summary_label.text()
    assert "recovered products" in dashboard.multiboard_summary_label.text().lower()
    # GUI should never pretend recovered product volume is additional usable material
    for row_index in range(dashboard.experiment_table.rowCount()):
        strategy = dashboard.experiment_table.item(row_index, 2)
        if strategy is not None and strategy.text() == "MULTI_BOARD_BREAKDOWN":
            assert dashboard.experiment_table.item(row_index, 11).text() != "0.0"
    app.processEvents()
