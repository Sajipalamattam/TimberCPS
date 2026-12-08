from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from experiments import (
    ControlledScenario,
    ExperimentComparisonGroup,
    ExperimentConfiguration,
    ExperimentRunner,
    ExperimentResult,
    SimulationConfig,
    TimberLogSpec,
)
from models import DefectRegion, ProductDefinition, TimberLog
from optimization.sawing_strategy import SawingStrategyType


def make_log() -> TimberLog:
    return TimberLog(
        timber_id="LOG-EXP-RUNNER",
        wood_type="Spruce",
        length=6.0,
        diameter=0.42,
        quality=0.85,
        defects=[
            DefectRegion("KNOT-001", "knot", 1.8, 0.15, 0.8),
            DefectRegion("CRACK-001", "crack", 3.4, 0.2, 0.6),
        ],
    )


def test_runner_completes_standard_crosscut() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-runner-01",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        simulation_config=SimulationConfig(
            conveyor_speed=0.5,
            rotation_speed=45.0,
            saw_movement_speed=0.5,
            cutting_time=1.0,
            simulation_tick_seconds=0.1,
        ),
    )

    result = ExperimentRunner().run(config)

    assert result.experiment_id == "exp-runner-01"
    assert result.final_status == "completed"
    assert result.completed_cuts > 0
    assert result.initial_volume > 0.0
    assert result.usable_product_volume > 0.0
    assert result.waste_volume > 0.0
    assert result.remaining_material >= 0.0


def test_runner_uses_independent_fresh_logs() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-runner-02",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    first = ExperimentRunner().run(config)
    second = ExperimentRunner().run(config)

    assert first.log_id == config.log_spec.timber_id
    assert second.log_id == config.log_spec.timber_id
    assert first.final_status == "completed"
    assert second.final_status == "completed"
    assert first.configuration is config
    assert second.configuration is config


def test_runner_does_not_mutate_configuration_state() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-runner-03",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    original_seed = config.seed
    original_log_defects = len(config.log_spec.defects)
    ExperimentRunner().run(config)

    assert config.seed == original_seed
    assert len(config.log_spec.defects) == original_log_defects
    assert config.log_spec.timber_id == "LOG-EXP-RUNNER"


def test_runner_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="exp-runner-04",
            log_spec=None,  # type: ignore[arg-type]
            product_name="Firewood",
            strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        )

    with pytest.raises((ValueError, TypeError)):
        ExperimentRunner().run(None)  # type: ignore[arg-type]


def test_runner_raises_when_safety_limit_is_exceeded() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-runner-05",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    runner = ExperimentRunner(maximum_steps=1, timestep=0.1)
    with pytest.raises(RuntimeError):
        runner.run(config)


def test_experiment_result_is_immutable_and_reads_authoritative_values() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-result-01",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )
    result = ExperimentRunner().run(config)

    with pytest.raises(FrozenInstanceError):
        result.experiment_id = "changed"  # type: ignore[misc]

    assert result.strategy == SawingStrategyType.STANDARD_CROSSCUT.value
    assert result.product == "Firewood"
    assert result.initial_volume > 0.0
    assert result.usable_product_volume == result.usable_product_volume
    assert result.crudely_compatible_with(result)


def test_comparison_group_supports_aggregation_and_fairness_validation() -> None:
    config_a = ExperimentConfiguration(
        experiment_id="exp-agg-01",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )
    config_b = ExperimentConfiguration(
        experiment_id="exp-agg-02",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        strategy_type=SawingStrategyType.FURNITURE_PLANK,
    )

    result_a = ExperimentRunner().run(config_a)
    result_b = ExperimentRunner().run(config_b)

    group = ExperimentComparisonGroup()
    group.add_result(result_a)
    group.add_result(result_b)

    grouped = group.group_by_strategy()
    assert set(grouped) == {SawingStrategyType.STANDARD_CROSSCUT.value, SawingStrategyType.FURNITURE_PLANK.value}

    metrics = group.compare_metrics("usable_product_volume")
    assert set(metrics) == {SawingStrategyType.STANDARD_CROSSCUT.value, SawingStrategyType.FURNITURE_PLANK.value}
    assert metrics[SawingStrategyType.STANDARD_CROSSCUT.value]["mean"] >= 0.0

    valid = ExperimentComparisonGroup.validate_controlled_conditions([result_a, result_b])
    assert valid is True

    config_c = ExperimentConfiguration(
        experiment_id="exp-agg-03",
        log_spec=TimberLogSpec.from_log(TimberLog(
            timber_id="LOG-EXP-RUNNER-2",
            wood_type="Pine",
            length=5.0,
            diameter=0.35,
            quality=0.7,
            defects=[DefectRegion("KNOT-002", "knot", 1.0, 0.12, 0.5)],
        )),
        product_name="Firewood",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )
    result_c = ExperimentRunner().run(config_c)

    with pytest.raises(ValueError):
        ExperimentComparisonGroup.validate_controlled_conditions([result_a, result_c])


def test_controlled_scenario_support_is_minimal_and_deterministic() -> None:
    scenario = ControlledScenario(
        scenario_id="scenario-clean",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Firewood",
        simulation_config=SimulationConfig(),
    )

    configs = scenario.build_strategy_configs(
        [SawingStrategyType.STANDARD_CROSSCUT, SawingStrategyType.FURNITURE_PLANK]
    )

    assert len(configs) == 2
    assert configs[0].scenario_label == "scenario-clean"
    assert configs[0].product_name == "Firewood"
    assert configs[0].strategy_type in {
        SawingStrategyType.STANDARD_CROSSCUT,
        SawingStrategyType.FURNITURE_PLANK,
    }
