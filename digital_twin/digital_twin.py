"""Central state container for the live cyber-physical digital twin."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from models import (
    BoardRecovery,
    BreakdownPlan,
    CutEvent,
    LongitudinalAccountingResult,
    LongitudinalCut,
    LongitudinalMaterialState,
    ParallelBreakdownPlan,
    ProductDefinition,
    ProductionSummary,
    TimberLog,
)


@dataclass
class DigitalTwin:
    """Owns the current operational state of the timber processing line.

    The DigitalTwin is the single source of truth for the simulation. It does not
    implement optimization logic, workflow sequencing, or UI rendering.
    """

    current_log: TimberLog | None = None
    selected_product: ProductDefinition | None = None
    current_position: float = 0.0
    log_position: float = 0.0
    current_rotation: float = 0.0
    conveyor_state: str = "idle"
    rotator_state: str = "idle"
    clamp_state: str = "released"
    saw_state: str = "idle"
    current_machine_state: str = "idle"
    cuts_completed: int = 0
    total_usable_product_volume: float = 0.0
    waste: float = 0.0
    utilization: float = 0.0
    processing_time: float = 0.0
    simulation_status: str = "idle"
    production_summary: ProductionSummary | None = None
    active_breakdown_plan: BreakdownPlan | None = None
    recovered_products: tuple[BoardRecovery, ...] = field(default_factory=tuple)
    active_parallel_breakdown_plan: ParallelBreakdownPlan | None = None
    longitudinal_material_state: LongitudinalMaterialState | None = None
    longitudinal_completed_cuts: tuple[LongitudinalCut, ...] = field(default_factory=tuple)
    longitudinal_accounting_results: tuple[LongitudinalAccountingResult, ...] = field(default_factory=tuple)
    longitudinal_recoveries: tuple[BoardRecovery, ...] = field(default_factory=tuple)
    longitudinal_status: str = "idle"
    metadata: dict[str, Any] = field(default_factory=dict)

    def publish_active_breakdown_plan(self, plan: BreakdownPlan | None) -> None:
        """Publish a safe copy of the currently active plan."""
        self.active_breakdown_plan = deepcopy(plan) if plan is not None else None

    def publish_recovered_product(self, recovery: BoardRecovery) -> None:
        """Publish one committed recovery without changing accounting totals."""
        if any(item.recovery_id == recovery.recovery_id for item in self.recovered_products):
            return
        self.recovered_products = self.recovered_products + (deepcopy(recovery),)

    def get_active_breakdown_plan(self) -> BreakdownPlan | None:
        """Return a safe copy of the active plan snapshot."""
        return deepcopy(self.active_breakdown_plan)

    def get_recovered_products(self) -> tuple[BoardRecovery, ...]:
        """Return safe copies of committed recovered-product snapshots."""
        return tuple(deepcopy(item) for item in self.recovered_products)

    def register_parallel_breakdown_plan(
        self,
        plan: ParallelBreakdownPlan,
        material_state: LongitudinalMaterialState | None = None,
    ) -> None:
        """Publish a longitudinal plan without claiming any cut is complete."""
        if not isinstance(plan, ParallelBreakdownPlan):
            raise TypeError("plan must be a ParallelBreakdownPlan")
        if not plan.longitudinal_cuts:
            raise ValueError("parallel breakdown plan must contain cuts")
        for cut in plan.longitudinal_cuts:
            if cut.longitudinal_start_position < 0:
                raise ValueError("longitudinal cut start cannot be negative")
            if cut.longitudinal_end_position <= cut.longitudinal_start_position:
                raise ValueError("longitudinal cut range must be positive")
        if material_state is None:
            if self.current_log is None:
                raise ValueError("current log is required to initialize longitudinal material state")
            material_state = LongitudinalMaterialState.from_initial_volume(
                self.current_log.initial_volume,
                plan.product_regions,
            )
        if material_state.planned_regions != plan.product_regions:
            raise ValueError("longitudinal material state does not match the plan regions")

        self.active_parallel_breakdown_plan = deepcopy(plan)
        self.longitudinal_material_state = deepcopy(material_state)
        self.longitudinal_completed_cuts = ()
        self.longitudinal_accounting_results = ()
        self.longitudinal_recoveries = ()
        self.longitudinal_status = "active"

    def register_longitudinal_cut(
        self,
        cut: LongitudinalCut,
        accounting_result: LongitudinalAccountingResult,
        committed_state: LongitudinalMaterialState,
        plan: ParallelBreakdownPlan,
    ) -> None:
        """Reflect one already-committed longitudinal transaction."""
        if not isinstance(cut, LongitudinalCut):
            raise TypeError("cut must be a LongitudinalCut")
        if not isinstance(accounting_result, LongitudinalAccountingResult):
            raise TypeError("accounting_result must be a LongitudinalAccountingResult")
        if not isinstance(committed_state, LongitudinalMaterialState):
            raise TypeError("committed_state must be a LongitudinalMaterialState")
        if not isinstance(plan, ParallelBreakdownPlan):
            raise TypeError("plan must be a ParallelBreakdownPlan")
        if cut != accounting_result.cut:
            raise ValueError("accounting result does not describe the supplied cut")
        if self.longitudinal_material_state is None:
            raise RuntimeError("no longitudinal plan is registered")
        if accounting_result.transaction_id in {
            result.transaction_id for result in self.longitudinal_accounting_results
        }:
            raise ValueError("longitudinal transaction has already been registered")
        if accounting_result.transaction_id not in {
            result.transaction_id for result in committed_state.committed_transactions
        }:
            raise ValueError("accounting result must be committed before DigitalTwin registration")

        self.longitudinal_material_state = deepcopy(committed_state)
        self.longitudinal_completed_cuts = self.longitudinal_completed_cuts + (deepcopy(cut),)
        self.longitudinal_accounting_results = self.longitudinal_accounting_results + (
            deepcopy(accounting_result),
        )
        self.active_parallel_breakdown_plan = deepcopy(plan)
        self.longitudinal_status = "completed" if not plan.has_pending_cuts() else "active"

    def mark_parallel_breakdown_stopped(self) -> None:
        """Mark an incomplete longitudinal plan stopped without adding a cut."""
        if self.active_parallel_breakdown_plan is not None:
            self.longitudinal_status = "stopped"

    def get_active_parallel_breakdown_plan(self) -> ParallelBreakdownPlan | None:
        """Return a safe copy of the longitudinal plan snapshot."""
        return deepcopy(self.active_parallel_breakdown_plan)

    def get_longitudinal_material_state(self) -> LongitudinalMaterialState | None:
        """Return a safe copy of the authoritative longitudinal material state."""
        return deepcopy(self.longitudinal_material_state)

    def get_longitudinal_completed_cuts(self) -> tuple[LongitudinalCut, ...]:
        """Return safe copies of physically completed longitudinal cuts."""
        return tuple(deepcopy(item) for item in self.longitudinal_completed_cuts)

    def get_longitudinal_recoveries(self) -> tuple[BoardRecovery, ...]:
        """Return longitudinal recoveries, deferred until region completion is known."""
        return tuple(deepcopy(item) for item in self.longitudinal_recoveries)

    def publish_longitudinal_recovery(self, recovery: BoardRecovery) -> None:
        """Publish one completed longitudinal recovery exactly once."""
        if any(item.recovery_id == recovery.recovery_id for item in self.longitudinal_recoveries):
            return
        self.longitudinal_recoveries = self.longitudinal_recoveries + (deepcopy(recovery),)

    def longitudinal_conservation_valid(self, tolerance: float = 1e-9) -> bool:
        """Return conservation status from the authoritative longitudinal state."""
        return (
            self.longitudinal_material_state is not None
            and self.longitudinal_material_state.conservation_balanced(tolerance)
        )

    def update_position(self, position: float) -> None:
        """Update the current conveyor or log position in the twin."""
        self.current_position = float(position)
        if self.current_log is not None:
            self.current_log.remaining_length = max(0.0, self.current_log.remaining_length)

    def update_rotation(self, rotation: float) -> None:
        """Update the current rotation angle in the twin."""
        self.current_rotation = float(rotation)

    def update_machine_state(self, new_state: str) -> None:
        """Update the current machine state and keep the twin consistent."""
        self.current_machine_state = str(new_state)
        self.simulation_status = str(new_state)

    def register_cut(self, cut_event: CutEvent) -> None:
        """Register a new cut in the digital twin and update aggregate counters."""
        self.cuts_completed += 1
        self.total_usable_product_volume += max(0.0, float(cut_event.usable_product_volume))
        self.waste += max(0.0, float(cut_event.waste_volume))

        if self.current_log is not None:
            self.current_log.register_cut(cut_event)
            if self.current_log.initial_volume > 0:
                self.update_utilization(
                    self.total_usable_product_volume / self.current_log.initial_volume * 100.0
                )

    def update_waste(self, waste_volume: float) -> None:
        """Update the tracked waste volume in the twin."""
        self.waste = max(0.0, float(waste_volume))

    def update_utilization(self, utilization_value: float) -> None:
        """Update the utilization percentage in the twin."""
        self.utilization = max(0.0, min(100.0, float(utilization_value)))

    def get_state_snapshot(self) -> dict[str, Any]:
        """Return a read-only snapshot of the live twin state."""
        snapshot = {
            "current_log": deepcopy(self.current_log.snapshot()) if self.current_log is not None else None,
            "selected_product": deepcopy(self.selected_product),
            "current_position": self.current_position,
            "log_position": self.log_position,
            "current_rotation": self.current_rotation,
            "conveyor_state": self.conveyor_state,
            "rotator_state": self.rotator_state,
            "clamp_state": self.clamp_state,
            "saw_state": self.saw_state,
            "current_machine_state": self.current_machine_state,
            "cuts_completed": self.cuts_completed,
            "total_usable_product_volume": self.total_usable_product_volume,
            "waste": self.waste,
            "utilization": self.utilization,
            "processing_time": self.processing_time,
            "simulation_status": self.simulation_status,
            "production_summary": deepcopy(self.production_summary),
            "active_breakdown_plan": deepcopy(self.active_breakdown_plan),
            "recovered_products": self.get_recovered_products(),
            "active_parallel_breakdown_plan": deepcopy(self.active_parallel_breakdown_plan),
            "longitudinal_material_state": deepcopy(self.longitudinal_material_state),
            "longitudinal_completed_cuts": self.get_longitudinal_completed_cuts(),
            "longitudinal_accounting_results": tuple(
                deepcopy(item) for item in self.longitudinal_accounting_results
            ),
            "longitudinal_recoveries": self.get_longitudinal_recoveries(),
            "longitudinal_status": self.longitudinal_status,
            "metadata": deepcopy(self.metadata),
        }
        return snapshot

    def snapshot(self) -> dict[str, Any]:
        """Compatibility alias for returning a read-only state snapshot."""
        return self.get_state_snapshot()

    def reset(self) -> None:
        """Reset the digital twin to its default empty state."""
        self.current_log = None
        self.selected_product = None
        self.current_position = 0.0
        self.log_position = 0.0
        self.current_rotation = 0.0
        self.conveyor_state = "idle"
        self.rotator_state = "idle"
        self.clamp_state = "released"
        self.saw_state = "idle"
        self.current_machine_state = "idle"
        self.cuts_completed = 0
        self.total_usable_product_volume = 0.0
        self.waste = 0.0
        self.utilization = 0.0
        self.processing_time = 0.0
        self.simulation_status = "idle"
        self.production_summary = None
        self.active_breakdown_plan = None
        self.recovered_products = ()
        self.active_parallel_breakdown_plan = None
        self.longitudinal_material_state = None
        self.longitudinal_completed_cuts = ()
        self.longitudinal_accounting_results = ()
        self.longitudinal_recoveries = ()
        self.longitudinal_status = "idle"
        self.metadata.clear()

    def create_production_summary(self, final_status: str | None = None) -> ProductionSummary | None:
        """Build a summary from the current log and committed material ledger."""
        if self.current_log is None or self.selected_product is None:
            return None
        rotations = [event.rotation_angle for event in self.current_log.cut_history]
        initial_volume = self.current_log.initial_volume
        waste_percentage = self.waste / initial_volume * 100.0 if initial_volume else 0.0
        summary = ProductionSummary(
            product_type=self.selected_product.product_type,
            initial_length=self.current_log.length,
            initial_diameter=self.current_log.diameter,
            initial_volume=initial_volume,
            number_of_cuts=self.cuts_completed,
            rotation_angles_used=rotations,
            total_waste=self.waste,
            total_usable_product_volume=self.total_usable_product_volume,
            waste_percentage=waste_percentage,
            utilization_percentage=self.utilization,
            remaining_timber=self.current_log.remaining_length,
            final_remaining_volume=self.current_log.remaining_volume,
            processing_time=self.processing_time,
            final_status=final_status or self.simulation_status,
        )
        self.production_summary = summary
        return summary
