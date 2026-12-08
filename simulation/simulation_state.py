"""Definition of the simulation state enumeration and associated data."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class SimulationState(str, Enum):
    """High-level lifecycle states for the timber processing simulation."""

    IDLE = "idle"
    LOADING_LOG = "loading_log"
    INITIALIZING_TWIN = "initializing_twin"
    ANALYZING_TIMBER = "analyzing_timber"
    OPTIMIZING_STRATEGY = "optimizing_strategy"
    CONVEYING = "conveying"
    ROTATING = "rotating"
    CLAMPING = "clamping"
    ADVANCING_SAW = "advancing_saw"
    CUTTING = "cutting"
    RETRACTING_SAW = "retracting_saw"
    RELEASING_CLAMP = "releasing_clamp"
    UPDATING_TWIN = "updating_twin"
    CALCULATING_WASTE = "calculating_waste"
    RE_OPTIMIZING = "re_optimizing"
    FINISHED_LOG = "finished_log"
    FINISHED_BATCH = "finished_batch"
    FAULT = "fault"


@dataclass
class SimulationSnapshot:
    """Lightweight state information for the simulation engine."""

    state: SimulationState
    log_id: str | None = None
    last_action: str | None = None
    progress: float = 0.0
    message: str = ""
