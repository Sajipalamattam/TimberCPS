from __future__ import annotations

import pytest

from experiments import ControlledScenario, ExperimentConfiguration, ExperimentRunner, ExperimentResult, TimberLogSpec
from experiments.experiment_study import ControlledExperimentStudy
from models import DefectRegion, ProductDefinition, TimberLog
from optimization.sawing_strategy import SawingStrategyType


def make_log(timber_id: str, quality: float, defects: list[DefectRegion] | None = None) -> TimberLog:
    return TimberLog(
        timber_id=timber_id,
        wood_type="Spruce",
        length=6.0,
        diameter=0.42,
        quality=quality,
        defects=defects or [DefectRegion(f"DEF-{timber_id}-01", "knot", 2.0, 0.12, 0.7)],
    )


def test_controlled_scenarios_are_deterministic() -> None:
    scenarios = ControlledExperimentStudy.deterministic_scenarios()
    assert len(scenarios) == 3
    assert {scenario.scenario_id for scenario in scenarios} == {"scenario-clean", "scenario-moderate", "scenario-high-defect"}
    assert all(scenario.log_spec.timber_id.startswith("LOG-DET-") for scenario in scenarios)


def test_same_scenario_has_equivalent_starting_conditions() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    configs = scenario.build_strategy_configs([
        SawingStrategyType.STANDARD_CROSSCUT,
        SawingStrategyType.FURNITURE_PLANK,
    ])
    assert len(configs) == 2
    assert configs[0].log_signature == configs[1].log_signature
    assert configs[0].product_name == configs[1].product_name
    assert configs[0].simulation_signature == configs[1].simulation_signature


def test_different_strategies_receive_independent_fresh_logs() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    configs = scenario.build_strategy_configs([
        SawingStrategyType.STANDARD_CROSSCUT,
        SawingStrategyType.MULTI_BOARD_BREAKDOWN,
    ])
    first = ExperimentRunner().run(configs[0])
    second = ExperimentRunner().run(configs[1])

    assert first.log_id == second.log_id == scenario.log_spec.timber_id
    assert first.final_status == "completed"
    assert second.final_status == "completed"
    assert first.configuration is not second.configuration


def test_standard_crosscut_is_baseline() -> None:
    assert ControlledExperimentStudy.baseline_strategy() is SawingStrategyType.STANDARD_CROSSCUT


def test_real_experiment_produces_real_result_and_metrics() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    config = scenario.build_strategy_configs([SawingStrategyType.STANDARD_CROSSCUT])[0]
    result = ExperimentRunner().run(config)

    assert isinstance(result, ExperimentResult)
    assert result.final_status == "completed"
    assert result.initial_volume > 0.0
    assert result.usable_product_volume >= 0.0
    assert result.waste_volume >= 0.0
    assert result.remaining_material >= 0.0
    assert 0.0 <= result.utilization_percentage <= 100.0
    assert 0.0 <= result.waste_percentage <= 100.0
    assert result.completed_cuts >= 0


def test_baseline_comparison_is_calculated_correctly() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    baseline_cfg = scenario.build_strategy_configs([SawingStrategyType.STANDARD_CROSSCUT])[0]
    comparison_cfg = scenario.build_strategy_configs([SawingStrategyType.FURNITURE_PLANK])[0]
    baseline = ExperimentRunner().run(baseline_cfg)
    comparison = ExperimentRunner().run(comparison_cfg)

    delta = ControlledExperimentStudy.calculate_baseline_delta(comparison, baseline)
    assert delta["utilization_improvement_pp"] == pytest.approx(comparison.utilization_percentage - baseline.utilization_percentage)
    assert delta["waste_reduction"] == pytest.approx(baseline.waste_volume - comparison.waste_volume)
    assert delta["usable_difference"] == pytest.approx(comparison.usable_product_volume - baseline.usable_product_volume)


