"""Time-based coordinator for the timber processing CPS."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, replace
from typing import Any, Callable

from digital_twin import DigitalTwin
from models import (
    BreakdownCut,
    BreakdownPlan,
    LongitudinalMaterialState,
    ParallelBreakdownPlan,
    CutEvent,
    ProductDefinition,
    TimberLog,
)
from optimization import (
    BreakdownPlanningStrategy,
    CutCandidate,
    CutPlan,
    CutPlanner,
    OptimizationEngine,
    SawingStrategy,
    StrategyCandidate,
    calculate_longitudinal_accounting,
    product_region_volume,
    validate_parallel_offsets,
)

from .actuators import (
    ClampActuator,
    ConveyorActuator,
    LongitudinalSawActuator,
    RotatorActuator,
    SawActuator,
)
from .simulation_state import SimulationState
from .state_machine import ProcessingState, StateMachine


@dataclass(frozen=True)
class SimulationTraceEntry:
    """One meaningful event in the simulation trace."""

    simulation_time: float
    state: ProcessingState
    event: str
    message: str = ""


class SimulationEngine:
    """Coordinate optimization, planning, actuators, and the digital twin."""

    def __init__(
        self,
        digital_twin: DigitalTwin,
        optimizer: OptimizationEngine,
        cut_planner: CutPlanner | None = None,
        state_machine: StateMachine | None = None,
        conveyor: ConveyorActuator | None = None,
        rotator: RotatorActuator | None = None,
        clamp: ClampActuator | None = None,
        saw: SawActuator | None = None,
        timber_log: TimberLog | None = None,
        product: ProductDefinition | None = None,
    ) -> None:
        """Create an engine from existing backend components."""
        self.digital_twin = digital_twin
        self.optimizer = optimizer
        self.cut_planner = cut_planner or CutPlanner()
        self.state_machine = state_machine or StateMachine()
        self.conveyor = conveyor or ConveyorActuator()
        self.rotator = rotator or RotatorActuator()
        self.clamp = clamp or ClampActuator()
        self.saw = saw or SawActuator()
        self.longitudinal_saw = LongitudinalSawActuator()
        self._configured_log = timber_log
        self._configured_product = product
        self._initial_log = deepcopy(timber_log) if timber_log is not None else None
        self._initial_product = product
        self.current_cut_plan: CutPlan | None = None
        self.active_breakdown_plan: BreakdownPlan | None = None
        self._breakdown_mode = False
        self._breakdown_finished = False
        self._parallel_breakdown_plan: ParallelBreakdownPlan | None = None
        self._longitudinal_material_state: LongitudinalMaterialState | None = None
        self._longitudinal_execution_active = False
        self._longitudinal_execution_complete = False
        self.error_message: str | None = None
        self.running = False
        self.paused = False
        self._stopped = False
        self.trace: list[SimulationTraceEntry] = []
        self._listeners: dict[str, list[Callable[[dict[str, Any]], None]]] = {}
        self._cut_registered = False
        self._operation_statistics = self._new_operation_statistics()

    @staticmethod
    def _new_operation_statistics() -> dict[str, int]:
        """Create counters for operations issued or completed by the engine."""
        return {
            "optimization_cycles": 0,
            "completed_cuts": 0,
            "saw_cycles": 0,
            "rotation_commands": 0,
            "actual_angle_changes": 0,
            "conveyor_movement_commands": 0,
            "actual_conveyor_movements": 0,
        }

    def start(
        self,
        timber_log: TimberLog | None = None,
        product: ProductDefinition | None = None,
        sawing_strategy: SawingStrategy | None = None,
    ) -> None:
        """Start processing a log from the IDLE state."""
        if self.state_machine.is_processing_complete() or self.state_machine.is_error_state():
            raise RuntimeError("Reset the engine before starting a completed or failed simulation")
        if self._stopped:
            raise RuntimeError("Reset the engine before restarting a stopped simulation")
        if self._longitudinal_execution_complete:
            raise RuntimeError("Reset the engine before starting another simulation")
        if self.running:
            return
        if sawing_strategy is not None:
            self.cut_planner.sawing_strategy = sawing_strategy
        self.active_breakdown_plan = None
        self._breakdown_mode = False
        self._breakdown_finished = False
        selected_log = timber_log or self._configured_log or self.digital_twin.current_log
        selected_product = product or self._configured_product or self.digital_twin.selected_product
        if selected_log is None or selected_product is None:
            self._fail("A timber log and product are required to start the simulation")
            return
        self.digital_twin.current_log = selected_log
        self.digital_twin.selected_product = selected_product
        self._configured_log = selected_log
        self._configured_product = selected_product
        if self._initial_log is None:
            self._initial_log = deepcopy(selected_log)
        if self._initial_product is None:
            self._initial_product = selected_product
        self.running = True
        self.paused = False
        self._record("started", "simulation started")
        self._transition(ProcessingState.LOADING_LOG, "load log")

    def pause(self) -> None:
        """Pause time and actuator updates without changing machine state."""
        if self.running:
            self.paused = True
            self.digital_twin.simulation_status = "paused"
            self._record("paused")

    def resume(self) -> None:
        """Resume from the exact paused state."""
        if self.running and self.paused:
            self.paused = False
            self._sync_twin()
            self._record("resumed")

    def reset(self) -> None:
        """Return the complete simulation to its safe initial state."""
        self.running = False
        self.paused = False
        self._stopped = False
        self.current_cut_plan = None
        self.active_breakdown_plan = None
        self._parallel_breakdown_plan = None
        self._longitudinal_material_state = None
        self._longitudinal_execution_active = False
        self._longitudinal_execution_complete = False
        self.longitudinal_saw.reset()
        self._breakdown_mode = False
        self._breakdown_finished = False
        self.error_message = None
        self.trace.clear()
        self._cut_registered = False
        self._operation_statistics = self._new_operation_statistics()
        self.state_machine.current_state = ProcessingState.IDLE
        self.state_machine.transition_history.clear()
        self.state_machine.simulation_time = 0.0
        self.digital_twin.reset()
        self._configured_log = deepcopy(self._initial_log) if self._initial_log is not None else None
        self.digital_twin.current_log = deepcopy(self._configured_log) if self._configured_log is not None else None
        self.digital_twin.selected_product = self._initial_product
        self.conveyor.current_position = 0.0
        self.conveyor.target_position = 0.0
        self.conveyor.current_log_position = 0.0
        self.conveyor.target_log_position = 0.0
        self.conveyor.stop()
        self.rotator.current_rotation_angle = 0.0
        self.rotator.target_rotation_angle = 0.0
        self.rotator.stop()
        self.clamp.clamp_state = type(self.clamp.clamp_state).OPEN
        self.clamp.operation_status = "reset"
        self.saw.current_position = self.saw.home_position
        self.saw.saw_state = type(self.saw.saw_state).HOME
        self.saw.time_in_state = 0.0
        self.saw.cut_completed = False
        self._sync_twin()

    def update(self, delta_time: float) -> None:
        """Advance the simulation by ``delta_time`` seconds."""
        if delta_time < 0:
            raise ValueError("delta_time cannot be negative")
        if self._longitudinal_execution_active:
            if not self.running or self.paused:
                return
            self.state_machine.update_simulation_time(self.state_machine.simulation_time + delta_time)
            self._update_parallel_breakdown(delta_time)
            return
        if not self.running or self.paused or self.state_machine.is_processing_complete():
            return
        self.state_machine.update_simulation_time(self.state_machine.simulation_time + delta_time)
        self.digital_twin.processing_time = self.state_machine.simulation_time
        try:
            self._advance_state(delta_time)
            self._sync_twin()
        except Exception as error:
            self._fail(str(error))

    def step(self) -> SimulationState:
        """Advance one deterministic compatibility tick and return legacy state."""
        self.update(0.1)
        return self._legacy_state()

    def stop(self) -> None:
        """Stop advancing while preserving the current state."""
        if self._longitudinal_execution_active:
            self.running = False
            self.paused = False
            self._stopped = True
            self.digital_twin.mark_parallel_breakdown_stopped()
            self._longitudinal_execution_active = False
            self._parallel_breakdown_plan = None
            self.longitudinal_saw.reset()
            return
        self.running = False
        self.paused = False
        self._stopped = True
        self.active_breakdown_plan = None
        self.digital_twin.publish_active_breakdown_plan(None)
        self.conveyor.stop()
        self.rotator.stop()
        self._sync_twin()

    def get_status(self) -> dict[str, Any]:
        """Return a framework-independent status snapshot."""
        return {
            "state": self.state_machine.get_current_state(),
            "running": self.running,
            "paused": self.paused,
            "simulation_time": self.state_machine.simulation_time,
            "error": self.error_message,
            "current_cut_plan": self.current_cut_plan,
            "active_breakdown_plan": self.active_breakdown_plan,
            "operation_statistics": dict(self._operation_statistics),
            "digital_twin": self.digital_twin.get_state_snapshot(),
        }

    def subscribe(self, event: str, callback: Callable[[dict[str, Any]], None]) -> None:
        """Subscribe a callback to a named engine event."""
        self._listeners.setdefault(event, []).append(callback)

    def get_trace(self) -> list[SimulationTraceEntry]:
        """Return a copy of the simulation trace."""
        return list(self.trace)

    def execute_parallel_breakdown(self, plan: ParallelBreakdownPlan) -> bool:
        """Execute a precomputed longitudinal plan through the dedicated path."""
        if not isinstance(plan, ParallelBreakdownPlan):
            raise TypeError("plan must be a ParallelBreakdownPlan")
        if self.running or self._longitudinal_execution_complete:
            raise RuntimeError("engine is already running or requires reset")
        log = self.digital_twin.current_log or self._configured_log
        if log is None:
            raise RuntimeError("a timber log is required for longitudinal execution")
        self._validate_parallel_execution_plan(plan, log)
        first_cut = plan.next_cut()
        if first_cut is None:
            raise ValueError("parallel breakdown plan must contain at least one cut")

        self._parallel_breakdown_plan = plan
        self._longitudinal_material_state = LongitudinalMaterialState.from_initial_volume(
            log.initial_volume,
            plan.product_regions,
        )
        self.digital_twin.register_parallel_breakdown_plan(
            plan,
            self._longitudinal_material_state,
        )
        self._longitudinal_execution_active = True
        self._longitudinal_execution_complete = False
        self.running = True
        self.paused = False
        self._stopped = False
        self.longitudinal_saw.reset()
        if not self.longitudinal_saw.start(first_cut):
            self._longitudinal_execution_active = False
            self.running = False
            raise RuntimeError("longitudinal saw actuator rejected the first cut")
        return True

    def is_parallel_breakdown_active(self) -> bool:
        """Return whether an explicit longitudinal plan is executing."""
        return self._longitudinal_execution_active

    def is_parallel_breakdown_complete(self) -> bool:
        """Return whether the explicit longitudinal plan has completed."""
        return self._longitudinal_execution_complete

    def get_parallel_breakdown_plan(self) -> ParallelBreakdownPlan | None:
        """Return the current longitudinal plan snapshot."""
        return self._parallel_breakdown_plan

    def get_longitudinal_material_state(self) -> LongitudinalMaterialState | None:
        """Return the isolated longitudinal material state."""
        return self._longitudinal_material_state

    def get_longitudinal_saw(self) -> LongitudinalSawActuator:
        """Return the dedicated longitudinal saw actuator."""
        return self.longitudinal_saw

    def get_active_longitudinal_cut(self):
        """Return the cut currently held by the longitudinal actuator."""
        return self.longitudinal_saw.get_current_cut()

    @staticmethod
    def _validate_parallel_execution_plan(
        plan: ParallelBreakdownPlan,
        log: TimberLog,
    ) -> None:
        """Validate plan geometry before any longitudinal state is initialized."""
        if not plan.longitudinal_cuts:
            raise ValueError("parallel breakdown plan must contain cuts")
        sequences = [cut.sequence for cut in plan.longitudinal_cuts]
        if sequences != list(range(len(sequences))):
            raise ValueError("longitudinal cut sequences must be contiguous")
        recovery_ids = [recovery.recovery_id for recovery in plan.board_recoveries]
        if len(set(recovery_ids)) != len(recovery_ids):
            raise ValueError("parallel breakdown recovery identifiers must be unique")
        associated_ids = {recovery.recovery_id for recovery in plan.board_recoveries}
        for cut in plan.longitudinal_cuts:
            cut.validate_for_log(log.length)
            if abs(cut.longitudinal_start_position) > 1e-9:
                raise ValueError("longitudinal cuts must start at the beginning of the log")
            if abs(cut.longitudinal_end_position - log.length) > 1e-9:
                raise ValueError("longitudinal cuts must end at the end of the log")
            if cut.associated_recovery_id is not None and cut.associated_recovery_id not in associated_ids:
                raise ValueError("longitudinal cut references an unknown recovery")
        first_cut = plan.longitudinal_cuts[0]
        if any(
            abs(cut.cross_section_angle - first_cut.cross_section_angle) > 1e-9
            or abs(cut.kerf_width - first_cut.kerf_width) > 1e-9
            for cut in plan.longitudinal_cuts[1:]
        ):
            raise ValueError("longitudinal cuts must share orientation and kerf width")
        validate_parallel_offsets(
            log.diameter / 2.0,
            [cut.cross_section_offset for cut in plan.longitudinal_cuts],
            first_cut.kerf_width,
        )

    def _update_parallel_breakdown(self, delta_time: float) -> None:
        """Advance one longitudinal cut and commit only on actuator completion."""
        if self._parallel_breakdown_plan is None or self._longitudinal_material_state is None:
            raise RuntimeError("longitudinal execution state is not initialized")
        if not self.longitudinal_saw.update(delta_time):
            return

        cut = self.longitudinal_saw.get_current_cut()
        if cut is None:
            raise RuntimeError("longitudinal actuator completed without a cut")
        transaction_id = f"longitudinal-cut-{cut.sequence}"
        result = replace(
            calculate_longitudinal_accounting(cut, transaction_id),
            associated_recovery_id=None,
        )
        self._longitudinal_material_state = self._longitudinal_material_state.commit(result)
        self._parallel_breakdown_plan = self._parallel_breakdown_plan.mark_cut_completed()
        self.digital_twin.register_longitudinal_cut(
            cut,
            result,
            self._longitudinal_material_state,
            self._parallel_breakdown_plan,
        )
        self._publish_completed_longitudinal_recoveries()

        next_cut = self._parallel_breakdown_plan.next_cut()
        if next_cut is None:
            self._longitudinal_execution_active = False
            self._longitudinal_execution_complete = True
            self.running = False
            return
        self.longitudinal_saw.reset()
        if not self.longitudinal_saw.start(next_cut):
            raise RuntimeError("longitudinal saw actuator rejected the next cut")

    def _publish_completed_longitudinal_recoveries(self) -> None:
        """Publish regions only after all of their physical boundaries complete."""
        if self._parallel_breakdown_plan is None:
            return
        completed_offsets = [
            cut.cross_section_offset
            for cut in self.digital_twin.get_longitudinal_completed_cuts()
        ]
        published_ids = {
            recovery.recovery_id
            for recovery in self.digital_twin.get_longitudinal_recoveries()
        }
        recoveries_by_id = {
            recovery.recovery_id: recovery
            for recovery in self._parallel_breakdown_plan.board_recoveries
        }
        for region in self._parallel_breakdown_plan.product_regions:
            recovery_id = region.associated_recovery_id
            if not region.recoverable or recovery_id is None or recovery_id in published_ids:
                continue
            recovery = recoveries_by_id.get(recovery_id)
            if recovery is None or not region.is_bounded_by(completed_offsets):
                continue
            product_width = region.product_width or recovery.product_width
            product_thickness = region.product_thickness or recovery.product_thickness
            product_volume = product_region_volume(
                region,
                product_width,
                product_thickness,
                recovery.product_length,
                region.rotation_angle,
            )
            self.digital_twin.publish_longitudinal_recovery(
                replace(recovery, usable_volume=product_volume)
            )

    def _advance_state(self, delta_time: float) -> None:
        state = self.state_machine.get_current_state()
        if state == ProcessingState.LOADING_LOG:
            self._transition(ProcessingState.ANALYZING_TIMBER, "log loaded")
        elif state == ProcessingState.ANALYZING_TIMBER:
            self._transition(ProcessingState.OPTIMIZING, "timber analyzed")
        elif state == ProcessingState.OPTIMIZING:
            if self._optimize_next_cut():
                self._transition(ProcessingState.MOVING_TO_POSITION, "cut plan generated")
                self._command_conveyor()
            else:
                self._complete_without_breakdown_cuts()
        elif state == ProcessingState.MOVING_TO_POSITION:
            self._require_plan()
            self._command_conveyor()
            self.conveyor.update(delta_time)
            if self.conveyor.is_at_log_target():
                self._transition(ProcessingState.ROTATING, "position reached")
        elif state == ProcessingState.ROTATING:
            self._require_plan()
            if not self.rotator.is_rotating() and not self.rotator.is_at_target():
                self._operation_statistics["rotation_commands"] += 1
                self._operation_statistics["actual_angle_changes"] += 1
                self.rotator.rotate_to(self.current_cut_plan.rotation_angle)
            self.rotator.update(delta_time)
            if self.rotator.is_at_target():
                self._transition(ProcessingState.CLAMPING, "rotation reached")
        elif state == ProcessingState.CLAMPING:
            if not self.clamp.is_clamped() and not self.clamp.clamp():
                raise RuntimeError("Clamp actuator rejected clamp command")
            self._transition(ProcessingState.CUTTING, "log clamped")
        elif state == ProcessingState.CUTTING:
            self._require_plan()
            if self.saw.is_retracted() and not self._cut_registered:
                if not self.saw.cut(self.current_cut_plan.selected_cut.cut_position):
                    raise RuntimeError("Saw actuator rejected cut command")
                self._operation_statistics["saw_cycles"] += 1
            self.saw.update(delta_time)
            if self.saw.has_cut_completed():
                self._register_completed_cut()
                self._transition(ProcessingState.RETRACTING_SAW, "cut completed")
        elif state == ProcessingState.RETRACTING_SAW:
            if self.saw.get_state().value == "cutting" and not self.saw.retract():
                raise RuntimeError("Saw actuator rejected retract command")
            self.saw.update(delta_time)
            if self.saw.is_retracted():
                self._transition(ProcessingState.RELEASING, "saw retracted")
        elif state == ProcessingState.RELEASING:
            if self.clamp.is_clamped() and not self.clamp.release():
                raise RuntimeError("Clamp actuator rejected release command")
            self._transition(ProcessingState.UPDATING_TWIN, "log released")
        elif state == ProcessingState.UPDATING_TWIN:
            self._sync_twin()
            self._transition(ProcessingState.CHECKING_REMAINING, "digital twin updated")
        elif state == ProcessingState.CHECKING_REMAINING:
            log = self.digital_twin.current_log
            if log is None:
                raise RuntimeError("Digital twin has no current log")
            product = self.digital_twin.selected_product
            has_next_product_cut = (
                product is not None
                and any(
                    interval_end - interval_start
                    >= product.product_length + product.kerf_width - 1e-9
                    for interval_start, interval_end in log.get_remaining_stock_intervals()
                )
                and log.remaining_volume > 0.0
            )
            if log.has_remaining_material() and has_next_product_cut:
                if self._breakdown_mode:
                    if self.active_breakdown_plan is not None and self.active_breakdown_plan.has_pending_cuts():
                        self._transition(ProcessingState.OPTIMIZING, "remaining breakdown cuts")
                    else:
                        self._complete_processing()
                elif self.active_breakdown_plan is None or self.active_breakdown_plan.has_pending_cuts():
                    self._transition(ProcessingState.OPTIMIZING, "remaining material")
                else:
                    self._complete_processing()
            else:
                self._complete_processing()

    def _optimize_next_cut(self) -> bool:
        if self._breakdown_finished:
            return False
        if self.active_breakdown_plan is not None or isinstance(
            self.cut_planner.sawing_strategy, BreakdownPlanningStrategy
        ):
            return self._dispatch_breakdown_cut()

        log = self.digital_twin.current_log
        product = self.digital_twin.selected_product
        if log is None or product is None:
            raise RuntimeError("Digital twin is missing log or product")
        strategy = self.optimizer.optimize(log, product)
        self.current_cut_plan = self.cut_planner.generate_next_cut(log, product, strategy)
        self._operation_statistics["optimization_cycles"] += 1
        self._cut_registered = False
        self._record("optimized", f"BEST ROTATION = {strategy.rotation_angle:g}°")
        return True

    def _dispatch_breakdown_cut(self) -> bool:
        """Evaluate once, then dispatch one pending breakdown cut at a time."""
        log = self.digital_twin.current_log
        product = self.digital_twin.selected_product
        if log is None or product is None:
            raise RuntimeError("Digital twin is missing log or product")

        if self.active_breakdown_plan is None:
            self.active_breakdown_plan = self.cut_planner.evaluate_breakdown_plan(log, product)
            self._breakdown_mode = True
            self._operation_statistics["optimization_cycles"] += 1
            self.digital_twin.publish_active_breakdown_plan(self.active_breakdown_plan)

        breakdown_cut = self.active_breakdown_plan.next_cut()
        if breakdown_cut is None:
            self.current_cut_plan = None
            self.active_breakdown_plan = None
            self._breakdown_finished = True
            self.digital_twin.publish_active_breakdown_plan(None)
            return False

        candidate = self._evaluate_breakdown_cut(log, product, breakdown_cut)
        self.current_cut_plan = CutPlan(
            selected_cut=candidate,
            candidates_evaluated=[candidate],
            total_candidates_generated=1,
            rotation_angle=breakdown_cut.rotation_angle,
            product_type=product.product_type,
            notes="Breakdown cut dispatched",
        )
        self._cut_registered = False
        self._record("breakdown_cut_dispatched", f"cut {breakdown_cut.sequence}")
        return True

    def _evaluate_breakdown_cut(
        self,
        log: TimberLog,
        product: ProductDefinition,
        breakdown_cut: BreakdownCut,
    ) -> CutCandidate:
        """Revalidate one pending breakdown cut without mutating the log."""
        if not any(
            breakdown_cut.source_interval_start >= interval_start - 1e-9
            and breakdown_cut.source_interval_end <= interval_end + 1e-9
            for interval_start, interval_end in log.get_remaining_stock_intervals()
        ):
            raise RuntimeError("breakdown cut source interval is no longer available")
        strategy = StrategyCandidate(
            rotation_angle=breakdown_cut.rotation_angle,
            cut_width=breakdown_cut.cut_width,
            expected_waste=0.0,
            expected_utilization=0.0,
        )
        candidate = self.cut_planner._evaluate_cut_candidate(
            log,
            product,
            strategy,
            breakdown_cut.cut_position,
        )
        if candidate is None or not candidate.feasible:
            reason = candidate.rejection_reason if candidate is not None else "invalid candidate"
            raise RuntimeError(f"breakdown cut is infeasible: {reason}")
        return candidate

    def _complete_without_breakdown_cuts(self) -> None:
        """Complete an empty breakdown plan without attempting a saw cycle."""
        self._complete_processing()

    def _complete_processing(self) -> None:
        """Transition to completion and create the existing production summary."""
        transition_recorded = False
        if self.state_machine.get_current_state() != ProcessingState.COMPLETED:
            transition_recorded = self.state_machine.transition(
                ProcessingState.COMPLETED,
                "no further product-sized cut remains",
            )
            if not transition_recorded:
                self.state_machine.current_state = ProcessingState.COMPLETED
        if transition_recorded:
            self._sync_twin()
            self._record("state_changed", "no further product-sized cut remains")
            self._emit(
                "state_changed",
                {
                    "state": ProcessingState.COMPLETED,
                    "message": "no further product-sized cut remains",
                    "status": self.get_status(),
                },
            )
        self.running = False
        self.digital_twin.create_production_summary("completed")
        self._emit("simulation_completed", self.get_status())

    def _register_completed_cut(self) -> None:
        if self._cut_registered or self.current_cut_plan is None:
            return
        selected_cut = self.current_cut_plan.selected_cut
        event = CutEvent(
            cut_number=self.digital_twin.cuts_completed + 1,
            cut_position=selected_cut.cut_position,
            cut_width=selected_cut.cut_width,
            rotation_angle=selected_cut.rotation_angle,
            usable_volume=selected_cut.usable_volume,
            waste_volume=selected_cut.waste_volume,
            timestamp=self.state_machine.simulation_time,
            cut_plane_position=selected_cut.cut_position,
            product_start_position=selected_cut.product_start_position,
            product_end_position=selected_cut.product_end_position,
            product_length=selected_cut.product_length,
            product_width=selected_cut.product_width,
            product_thickness=selected_cut.product_thickness,
            consumed_end_position=selected_cut.product_end_position + selected_cut.kerf_loss_volume / max(
                3.141592653589793 * (self.digital_twin.current_log.diameter / 2.0) ** 2,
                1e-12,
            ),
            defect_loss_volume=selected_cut.defect_loss_volume,
            kerf_loss_volume=selected_cut.kerf_loss_volume,
            trimming_loss_volume=selected_cut.trimming_loss_volume,
            offcut_loss_volume=selected_cut.offcut_volume,
        )
        self.digital_twin.register_cut(event)
        self._operation_statistics["completed_cuts"] += 1
        log = self.digital_twin.current_log
        if log is not None:
            removed = log.initial_volume - log.remaining_volume
            self.digital_twin.update_utilization(
                max(0.0, min(100.0, (removed - self.digital_twin.waste) / log.initial_volume * 100.0))
            )
        self._cut_registered = True
        if self.active_breakdown_plan is not None:
            breakdown_cut = self.active_breakdown_plan.next_cut()
            if breakdown_cut is not None:
                recovery = next(
                    (
                        item
                        for item in self.active_breakdown_plan.board_recoveries
                        if item.recovery_id == breakdown_cut.board_recovery_id
                    ),
                    None,
                )
                if recovery is not None:
                    self.digital_twin.publish_recovered_product(recovery)
            self.active_breakdown_plan = self.active_breakdown_plan.mark_cut_completed()
            if self.active_breakdown_plan.has_pending_cuts():
                self.digital_twin.publish_active_breakdown_plan(self.active_breakdown_plan)
            else:
                self.active_breakdown_plan = None
                self._breakdown_finished = True
                self.digital_twin.publish_active_breakdown_plan(None)
        self._record("cut_completed", f"cut {event.cut_number} at {event.rotation_angle:g}°")
        self._emit("cut_completed", {"event": event, "status": self.get_status()})

    def _require_plan(self) -> None:
        if self.current_cut_plan is None:
            raise RuntimeError("No cut plan is available for the current operation")

    def _command_conveyor(self) -> None:
        """Command the conveyor for the current plan exactly once."""
        self._require_plan()
        target_position = self.current_cut_plan.selected_cut.cut_position
        if not self.conveyor.is_moving() and abs(self.conveyor.target_position - target_position) > 1e-9:
            self._operation_statistics["conveyor_movement_commands"] += 1
            target_log_position = self.conveyor.saw_station_position - target_position
            if abs(self.conveyor.current_log_position - target_log_position) > 1e-9:
                self._operation_statistics["actual_conveyor_movements"] += 1
            self.conveyor.move_to(target_position, target_log_position)

    def _transition(self, state: ProcessingState, message: str) -> None:
        if not self.state_machine.transition(state, message):
            raise RuntimeError(f"Invalid transition to {state.value}")
        self._sync_twin()
        self._record("state_changed", message)
        self._emit("state_changed", {"state": state, "message": message, "status": self.get_status()})

    def _sync_twin(self) -> None:
        self.digital_twin.current_position = self.conveyor.current_position
        self.digital_twin.log_position = self.conveyor.current_log_position
        self.digital_twin.current_rotation = self.rotator.get_current_angle()
        self.digital_twin.conveyor_state = "moving" if self.conveyor.is_moving() else "idle"
        self.digital_twin.rotator_state = "rotating" if self.rotator.is_rotating() else "idle"
        self.digital_twin.clamp_state = "clamped" if self.clamp.is_clamped() else "released"
        self.digital_twin.saw_state = self.saw.get_state().value
        self.digital_twin.update_machine_state(self.state_machine.get_current_state().value)
        self.digital_twin.processing_time = self.state_machine.simulation_time
        self._emit("digital_twin_updated", {"status": self.digital_twin.get_state_snapshot()})

    def _record(self, event: str, message: str = "") -> None:
        self.trace.append(
            SimulationTraceEntry(self.state_machine.simulation_time, self.state_machine.get_current_state(), event, message)
        )

    def _fail(self, message: str) -> None:
        self.running = False
        self.paused = False
        self.error_message = message
        self.active_breakdown_plan = None
        self._breakdown_finished = True
        self.digital_twin.publish_active_breakdown_plan(None)
        self.conveyor.stop()
        self.rotator.stop()
        if self.state_machine.get_current_state() != ProcessingState.ERROR:
            self.state_machine.transition(ProcessingState.ERROR, message)
        self._sync_twin()
        self.digital_twin.create_production_summary("error")
        self._record("simulation_error", message)
        self._emit("simulation_error", {"message": message, "status": self.get_status()})

    def _emit(self, event: str, payload: dict[str, Any]) -> None:
        for callback in self._listeners.get(event, []):
            callback(payload)

    def _legacy_state(self) -> SimulationState:
        mapping = {
            ProcessingState.IDLE: SimulationState.IDLE,
            ProcessingState.LOADING_LOG: SimulationState.LOADING_LOG,
            ProcessingState.ANALYZING_TIMBER: SimulationState.ANALYZING_TIMBER,
            ProcessingState.OPTIMIZING: SimulationState.OPTIMIZING_STRATEGY,
            ProcessingState.MOVING_TO_POSITION: SimulationState.CONVEYING,
            ProcessingState.ROTATING: SimulationState.ROTATING,
            ProcessingState.CLAMPING: SimulationState.CLAMPING,
            ProcessingState.CUTTING: SimulationState.CUTTING,
            ProcessingState.RETRACTING_SAW: SimulationState.RETRACTING_SAW,
            ProcessingState.RELEASING: SimulationState.RELEASING_CLAMP,
            ProcessingState.UPDATING_TWIN: SimulationState.UPDATING_TWIN,
            ProcessingState.CHECKING_REMAINING: SimulationState.RE_OPTIMIZING,
            ProcessingState.COMPLETED: SimulationState.FINISHED_LOG,
            ProcessingState.ERROR: SimulationState.FAULT,
        }
        return mapping[self.state_machine.get_current_state()]
