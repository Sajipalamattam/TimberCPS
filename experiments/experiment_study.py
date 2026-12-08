"""Small controlled strategy study for the existing backend experiment layer."""

from __future__ import annotations

from statistics import mean, pstdev

from data.log_generator import LogGenerator
from experiments.controlled_scenario import ControlledScenario
from experiments.experiment_configuration import ExperimentConfiguration, SimulationConfig, TimberLogSpec
from experiments.experiment_runner import ExperimentRunner
from models import ProductDefinition
from optimization.sawing_strategy import SawingStrategyType


class ControlledExperimentStudy:
    """Deterministic, reproducible strategy comparison for the backend experiment layer."""

    @staticmethod
    def baseline_strategy() -> SawingStrategyType:
        return SawingStrategyType.STANDARD_CROSSCUT

    @staticmethod
    def deterministic_scenarios() -> list[ControlledScenario]:
        logs = LogGenerator().generate_deterministic_logs()
        return [
            ControlledScenario(
                scenario_id="scenario-clean",
                log_spec=TimberLogSpec.from_log(logs[0]),
                product_name="Furniture Plank",
                simulation_config=SimulationConfig(),
                scenario_label="scenario-clean",
            ),
            ControlledScenario(
                scenario_id="scenario-moderate",
                log_spec=TimberLogSpec.from_log(logs[1]),
                product_name="Furniture Plank",
                simulation_config=SimulationConfig(),
                scenario_label="scenario-moderate",
            ),
            ControlledScenario(
                scenario_id="scenario-high-defect",
                log_spec=TimberLogSpec.from_log(logs[2]),
                product_name="Furniture Plank",
                simulation_config=SimulationConfig(),
                scenario_label="scenario-high-defect",
            ),
        ]

    @staticmethod
    def is_valid_strategy_product_combo(configuration: ExperimentConfiguration) -> bool:
        """Accept a known strategy and a supported product as a fair comparison candidate."""
        if not isinstance(configuration, ExperimentConfiguration):
            return False
        try:
            ProductDefinition.get_product(configuration.product_name)
        except KeyError:
            return False
        return configuration.strategy_type in SawingStrategyType

    @staticmethod
    def _strategy_order() -> list[SawingStrategyType]:
        return [
            SawingStrategyType.STANDARD_CROSSCUT,
            SawingStrategyType.FURNITURE_PLANK,
            SawingStrategyType.MULTI_BOARD_BREAKDOWN,
        ]

    @staticmethod
    def _scenario_result_key(result: object) -> str:
        return getattr(result, "scenario_label", "unknown")

    @staticmethod
    def calculate_baseline_delta(strategy_result: object, baseline_result: object) -> dict[str, float | str]:
        """Compute non-baseline deltas against the Standard Crosscut baseline."""
        utilization_improvement_pp = float(strategy_result.utilization_percentage) - float(baseline_result.utilization_percentage)
        waste_reduction = float(baseline_result.waste_volume) - float(strategy_result.waste_volume)
        usable_difference = float(strategy_result.usable_product_volume) - float(baseline_result.usable_product_volume)
        remaining_difference = float(strategy_result.remaining_material) - float(baseline_result.remaining_material)
        return {
            "comparison_strategy": strategy_result.strategy,
            "baseline_strategy": baseline_result.strategy,
            "utilization_improvement_pp": utilization_improvement_pp,
            "waste_reduction": waste_reduction,
            "usable_difference": usable_difference,
            "remaining_difference": remaining_difference,
        }

    @staticmethod
    def _result_to_dict(result: object) -> dict[str, object]:
        return {
            "scenario": result.scenario_label,
            "product": result.product,
            "strategy": result.strategy,
            "status": result.final_status,
            "initial_volume": result.initial_volume,
            "usable_volume": result.usable_product_volume,
            "waste_volume": result.waste_volume,
            "remaining_volume": result.remaining_material,
            "utilization_pct": result.utilization_percentage,
            "waste_pct": result.waste_percentage,
            "defect_loss": result.defect_loss_volume,
            "kerf_loss": result.kerf_loss_volume,
            "offcut": result.offcut_loss_volume,
            "completed_cuts": result.completed_cuts,
            "recovered_products": result.recovered_product_count,
        }

    @staticmethod
    def _aggregate_by_strategy(results: list[object]) -> dict[str, dict[str, float | int]]:
        by_strategy: dict[str, list[object]] = {}
        for result in results:
            by_strategy.setdefault(result.strategy, []).append(result)

        aggregated: dict[str, dict[str, float | int]] = {}
        for strategy, strategy_results in by_strategy.items():
            metrics = {
                "utilization_mean": mean(float(item.utilization_percentage) for item in strategy_results),
                "utilization_min": min(float(item.utilization_percentage) for item in strategy_results),
                "utilization_max": max(float(item.utilization_percentage) for item in strategy_results),
                "utilization_stddev": pstdev(float(item.utilization_percentage) for item in strategy_results) if len(strategy_results) > 1 else 0.0,
                "waste_mean": mean(float(item.waste_volume) for item in strategy_results),
                "waste_min": min(float(item.waste_volume) for item in strategy_results),
                "waste_max": max(float(item.waste_volume) for item in strategy_results),
                "waste_stddev": pstdev(float(item.waste_volume) for item in strategy_results) if len(strategy_results) > 1 else 0.0,
                "usable_mean": mean(float(item.usable_product_volume) for item in strategy_results),
                "usable_min": min(float(item.usable_product_volume) for item in strategy_results),
                "usable_max": max(float(item.usable_product_volume) for item in strategy_results),
                "usable_stddev": pstdev(float(item.usable_product_volume) for item in strategy_results) if len(strategy_results) > 1 else 0.0,
                "remaining_mean": mean(float(item.remaining_material) for item in strategy_results),
                "remaining_min": min(float(item.remaining_material) for item in strategy_results),
                "remaining_max": max(float(item.remaining_material) for item in strategy_results),
                "remaining_stddev": pstdev(float(item.remaining_material) for item in strategy_results) if len(strategy_results) > 1 else 0.0,
                "runs": len(strategy_results),
            }
            aggregated[strategy] = metrics
        return aggregated

    def run(self) -> dict[str, object]:
        """Execute a small controlled experiment set and return a structured study summary."""
        scenarios = self.deterministic_scenarios()
        runner = ExperimentRunner()
        results: list[object] = []
        failed: list[dict[str, str]] = []

        for scenario in scenarios:
            strategy_types = [
                SawingStrategyType.STANDARD_CROSSCUT,
                SawingStrategyType.FURNITURE_PLANK,
                SawingStrategyType.MULTI_BOARD_BREAKDOWN,
            ]
            for strategy_type in strategy_types:
                config = ExperimentConfiguration(
                    experiment_id=f"{scenario.scenario_id}-{strategy_type.value.lower()}",
                    log_spec=scenario.log_spec,
                    product_name=scenario.product_name,
                    strategy_type=strategy_type,
                    simulation_config=scenario.simulation_config,
                    scenario_label=scenario.scenario_label,
                )
                if not self.is_valid_strategy_product_combo(config):
                    continue
                try:
                    result = runner.run(config)
                    if result.final_status != "completed":
                        failed.append({"scenario": scenario.scenario_id, "strategy": result.strategy, "status": result.final_status})
                        continue
                    results.append(result)
                except Exception as exc:  # pragma: no cover - explicitly recorded in study output
                    failed.append({"scenario": scenario.scenario_id, "strategy": strategy_type.value, "status": type(exc).__name__})

        baseline_by_scenario: dict[str, object] = {}
        for result in results:
            if result.strategy == self.baseline_strategy().value:
                baseline_by_scenario[result.scenario_label] = result

        baseline_comparisons: list[dict[str, object]] = []
        for result in results:
            if result.strategy == self.baseline_strategy().value:
                continue
            baseline = baseline_by_scenario.get(result.scenario_label)
            if baseline is not None:
                baseline_comparisons.append({
                    "scenario": result.scenario_label,
                    "product": result.product,
                    "comparison_strategy": result.strategy,
                    "baseline_strategy": baseline.strategy,
                    **self.calculate_baseline_delta(result, baseline),
                })

        return {
            "scenarios": [
                {
                    "scenario_id": scenario.scenario_id,
                    "scenario_label": scenario.scenario_label,
                    "log_id": scenario.log_spec.timber_id,
                    "wood_type": scenario.log_spec.wood_type,
                    "length": scenario.log_spec.length,
                    "diameter": scenario.log_spec.diameter,
                    "quality": scenario.log_spec.quality,
                    "defect_count": len(scenario.log_spec.defects),
                    "product": scenario.product_name,
                    "strategy_variable": "sawing_strategy",
                }
                for scenario in scenarios
            ],
            "results": [self._result_to_dict(result) for result in results],
            "baseline_comparisons": baseline_comparisons,
            "aggregated": self._aggregate_by_strategy(results),
            "multiboard": [
                self._result_to_dict(result)
                for result in results
                if result.strategy == SawingStrategyType.MULTI_BOARD_BREAKDOWN.value
            ],
            "failed": failed,
            "baseline": self.baseline_strategy().value,
        }


__all__ = ["ControlledExperimentStudy"]
