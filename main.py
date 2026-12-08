"""Application entry point for the TimberCPS project.

Launches the PySide6 desktop application with the SimulationEngine backend integrated.
Uses QTimer for non-blocking update loop and PySide6 for responsive GUI.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from models import ProductDefinition, TimberLog
from ui.main_window import MainWindow


def main() -> None:
    """Start the TimberCPS PySide6 application.

    Creates the QApplication with a default timber log and product,
    instantiates the MainWindow with backend integration,
    and launches the event loop.

    The backend SimulationEngine is initialized in the MainWindow
    via SimulationController and updated via QTimer each frame.
    """
    # Create the Qt application
    app = QApplication(sys.argv)

    # Create default test timber log
    timber_log = TimberLog(
        timber_id="test_log_001",
        wood_type="pine",
        length=6.0,
        diameter=0.42,
        quality=1.0,
        defects=[],
    )

    # Create default product specification
    product = ProductDefinition(
        product_type="Construction Timber",
        target_cut_width=0.05,
        min_cut_width=0.05,
        max_cut_width=0.05,
        product_width=0.05,
        product_thickness=0.05,
        preferred_product_length=0.05,
        kerf_width=0.003,
    )

    # Create and show the main window with backend integrated
    window = MainWindow(timber_log, product)
    window.show()

    # Run the event loop
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
