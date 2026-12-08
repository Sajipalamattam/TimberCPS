"""Focused validation for the four pre-frontend backend fixes."""

from __future__ import annotations

from copy import deepcopy

from simulation import ProcessingState
from test_simulation_engine_validation import create_engine, run_until_terminal


def main() -> None:
    """Validate snapshot safety, lifecycle behavior, reset, and conveyor start."""
    # Snapshot mutations must not reach live DigitalTwin or TimberLog objects.
    snapshot_engine = create_engine()
    snapshot_engine.start()
    snapshot = snapshot_engine.digital_twin.get_state_snapshot()
    snapshot["selected_product"].product_width = 999.0
    snapshot["metadata"]["changed"] = True
    snapshot["current_log"]["defects"].clear()
    snapshot["current_log"]["cut_history"].clear()
    assert snapshot_engine.digital_twin.selected_product.product_width != 999.0
    assert "changed" not in snapshot_engine.digital_twin.metadata
    assert snapshot_engine.digital_twin.current_log.defects
    assert not snapshot_engine.digital_twin.current_log.cut_history
    print("✓ Snapshot mutations do not affect live DigitalTwin or TimberLog")

    # A new run after reset must use a fresh copy of the original log.
    first_engine = create_engine()
    first_engine.start()
    run_until_terminal(first_engine)
    first_log = first_engine.digital_twin.current_log
    first_result = (
        first_engine.digital_twin.cuts_completed,
        first_engine.digital_twin.waste,
        first_engine.digital_twin.current_log.remaining_volume,
    )
    first_engine.reset()
    reset_log = first_engine.digital_twin.current_log
    assert reset_log is not first_log
    assert reset_log.remaining_volume == reset_log.initial_volume
    assert reset_log.cut_history == []
    assert reset_log.get_remaining_stock_intervals() == [(0.0, reset_log.length)]
    first_engine.start()
    run_until_terminal(first_engine)
    second_log = first_engine.digital_twin.current_log
    second_result = (
        first_engine.digital_twin.cuts_completed,
        first_engine.digital_twin.waste,
        first_engine.digital_twin.current_log.remaining_volume,
    )
    assert second_log is not first_log
    assert second_result == first_result
    print("✓ Reset creates a fresh original log and deterministic second run")

    # Stop is terminal for the current run and synchronizes actuator state.
    lifecycle_engine = create_engine()
    lifecycle_engine.start()
    for _ in range(5):
        lifecycle_engine.update(0.1)
    lifecycle_engine.stop()
    assert not lifecycle_engine.running
    assert lifecycle_engine.digital_twin.conveyor_state == (
        "moving" if lifecycle_engine.conveyor.is_moving() else "idle"
    )
    assert lifecycle_engine.digital_twin.rotator_state == (
        "rotating" if lifecycle_engine.rotator.is_rotating() else "idle"
    )
    try:
        lifecycle_engine.start()
    except RuntimeError:
        pass
    else:
        raise AssertionError("stopped engine unexpectedly restarted")
    assert not lifecycle_engine.running
    lifecycle_engine.reset()
    assert lifecycle_engine.state_machine.get_current_state() == ProcessingState.IDLE
    print("✓ Stop synchronizes actuator state and rejects unsafe restart")

    # The first movement command is issued on entry to positioning.
    conveyor_engine = create_engine()
    conveyor_engine.start()
    for _ in range(3):
        conveyor_engine.update(0.1)
    assert conveyor_engine.state_machine.get_current_state() == ProcessingState.MOVING_TO_POSITION
    assert conveyor_engine.conveyor.target_position > 0.0
    assert conveyor_engine.conveyor.is_moving()
    position_before = conveyor_engine.conveyor.current_position
    conveyor_engine.update(0.1)
    assert conveyor_engine.conveyor.current_position > position_before
    while not conveyor_engine.conveyor.is_at_target():
        conveyor_engine.update(0.1)
    print("✓ Initial conveyor command activates motion and reaches its target")

    print("BACKEND FIX VALIDATION PASSED")


if __name__ == "__main__":
    main()
