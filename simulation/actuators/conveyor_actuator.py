"""Conveyor actuator for the timber processing machine.

Manages virtual conveyor motion toward a target position.
Does not contain optimization logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ConveyorActuator:
    """Virtual conveyor belt that moves logs toward the cutting position.

    Tracks:
    - current_position: Where the conveyor currently is (meters)
    - target_position: Where the conveyor should move to (meters)
    - speed: How fast the conveyor moves (m/s)
    - moving: Whether the conveyor is currently moving

    The conveyor moves gradually toward the target position at the specified speed.
    """

    current_position: float = 0.0
    target_position: float = 0.0
    current_log_position: float = 0.0
    target_log_position: float = 0.0
    saw_station_position: float = 6.5
    speed: float = 0.5  # meters per second
    moving: bool = field(default=False, init=False)

    def move_to(self, target_position: float, target_log_position: float | None = None) -> None:
        """Command the conveyor to move to a target position.

        Args:
            target_position: The position to move to (meters)
        """
        if target_position < 0.0:
            raise ValueError(f"target_position must be >= 0, got {target_position}")

        self.target_position = target_position
        self.target_log_position = (
            target_position if target_log_position is None else target_log_position
        )
        self.moving = True

    def update(self, delta_time: float) -> None:
        """Update conveyor position based on elapsed time.

        The conveyor moves toward the target at the specified speed.
        Once the target is reached, the conveyor stops.

        Args:
            delta_time: Time elapsed since last update (seconds)
        """
        if not self.moving:
            self.moving = False
            return

        # Calculate distance and direction to target
        movement = self.speed * delta_time

        axial_distance = self.target_position - self.current_position
        if abs(axial_distance) <= movement:
            self.current_position = self.target_position
        else:
            self.current_position += movement if axial_distance > 0.0 else -movement

        log_distance = self.target_log_position - self.current_log_position
        if abs(log_distance) <= movement:
            self.current_log_position = self.target_log_position
        else:
            self.current_log_position += movement if log_distance > 0.0 else -movement

        self.moving = not self.is_at_log_target()

    def stop(self) -> None:
        """Stop the conveyor immediately."""
        self.moving = False

    def is_at_target(self) -> bool:
        """Check if the conveyor has reached its target position.

        Returns:
            True if within 1mm of target, False otherwise
        """
        return abs(self.current_position - self.target_position) < 0.001

    def is_at_log_target(self) -> bool:
        """Return whether the physical log translation reached its target."""
        return abs(self.current_log_position - self.target_log_position) < 0.001

    def is_moving(self) -> bool:
        """Check if the conveyor is currently moving.

        Returns:
            True if moving, False if stopped
        """
        return self.moving

    def __str__(self) -> str:
        """Return status string."""
        status = "moving" if self.moving else "idle"
        return (
            f"Conveyor({status}): {self.current_position:.3f}m "
            f"→ {self.target_position:.3f}m, log={self.current_log_position:.3f}m "
            f"→ {self.target_log_position:.3f}m @ {self.speed}m/s"
        )
