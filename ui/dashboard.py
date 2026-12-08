"""Dashboard panel displaying system status and information."""

from __future__ import annotations

from typing import Any

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
except Exception:  # pragma: no cover - graceful fallback when matplotlib is unavailable
    FigureCanvasQTAgg = None
    Figure = None

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class Dashboard(QWidget):
    """Right-side information panel displaying system status and experiment data."""

    EXPERIMENT_COLUMNS = [
        "Scenario",
        "Product",
        "Strategy",
        "Status",
        "Initial Volume",
        "Usable Volume",
        "Waste Volume",
        "Remaining Volume",
        "Utilization %",
        "Waste %",
        "Completed Cuts",
        "Recovered Products",
    ]

    def __init__(self) -> None:
        """Initialize the dashboard panel."""
        super().__init__()
        self.setMinimumWidth(300)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Product Information Group
        product_group = QGroupBox("Product")
        product_layout = QVBoxLayout()
        self.label_product_name = QLabel("Name: Standard Lumber")
        self.label_product_dims = QLabel("Dimensions: 0.05×0.05×6.0 m")
        product_layout.addWidget(self.label_product_name)
        product_layout.addWidget(self.label_product_dims)
        product_group.setLayout(product_layout)
        layout.addWidget(product_group)

        # Log Information Group
        log_group = QGroupBox("Log")
        log_layout = QVBoxLayout()
        self.label_log_length = QLabel("Length: 6.0 m")
        self.label_log_diameter = QLabel("Diameter: 0.42 m")
        self.label_log_volume = QLabel("Volume: 0.8315 m³")
        log_layout.addWidget(self.label_log_length)
        log_layout.addWidget(self.label_log_diameter)
        log_layout.addWidget(self.label_log_volume)
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)

        # State Information Group
        state_group = QGroupBox("Current State")
        state_layout = QVBoxLayout()
        self.label_state_machine = QLabel("Machine State: IDLE")
        self.label_conveyor_pos = QLabel("Conveyor Pos: 0.0 m")
        self.label_rotation = QLabel("Log Rotation: 0.0°")
        state_layout.addWidget(self.label_state_machine)
        state_layout.addWidget(self.label_conveyor_pos)
        state_layout.addWidget(self.label_rotation)
        state_group.setLayout(state_layout)
        layout.addWidget(state_group)

        # Production Metrics Group
        metrics_group = QGroupBox("Production Metrics")
        metrics_layout = QVBoxLayout()
        self.label_cuts = QLabel("Cuts Completed: 0")
        self.label_waste_volume = QLabel("Waste Volume: 0.0 m³")
        self.label_usable_volume = QLabel("Usable Product: 0.0 m³")
        self.label_utilization = QLabel("Utilization: 0%")
        metrics_layout.addWidget(self.label_cuts)
        metrics_layout.addWidget(self.label_waste_volume)
        metrics_layout.addWidget(self.label_usable_volume)
        metrics_layout.addWidget(self.label_utilization)
        metrics_group.setLayout(metrics_layout)
        layout.addWidget(metrics_group)

        # Operation statistics
        operations_group = QGroupBox("Operation Statistics")
        operations_layout = QVBoxLayout()
        self.label_optimization_cycles = QLabel("Optimization Cycles: 0")
        self.label_completed_cuts = QLabel("Completed Cuts: 0")
        self.label_saw_cycles = QLabel("Saw Cycles: 0")
        self.label_actual_rotations = QLabel("Actual Rotations: 0")
        self.label_conveyor_movements = QLabel("Conveyor Movements: 0")
        operations_layout.addWidget(self.label_optimization_cycles)
        operations_layout.addWidget(self.label_completed_cuts)
        operations_layout.addWidget(self.label_saw_cycles)
        operations_layout.addWidget(self.label_actual_rotations)
        operations_layout.addWidget(self.label_conveyor_movements)
        operations_group.setLayout(operations_layout)
        layout.addWidget(operations_group)

        breakdown_group = QGroupBox("Multi-Board Breakdown")
        breakdown_layout = QVBoxLayout()
        self.label_breakdown_strategy = QLabel("Strategy: None")
        self.label_breakdown_status = QLabel("Status: Idle")
        self.label_breakdown_progress = QLabel("Progress: 0 / 0 cuts")
        self.label_breakdown_recovered = QLabel("Recovered: 0 / 0 boards")
        self.label_breakdown_current = QLabel("Current Board: None")
        self.label_breakdown_products = QLabel("Recovered Products: None")
        self.label_breakdown_legend = QLabel(
            '<span style="color:#6498c5">- - Planned</span> '
            '<span style="color:#d64b3c">| Active</span> '
            '<span style="color:#235587">| Completed</span> '
            '<span style="color:#469650">| Recovered</span> '
            '<span style="color:#999999">| Unused section</span>'
        )
        breakdown_layout.addWidget(self.label_breakdown_strategy)
        breakdown_layout.addWidget(self.label_breakdown_status)
        breakdown_layout.addWidget(self.label_breakdown_progress)
        breakdown_layout.addWidget(self.label_breakdown_recovered)
        breakdown_layout.addWidget(self.label_breakdown_current)
        breakdown_layout.addWidget(self.label_breakdown_products)
        breakdown_layout.addWidget(self.label_breakdown_legend)
        breakdown_group.setLayout(breakdown_layout)
        layout.addWidget(breakdown_group)

        longitudinal_group = QGroupBox("Parallel Longitudinal Sawing")
        longitudinal_layout = QVBoxLayout()
        self.label_longitudinal_status = QLabel("Status: Idle")
        self.label_longitudinal_progress = QLabel("Cuts: 0 / 0")
        self.label_longitudinal_current = QLabel("Current Cut: None")
        self.label_longitudinal_travel = QLabel("Progress: 0.0%")
        self.label_longitudinal_recoveries = QLabel("Recovered Products: 0")
        self.label_longitudinal_volume = QLabel("Recovered Product Volume (logical): 0.0000 m³")
        self.label_longitudinal_conservation = QLabel("Conservation: Not available")
        longitudinal_layout.addWidget(self.label_longitudinal_status)
        longitudinal_layout.addWidget(self.label_longitudinal_progress)
        longitudinal_layout.addWidget(self.label_longitudinal_current)
        longitudinal_layout.addWidget(self.label_longitudinal_travel)
        longitudinal_layout.addWidget(self.label_longitudinal_recoveries)
        longitudinal_layout.addWidget(self.label_longitudinal_volume)
        longitudinal_layout.addWidget(self.label_longitudinal_conservation)
        longitudinal_group.setLayout(longitudinal_layout)
        layout.addWidget(longitudinal_group)

        self.experiment_group = QGroupBox("EXPERIMENT RESULTS")
        self.experiment_group.setSizePolicy(
            self.sizePolicy().horizontalPolicy(),
            self.sizePolicy().verticalPolicy(),
        )
        self.experiment_layout = QVBoxLayout(self.experiment_group)
        self.experiment_layout.setContentsMargins(10, 10, 10, 10)
        self.experiment_layout.setSpacing(6)
        self.baseline_label = QLabel("BASELINE:\nStandard Crosscut")
        self.strategy_summary_label = QLabel("Strategy comparison will appear here.")
        self.multiboard_summary_label = QLabel("Multi-Board Recovery: no data")
        self.experiment_empty_state = QLabel("No experiment data loaded.")

        self.experiment_table = QTableWidget(0, len(self.EXPERIMENT_COLUMNS))
        self.experiment_table.setSizePolicy(
            self.experiment_table.sizePolicy().horizontalPolicy(),
            self.experiment_table.sizePolicy().verticalPolicy(),
        )
        self.experiment_table.setMinimumHeight(180)
        self.experiment_table.setHorizontalHeaderLabels(self.EXPERIMENT_COLUMNS)
        self.experiment_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.experiment_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.experiment_table.setAlternatingRowColors(True)
        self.experiment_table.verticalHeader().setVisible(False)
        experiment_header = self.experiment_table.horizontalHeader()
        experiment_header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        experiment_header.setMinimumSectionSize(58)
        experiment_header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        experiment_header.setStretchLastSection(True)
        experiment_header.setTextElideMode(Qt.TextElideMode.ElideNone)

        self.experiment_layout.addWidget(self.baseline_label)
        self.experiment_layout.addWidget(self.strategy_summary_label)
        self.experiment_layout.addWidget(self.experiment_empty_state)
        self.experiment_layout.addWidget(self.experiment_table)
        self.experiment_layout.addWidget(self.multiboard_summary_label)
        self.chart_container = QWidget()
        self.chart_container.setSizePolicy(self.sizePolicy())
        self.chart_layout = QVBoxLayout(self.chart_container)
        self.chart_layout.setContentsMargins(0, 0, 0, 0)
        self.chart_canvas = None
        self.experiment_layout.addWidget(self.chart_container)
        self.experiment_table.setVisible(False)
        self.experiment_empty_state.setVisible(True)
        self.chart_container.setVisible(False)
        layout.addWidget(self.experiment_group)

        # System Information Group
        system_group = QGroupBox("System")
        system_layout = QVBoxLayout()
        self.label_status = QLabel("Status: Ready")
        self.label_error = QLabel("Errors: None")
        system_layout.addWidget(self.label_status)
        system_layout.addWidget(self.label_error)
        system_group.setLayout(system_layout)
        layout.addWidget(system_group)

        # Add stretch to push everything to the top
        layout.addStretch()

    @staticmethod
    def _normalize_strategy_name(strategy: str | None) -> str:
        mapping = {
            "STANDARD_CROSSCUT": "Standard Crosscut",
            "FURNITURE_PLANK": "Furniture Plank",
            "MULTI_BOARD_BREAKDOWN": "Multi Board Breakdown",
        }
        if strategy is None:
            return "Unknown"
        return mapping.get(str(strategy).upper(), str(strategy).replace("_", " ").title())

    @staticmethod
    def _format_metric(value: Any, digits: int = 4) -> str:
        if value is None:
            return "-"
        if isinstance(value, str):
            return value
        try:
            return f"{float(value):.{digits}f}"
        except (TypeError, ValueError):
            return str(value)

    def _clear_experiment_chart(self) -> None:
        if self.chart_canvas is not None:
            self.chart_canvas.deleteLater()
            self.chart_canvas = None
        self.chart_container.setVisible(False)

    def _render_strategy_charts(self, results_by_strategy: dict[str, dict[str, float]]) -> None:
        if FigureCanvasQTAgg is None or Figure is None or not results_by_strategy:
            self._clear_experiment_chart()
            return

        strategies = []
        util_means = []
        waste_means = []
        for key in ["STANDARD_CROSSCUT", "FURNITURE_PLANK", "MULTI_BOARD_BREAKDOWN"]:
            metrics = results_by_strategy.get(key)
            if metrics is None:
                continue
            strategies.append(self._normalize_strategy_name(key))
            util_means.append(float(metrics.get("utilization_mean", 0.0)))
            waste_means.append(float(metrics.get("waste_pct_mean", 0.0)))

        if not strategies:
            self._clear_experiment_chart()
            return

        fig = Figure(figsize=(5.0, 3.0), dpi=100)
        ax1 = fig.add_subplot(211)
        ax1.bar(strategies, util_means, color=["#4C78A8", "#F58518", "#54A24B"][: len(strategies)])
        ax1.set_title("Mean Utilization by Strategy")
        ax1.set_ylabel("Utilization (%)")
        ax1.set_ylim(0, max(util_means) * 1.25 if util_means else 1.0)

        ax2 = fig.add_subplot(212)
        ax2.bar(strategies, waste_means, color=["#4C78A8", "#F58518", "#54A24B"][: len(strategies)])
        ax2.set_title("Mean Waste Percentage by Strategy")
        ax2.set_ylabel("Waste %")
        if waste_means and max(waste_means) == min(waste_means):
            pad = 1.0 if max(waste_means) == 0 else abs(max(waste_means)) * 0.1
            ax2.set_ylim(min(waste_means) - pad, max(waste_means) + pad)
        else:
            ax2.set_ylim(0, max(waste_means) * 1.25 if waste_means else 1.0)
        fig.tight_layout()

        if self.chart_canvas is not None:
            self.chart_canvas.deleteLater()
        self.chart_canvas = FigureCanvasQTAgg(fig)
        self.chart_layout.addWidget(self.chart_canvas)
        self.chart_container.setVisible(True)

    def set_experiment_data(self, study: dict[str, Any] | None) -> None:
        """Populate the experiment results panel from a Phase 6 study dictionary."""
        if not isinstance(study, dict) or not study.get("results"):
            self.experiment_empty_state.setText("No experiment data available. Run Strategy Comparison to load results.")
            self.experiment_empty_state.setVisible(True)
            self.experiment_table.setVisible(False)
            self.baseline_label.setText("BASELINE:\nStandard Crosscut")
            self.strategy_summary_label.setText("Strategy comparison not yet available.")
            self.multiboard_summary_label.setText("Multi-Board Recovery: no data")
            self._clear_experiment_chart()
            return

        results = list(study.get("results", []))
        baseline_name = self._normalize_strategy_name(study.get("baseline", "STANDARD_CROSSCUT"))
        self.baseline_label.setText(f"BASELINE:\n{baseline_name}")

        aggregated = study.get("aggregated", {})
        strategy_metrics: dict[str, dict[str, float]] = {}
        for strategy, metrics in aggregated.items():
            strategy_metrics[str(strategy.upper())] = dict(metrics)

        for result in results:
            strategy_key = str(result.get("strategy", "")).upper()
            if strategy_key in strategy_metrics:
                continue
            values = [float(item.get("waste_pct", 0.0)) for item in results if str(item.get("strategy", "")).upper() == strategy_key]
            if values:
                strategy_metrics[strategy_key] = {
                    "utilization_mean": float(sum(float(item.get("utilization_pct", 0.0)) for item in results if str(item.get("strategy", "")).upper() == strategy_key) / len(values)),
                    "waste_pct_mean": float(sum(values) / len(values)),
                }

        best_strategy = None
        best_utilization = -1.0
        for strategy_key, metrics in strategy_metrics.items():
            utilization = float(metrics.get("utilization_mean", -1.0))
            if utilization > best_utilization:
                best_utilization = utilization
                best_strategy = strategy_key

        if best_strategy is not None:
            self.strategy_summary_label.setText(
                f"Best mean utilization: {self._normalize_strategy_name(best_strategy)} ({best_utilization:.4f}%)"
            )
        else:
            self.strategy_summary_label.setText("Strategy comparison is not available.")

        furniture_key = "FURNITURE_PLANK"
        furniture_metrics = strategy_metrics.get(furniture_key, {})
        baseline_utilization = float(strategy_metrics.get(str(study.get("baseline", "STANDARD_CROSSCUT")).upper(), {}).get("utilization_mean", 0.0))
        furniture_utilization = float(furniture_metrics.get("utilization_mean", baseline_utilization))
        furniture_waste = float(furniture_metrics.get("waste_pct_mean", 0.0))
        baseline_waste = float(strategy_metrics.get(str(study.get("baseline", "STANDARD_CROSSCUT")).upper(), {}).get("waste_pct_mean", 0.0))
        if furniture_utilization < baseline_utilization and furniture_waste < baseline_waste:
            self.strategy_summary_label.setText(
                "Furniture Plank reduced waste percentage but produced lower utilization in the tested scenarios."
            )

        self.experiment_table.setRowCount(len(results))
        for row_index, result in enumerate(results):
            values = [
                result.get("scenario", "-"),
                result.get("product", "-"),
                self._normalize_strategy_name(result.get("strategy")),
                str(result.get("status", "-")),
                self._format_metric(result.get("initial_volume", 0.0), 6),
                self._format_metric(result.get("usable_volume", 0.0), 6),
                self._format_metric(result.get("waste_volume", 0.0), 6),
                self._format_metric(result.get("remaining_volume", 0.0), 6),
                self._format_metric(result.get("utilization_pct", 0.0), 4),
                self._format_metric(result.get("waste_pct", 0.0), 4),
                str(result.get("completed_cuts", 0)),
                str(result.get("recovered_products", 0)),
            ]
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.experiment_table.setItem(row_index, column_index, item)

        self.experiment_table.setVisible(True)
        self.experiment_empty_state.setVisible(False)

        multi_results = list(study.get("multiboard", []))
        recovered_total = sum(int(item.get("recovered_products", 0)) for item in multi_results)
        if multi_results:
            self.multiboard_summary_label.setText(
                f"Multi-Board Recovery: {recovered_total} recovered products recorded as output records; not added to usable material totals."
            )
        else:
            self.multiboard_summary_label.setText("Multi-Board Recovery: no data")

        self._render_strategy_charts(strategy_metrics)

    def update_product_info(self, name: str = "Standard Lumber", dims: str = "0.05×0.05×6.0 m") -> None:
        """Update product information display."""
        self.label_product_name.setText(f"Name: {name}")
        self.label_product_dims.setText(f"Dimensions: {dims}")

    def update_log_info(self, length: float = 6.0, diameter: float = 0.42, volume: float = 0.8315) -> None:
        """Update log information display."""
        self.label_log_length.setText(f"Length: {length:.2f} m")
        self.label_log_diameter.setText(f"Diameter: {diameter:.2f} m")
        self.label_log_volume.setText(f"Volume: {volume:.4f} m³")

    def update_state_info(
        self,
        state: str = "IDLE",
        conveyor_pos: float = 0.0,
        rotation: float = 0.0,
    ) -> None:
        """Update current state information display."""
        self.label_state_machine.setText(f"Machine State: {state}")
        self.label_conveyor_pos.setText(f"Conveyor Pos: {conveyor_pos:.3f} m")
        self.label_rotation.setText(f"Log Rotation: {rotation:.1f}°")

    def update_metrics(
        self,
        cuts: int = 0,
        waste_volume: float = 0.0,
        usable_volume: float = 0.0,
        utilization_pct: float = 0.0,
    ) -> None:
        """Update production metrics display."""
        self.label_cuts.setText(f"Cuts Completed: {cuts}")
        self.label_waste_volume.setText(f"Waste Volume: {waste_volume:.4f} m³")
        self.label_usable_volume.setText(f"Usable Product: {usable_volume:.4f} m³")
        self.label_utilization.setText(f"Utilization: {utilization_pct:.1f}%")

    def update_status(self, status: str = "Ready", error: str = "None") -> None:
        """Update system status display."""
        self.label_status.setText(f"Status: {status}")
        self.label_error.setText(f"Errors: {error}")

    def update_operation_statistics(self, statistics: dict[str, int]) -> None:
        """Update compact operation counters from the simulation engine."""
        self.label_optimization_cycles.setText(
            f"Optimization Cycles: {statistics.get('optimization_cycles', 0)}"
        )
        self.label_completed_cuts.setText(
            f"Completed Cuts: {statistics.get('completed_cuts', 0)}"
        )
        self.label_saw_cycles.setText(f"Saw Cycles: {statistics.get('saw_cycles', 0)}")
        self.label_actual_rotations.setText(
            f"Actual Rotations: {statistics.get('actual_angle_changes', 0)}"
        )
        self.label_conveyor_movements.setText(
            f"Conveyor Movements: {statistics.get('actual_conveyor_movements', 0)}"
        )

    def update_longitudinal_info(
        self,
        plan: object | None,
        completed_cuts: tuple[object, ...],
        recoveries: tuple[object, ...],
        material_state: object | None,
        actuator: object | None = None,
        status: str = "idle",
    ) -> None:
        """Display longitudinal state supplied by the DigitalTwin/runtime."""
        if plan is None:
            self.label_longitudinal_status.setText("Status: Idle")
            self.label_longitudinal_progress.setText("Cuts: 0 / 0")
            self.label_longitudinal_current.setText("Current Cut: None")
            self.label_longitudinal_travel.setText("Progress: 0.0%")
            self.label_longitudinal_recoveries.setText("Recovered Products: 0")
            self.label_longitudinal_volume.setText("Recovered Product Volume (logical): 0.0000 m³")
            self.label_longitudinal_conservation.setText("Conservation: Not available")
            return

        cuts = tuple(getattr(plan, "longitudinal_cuts", ()))
        current_cut = actuator.get_current_cut() if actuator is not None else None
        current_sequence = getattr(current_cut, "sequence", None)
        progress = actuator.get_progress() if actuator is not None else 0.0
        normalized_status = str(status or "active").title()
        if not getattr(plan, "has_pending_cuts", lambda: True)() and normalized_status == "Active":
            normalized_status = "Completed"
        logical_volume = sum(float(getattr(item, "usable_volume", 0.0)) for item in recoveries)
        conservation = (
            material_state is not None
            and material_state.conservation_balanced()
        )
        self.label_longitudinal_status.setText(f"Status: {normalized_status}")
        self.label_longitudinal_progress.setText(
            f"Cuts: {len(completed_cuts)} / {len(cuts)}"
        )
        self.label_longitudinal_current.setText(
            f"Current Cut: {current_sequence if current_sequence is not None else 'None'}"
        )
        self.label_longitudinal_travel.setText(f"Progress: {progress * 100.0:.1f}%")
        self.label_longitudinal_recoveries.setText(
            f"Recovered Products: {len(recoveries)}"
        )
        self.label_longitudinal_volume.setText(
            f"Recovered Product Volume (logical): {logical_volume:.4f} m³"
        )
        self.label_longitudinal_conservation.setText(
            f"Conservation: {'Valid' if conservation else 'Not valid'}"
        )

    def update_breakdown(self, plan: object | None, recovered_products: tuple[object, ...]) -> None:
        """Display backend-published breakdown state without deriving decisions."""
        recovered_count = len(recovered_products)
        if plan is None:
            self.label_breakdown_strategy.setText("Strategy: None")
            self.label_breakdown_status.setText(
                "Status: Completed" if recovered_count else "Status: Idle"
            )
            self.label_breakdown_progress.setText("Progress: 0 / 0 cuts")
            self.label_breakdown_recovered.setText(f"Recovered: {recovered_count} / {recovered_count} boards")
            self.label_breakdown_current.setText("Current Board: None")
            self.label_breakdown_products.setText("Recovered Products: None" if not recovered_count else "Recovered Products: " + ", ".join(getattr(item, "recovery_id", "?") for item in recovered_products))
            return

        cuts = getattr(plan, "breakdown_cuts", ())
        recoveries = getattr(plan, "board_recoveries", ())
        sequence = getattr(plan, "current_sequence", 0)
        current_cut = plan.next_cut()
        current_board = getattr(current_cut, "board_recovery_id", None) if current_cut else None
        self.label_breakdown_strategy.setText(f"Strategy: {getattr(plan, 'strategy_type', 'Unknown')}")
        self.label_breakdown_status.setText(
            "Status: Active" if plan.has_pending_cuts() else "Status: Completed"
        )
        self.label_breakdown_progress.setText(f"Progress: {sequence} / {len(cuts)} cuts")
        self.label_breakdown_recovered.setText(f"Recovered: {recovered_count} / {len(recoveries)} boards")
        self.label_breakdown_current.setText(
            f"Current Board: {current_board or 'None'}"
        )

        recovery_lines = [
            f"{getattr(item, 'recovery_id', '?')}: "
            f"{getattr(item, 'product_length', 0.0):.2f} x "
            f"{getattr(item, 'product_width', 0.0):.2f} x "
            f"{getattr(item, 'product_thickness', 0.0):.2f} m"
            for item in recovered_products
        ]
        self.label_breakdown_current.setToolTip("\n".join(recovery_lines))
        self.label_breakdown_products.setText(
            "Recovered Products: "
            + (", ".join(getattr(item, "recovery_id", "?") for item in recovered_products) or "None")
        )
