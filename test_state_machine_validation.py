"""Validation test for the timber processing state machine.

This test verifies that the StateMachine correctly implements the CPS control
workflow with proper state management and transition validation.
"""

import sys

from simulation import ProcessingState, StateMachine, StateTransition


def main():
    """Run comprehensive state machine validation tests."""
    # Verify no PySide6 imports
    pyside_modules = [mod for mod in sys.modules if "PySide" in mod]
    assert not pyside_modules, f"PySide6 found in sys.modules: {pyside_modules}"

    print("=" * 80)
    print("STATE MACHINE VALIDATION TEST SUITE")
    print("=" * 80)

    # Test 1: Initial state is IDLE
    print("\n1. INITIAL STATE CHECK")
    print("-" * 40)
    machine = StateMachine()
    assert machine.get_current_state() == ProcessingState.IDLE, "Initial state should be IDLE"
    assert machine.is_idle(), "is_idle() should return True"
    assert not machine.is_processing_complete(), "Should not be complete initially"
    assert not machine.is_error_state(), "Should not be in error initially"
    print("✓ Initial state is IDLE")
    print("✓ is_idle() returns True")
    print("✓ is_processing_complete() returns False")
    print("✓ is_error_state() returns False")

    # Test 2: Valid transitions work
    print("\n2. VALID TRANSITION CHECK")
    print("-" * 40)
    machine.update_simulation_time(0.0)

    # IDLE → LOADING_LOG
    success = machine.transition(ProcessingState.LOADING_LOG, "starting production")
    assert success, "IDLE → LOADING_LOG should succeed"
    assert machine.get_current_state() == ProcessingState.LOADING_LOG
    print(f"✓ IDLE → LOADING_LOG (success)")

    # LOADING_LOG → ANALYZING_TIMBER
    success = machine.transition(ProcessingState.ANALYZING_TIMBER)
    assert success, "LOADING_LOG → ANALYZING_TIMBER should succeed"
    assert machine.get_current_state() == ProcessingState.ANALYZING_TIMBER
    print(f"✓ LOADING_LOG → ANALYZING_TIMBER (success)")

    # ANALYZING_TIMBER → OPTIMIZING
    success = machine.transition(ProcessingState.OPTIMIZING)
    assert success, "ANALYZING_TIMBER → OPTIMIZING should succeed"
    assert machine.get_current_state() == ProcessingState.OPTIMIZING
    print(f"✓ ANALYZING_TIMBER → OPTIMIZING (success)")

    # Test 3: Invalid transitions are rejected
    print("\n3. INVALID TRANSITION CHECK")
    print("-" * 40)

    # Try to transition from OPTIMIZING to IDLE (should fail)
    success = machine.transition(ProcessingState.IDLE)
    assert not success, "OPTIMIZING → IDLE should fail"
    assert machine.get_current_state() == ProcessingState.OPTIMIZING, "State should not change"
    print("✓ OPTIMIZING → IDLE (rejected, as expected)")

    # Try to transition from OPTIMIZING to COMPLETED (should fail)
    success = machine.transition(ProcessingState.COMPLETED)
    assert not success, "OPTIMIZING → COMPLETED should fail"
    print("✓ OPTIMIZING → COMPLETED (rejected, as expected)")

    # Try to transition from OPTIMIZING to LOADING_LOG (should fail)
    success = machine.transition(ProcessingState.LOADING_LOG)
    assert not success, "OPTIMIZING → LOADING_LOG should fail"
    print("✓ OPTIMIZING → LOADING_LOG (rejected, as expected)")

    # Test 4: Complete normal production sequence
    print("\n4. COMPLETE PRODUCTION CYCLE CHECK")
    print("-" * 40)
    machine = StateMachine()
    machine.update_simulation_time(0.0)

    expected_sequence = [
        (ProcessingState.LOADING_LOG, "load"),
        (ProcessingState.ANALYZING_TIMBER, "analyze"),
        (ProcessingState.OPTIMIZING, "optimize"),
        (ProcessingState.MOVING_TO_POSITION, "move"),
        (ProcessingState.ROTATING, "rotate"),
        (ProcessingState.CLAMPING, "clamp"),
        (ProcessingState.CUTTING, "cut"),
        (ProcessingState.RETRACTING_SAW, "retract"),
        (ProcessingState.RELEASING, "release"),
        (ProcessingState.UPDATING_TWIN, "update"),
        (ProcessingState.CHECKING_REMAINING, "check"),
        (ProcessingState.COMPLETED, "done"),
    ]

    for i, (next_state, reason) in enumerate(expected_sequence):
        machine.update_simulation_time(float(i))
        success = machine.transition(next_state, reason)
        assert success, f"Transition to {next_state} should succeed"
        assert machine.get_current_state() == next_state, f"Should be in {next_state}"
        print(f"✓ Step {i+1:2d}: {next_state.value} ({reason})")

    assert machine.is_processing_complete(), "Should be complete after full sequence"
    print("\n✓ Complete production sequence executed successfully")

    # Test 5: CHECKING_REMAINING can transition back to OPTIMIZING
    print("\n5. LOOP BACK TO OPTIMIZING CHECK")
    print("-" * 40)
    machine = StateMachine()
    machine.update_simulation_time(0.0)

    # Get to CHECKING_REMAINING
    for state in [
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
    ]:
        machine.transition(state)

    assert machine.get_current_state() == ProcessingState.CHECKING_REMAINING
    print(f"Current state: {machine.get_current_state()}")

    # Transition back to OPTIMIZING (material remains)
    success = machine.transition(ProcessingState.OPTIMIZING, "material remains")
    assert success, "CHECKING_REMAINING → OPTIMIZING should succeed"
    assert machine.get_current_state() == ProcessingState.OPTIMIZING
    print("✓ CHECKING_REMAINING → OPTIMIZING (for next cut)")

    # Test 6: CHECKING_REMAINING can transition to COMPLETED
    print("\n6. COMPLETE PROCESSING CHECK")
    print("-" * 40)
    machine = StateMachine()

    # Get to CHECKING_REMAINING
    for state in [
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
    ]:
        machine.transition(state)

    # Transition to COMPLETED (no material remains)
    success = machine.transition(ProcessingState.COMPLETED, "no material remains")
    assert success, "CHECKING_REMAINING → COMPLETED should succeed"
    assert machine.get_current_state() == ProcessingState.COMPLETED
    assert machine.is_processing_complete(), "is_processing_complete() should return True"
    print("✓ CHECKING_REMAINING → COMPLETED (production done)")

    # Test 7: ERROR state works
    print("\n7. ERROR STATE CHECK")
    print("-" * 40)
    machine = StateMachine()
    machine.update_simulation_time(0.0)

    # Transition to ERROR from IDLE
    success = machine.transition(ProcessingState.ERROR, "sensor failure")
    assert success, "IDLE → ERROR should succeed"
    assert machine.is_error_state(), "is_error_state() should return True"
    print("✓ IDLE → ERROR (error detected)")
    print("✓ is_error_state() returns True")

    # Transition to ERROR from ERROR (multiple errors)
    success = machine.transition(ProcessingState.ERROR, "additional error")
    assert success, "ERROR → ERROR should succeed"
    assert machine.is_error_state(), "Should still be in error state"
    print("✓ ERROR → ERROR (multiple errors handled)")

    # Test 8: Reset returns to IDLE
    print("\n8. RESET FUNCTIONALITY CHECK")
    print("-" * 40)

    # Reset from ERROR state
    machine = StateMachine()
    machine.transition(ProcessingState.ERROR)
    success = machine.reset()
    assert success, "Reset from ERROR should succeed"
    assert machine.is_idle(), "Should be IDLE after reset"
    print("✓ ERROR → IDLE (via reset)")

    # Reset from COMPLETED state
    machine = StateMachine()
    for state in [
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
    ]:
        machine.transition(state)

    success = machine.reset()
    assert success, "Reset from COMPLETED should succeed"
    assert machine.is_idle(), "Should be IDLE after reset"
    assert machine.get_current_state() == ProcessingState.IDLE
    print("✓ COMPLETED → IDLE (via reset)")

    # Test that reset fails from invalid states
    machine = StateMachine()
    machine.transition(ProcessingState.LOADING_LOG)
    success = machine.reset()
    assert not success, "Reset from LOADING_LOG should fail"
    print("✓ Reset from LOADING_LOG (rejected, as expected)")

    # Test 9: Transition history is recorded
    print("\n9. TRANSITION HISTORY CHECK")
    print("-" * 40)
    machine = StateMachine()
    machine.update_simulation_time(0.0)

    transitions_to_make = [
        (ProcessingState.LOADING_LOG, "start", 0.0),
        (ProcessingState.ANALYZING_TIMBER, "analyze", 1.0),
        (ProcessingState.OPTIMIZING, "optimize", 2.0),
        (ProcessingState.ERROR, "error", 3.0),
    ]

    for i, (state, reason, time) in enumerate(transitions_to_make):
        machine.update_simulation_time(time)
        machine.transition(state, reason)

    history = machine.get_transition_history()
    assert len(history) == len(transitions_to_make), "All transitions should be recorded"
    print(f"✓ Recorded {len(history)} transitions")

    # Verify transition details
    assert history[0].from_state == ProcessingState.IDLE
    assert history[0].to_state == ProcessingState.LOADING_LOG
    assert history[0].reason == "start"
    assert history[0].timestamp == 0.0
    print("✓ First transition details correct")

    assert history[-1].from_state == ProcessingState.OPTIMIZING
    assert history[-1].to_state == ProcessingState.ERROR
    assert history[-1].reason == "error"
    assert history[-1].timestamp == 3.0
    print("✓ Last transition details correct")

    # Verify string representation
    history_str = machine.get_transition_summary()
    assert "Transition History:" in history_str
    assert len(history_str) > 0
    print("✓ Transition summary generated")

    # Test 10: No PySide6 imports
    print("\n10. PYSIDE6 IMPORT CHECK")
    print("-" * 40)
    pyside_modules = [mod for mod in sys.modules if "PySide" in mod]
    assert not pyside_modules, f"PySide6 should not be imported: {pyside_modules}"
    print("✓ No PySide6 imports detected")

    # Final summary
    print("\n" + "=" * 80)
    print("FULL PRODUCTION CYCLE SEQUENCE")
    print("=" * 80)
    machine = StateMachine()
    machine.update_simulation_time(0.0)

    full_cycle = [
        (ProcessingState.LOADING_LOG, "Load log from deck"),
        (ProcessingState.ANALYZING_TIMBER, "Scan for defects and dimensions"),
        (ProcessingState.OPTIMIZING, "Calculate best cut strategy"),
        (ProcessingState.MOVING_TO_POSITION, "Position log to cut start"),
        (ProcessingState.ROTATING, "Rotate log to optimal angle"),
        (ProcessingState.CLAMPING, "Clamp log in place"),
        (ProcessingState.CUTTING, "Execute saw cut"),
        (ProcessingState.RETRACTING_SAW, "Retract saw blade"),
        (ProcessingState.RELEASING, "Release log from clamp"),
        (ProcessingState.UPDATING_TWIN, "Update digital twin state"),
        (ProcessingState.CHECKING_REMAINING, "Check if material remains"),
    ]

    print("\nPRODUCTION WORKFLOW:\n")
    for i, (state, description) in enumerate(full_cycle, 1):
        machine.update_simulation_time(float(i - 1))
        success = machine.transition(state)
        status = "✓" if success else "✗"
        print(f"{i:2d}. {status} {state.value:20s} - {description}")

    print(f"\n{'':3}DECISION POINT: {machine.get_current_state().value}")
    print(f"\n{'':3}Option A: Material remains")

    machine_a = StateMachine()
    for state in [s[0] for s in full_cycle]:
        machine_a.transition(state)
    machine_a.update_simulation_time(11.0)
    success_a = machine_a.transition(ProcessingState.OPTIMIZING, "another cut needed")
    print(f"{'':5}→ OPTIMIZING (loop back for next cut)")

    print(f"\n{'':3}Option B: No material remains")
    machine_b = StateMachine()
    for state in [s[0] for s in full_cycle]:
        machine_b.transition(state)
    machine_b.update_simulation_time(11.0)
    success_b = machine_b.transition(ProcessingState.COMPLETED, "production complete")
    print(f"{'':5}→ COMPLETED (end production)")

    print("\n" + "=" * 80)
    print("VALIDATION RESULTS")
    print("=" * 80)
    print("\n✓ Test 1:  Initial state is IDLE")
    print("✓ Test 2:  Valid transitions work")
    print("✓ Test 3:  Invalid transitions are rejected")
    print("✓ Test 4:  Complete production sequence can be executed")
    print("✓ Test 5:  CHECKING_REMAINING → OPTIMIZING (loop)")
    print("✓ Test 6:  CHECKING_REMAINING → COMPLETED")
    print("✓ Test 7:  ERROR state works")
    print("✓ Test 8:  Reset returns to IDLE")
    print("✓ Test 9:  Transition history is recorded")
    print("✓ Test 10: No PySide6 imports")

    print("\n" + "=" * 80)
    print("ALL VALIDATION TESTS PASSED")
    print("=" * 80)
    print("\nState Machine Status:")
    print(f"  - Total states defined: {len(ProcessingState)}")
    print(f"  - State transitions tracked: Yes")
    print(f"  - Invalid transitions rejected: Yes")
    print(f"  - Transition history recorded: Yes")
    print(f"  - Error handling: Yes")
    print(f"  - Reset capability: Yes")
    print(f"  - CPS-ready: Yes")
    print()


if __name__ == "__main__":
    main()
