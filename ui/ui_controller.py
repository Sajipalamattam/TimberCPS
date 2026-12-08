"""Thin UI controller that observes the simulation and exposes controls."""

from __future__ import annotations

from typing import Any

from digital_twin import DigitalTwin


class UIController:
    """Controls the user-facing view without owning optimization or workflow logic.

    This class intentionally does not implement PySide6 widgets or animations.
    """

    def __init__(self, digital_twin: DigitalTwin | None = None) -> None:
        """Initialize the controller with a digital twin state source."""
        self.digital_twin = digital_twin

    def bind(self, digital_twin: DigitalTwin) -> None:
        """Bind the controller to a live digital twin."""
        raise NotImplementedError

    def update_view(self) -> None:
        """Refresh the current UI state from the live twin."""
        raise NotImplementedError

    def handle_start(self) -> None:
        """Trigger a start action from the UI layer."""
        raise NotImplementedError

    def get_state_snapshot(self) -> dict[str, Any]:
        """Return the current state needed by the view layer."""
        raise NotImplementedError
