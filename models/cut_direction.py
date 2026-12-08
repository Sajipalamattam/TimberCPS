"""Directions for planned sawing operations."""

from __future__ import annotations

from enum import Enum


class CutDirection(Enum):
    """Explicit orientation of a sawing operation."""

    CROSSCUT = "CROSSCUT"
    LONGITUDINAL = "LONGITUDINAL"