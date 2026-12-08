"""Deterministic end-to-end validation for SimulationEngine."""

from __future__ import annotations

import sys

from data import LogGenerator
from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import CutPlanner, OptimizationEngine
from simulation import (
    ClampActuator,
    ConveyorActuator,
    ProcessingState,
    RotatorActuator,
    SawActuator,
    SimulationEngine,
    StateMachine,
)


def create_engine() -> SimulationEngine:
    """Create a deterministic engine with all explicit dependencies."""
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Firewood")
    twin = DigitalTwin(current_log=log, selected_product=product)
    return SimulationEngine(
        digital_twin=twin,
        optimizer=OptimizationEngine(),
        cut_planner=CutPlanner(),
        state_machine=StateMachine(),
        conveyor=ConveyorActuator(speed=1.0),
        rotator=RotatorActuator(rotation_speed=90.0),
        clamp=ClampActuator(),
        saw=SawActuator(movement_speed=1.0, cutting_time=0.2),
    )


def run_until_terminal(engine: SimulationEngine, maximum_steps: int = 10000) -> int:
    """Advance an engine at 0.1 seconds until COMPLETED or ERROR."""
    for step in range(maximum_steps):
        engine.update(0.1)
        if engine.state_machine.get_current_state() in (
            ProcessingState.COMPLETED,
            ProcessingState.ERROR,
        ):
            return step + 1
    raise AssertionError("Simulation exceeded maximum step count")


def main() -> None:
    """Run SimulationEngine validation checks."""
    assert not [name for name in sys.modules if "PySide" in name]
    engine = create_engine()
    assert engine.state_machine.get_current_state() == ProcessingState.IDLE

    engine.start()
    assert engine.running
    assert engine.state_machine.get_current_state() == ProcessingState.LOADING_LOG

    engine.update(0.1)
    state_before_pause = engine.state_machine.get_current_state()
    time_before_pause = engine.state_machine.simulation_time
    position_before_pause = engine.conveyor.current_position
    engine.pause()
    engine.update(0.1)
    assert engine.state_machine.get_current_state() == state_before_pause
    assert engine.state_machine.simulation_time == time_before_pause
    assert engine.conveyor.current_position == position_before_pause
    engine.resume()

    steps = run_until_terminal(engine)
    assert steps < 10000
    assert engine.state_machine.get_current_state() == ProcessingState.COMPLETED
    twin = engine.digital_twin
    assert twin.current_log is not None
    assert twin.cuts_completed > 1
    assert len(twin.current_log.cut_history) == twin.cuts_completed
    assert twin.current_log.remaining_volume < twin.current_log.initial_volume
    assert twin.waste > 0.0
    assert twin.utilization > 0.0
    assert engine.current_cut_plan is not None

    trace_states = [entry.state for entry in engine.get_trace()]
    expected_states = {
        ProcessingState.LOADING_LOG,
        ProcessingState.ANALYZING_TIMBER,
        ProcessingState.OPTIMIZING,
        ProcessingState.MOVING_TO_POSITION,
        ProcessingState.ROTATING,
        ProcessingState.CLAMPING,
        ProcessingState.CUTTING,
        ProcessingState.RETRACTING_SAW,
        ProcessingState.RELEASING,
        ProcessingState.UPDATING_TWIN,
        ProcessingState.CHECKING_REMAINING,
        ProcessingState.COMPLETED,
    }
    assert expected_states.issubset(set(trace_states))
    assert sum(state == ProcessingState.OPTIMIZING for state in trace_states) > 1
    assert sum(entry.event == "cut_completed" for entry in engine.get_trace()) == twin.cuts_completed

    completed_trace = engine.get_trace()
    completed_cuts = twin.cuts_completed
    completed_waste = twin.waste
    completed_utilization = twin.utilization
    completed_remaining = twin.current_log.remaining_volume
    completed_time = twin.processing_time

    # An actuator rejection must stop the engine and enter ERROR.
    failing_engine = create_engine()
    failing_engine.saw.cut = lambda *args, **kwargs: False  # type: ignore[method-assign]
    failing_engine.start()
    for _ in range(100):
        failing_engine.update(0.1)
        if failing_engine.state_machine.is_error_state():
            break
    assert failing_engine.state_machine.is_error_state()
    assert not failing_engine.running
    assert failing_engine.error_message

    # Reset restores the complete system to its initial state.
    engine.reset()
    assert engine.state_machine.get_current_state() == ProcessingState.IDLE
    assert engine.state_machine.simulation_time == 0.0
    assert not engine.running
    assert engine.current_cut_plan is None
    assert engine.digital_twin.current_log is not None
    assert engine.digital_twin.cuts_completed == 0
    assert engine.digital_twin.waste == 0.0
    assert engine.digital_twin.utilization == 0.0
    assert engine.digital_twin.current_log.remaining_volume == engine.digital_twin.current_log.initial_volume
    assert engine.conveyor.current_position == 0.0
    assert engine.rotator.get_current_angle() == 0.0
    assert engine.clamp.is_open()
    assert engine.saw.is_retracted()
    assert not [name for name in sys.modules if "PySide" in name]

    print("SIMULATION ENGINE VALIDATION PASSED")
    print("STATE TRACE:")
    printed_states: list[ProcessingState] = []
    for entry in completed_trace:
        if entry.state not in printed_states:
            printed_states.append(entry.state)
    print(" -> ".join(state.value for state in printed_states))
    print("FINAL STATE: COMPLETED")
    print(f"Cuts completed: {completed_cuts}")
    print(f"Rotations used: {completed_cuts} recorded cut rotations")
    print(f"Final waste: {completed_waste:.6f}")
    print(f"Final utilization: {completed_utilization:.2f}%")
    print(f"Remaining material: {completed_remaining:.6f}")
    print(f"Simulation time: {completed_time:.1f}s")
    print(f"Completed run steps: {steps}")
    print("RESET CHECK: state=idle, cuts=0, time=0.0s")


if __name__ == "__main__":
    main()
