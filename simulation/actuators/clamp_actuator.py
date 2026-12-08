"""Clamp actuator for the timber processing machine.

Manages virtual log clamping and release.
Does not contain optimization logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ClampState(Enum):
    """States of the clamp."""

    OPEN = "open"
    CLAMPED = "clamped"

    def __str__(self) -> str:
        """Return display name."""
        return self.value.upper()


@dataclass
class ClampActuator:
    """Virtual clamp that holds logs in place during cutting.

    Tracks:
    - clamp_state: Whether the clamp is OPEN or CLAMPED
    - operation_status: Result of last operation

    Provides simple state transitions with validation to prevent
    inappropriate operations.
    """

    clamp_state: ClampState = ClampState.OPEN
    operation_status: str = field(default="initialized", init=False)

    def clamp(self) -> bool:
        """Clamp the log in place.

        Returns:
            True if clamping succeeded, False if already clamped
        """
        if self.clamp_state == ClampState.CLAMPED:
            self.operation_status = "already clamped"
            return False

        self.clamp_state = ClampState.CLAMPED
        self.operation_status = "clamped successfully"
        return True

    def release(self) -> bool:
        """Release the clamp.

        Returns:
            True if release succeeded, False if already open
        """
        if self.clamp_state == ClampState.OPEN:
            self.operation_status = "already open"
            return False

        self.clamp_state = ClampState.OPEN
        self.operation_status = "released successfully"
        return True

    def is_clamped(self) -> bool:
        """Check if the log is clamped.

        Returns:
            True if clamped, False if open
        """
        return self.clamp_state == ClampState.CLAMPED

    def is_open(self) -> bool:
        """Check if the clamp is open.

        Returns:
            True if open, False if clamped
        """
        return self.clamp_state == ClampState.OPEN

    def get_status(self) -> str:
        """Get the last operation status.

        Returns:
            Description of last operation result
        """
        return self.operation_status

    def __str__(self) -> str:
        """Return status string."""
        return f"Clamp({self.clamp_state}): {self.operation_status}"
