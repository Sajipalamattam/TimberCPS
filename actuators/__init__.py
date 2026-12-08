"""Deprecated compatibility imports for the actuator package.

The authoritative implementations live in ``simulation.actuators``.
"""

from simulation.actuators import (
    ClampActuator,
    ConveyorActuator,
    LongitudinalSawActuator,
    LongitudinalSawState,
    RotatorActuator,
    SawActuator,
)

__all__ = [
    "ClampActuator",
    "ConveyorActuator",
    "LongitudinalSawActuator",
    "LongitudinalSawState",
    "RotatorActuator",
    "SawActuator",
]
