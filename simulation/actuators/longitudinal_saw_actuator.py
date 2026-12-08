"""Dedicated virtual actuator for one full-length longitudinal saw cut."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from models import LongitudinalCut


class LongitudinalSawState(Enum):
    """Lifecycle states for one longitudinal saw traversal."""

    IDLE = "idle"
    TRAVERSING = "traversing"
    COMPLETED = "completed"


@dataclass
class LongitudinalSawActuator:
    """Advance a longitudinal cut from its start to its end without accounting."""

    cutting_speed: float = 1.0
    state: LongitudinalSawState = field(default=LongitudinalSawState.IDLE, init=False)
    current_cut: LongitudinalCut | None = field(default=None, init=False)
    current_position: float = field(default=0.0, init=False)
    elapsed_time: float = field(default=0.0, init=False)
    duration: float = field(default=0.0, init=False)

    def __post_init__(self) -> None:
        """Validate the deterministic travel-speed configuration."""
        if self.cutting_speed <= 0:
            raise ValueError("cutting_speed must be positive")

    def start(self, cut: LongitudinalCut) -> bool:
        """Start one longitudinal traversal from the cut's start position."""
        if not isinstance(cut, LongitudinalCut):
            raise TypeError("cut must be a LongitudinalCut")
        if cut.kerf_width <= 0:
            raise ValueError("cut kerf_width must be positive")
        if cut.longitudinal_end_position <= cut.longitudinal_start_position:
            raise ValueError("cut longitudinal range must be positive")
        if self.state is not LongitudinalSawState.IDLE:
            return False

        cut_length = cut.longitudinal_end_position - cut.longitudinal_start_position
        self.current_cut = cut
        self.current_position = cut.longitudinal_start_position
        self.elapsed_time = 0.0
        self.duration = cut_length / self.cutting_speed
        self.state = LongitudinalSawState.TRAVERSING
        return True

    def update(self, delta_time: float) -> bool:
        """Advance traversal and return True only on the completion transition."""
        if delta_time < 0:
            raise ValueError("delta_time cannot be negative")
        if self.state is not LongitudinalSawState.TRAVERSING:
            return False

        self.elapsed_time = min(self.duration, self.elapsed_time + delta_time)
        progress = self.get_progress()
        start = self.current_cut.longitudinal_start_position
        end = self.current_cut.longitudinal_end_position
        self.current_position = start + (end - start) * progress
        if self.elapsed_time >= self.duration:
            self.current_position = end
            self.state = LongitudinalSawState.COMPLETED
            return True
        return False

    def reset(self) -> None:
        """Return the actuator to idle without creating an accounting event."""
        self.state = LongitudinalSawState.IDLE
        self.current_cut = None
        self.current_position = 0.0
        self.elapsed_time = 0.0
        self.duration = 0.0

    def is_active(self) -> bool:
        """Return whether a longitudinal traversal is in progress."""
        return self.state is LongitudinalSawState.TRAVERSING

    def is_completed(self) -> bool:
        """Return whether the current traversal has completed."""
        return self.state is LongitudinalSawState.COMPLETED

    def get_progress(self) -> float:
        """Return deterministic traversal progress bounded to ``[0.0, 1.0]``."""
        if self.duration <= 0:
            return 0.0
        return max(0.0, min(1.0, self.elapsed_time / self.duration))

    def get_current_cut(self) -> LongitudinalCut | None:
        """Return the currently executing cut, if any."""
        return self.current_cut

    def get_position(self) -> float:
        """Return the current longitudinal saw position."""
        return self.current_position

    def get_elapsed_time(self) -> float:
        """Return elapsed traversal time."""
        return self.elapsed_time

    def get_remaining_time(self) -> float:
        """Return remaining traversal time."""
        return max(0.0, self.duration - self.elapsed_time)

    def get_state(self) -> LongitudinalSawState:
        """Return the actuator lifecycle state."""
        return self.state