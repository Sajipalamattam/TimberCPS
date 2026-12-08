"""Immutable extraction of one experiment's final authoritative outcome."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from digital_twin import DigitalTwin
from models import ProductionSummary

from .experiment_configuration import ExperimentConfiguration


@dataclass(frozen=True)
class ExperimentResult:
    """Immutable result of one controlled backend simulation run."""

    experiment_id: str
    strategy: str
    product: str
    log_id: str
    scenario_label: str | None
    final_status: str
    initial_volume: float
    usable_product_volume: float
    waste_volume: float
    remaining_material: float
    utilization_percentage: float
    waste_percentage: float
    defect_loss_volume: float
    kerf_loss_volume: float
    trimming_loss_volume: float
    offcut_loss_volume: float
    completed_cuts: int
    recovered_product_count: int
    processing_time: float
    log_definition_signature: tuple[Any, ...]
    simulation_signature: tuple[Any, ...]
    actuator_signature: tuple[Any, ...]
    configuration: ExperimentConfiguration | None = None
    metric_sources: dict[str, str] = field(default_factory=dict, compare=False)

    def __post_init__(self) -> None:
        if not self.experiment_id.strip():
            raise ValueError("experiment_id cannot be empty")
        if not self.product.strip():
            raise ValueError("product cannot be empty")
        if not self.log_id.strip():
            raise ValueError("log_id cannot be empty")
        if self.completed_cuts < 0:
            raise ValueError("completed_cuts cannot be negative")
        if self.recovered_product_count < 0:
            raise ValueError("recovered_product_count cannot be negative")
        object.__setattr__(self, "metric_sources", dict(self.metric_sources))

        if not self.metric_sources:
            object.__setattr__(
                self,
                "metric_sources",
                {
                    "initial_volume": "ProductionSummary.initial_volume",
                    "usable_product_volume": "DigitalTwin.total_usable_product_volume",
                    "waste_volume": "DigitalTwin.waste",
                    "remaining_material": "TimberLog.remaining_volume",
                    "utilization_percentage": "ProductionSummary.utilization_percentage",
                    "waste_percentage": "ProductionSummary.waste_percentage",
                    "defect_loss_volume": "CutEvent.defect_loss_volume",
                    "kerf_loss_volume": "CutEvent.kerf_loss_volume",
                    "trimming_loss_volume": "CutEvent.trimming_loss_volume",
                    "offcut_loss_volume": "CutEvent.offcut_loss_volume",
                    "completed_cuts": "DigitalTwin.cuts_completed",
                    "recovered_product_count": "DigitalTwin.recovered_products",
                    "processing_time": "ProductionSummary.processing_time",
                },
            )

    @classmethod
    def from_engine(
        cls,
        configuration: ExperimentConfiguration,
        engine: Any,
        final_status: str | None = None,
    ) -> "ExperimentResult":
        if not isinstance(configuration, ExperimentConfiguration):
            raise TypeError("configuration must be an ExperimentConfiguration")

        digital_twin: DigitalTwin = engine.digital_twin
        summary: ProductionSummary | None = digital_twin.production_summary
        if summary is None:
            summary = digital_twin.create_production_summary(final_status or engine.state_machine.get_current_state().value)
        if summary is None:
            raise RuntimeError("Simulation did not produce an authoritative production summary")

        current_log = digital_twin.current_log
        if current_log is None:
            raise RuntimeError("Simulation did not populate a current log in the digital twin")

        totals = {
            "defect_loss": sum(getattr(event, "defect_loss_volume", 0.0) for event in current_log.cut_history),
            "kerf_loss": sum(getattr(event, "kerf_loss_volume", 0.0) for event in current_log.cut_history),
            "trimming_loss": sum(getattr(event, "trimming_loss_volume", 0.0) for event in current_log.cut_history),
            "offcut_loss": sum(getattr(event, "offcut_loss_volume", 0.0) for event in current_log.cut_history),
        }

        return cls(
            experiment_id=configuration.experiment_id,
            strategy=configuration.strategy_type.value,
            product=configuration.product_name,
            log_id=current_log.timber_id,
            scenario_label=configuration.scenario_label,
            final_status=(final_status or summary.final_status or engine.state_machine.get_current_state().value),
            initial_volume=summary.initial_volume,
            usable_product_volume=summary.total_usable_product_volume,
            waste_volume=summary.total_waste,
            remaining_material=current_log.remaining_volume,
            utilization_percentage=summary.utilization_percentage,
            waste_percentage=summary.waste_percentage,
            defect_loss_volume=totals["defect_loss"],
            kerf_loss_volume=totals["kerf_loss"],
            trimming_loss_volume=totals["trimming_loss"],
            offcut_loss_volume=totals["offcut_loss"],
            completed_cuts=digital_twin.cuts_completed,
            recovered_product_count=len(digital_twin.get_recovered_products()),
            processing_time=summary.processing_time,
            log_definition_signature=configuration.log_signature,
            simulation_signature=configuration.simulation_signature,
            actuator_signature=configuration.actuator_signature,
            configuration=configuration,
            metric_sources={
                "initial_volume": "ProductionSummary.initial_volume",
                "usable_product_volume": "ProductionSummary.total_usable_product_volume",
                "waste_volume": "ProductionSummary.total_waste",
                "remaining_material": "TimberLog.remaining_volume",
                "utilization_percentage": "ProductionSummary.utilization_percentage",
                "waste_percentage": "ProductionSummary.waste_percentage",
                "defect_loss_volume": "CutEvent.defect_loss_volume",
                "kerf_loss_volume": "CutEvent.kerf_loss_volume",
                "trimming_loss_volume": "CutEvent.trimming_loss_volume",
                "offcut_loss_volume": "CutEvent.offcut_loss_volume",
                "completed_cuts": "DigitalTwin.cuts_completed",
                "recovered_product_count": "DigitalTwin.recovered_products",
                "processing_time": "ProductionSummary.processing_time",
            },
        )

    def crudely_compatible_with(self, other: "ExperimentResult") -> bool:
        return (
            self.product == other.product
            and self.log_definition_signature == other.log_definition_signature
            and self.simulation_signature == other.simulation_signature
            and self.actuator_signature == other.actuator_signature
        )


__all__ = ["ExperimentResult"]
