"""Thin orchestration layer that executes a single configured experiment."""

from __future__ import annotations

from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import CutPlanner, OptimizationEngine, SawingStrategy, create_sawing_strategy
from simulation import ClampActuator, ConveyorActuator, ProcessingState, RotatorActuator, SawActuator, SimulationEngine, StateMachine

from .experiment_configuration import ExperimentConfiguration
from .experiment_result import ExperimentResult


class ExperimentRunner:
    """Execute one ExperimentConfiguration against the real backend engine."""

    def __init__(self, timestep: float = 0.1, maximum_steps: int = 10000) -> None:
        if timestep <= 0:
            raise ValueError("timestep must be positive")
        if maximum_steps <= 0:
            raise ValueError("maximum_steps must be positive")
        self.timestep = timestep
        self.maximum_steps = maximum_steps

    def run(self, configuration: ExperimentConfiguration) -> ExperimentResult:
        if not isinstance(configuration, ExperimentConfiguration):
            raise TypeError("configuration must be an ExperimentConfiguration")

        fresh_log = configuration.create_fresh_log()
        product = ProductDefinition.get_product(configuration.product_name)
        strategy: SawingStrategy = create_sawing_strategy(configuration.strategy_type)

        digital_twin = DigitalTwin(current_log=fresh_log, selected_product=product)
        engine = SimulationEngine(
            digital_twin=digital_twin,
            optimizer=OptimizationEngine(),
            cut_planner=CutPlanner(sawing_strategy=strategy),
            state_machine=StateMachine(),
            conveyor=ConveyorActuator(speed=configuration.simulation_config.conveyor_speed),
            rotator=RotatorActuator(rotation_speed=configuration.simulation_config.rotation_speed),
            clamp=ClampActuator(),
            saw=SawActuator(
                movement_speed=configuration.simulation_config.saw_movement_speed,
                cutting_time=configuration.simulation_config.cutting_time,
            ),
            timber_log=fresh_log,
            product=product,
        )

        engine.start(timber_log=fresh_log, product=product, sawing_strategy=strategy)

        for _ in range(self.maximum_steps):
            state = engine.state_machine.get_current_state()
            if state in (ProcessingState.COMPLETED, ProcessingState.ERROR):
                break
            engine.update(self.timestep)
        else:
            final_state = engine.state_machine.get_current_state()
            raise RuntimeError(
                f"Experiment safety limit reached before terminal state. Final state: {final_state.value}"
            )

        if engine.state_machine.is_error_state():
            status = ProcessingState.ERROR.value
            engine.digital_twin.create_production_summary(status)
        else:
            status = engine.state_machine.get_current_state().value
            engine.digital_twin.create_production_summary(status)

        return ExperimentResult.from_engine(configuration, engine, final_status=status)


__all__ = ["ExperimentRunner"]
