"""Rotator actuator for the timber processing machine.

Manages virtual log rotation toward a target angle.
Does not contain optimization logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def normalize_angle(angle: float) -> float:
    """Normalize angle to range [0, 360).

    Args:
        angle: Angle in degrees

    Returns:
        Normalized angle in range [0, 360)
    """
    return angle % 360.0


def shortest_rotation_direction(current: float, target: float) -> tuple[float, float]:
    """Calculate the shortest rotation direction and distance.

    Args:
        current: Current angle in degrees
        target: Target angle in degrees

    Returns:
        Tuple of (normalized_current, normalized_target, direction)
        where direction is 1.0 (clockwise) or -1.0 (counter-clockwise)
    """
    current = normalize_angle(current)
    target = normalize_angle(target)

    # Calculate clockwise distance
    clockwise = (target - current) % 360.0

    # Counter-clockwise distance is 360 - clockwise
    counter_clockwise = 360.0 - clockwise

    # Choose the shorter direction
    if clockwise <= counter_clockwise:
        return current, target, 1.0  # Clockwise
    else:
        return current, target, -1.0  # Counter-clockwise


@dataclass
class RotatorActuator:
    """Virtual log rotator that rotates logs to target angles.

    Tracks:
    - current_rotation_angle: Current angle in degrees [0, 360)
    - target_rotation_angle: Target angle in degrees
    - rotation_speed: How fast rotation occurs (degrees/second)
    - rotating: Whether rotation is currently in progress

    Supported angles: 0°, 45°, 90°, 135°, 180°, 225°, 270°, 315°

    The rotator moves gradually from current to target using the shortest path.
    """

    current_rotation_angle: float = 0.0
    target_rotation_angle: float = 0.0
    rotation_speed: float = 45.0  # degrees per second
    rotating: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        """Initialize by normalizing angles."""
        self.current_rotation_angle = normalize_angle(self.current_rotation_angle)
        self.target_rotation_angle = normalize_angle(self.target_rotation_angle)

    def rotate_to(self, target_angle: float) -> None:
        """Command the rotator to rotate to a target angle.

        Args:
            target_angle: The angle to rotate to (degrees)

        Raises:
            ValueError if angle is invalid
        """
        if not isinstance(target_angle, (int, float)):
            raise ValueError(f"target_angle must be numeric, got {type(target_angle)}")

        self.target_rotation_angle = normalize_angle(target_angle)
        self.rotating = True

    def update(self, delta_time: float) -> None:
        """Update rotation based on elapsed time.

        The rotator rotates toward the target at the specified speed,
        choosing the shortest path.
        Once the target is reached, rotation stops.

        Args:
            delta_time: Time elapsed since last update (seconds)
        """
        if not self.rotating or self.is_at_target():
            self.rotating = False
            return

        # Calculate shortest path to target
        current_norm = normalize_angle(self.current_rotation_angle)
        target_norm = normalize_angle(self.target_rotation_angle)

        # Calculate clockwise and counter-clockwise distances
        clockwise_distance = (target_norm - current_norm) % 360.0
        counter_clockwise_distance = 360.0 - clockwise_distance

        # Choose shortest path
        if clockwise_distance <= counter_clockwise_distance:
            direction = 1.0
            distance_to_rotate = clockwise_distance
        else:
            direction = -1.0
            distance_to_rotate = counter_clockwise_distance

        # Calculate rotation for this time step
        rotation_amount = self.rotation_speed * delta_time * direction

        # Rotate toward target, but don't overshoot
        if abs(rotation_amount) >= distance_to_rotate:
            self.current_rotation_angle = self.target_rotation_angle
            self.rotating = False
        else:
            self.current_rotation_angle = normalize_angle(
                self.current_rotation_angle + rotation_amount
            )

    def stop(self) -> None:
        """Stop rotation immediately."""
        self.rotating = False

    def is_at_target(self) -> bool:
        """Check if the rotator has reached its target angle.

        Returns:
            True if within 0.1 degrees of target, False otherwise
        """
        current_norm = normalize_angle(self.current_rotation_angle)
        target_norm = normalize_angle(self.target_rotation_angle)

        # Calculate shortest angular distance
        angle_diff = abs(current_norm - target_norm)
        if angle_diff > 180.0:
            angle_diff = 360.0 - angle_diff

        return angle_diff < 0.1

    def is_rotating(self) -> bool:
        """Check if the rotator is currently rotating.

        Returns:
            True if rotating, False if stopped
        """
        return self.rotating

    def get_current_angle(self) -> float:
        """Get current rotation angle [0, 360).

        Returns:
            Current angle in degrees
        """
        return normalize_angle(self.current_rotation_angle)

    def __str__(self) -> str:
        """Return status string."""
        status = "rotating" if self.rotating else "idle"
        return (
            f"Rotator({status}): {self.get_current_angle():.1f}° "
            f"→ {normalize_angle(self.target_rotation_angle):.1f}° "
            f"@ {self.rotation_speed}°/s"
        )