def test_utilization_improvement_uses_percentage_points() -> None:
    baseline = ExperimentResult(
        experiment_id="baseline",
        strategy=SawingStrategyType.STANDARD_CROSSCUT.value,
        product="Furniture Plank",
        log_id="LOG-DET-001",
        scenario_label="scenario-clean",
        final_status="completed",
        initial_volume=1.0,
        usable_product_volume=0.10,
        waste_volume=0.70,
        remaining_material=0.20,
        utilization_percentage=10.0,
        waste_percentage=70.0,
        defect_loss_volume=0.05,
        kerf_loss_volume=0.02,
        trimming_loss_volume=0.01,
        offcut_loss_volume=0.03,
        completed_cuts=5,
        recovered_product_count=0,
        processing_time=10.0,
        log_definition_signature=("LOG-DET-001", "Spruce", 6.0, 0.42, 0.85, ()),
        simulation_signature=(0.5, 45.0, 0.5, 1.0, 0.1),
        actuator_signature=(0.5, 45.0, 0.5, 1.0),
    )
    improved = ExperimentResult(
        experiment_id="improved",
        strategy=SawingStrategyType.FURNITURE_PLANK.value,
        product="Furniture Plank",
        log_id="LOG-DET-001",
        scenario_label="scenario-clean",
        final_status="completed",
        initial_volume=1.0,
        usable_product_volume=0.12,
        waste_volume=0.68,
        remaining_material=0.20,
        utilization_percentage=12.0,
        waste_percentage=68.0,
        defect_loss_volume=0.04,
        kerf_loss_volume=0.02,
        trimming_loss_volume=0.01,
        offcut_loss_volume=0.03,
        completed_cuts=5,
        recovered_product_count=0,
        processing_time=10.0,
        log_definition_signature=("LOG-DET-001", "Spruce", 6.0, 0.42, 0.85, ()),
        simulation_signature=(0.5, 45.0, 0.5, 1.0, 0.1),
        actuator_signature=(0.5, 45.0, 0.5, 1.0),
    )
    delta = ControlledExperimentStudy.calculate_baseline_delta(improved, baseline)
    assert delta["utilization_improvement_pp"] == pytest.approx(2.0)
    assert delta["waste_reduction"] == pytest.approx(0.02)


def test_multiboard_recovered_products_are_not_double_counted() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    config = scenario.build_strategy_configs([SawingStrategyType.MULTI_BOARD_BREAKDOWN])[0]
    result = ExperimentRunner().run(config)

    assert result.recovered_product_count > 0
    assert result.completed_cuts >= result.recovered_product_count
    assert result.usable_product_volume >= 0.0
    assert abs(result.initial_volume - (result.usable_product_volume + result.waste_volume + result.remaining_material)) < 1e-8


def test_conservation_remains_valid() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[2]
    config = scenario.build_strategy_configs([SawingStrategyType.STANDARD_CROSSCUT])[0]
    result = ExperimentRunner().run(config)

    residual = abs(result.initial_volume - (result.usable_product_volume + result.waste_volume + result.remaining_material))
    assert residual < 1e-6


def test_experiment_results_are_deterministic_across_repeated_execution() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    config = scenario.build_strategy_configs([SawingStrategyType.STANDARD_CROSSCUT])[0]
    first = ExperimentRunner().run(config)
    second = ExperimentRunner().run(config)

    assert first.usable_product_volume == pytest.approx(second.usable_product_volume)
    assert first.waste_volume == pytest.approx(second.waste_volume)
    assert first.remaining_material == pytest.approx(second.remaining_material)
    assert first.completed_cuts == second.completed_cuts
    assert first.final_status == second.final_status


def test_invalid_product_strategy_combinations_are_rejected_or_skipped() -> None:
    scenario = ControlledExperimentStudy.deterministic_scenarios()[0]
    config = ExperimentConfiguration(
        experiment_id="invalid-combo",
        log_spec=scenario.log_spec,
        product_name="Construction Timber",
        strategy_type=SawingStrategyType.MULTI_BOARD_BREAKDOWN,
    )
    assert ControlledExperimentStudy.is_valid_strategy_product_combo(config)

    with pytest.raises(ValueError):
        ExperimentConfiguration(
            experiment_id="invalid-combo-2",
            log_spec=scenario.log_spec,
            product_name="Furniture Plank",
            strategy_type="INVALID",
        )


def test_study_run_builds_the_expected_report_structure() -> None:
    study = ControlledExperimentStudy().run()
    assert "scenarios" in study
    assert "results" in study
    assert "baseline_comparisons" in study
    assert "aggregated" in study
    assert len(study["results"]) > 0
