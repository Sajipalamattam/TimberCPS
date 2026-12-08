"""Configuration loader for JSON-based application defaults."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class ConfigLoader:
    """Loads configuration values from JSON files into the application."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        """Initialize the configuration loader."""
        self.config_path = Path(config_path) if config_path is not None else None

    def load(self) -> dict[str, Any]:
        """Load and return configuration data."""
        raise NotImplementedError

    def save(self, data: dict[str, Any], output_path: str | Path | None = None) -> None:
        """Persist configuration data to a JSON file."""
        raise NotImplementedError
