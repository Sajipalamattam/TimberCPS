"""Minimal controlled scenario support for fair strategy comparison."""

from __future__ import annotations

from dataclasses import dataclass, field

from models import ProductDefinition

from .experiment_configuration import ExperimentConfiguration, SimulationConfig, TimberLogSpec


@dataclass(frozen=True)
class ControlledScenario:
    """Lightweight deterministic scenario definition for strategy comparison."""

    scenario_id: str
    log_spec: TimberLogSpec
    product_name: str
    simulation_config: SimulationConfig = field(default_factory=SimulationConfig)
    seed: int | None = None
    scenario_label: str | None = None

    def __post_init__(self) -> None:
        if not self.scenario_id.strip():
            raise ValueError("scenario_id cannot be empty")
        if not isinstance(self.log_spec, TimberLogSpec):
            raise ValueError("log_spec must be a TimberLogSpec")
        if not self.product_name.strip():
            raise ValueError("product_name cannot be empty")
        ProductDefinition.get_product(self.product_name)
        if self.simulation_config is None:
            object.__setattr__(self, "simulation_config", SimulationConfig())
        if self.scenario_label is not None and not self.scenario_label.strip():
            raise ValueError("scenario_label cannot be blank when provided")

    def build_strategy_configs(self, strategy_types: list[object]) -> list[ExperimentConfiguration]:
        configs: list[ExperimentConfiguration] = []
        for index, strategy in enumerate(strategy_types):
            configuration = ExperimentConfiguration(
                experiment_id=f"{self.scenario_id}-{index + 1}",
                log_spec=self.log_spec,
                product_name=self.product_name,
                strategy_type=strategy,
                simulation_config=self.simulation_config,
                deterministic_log_id=self.log_spec.timber_id,
                seed=self.seed,
                scenario_label=self.scenario_label or self.scenario_id,
            )
            configs.append(configuration)
        return configs


__all__ = ["ControlledScenario"]
