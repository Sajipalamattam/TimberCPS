"""Main application window for the Timber CPS GUI."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QTimer, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QComboBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from digital_twin import DigitalTwin
from experiments.experiment_study import ControlledExperimentStudy
from models import ProductDefinition, TimberLog
from optimization import ParallelLongitudinalStrategyType, SawingStrategyType
from simulation.actuators import ClampActuator, ConveyorActuator, RotatorActuator, SawActuator
from simulation.simulation_engine import SimulationEngine
from simulation.state_machine import ProcessingState, StateMachine
from ui.dashboard import Dashboard
from ui.simulation_controller import SimulationController
from ui.simulation_view import SimulationView


class MainWindow(QMainWindow):
    """Main application window for the Timber CPS desktop application.

    Layout:
    - Title: "Cyber-Physical Timber Handling and Cutting Optimization System"
    - Left/Center: Visual simulation viewport (QGraphicsView)
    - Right: System information dashboard with controls
    - Bottom: Status bar with real-time information

    The GUI observes backend state through SimulationController and updates
    visual components in response to DigitalTwin state changes.
    """

    def __init__(self, timber_log: TimberLog | None = None, product: ProductDefinition | None = None) -> None:
        """Initialize the main application window with integration.

        Args:
            timber_log: Initial timber log for simulation (optional)
            product: Product specification (optional)
        """
        super().__init__()

        # Set window title and properties
        self.setWindowTitle("Cyber-Physical Timber Handling and Cutting Optimization System")
        self.setGeometry(100, 100, 1400, 750)

        # Create central widget and main layout
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(5)

        # Create simulation view (left/center)
        self.simulation_view = SimulationView()
        self.simulation_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.simulation_view.setMinimumWidth(420)
        main_layout.addWidget(self.simulation_view, stretch=2)

        # Create right panel with dashboard and controls
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(5)

        self.dashboard = Dashboard()
        self.dashboard.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.dashboard.setMinimumWidth(300)

        # Create control buttons
        button_layout = QVBoxLayout()
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(5)
        button_layout.setSpacing(5)

        selection_group = QGroupBox("Production Selection")
        selection_layout = QVBoxLayout(selection_group)
        selection_layout.addWidget(QLabel("Product"))
        self.product_selector = QComboBox()
        for product_name in ProductDefinition.get_all_default_products():
            self.product_selector.addItem(product_name, product_name)
        default_product_name = (product.product_type if product is not None else "Construction Timber")
        default_product_index = self.product_selector.findData(default_product_name)
        self.product_selector.setCurrentIndex(max(0, default_product_index))
        selection_layout.addWidget(self.product_selector)

        selection_layout.addWidget(QLabel("Sawing Strategy"))
        self.strategy_selector = QComboBox()
        strategy_options = (
            SawingStrategyType.STANDARD_CROSSCUT,
            SawingStrategyType.FURNITURE_PLANK,
            SawingStrategyType.MULTI_BOARD_BREAKDOWN,
            ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING,
        )
        for strategy_type in strategy_options:
            self.strategy_selector.addItem(strategy_type.value, strategy_type)
        self.strategy_selector.setCurrentIndex(
            self.strategy_selector.findData(SawingStrategyType.STANDARD_CROSSCUT)
        )
        selection_layout.addWidget(self.strategy_selector)
        button_layout.addWidget(selection_group)

        self.btn_start = QPushButton("Start")
        self.btn_start.clicked.connect(self._on_start_clicked)
        button_layout.addWidget(self.btn_start)

        self.btn_pause = QPushButton("Pause")
        self.btn_pause.clicked.connect(self._on_pause_clicked)
        self.btn_pause.setEnabled(False)
        button_layout.addWidget(self.btn_pause)

        self.btn_resume = QPushButton("Resume")
        self.btn_resume.clicked.connect(self._on_resume_clicked)
        self.btn_resume.setEnabled(False)
        button_layout.addWidget(self.btn_resume)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        self.btn_stop.setEnabled(False)
        button_layout.addWidget(self.btn_stop)

        self.btn_reset = QPushButton("Reset")
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        button_layout.addWidget(self.btn_reset)

        self.btn_run_experiment = QPushButton("Run Strategy Comparison")
        self.btn_run_experiment.clicked.connect(self._on_run_experiment_clicked)
        button_layout.addWidget(self.btn_run_experiment)

        speed_group = QGroupBox("Simulation Speed")
        speed_layout = QHBoxLayout(speed_group)
        self.speed_buttons: dict[float, QPushButton] = {}
        speed_group_buttons = QButtonGroup(self)
        speed_group_buttons.setExclusive(True)
        for multiplier, label in ((1.0, "1x"), (2.0, "2x"), (5.0, "5x")):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setChecked(multiplier == 1.0)
            button.clicked.connect(
                lambda _checked, value=multiplier: self._set_simulation_speed(value)
            )
            speed_group_buttons.addButton(button)
            speed_layout.addWidget(button)
            self.speed_buttons[multiplier] = button
        button_layout.addWidget(speed_group)

        right_panel_content = QWidget()
        right_panel_content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        right_panel_content_layout = QVBoxLayout(right_panel_content)
        right_panel_content_layout.setContentsMargins(0, 0, 0, 0)
        right_panel_content_layout.setSpacing(5)
        right_panel_content_layout.addWidget(self.dashboard)
        right_panel_content_layout.addLayout(button_layout)

        right_scroll_area = QScrollArea()
        right_scroll_area.setWidgetResizable(True)
        right_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        right_scroll_area.setWidget(right_panel_content)
        right_scroll_area.setFrameShape(right_scroll_area.Shape.NoFrame)
        right_layout.addWidget(right_scroll_area)

        main_layout.addWidget(right_panel, stretch=1)

        # Set central widget
        self.setCentralWidget(central_widget)

        # Create status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready - Application started")

        # Create simulation controller (owns the backend)
        self._initial_product = product
        self.controller = SimulationController(timber_log, product)

        # Subscribe to controller updates
        self.controller.subscribe(self._on_simulation_update)

        # Create update timer for simulation loop
        # 60 FPS for smooth visual updates (~16.67 ms per frame)
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._on_timer_tick)
        self.timer_interval_ms = 16  # ~60 FPS
        self.elapsed_timer = QElapsedTimer()

    def _on_timer_tick(self) -> None:
        """QTimer callback to advance simulation each frame.

        Uses elapsed time from last tick to calculate delta_time.
        This ensures smooth visual animation synchronized with backend updates.
        """
        # Calculate delta_time based on real elapsed time
        if not self.elapsed_timer.isValid():
            self.elapsed_timer.start()
            delta_time = 0.016  # First frame, use 60 FPS default
        else:
            elapsed_ms = self.elapsed_timer.restart()
            delta_time = elapsed_ms / 1000.0

        # Clamp delta_time to reasonable bounds (max 0.05 seconds = 20 FPS minimum)
        delta_time = min(0.05, max(0.001, delta_time))

        # Advance simulation
        self.controller.update(delta_time)

    def _on_simulation_update(self, status: dict) -> None:
        """Callback when simulation state changes.

        Updates visual components from the backend state.

        Args:
            status: Status dictionary from SimulationController
        """
        if status is None:
            return

        # Get digital twin snapshot
        dt_snapshot = status.get("digital_twin", {})
        if not dt_snapshot:
            return

        active_breakdown_plan = dt_snapshot.get("active_breakdown_plan")
        recovered_products = tuple(dt_snapshot.get("recovered_products", ()))
        is_multiboard = (
            self.controller.engine.cut_planner.sawing_strategy.strategy_type
            is SawingStrategyType.MULTI_BOARD_BREAKDOWN
        )
        self.dashboard.update_breakdown(active_breakdown_plan, recovered_products)
        self.simulation_view.update_breakdown_visualization(
            active_breakdown_plan,
            recovered_products,
            dt_snapshot.get("current_log", {}).get("diameter", 0.42)
            if dt_snapshot.get("current_log")
            else 0.42,
        )
        longitudinal_plan = dt_snapshot.get("active_parallel_breakdown_plan")
        longitudinal_completed_cuts = tuple(
            dt_snapshot.get("longitudinal_completed_cuts", ())
        )
        longitudinal_recoveries = tuple(
            dt_snapshot.get("longitudinal_recoveries", ())
        )
        longitudinal_material_state = dt_snapshot.get("longitudinal_material_state")
        longitudinal_actuator = self.controller.engine.get_longitudinal_saw()
        self.simulation_view.update_longitudinal_visualization(
            longitudinal_plan,
            longitudinal_completed_cuts,
            longitudinal_recoveries,
            longitudinal_actuator,
        )
        self.dashboard.update_longitudinal_info(
            longitudinal_plan,
            longitudinal_completed_cuts,
            longitudinal_recoveries,
            longitudinal_material_state,
            longitudinal_actuator,
            dt_snapshot.get("longitudinal_status", "idle"),
        )

        # Update visualization from DigitalTwin state
        current_log = dt_snapshot.get("current_log")
        rotation = dt_snapshot.get("current_rotation", 0.0)
        cut_plan = self.controller.get_current_cut_plan()
        selected_cut = getattr(cut_plan, "selected_cut", None)
        cut_position = getattr(selected_cut, "cut_position", None)
        if current_log is not None:
            log_position = dt_snapshot.get("log_position", 0.0)
            self.simulation_view.update_completed_cut_markers(
                current_log.get("cut_history", []),
                QColor(35, 85, 135) if is_multiboard else None,
            )
            self.simulation_view.update_log_position(log_position, 20, cut_position)

            # Update log rotation from digital twin
            self.simulation_view.update_log_rotation(rotation)
        if is_multiboard:
            self.simulation_view.update_breakdown_cut_visualization(
                active_breakdown_plan,
                cut_position,
            )
        else:
            self.simulation_view.clear_breakdown_cut_visualization()

        # Update clamp state (0=open, 1=closed)
        clamp_state_str = dt_snapshot.get("clamp_state", "released")
        clamp_visual_state = 1.0 if clamp_state_str == "clamped" else 0.0
        self.simulation_view.update_clamp_state(clamp_visual_state)

        # Update saw based on saw state from DigitalTwin
        saw_state_str = dt_snapshot.get("saw_state", "home")
        # Map saw states to visual feedback
        # For now, show blade rotation based on saw state
        if "cutting" in saw_state_str.lower():
            self.simulation_view.update_saw_rotation(45.0)  # Rotating during cut
        else:
            self.simulation_view.update_saw_rotation(0.0)  # At rest

        # Update dashboard from DigitalTwin
        if current_log:
            self.dashboard.update_log_info(
                length=current_log.get("length", 6.0),
                diameter=current_log.get("diameter", 0.42),
                volume=current_log.get("initial_volume", 0.8315),
            )

        cuts_completed = dt_snapshot.get("cuts_completed", 0)
        waste_volume = dt_snapshot.get("waste", 0.0)
        usable_volume = dt_snapshot.get("total_usable_product_volume", 0.0)
        utilization = dt_snapshot.get("utilization", 0.0)

        self.dashboard.update_metrics(cuts_completed, waste_volume, usable_volume, utilization)
        self.dashboard.update_operation_statistics(status.get("operation_statistics", {}))

        # Update state indicator
        machine_state = dt_snapshot.get("current_machine_state", "idle").upper()
        self.dashboard.update_state_info(machine_state, dt_snapshot.get("current_position", 0.0), rotation)

        # Update system status
        error = status.get("error")
        if error:
            self.status_bar.showMessage(f"ERROR: {error}")
            self.dashboard.update_status("Error", error)
        else:
            state = machine_state
            processing_time = status.get("simulation_time", 0.0)
            if self.controller.is_paused():
                self.status_bar.showMessage(f"{state} (paused) - {processing_time:.2f}s")
            elif self.controller.is_running():
                self.status_bar.showMessage(f"{state} - {processing_time:.2f}s")
            else:
                self.status_bar.showMessage(f"{state} - Ready")

    def _on_start_clicked(self) -> None:
        """Handle Start button click."""
        selected_product_name = self.product_selector.currentData()
        selected_product = (
            self._initial_product
            if self._initial_product is not None
            and self._initial_product.product_type == selected_product_name
            else None
        )
        start_kwargs = {
            "product_name": selected_product_name,
            "strategy_type": self.strategy_selector.currentData(),
        }
        if selected_product is not None:
            start_kwargs["product"] = selected_product
        if self.controller.start(**start_kwargs):
            self.btn_start.setEnabled(False)
            self.btn_pause.setEnabled(True)
            self.btn_stop.setEnabled(True)
            self.btn_resume.setEnabled(False)
            self.elapsed_timer.start()
            self.update_timer.start(self.timer_interval_ms)
            self.status_bar.showMessage("Simulation started")
        else:
            self.status_bar.showMessage("Cannot start: simulation already running or invalid state")

    def _set_simulation_speed(self, multiplier: float) -> None:
        """Apply a supported speed multiplier at the controller timing layer."""
        self.controller.set_simulation_speed(multiplier)
        self.status_bar.showMessage(f"Simulation speed: {multiplier:g}x")

    def _on_pause_clicked(self) -> None:
        """Handle Pause button click."""
        if self.controller.pause():
            self.btn_pause.setEnabled(False)
            self.btn_resume.setEnabled(True)
            self.status_bar.showMessage("Simulation paused")

    def _on_resume_clicked(self) -> None:
        """Handle Resume button click."""
        if self.controller.resume():
            self.btn_pause.setEnabled(True)
            self.btn_resume.setEnabled(False)
            self.elapsed_timer.restart()
            self.status_bar.showMessage("Simulation resumed")

    def _on_stop_clicked(self) -> None:
        """Handle Stop button click."""
        if self.controller.stop():
            self.update_timer.stop()
            self.btn_start.setEnabled(True)
            self.btn_pause.setEnabled(False)
            self.btn_resume.setEnabled(False)
            self.btn_stop.setEnabled(False)
            self.status_bar.showMessage("Simulation stopped")

    def _on_reset_clicked(self) -> None:
        """Handle Reset button click."""
        self.update_timer.stop()
        if self.controller.reset():
            self.btn_start.setEnabled(True)
            self.btn_pause.setEnabled(False)
            self.btn_resume.setEnabled(False)
            self.btn_stop.setEnabled(False)
            # Reset visual state to initial
            self.simulation_view.reset_view()
            self.simulation_view.clear_completed_cut_markers()
            self.dashboard.update_state_info("IDLE", 0.0, 0.0)
            self.dashboard.update_metrics(0, 0.0, 0.0, 0.0)
            self.dashboard.update_operation_statistics({})
            self.status_bar.showMessage("Simulation reset - Ready to start")
            self._on_simulation_update(self.controller.get_status())

    def _on_run_experiment_clicked(self) -> None:
        """Load the existing Phase 6 controlled experiment study into the GUI."""
        try:
            study = ControlledExperimentStudy().run()
            self.dashboard.set_experiment_data(study)
            self.status_bar.showMessage("Strategy comparison loaded")
        except Exception as exc:  # pragma: no cover - handled at the GUI boundary
            self.dashboard.set_experiment_data({})
            self.dashboard.experiment_empty_state.setText(f"Experiment study failed: {exc}")
            self.status_bar.showMessage(f"Experiment study failed: {exc}")

    def update_status_bar(self, message: str) -> None:
        """Update the status bar message.

        Args:
            message: Status message to display.
        """
        self.status_bar.showMessage(message)

    def get_simulation_view(self) -> SimulationView:
        """Get reference to the simulation view for external updates.

        Returns:
            The SimulationView widget.
        """
        return self.simulation_view

    def get_dashboard(self) -> Dashboard:
        """Get reference to the dashboard for external updates.

        Returns:
            The Dashboard widget.
        """
        return self.dashboard

    def get_controller(self) -> SimulationController:
        """Get reference to the simulation controller.

        Returns:
            The SimulationController.
        """
        return self.controller

    def closeEvent(self, event) -> None:
        """Clean up when window closes.

        Args:
            event: Close event
        """
        self.update_timer.stop()
        super().closeEvent(event)
