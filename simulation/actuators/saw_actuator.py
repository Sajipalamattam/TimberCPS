"""Saw actuator for the timber processing machine.

Manages virtual saw motion for cutting operations.
Does not contain material calculation logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SawState(Enum):
    """States of the saw."""

    HOME = "home"
    MOVING_DOWN = "moving_down"
    CUTTING = "cutting"
    MOVING_UP = "moving_up"

    def __str__(self) -> str:
        """Return display name."""
        return self.value.upper()


@dataclass
class SawActuator:
    """Virtual saw that performs cutting operations.

    Tracks:
    - saw_state: Current state (HOME, MOVING_DOWN, CUTTING, MOVING_UP)
    - home_position: Where the saw retracts to (meters, default 0)
    - cut_position: Where the saw moves to for cutting (meters, default -1)
    - current_position: Current saw position (meters)
    - movement_speed: Speed of saw movement (meters/second)
    - cutting_time: Duration of cut (seconds)
    - time_in_state: Elapsed time in current state

    The saw follows a logical sequence:
    1. HOME (ready state)
    2. Move down to cut position (MOVING_DOWN)
    3. Execute cut at position (CUTTING)
    4. Move back up to home (MOVING_UP)
    5. Return to HOME

    The actual material calculations stay in WasteCalculator, not here.
    """

    home_position: float = 0.0
    cut_position: float = -1.0
    current_position: float = field(default=0.0, init=False)
    movement_speed: float = 0.5  # meters per second
    cutting_time: float = 1.0  # seconds
    saw_state: SawState = field(default=SawState.HOME, init=False)
    time_in_state: float = field(default=0.0, init=False)
    cut_completed: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        """Initialize saw position."""
        self.current_position = self.home_position

    def move_to_cut_position(self) -> bool:
        """Command the saw to move to the cutting position.

        Returns:
            True if movement started successfully, False if not in HOME state
        """
        if self.saw_state != SawState.HOME:
            return False

        self.saw_state = SawState.MOVING_DOWN
        self.time_in_state = 0.0
        self.cut_completed = False
        return True

    def retract(self) -> bool:
        """Command the saw to retract to home position.

        Returns:
            True if retraction started, False if not in appropriate state
        """
        if self.saw_state not in (SawState.CUTTING, SawState.MOVING_UP):
            return False

        self.saw_state = SawState.MOVING_UP
        self.time_in_state = 0.0
        return True

    def update(self, delta_time: float) -> None:
        """Update saw position and state based on elapsed time.

        This method drives the state machine through:
        HOME → MOVING_DOWN → CUTTING → MOVING_UP → HOME

        Args:
            delta_time: Time elapsed since last update (seconds)
        """
        if self.saw_state == SawState.HOME:
            self.current_position = self.home_position
            return

        self.time_in_state += delta_time

        if self.saw_state == SawState.MOVING_DOWN:
            # Move toward cut position
            distance_to_cut = abs(self.cut_position - self.home_position)
            expected_time = distance_to_cut / self.movement_speed

            if self.time_in_state >= expected_time:
                # Reached cut position
                self.current_position = self.cut_position
                self.saw_state = SawState.CUTTING
                self.time_in_state = 0.0
            else:
                # Moving toward cut position
                progress = self.time_in_state / expected_time
                self.current_position = (
                    self.home_position
                    + (self.cut_position - self.home_position) * progress
                )

        elif self.saw_state == SawState.CUTTING:
            # Perform cutting
            if self.time_in_state >= self.cutting_time:
                # Cutting complete; the engine observes the completion flag
                # and then transitions this actuator to MOVING_UP.
                self.cut_completed = True
                self.saw_state = SawState.MOVING_UP
                self.time_in_state = 0.0
            # Position stays at cut_position during cutting

        elif self.saw_state == SawState.MOVING_UP:
            # Move back to home position
            distance_to_home = abs(self.home_position - self.cut_position)
            expected_time = distance_to_home / self.movement_speed

            if self.time_in_state >= expected_time:
                # Reached home position
                self.current_position = self.home_position
                self.saw_state = SawState.HOME
                self.time_in_state = 0.0
            else:
                # Moving toward home position
                progress = self.time_in_state / expected_time
                self.current_position = (
                    self.cut_position
                    + (self.home_position - self.cut_position) * progress
                )

    def cut(
        self, cut_position: float, cutting_duration: float = 1.0
    ) -> bool:
        """Perform a cut at the specified position.

        This is a convenience method that sets parameters and initiates movement.
        In a real system, this would coordinate with the digital twin.

        Args:
            cut_position: Position to cut at (meters)
            cutting_duration: How long to cut (seconds)

        Returns:
            True if cut initiated, False if not ready
        """
        if self.saw_state != SawState.HOME:
            return False

        self.cut_position = cut_position
        self.cutting_time = cutting_duration
        return self.move_to_cut_position()

    def is_at_cut_position(self) -> bool:
        """Check if the saw is at the cutting position.

        Returns:
            True if within 1mm of cut position, False otherwise
        """
        return abs(self.current_position - self.cut_position) < 0.001

    def is_retracted(self) -> bool:
        """Check if the saw is fully retracted to home.

        Returns:
            True if in HOME state, False otherwise
        """
        return self.saw_state == SawState.HOME

    def get_state(self) -> SawState:
        """Get current saw state.

        Returns:
            Current SawState
        """
        return self.saw_state

    def has_cut_completed(self) -> bool:
        """Check if a cut has been completed.

        Returns:
            True if a cut was executed, False otherwise
        """
        return self.cut_completed

    def get_position(self) -> float:
        """Get current saw position.

        Returns:
            Current position in meters
        """
        return self.current_position

    def __str__(self) -> str:
        """Return status string."""
        return (
            f"Saw({self.saw_state}): pos={self.current_position:.3f}m "
            f"home={self.home_position:.3f}m cut={self.cut_position:.3f}m"
        )
