"""Bridge between SimulationEngine and PySide6 UI.

This controller synchronizes the visual state with the backend state.
It uses QTimer for non-blocking updates and observes DigitalTwin changes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import (
    CutPlanner,
    OptimizationEngine,
    ParallelLongitudinalStrategyType,
    SawingStrategy,
    SawingStrategyType,
    create_sawing_strategy,
)
from simulation.actuators import ClampActuator, ConveyorActuator, RotatorActuator, SawActuator
from simulation.simulation_engine import SimulationEngine
from simulation.state_machine import ProcessingState, StateMachine

if TYPE_CHECKING:
    pass


class SimulationController:
    """Coordinates SimulationEngine state with PySide6 UI updates.

    This controller:
    - Owns the SimulationEngine
    - Orchestrates the update loop via QTimer (from UI layer)
    - Provides state snapshots to UI components
    - Translates UI button clicks to backend commands
    - Ensures backend remains source of truth

    The controller does NOT:
    - Own Qt widgets
    - Implement rendering
    - Calculate material or optimization
    - Mutate backend state directly (only via SimulationEngine API)
    """

    def __init__(
        self,
        timber_log: TimberLog | None = None,
        product: ProductDefinition | None = None,
    ) -> None:
        """Initialize the simulation controller with a fresh backend setup.

        Args:
            timber_log: Initial timber log (optional)
            product: Product specification (optional)
        """
        # Create backend components
        digital_twin = DigitalTwin()
        optimizer = OptimizationEngine()
        cut_planner = CutPlanner()
        state_machine = StateMachine()
        conveyor = ConveyorActuator()
        rotator = RotatorActuator()
        clamp = ClampActuator()
        saw = SawActuator()

        # Create simulation engine with all components
        self.engine = SimulationEngine(
            digital_twin=digital_twin,
            optimizer=optimizer,
            cut_planner=cut_planner,
            state_machine=state_machine,
            conveyor=conveyor,
            rotator=rotator,
            clamp=clamp,
            saw=saw,
            timber_log=timber_log,
            product=product,
        )

        # Track listeners so UI can subscribe to changes
        self.ui_listeners: list[Callable[[dict], None]] = []
        self.simulation_speed = 1.0

    def set_simulation_speed(self, multiplier: float) -> None:
        """Set the GUI timing multiplier without changing machine timings."""
        if multiplier not in (1.0, 2.0, 5.0):
            raise ValueError("simulation speed must be 1.0, 2.0, or 5.0")
        self.simulation_speed = multiplier

    def start(
        self,
        timber_log: TimberLog | None = None,
        product: ProductDefinition | None = None,
        product_name: str | None = None,
        strategy_type: SawingStrategyType | ParallelLongitudinalStrategyType = SawingStrategyType.STANDARD_CROSSCUT,
    ) -> bool:
        """Start the simulation from the backend.

        Args:
            timber_log: Timber log to process (optional, uses configured if not provided)
            product: Product specification (optional, uses configured if not provided)

        Returns:
            True if started successfully, False if already running or invalid state
        """
        try:
            selected_product = product or (
                ProductDefinition.get_product(product_name)
                if product_name is not None
                else None
            )
            if strategy_type is ParallelLongitudinalStrategyType.PARALLEL_LONGITUDINAL_SAWING:
                selected_log = timber_log or self.engine._configured_log or self.engine.digital_twin.current_log
                if selected_log is None or selected_product is None:
                    return False
                strategy = create_sawing_strategy(strategy_type)
                self.engine.cut_planner.sawing_strategy = strategy
                self.engine.digital_twin.current_log = selected_log
                self.engine.digital_twin.selected_product = selected_product
                plan = self.engine.cut_planner.generate_parallel_breakdown_plan(
                    selected_log,
                    selected_product,
                )
                self.engine.execute_parallel_breakdown(plan)
                self._notify_ui("simulation_started", self.get_status())
                return True
            selected_strategy: SawingStrategy = create_sawing_strategy(strategy_type)
            self.engine.start(timber_log, selected_product, selected_strategy)
            self._notify_ui("simulation_started", self.get_status())
            return True
        except RuntimeError:
            return False

    def pause(self) -> bool:
        """Pause the simulation.

        Returns:
            True if paused successfully, False if not running
        """
        if not self.engine.running:
            return False
        self.engine.pause()
        self._notify_ui("simulation_paused", self.get_status())
        return True

    def resume(self) -> bool:
        """Resume from pause.

        Returns:
            True if resumed successfully, False if not paused
        """
        if not self.engine.paused:
            return False
        self.engine.resume()
        self._notify_ui("simulation_resumed", self.get_status())
        return True

    def stop(self) -> bool:
        """Stop the simulation while preserving current state.

        Returns:
            True if stopped successfully, False if not running
        """
        if not self.engine.running:
            return False
        self.engine.stop()
        self._notify_ui("simulation_stopped", self.get_status())
        return True

    def reset(self) -> bool:
        """Reset the simulation to initial state.

        Returns:
            Always True
        """
        self.engine.reset()
        self._notify_ui("simulation_reset", self.get_status())
        return True

    def update(self, delta_time: float) -> None:
        """Advance the simulation by delta_time seconds (called by QTimer).

        This is the primary update method called periodically by the UI's timer loop.

        Args:
            delta_time: Time elapsed since last update (seconds)
        """
        if not self.engine.running or self.engine.paused:
            return

        # Advance the backend
        self.engine.update(delta_time * self.simulation_speed)

        # Notify UI of state changes
        self._notify_ui("simulation_updated", self.get_status())

    def get_status(self) -> dict:
        """Get the current simulation status snapshot.

        Returns:
            Dictionary with state, running, paused, time, error, and digital_twin snapshot
        """
        return self.engine.get_status()

    def get_digital_twin(self) -> DigitalTwin:
        """Get the digital twin reference for direct state inspection.

        Returns:
            The DigitalTwin instance (source of truth)
        """
        return self.engine.digital_twin

    def get_current_state(self) -> ProcessingState:
        """Get the current machine state from the state machine.

        Returns:
            The current ProcessingState
        """
        return self.engine.state_machine.get_current_state()

    def get_current_cut_plan(self):
        """Get the current cut plan if available.

        Returns:
            The current CutPlan or None
        """
        return self.engine.current_cut_plan

    def is_running(self) -> bool:
        """Check if simulation is actively running.

        Returns:
            True if running and not paused
        """
        return self.engine.running and not self.engine.paused

    def is_paused(self) -> bool:
        """Check if simulation is paused.

        Returns:
            True if paused
        """
        return self.engine.paused

    def is_idle(self) -> bool:
        """Check if simulation is in IDLE state.

        Returns:
            True if in IDLE state
        """
        return self.get_current_state() == ProcessingState.IDLE

    def subscribe(self, callback: Callable[[dict], None]) -> None:
        """Subscribe a UI callback to simulation updates.

        The callback will be called with the status snapshot whenever
        the simulation state changes.

        Args:
            callback: Function to call with status updates
        """
        self.ui_listeners.append(callback)

    def _notify_ui(self, event: str, status: dict) -> None:
        """Notify all UI listeners of a state change.

        Args:
            event: Event name (for logging)
            status: Current status snapshot
        """
        for callback in self.ui_listeners:
            try:
                callback(status)
            except Exception as err:
                print(f"UI listener error: {err}")
