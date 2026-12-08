"""State machine for the timber processing CPS control workflow.

This module defines the operating states and valid transitions for the virtual
timber processing machine. It does NOT implement actual machine behavior,
only tracks which stage the machine is currently in.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class ProcessingState(Enum):
    """Valid states in the timber processing workflow."""

    IDLE = "idle"
    LOADING_LOG = "loading_log"
    ANALYZING_TIMBER = "analyzing_timber"
    OPTIMIZING = "optimizing"
    MOVING_TO_POSITION = "moving_to_position"
    ROTATING = "rotating"
    CLAMPING = "clamping"
    CUTTING = "cutting"
    RETRACTING_SAW = "retracting_saw"
    RELEASING = "releasing"
    UPDATING_TWIN = "updating_twin"
    CHECKING_REMAINING = "checking_remaining"
    COMPLETED = "completed"
    ERROR = "error"

    def __str__(self) -> str:
        """Return display name of the state."""
        return self.value.upper()


@dataclass
class StateTransition:
    """Record of one state transition in the machine workflow."""

    from_state: ProcessingState
    to_state: ProcessingState
    timestamp: float
    reason: Optional[str] = None

    def __str__(self) -> str:
        """Return human-readable transition description."""
        reason_str = f" ({self.reason})" if self.reason else ""
        return f"{self.from_state.value} → {self.to_state.value}{reason_str} @ {self.timestamp:.2f}s"


@dataclass
class StateMachine:
    """Manages the operating state and transitions for the timber processing machine.

    This state machine represents the control flow of the CPS (Cyber-Physical System).
    It maintains the current state, validates transitions, and tracks history.

    The state machine is intentionally separate from actual machine behavior:
    - Does NOT rotate timber
    - Does NOT move conveyor
    - Does NOT perform cuts
    - Does NOT calculate optimization
    - Only controls which stage the machine is currently in
    """

    current_state: ProcessingState = ProcessingState.IDLE
    transition_history: list[StateTransition] = field(default_factory=list)
    simulation_time: float = 0.0

    # Valid transitions: from_state -> list of valid to_states
    _VALID_TRANSITIONS: dict[ProcessingState, list[ProcessingState]] = field(
        default_factory=lambda: {
            ProcessingState.IDLE: [
                ProcessingState.LOADING_LOG,
                ProcessingState.ERROR,
            ],
            ProcessingState.LOADING_LOG: [
                ProcessingState.ANALYZING_TIMBER,
                ProcessingState.ERROR,
            ],
            ProcessingState.ANALYZING_TIMBER: [
                ProcessingState.OPTIMIZING,
                ProcessingState.ERROR,
            ],
            ProcessingState.OPTIMIZING: [
                ProcessingState.MOVING_TO_POSITION,
                ProcessingState.ERROR,
            ],
            ProcessingState.MOVING_TO_POSITION: [
                ProcessingState.ROTATING,
                ProcessingState.ERROR,
            ],
            ProcessingState.ROTATING: [
                ProcessingState.CLAMPING,
                ProcessingState.ERROR,
            ],
            ProcessingState.CLAMPING: [
                ProcessingState.CUTTING,
                ProcessingState.ERROR,
            ],
            ProcessingState.CUTTING: [
                ProcessingState.RETRACTING_SAW,
                ProcessingState.ERROR,
            ],
            ProcessingState.RETRACTING_SAW: [
                ProcessingState.RELEASING,
                ProcessingState.ERROR,
            ],
            ProcessingState.RELEASING: [
                ProcessingState.UPDATING_TWIN,
                ProcessingState.ERROR,
            ],
            ProcessingState.UPDATING_TWIN: [
                ProcessingState.CHECKING_REMAINING,
                ProcessingState.ERROR,
            ],
            ProcessingState.CHECKING_REMAINING: [
                ProcessingState.OPTIMIZING,  # Loop back to optimize if material remains
                ProcessingState.COMPLETED,  # Move to completed if no material remains
                ProcessingState.ERROR,
            ],
            ProcessingState.COMPLETED: [
                ProcessingState.IDLE,  # Can reset from completed
                ProcessingState.ERROR,
            ],
            ProcessingState.ERROR: [
                ProcessingState.IDLE,  # Can always reset from error
                ProcessingState.ERROR,  # Can transition error->error if multiple errors
            ],
        },
        init=False,
    )

    def __post_init__(self) -> None:
        """Initialize the state machine after dataclass construction."""
        # Ensure valid transitions dict is set
        if not self._VALID_TRANSITIONS:
            self._VALID_TRANSITIONS = {
                ProcessingState.IDLE: [
                    ProcessingState.LOADING_LOG,
                    ProcessingState.ERROR,
                ],
                ProcessingState.LOADING_LOG: [
                    ProcessingState.ANALYZING_TIMBER,
                    ProcessingState.ERROR,
                ],
                ProcessingState.ANALYZING_TIMBER: [
                    ProcessingState.OPTIMIZING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.OPTIMIZING: [
                    ProcessingState.MOVING_TO_POSITION,
                    ProcessingState.ERROR,
                ],
                ProcessingState.MOVING_TO_POSITION: [
                    ProcessingState.ROTATING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.ROTATING: [
                    ProcessingState.CLAMPING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.CLAMPING: [
                    ProcessingState.CUTTING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.CUTTING: [
                    ProcessingState.RETRACTING_SAW,
                    ProcessingState.ERROR,
                ],
                ProcessingState.RETRACTING_SAW: [
                    ProcessingState.RELEASING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.RELEASING: [
                    ProcessingState.UPDATING_TWIN,
                    ProcessingState.ERROR,
                ],
                ProcessingState.UPDATING_TWIN: [
                    ProcessingState.CHECKING_REMAINING,
                    ProcessingState.ERROR,
                ],
                ProcessingState.CHECKING_REMAINING: [
                    ProcessingState.OPTIMIZING,
                    ProcessingState.COMPLETED,
                    ProcessingState.ERROR,
                ],
                ProcessingState.COMPLETED: [
                    ProcessingState.IDLE,
                    ProcessingState.ERROR,
                ],
                ProcessingState.ERROR: [
                    ProcessingState.IDLE,
                    ProcessingState.ERROR,
                ],
            }

    def transition(self, new_state: ProcessingState, reason: Optional[str] = None) -> bool:
        """Attempt to transition to a new state.

        Args:
            new_state: The desired next state
            reason: Optional description of why the transition occurred

        Returns:
            True if the transition was valid and executed, False otherwise

        Raises:
            ValueError if the new_state is invalid
        """
        if not isinstance(new_state, ProcessingState):
            raise ValueError(f"new_state must be a ProcessingState, got {type(new_state)}")

        # Check if this transition is valid
        valid_next_states = self._VALID_TRANSITIONS.get(self.current_state, [])
        if new_state not in valid_next_states:
            return False

        # Record the transition
        transition = StateTransition(
            from_state=self.current_state,
            to_state=new_state,
            timestamp=self.simulation_time,
            reason=reason,
        )
        self.transition_history.append(transition)

        # Update current state
        self.current_state = new_state
        return True

    def get_current_state(self) -> ProcessingState:
        """Return the current operating state."""
        return self.current_state

    def get_valid_transitions(self) -> list[ProcessingState]:
        """Return list of valid next states from current state."""
        return self._VALID_TRANSITIONS.get(self.current_state, [])

    def is_processing_complete(self) -> bool:
        """Return True if the machine has completed all processing."""
        return self.current_state == ProcessingState.COMPLETED

    def is_error_state(self) -> bool:
        """Return True if the machine is in an error state."""
        return self.current_state == ProcessingState.ERROR

    def is_idle(self) -> bool:
        """Return True if the machine is idle."""
        return self.current_state == ProcessingState.IDLE

    def reset(self) -> bool:
        """Reset the machine to IDLE state.

        Returns:
            True if reset was successful, False if not allowed from current state
        """
        if ProcessingState.IDLE not in self._VALID_TRANSITIONS.get(self.current_state, []):
            return False

        transition = StateTransition(
            from_state=self.current_state,
            to_state=ProcessingState.IDLE,
            timestamp=self.simulation_time,
            reason="manual reset",
        )
        self.transition_history.append(transition)
        self.current_state = ProcessingState.IDLE
        return True

    def update_simulation_time(self, time_seconds: float) -> None:
        """Update the simulation clock.

        Args:
            time_seconds: Current simulation time in seconds
        """
        self.simulation_time = float(time_seconds)

    def get_transition_history(self) -> list[StateTransition]:
        """Return the complete transition history."""
        return list(self.transition_history)

    def get_transition_summary(self) -> str:
        """Return a formatted summary of all transitions."""
        if not self.transition_history:
            return "No transitions recorded"

        lines = ["Transition History:"]
        lines.append("=" * 80)
        for i, transition in enumerate(self.transition_history, 1):
            lines.append(f"{i:2d}. {transition}")
        return "\n".join(lines)

    def __str__(self) -> str:
        """Return current state as string."""
        return str(self.current_state)
