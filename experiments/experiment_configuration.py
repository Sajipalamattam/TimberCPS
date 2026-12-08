"""Immutable input configuration for a single controlled experiment."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from models import DefectRegion, ProductDefinition, TimberLog
from optimization.sawing_strategy import SawingStrategyType


@dataclass(frozen=True)
class SimulationConfig:
    """Small immutable runtime configuration relevant to reproducible strategy comparison."""

    conveyor_speed: float = 0.5
    rotation_speed: float = 45.0
    saw_movement_speed: float = 0.5
    cutting_time: float = 1.0
    simulation_tick_seconds: float = 0.1

    def __post_init__(self) -> None:
        """Validate only the values that materially affect the repeatable runtime conditions."""
        if self.conveyor_speed <= 0:
            raise ValueError("conveyor_speed must be positive")
        if self.rotation_speed <= 0:
            raise ValueError("rotation_speed must be positive")
        if self.saw_movement_speed <= 0:
            raise ValueError("saw_movement_speed must be positive")
        if self.cutting_time <= 0:
            raise ValueError("cutting_time must be positive")
        if self.simulation_tick_seconds <= 0:
            raise ValueError("simulation_tick_seconds must be positive")


@dataclass(frozen=True)
class TimberLogSpec:
    """Immutable, copy-safe specification for recreating a fresh TimberLog instance."""

    timber_id: str
    wood_type: str
    length: float
    diameter: float
    quality: float
    defects: tuple[DefectRegion, ...] = ()

    def __post_init__(self) -> None:
        """Validate the log specification and freeze the defect tuple."""
        if not self.timber_id.strip():
            raise ValueError("timber_id cannot be empty")
        if not self.wood_type.strip():
            raise ValueError("wood_type cannot be empty")
        if self.length <= 0:
            raise ValueError("length must be positive")
        if self.diameter <= 0:
            raise ValueError("diameter must be positive")
        if self.quality < 0:
            raise ValueError("quality cannot be negative")

        normalized_defects = tuple(deepcopy(defect) for defect in self.defects)
        for defect in normalized_defects:
            if not isinstance(defect, DefectRegion):
                raise ValueError("Each defect must be a DefectRegion instance")
        object.__setattr__(self, "defects", normalized_defects)

    @classmethod
    def from_log(cls, log: TimberLog) -> "TimberLogSpec":
        """Create a log specification from the current runtime TimberLog structure."""
        if not isinstance(log, TimberLog):
            raise TypeError("log must be a TimberLog instance")
        return cls(
            timber_id=log.timber_id,
            wood_type=log.wood_type,
            length=log.length,
            diameter=log.diameter,
            quality=log.quality,
            defects=tuple(deepcopy(defect) for defect in log.defects),
        )

    def create_log(self) -> TimberLog:
        """Create a fresh TimberLog with an equivalent geometry and defect layout."""
        log = TimberLog(
            timber_id=self.timber_id,
            wood_type=self.wood_type,
            length=self.length,
            diameter=self.diameter,
            quality=self.quality,
            defects=[deepcopy(defect) for defect in self.defects],
        )
        return log


@dataclass(frozen=True)
class ExperimentConfiguration:
    """Immutable description of one controlled experiment run."""

    experiment_id: str
    log_spec: TimberLogSpec
    product_name: str
    strategy_type: SawingStrategyType
    simulation_config: SimulationConfig = field(default_factory=SimulationConfig)
    deterministic_log_id: str | None = None
    seed: int | None = None
    scenario_label: str | None = None
    product: ProductDefinition | None = field(default=None, repr=False, compare=False)
    log_signature: tuple[Any, ...] = field(default_factory=tuple, init=False, repr=False, compare=False)
    simulation_signature: tuple[Any, ...] = field(default_factory=tuple, init=False, repr=False, compare=False)
    actuator_signature: tuple[Any, ...] = field(default_factory=tuple, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Validate the experiment inputs without introducing runtime behavior."""
        if not self.experiment_id.strip():
            raise ValueError("experiment_id cannot be empty")
        if not isinstance(self.log_spec, TimberLogSpec):
            raise ValueError("log_spec must be a TimberLogSpec instance")
        if not self.product_name.strip():
            raise ValueError("product_name cannot be empty")
        if isinstance(self.strategy_type, str):
            try:
                object.__setattr__(self, "strategy_type", SawingStrategyType(self.strategy_type))
            except ValueError as exc:
                raise ValueError(f"Unsupported strategy type: {self.strategy_type}") from exc
        if not isinstance(self.strategy_type, SawingStrategyType):
            raise ValueError("strategy_type must be a SawingStrategyType value")
        if self.simulation_config is None:
            object.__setattr__(self, "simulation_config", SimulationConfig())
        if not isinstance(self.simulation_config, SimulationConfig):
            raise ValueError("simulation_config must be a SimulationConfig instance")
        if self.deterministic_log_id is not None and not self.deterministic_log_id.strip():
            raise ValueError("deterministic_log_id cannot be blank when provided")
        if self.seed is not None and not isinstance(self.seed, int):
            raise ValueError("seed must be an int when provided")
        if self.scenario_label is not None and not self.scenario_label.strip():
            raise ValueError("scenario_label cannot be blank when provided")

        try:
            product = ProductDefinition.get_product(self.product_name)
        except KeyError as exc:
            raise ValueError(f"Unknown product: {self.product_name}") from exc

        if self.product is None:
            object.__setattr__(self, "product", product)
        elif not isinstance(self.product, ProductDefinition):
            raise ValueError("product must be a ProductDefinition instance when provided")
        elif self.product.product_type != self.product_name:
            raise ValueError("product_name must match the supplied ProductDefinition.product_type")

        object.__setattr__(self, "product_name", product.product_type)
        object.__setattr__(
            self,
            "log_signature",
            (
                self.log_spec.timber_id,
                self.log_spec.wood_type,
                self.log_spec.length,
                self.log_spec.diameter,
                self.log_spec.quality,
                tuple((d.defect_id, d.defect_type, d.position, d.size, d.severity) for d in self.log_spec.defects),
            ),
        )
        object.__setattr__(
            self,
            "simulation_signature",
            (
                self.simulation_config.conveyor_speed,
                self.simulation_config.rotation_speed,
                self.simulation_config.saw_movement_speed,
                self.simulation_config.cutting_time,
                self.simulation_config.simulation_tick_seconds,
            ),
        )
        object.__setattr__(
            self,
            "actuator_signature",
            (
                self.simulation_config.conveyor_speed,
                self.simulation_config.rotation_speed,
                self.simulation_config.saw_movement_speed,
                self.simulation_config.cutting_time,
            ),
        )

    @property
    def product_type(self) -> str:
        """Compatibility alias for the configured product type."""
        return self.product_name

    def create_fresh_log(self) -> TimberLog:
        """Return a fresh log instance equivalent to the configured log specification."""
        return self.log_spec.create_log()

    def with_strategy(self, strategy_type: SawingStrategyType | str) -> "ExperimentConfiguration":
        """Return a copy with the same conditions but a different strategy selection."""
        normalized = strategy_type
        if isinstance(strategy_type, str):
            normalized = SawingStrategyType(strategy_type)
        return ExperimentConfiguration(
            experiment_id=self.experiment_id,
            log_spec=self.log_spec,
            product_name=self.product_name,
            strategy_type=normalized,
            simulation_config=self.simulation_config,
            deterministic_log_id=self.deterministic_log_id,
            seed=self.seed,
            scenario_label=self.scenario_label,
            product=self.product,
        )

    def as_dict(self) -> dict[str, Any]:
        """Return a plain dictionary representation of the input configuration."""
        return {
            "experiment_id": self.experiment_id,
            "timber_id": self.log_spec.timber_id,
            "wood_type": self.log_spec.wood_type,
            "length": self.log_spec.length,
            "diameter": self.log_spec.diameter,
            "quality": self.log_spec.quality,
            "defects": tuple(deepcopy(defect) for defect in self.log_spec.defects),
            "product_name": self.product_name,
            "strategy_type": self.strategy_type,
            "simulation_config": self.simulation_config,
            "deterministic_log_id": self.deterministic_log_id,
            "seed": self.seed,
            "scenario_label": self.scenario_label,
        }


__all__ = [
    "ExperimentConfiguration",
    "SimulationConfig",
    "TimberLogSpec",
]
