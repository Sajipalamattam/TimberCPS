"""Focused tests for the immutable experiment configuration model."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from experiments.experiment_configuration import (
    ExperimentConfiguration,
    SimulationConfig,
    TimberLogSpec,
)
from models import DefectRegion, ProductDefinition, TimberLog
from optimization.sawing_strategy import SawingStrategyType


def make_log() -> TimberLog:
    log = TimberLog(
        timber_id="LOG-EXP-001",
        wood_type="Spruce",
        length=6.0,
        diameter=0.42,
        quality=0.85,
        defects=[
            DefectRegion("KNOT-EXP-001", "knot", 1.8, 0.15, 0.8),
            DefectRegion("CRACK-EXP-001", "crack", 3.4, 0.2, 0.6),
        ],
    )
    return log


def test_valid_configuration_can_be_created() -> None:
    log = make_log()
    config = ExperimentConfiguration(
        experiment_id="exp-001",
        log_spec=TimberLogSpec.from_log(log),
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.FURNITURE_PLANK,
        simulation_config=SimulationConfig(conveyor_speed=0.5, rotation_speed=45.0, saw_movement_speed=0.5, cutting_time=1.0),
        deterministic_log_id="LOG-EXP-001",
        seed=42,
        scenario_label="baseline furniture",
    )

    assert config.experiment_id == "exp-001"
    assert config.strategy_type is SawingStrategyType.FURNITURE_PLANK
    assert config.product_name == "Furniture Plank"
    assert config.log_spec.timber_id == "LOG-EXP-001"
    assert config.simulation_config.conveyor_speed == 0.5


def test_configuration_is_immutable() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-002",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Construction Timber",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    with pytest.raises(FrozenInstanceError):
        config.experiment_id = "changed"  # type: ignore[misc]


def test_different_strategies_share_common_conditions() -> None:
    log = make_log()
    base = ExperimentConfiguration(
        experiment_id="exp-003",
        log_spec=TimberLogSpec.from_log(log),
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        deterministic_log_id="LOG-EXP-001",
        simulation_config=SimulationConfig(),
    )

    alternate = base.with_strategy(SawingStrategyType.MULTI_BOARD_BREAKDOWN)

    assert base.log_spec == alternate.log_spec
    assert base.product_name == alternate.product_name
    assert base.simulation_config == alternate.simulation_config
    assert base.deterministic_log_id == alternate.deterministic_log_id
    assert alternate.strategy_type is SawingStrategyType.MULTI_BOARD_BREAKDOWN


def test_configuration_preserves_log_product_and_strategy_reference() -> None:
    log = make_log()
    product = ProductDefinition.get_product("Furniture Plank")
    config = ExperimentConfiguration(
        experiment_id="exp-004",
        log_spec=TimberLogSpec.from_log(log),
        product_name=product.product_type,
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    assert config.log_spec.timber_id == log.timber_id
    assert config.product_name == product.product_type
    assert config.product == product
    assert config.strategy_type is SawingStrategyType.STANDARD_CROSSCUT


def test_invalid_required_configuration_data_is_rejected() -> None:
    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="",
            log_spec=TimberLogSpec.from_log(make_log()),
            product_name="Furniture Plank",
            strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        )

    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="exp-005",
            log_spec=None,  # type: ignore[arg-type]
            product_name="Furniture Plank",
            strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        )

    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="exp-006",
            log_spec=TimberLogSpec.from_log(make_log()),
            product_name="Unknown Product",
            strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
        )

    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="exp-007",
            log_spec=TimberLogSpec.from_log(make_log()),
            product_name="Furniture Plank",
            strategy_type="not-an-enum",
        )


def test_seed_and_identifier_are_preserved_exactly() -> None:
    config = ExperimentConfiguration(
        experiment_id="exp-008",
        log_spec=TimberLogSpec.from_log(make_log()),
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.FURNITURE_PLANK,
        deterministic_log_id="LOG-EXP-001",
        seed=123,
    )

    assert config.deterministic_log_id == "LOG-EXP-001"
    assert config.seed == 123


def test_configuration_does_not_mutate_original_log() -> None:
    original = make_log()
    config = ExperimentConfiguration(
        experiment_id="exp-009",
        log_spec=TimberLogSpec.from_log(original),
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.STANDARD_CROSSCUT,
    )

    original.defects.append(DefectRegion("NEW-DEFECT", "rotten", 5.0, 0.12, 0.9))
    assert len(config.log_spec.defects) == 2
    assert config.log_spec.timber_id == original.timber_id
    assert config.create_fresh_log().timber_id == original.timber_id


def test_fresh_log_is_equivalent_and_independent() -> None:
    log = make_log()
    config = ExperimentConfiguration(
        experiment_id="exp-010",
        log_spec=TimberLogSpec.from_log(log),
        product_name="Furniture Plank",
        strategy_type=SawingStrategyType.MULTI_BOARD_BREAKDOWN,
    )

    fresh = config.create_fresh_log()
    assert fresh.length == log.length
    assert fresh.diameter == log.diameter
    assert fresh.quality == log.quality
    assert len(fresh.defects) == len(log.defects)
    assert fresh.defects[0] == log.defects[0]
    assert fresh is not log

    fresh.defects.append(DefectRegion("ADDED-DEFECT", "rotten", 4.0, 0.1, 0.7))
    assert len(log.defects) == 2
    assert len(fresh.defects) == 3
    assert fresh.remaining_volume == fresh.initial_volume
