"""Temporary GUI demonstration for Parallel Longitudinal Sawing."""

from __future__ import annotations

import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from models import ProductDefinition, TimberLog
from optimization import CutPlanner, ParallelLongitudinalSawingStrategy
from ui.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    log = TimberLog("gui-demo-longitudinal", "pine", 6.0, 0.42, 1.0)
    product = ProductDefinition.get_product("Furniture Plank")
    planner = CutPlanner(sawing_strategy=ParallelLongitudinalSawingStrategy())
    plan = planner.generate_parallel_breakdown_plan(log, product)

    window = MainWindow(log, product)
    engine = window.get_controller().engine
    engine.longitudinal_saw.cutting_speed = 2.0
    engine.execute_parallel_breakdown(plan)
    window.show()

    print("Parallel Longitudinal Sawing GUI demo launched")
    print(f"planned cuts: {len(plan.longitudinal_cuts)}")
    print(f"offsets: {[cut.cross_section_offset for cut in plan.longitudinal_cuts]}")
    print("Close the GUI window to end the demonstration.")

    def advance_demo() -> None:
        if not engine.is_parallel_breakdown_active():
            timer.stop()
            print("Parallel Longitudinal Sawing GUI demo reached final state")
            return
        engine.update(0.1)
        window._on_simulation_update(engine.get_status())

    timer = QTimer(window)
    timer.setInterval(100)
    timer.timeout.connect(advance_demo)
    timer.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
