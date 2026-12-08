"""Focused Phase 5E tests for sequential breakdown runtime execution."""

from __future__ import annotations

from dataclasses import dataclass

from data import LogGenerator
from digital_twin import DigitalTwin
from models import BoardRecovery, BreakdownCut, BreakdownPlan, CrossSectionSlot, ProductDefinition
from optimization import BreakdownPlanningStrategy, CutPlanner, MultiBoardBreakdownStrategy, OptimizationEngine, SawingStrategy
from simulation import (
    ClampActuator,
    ConveyorActuator,
    ProcessingState,
    RotatorActuator,
    SawActuator,
    SimulationEngine,
    StateMachine,
)


def make_engine(strategy: SawingStrategy) -> SimulationEngine:
    """Create a fast test engine without changing production defaults."""
    log = LogGenerator().generate_deterministic_logs()[0]
    product = ProductDefinition.get_product("Furniture Plank")
    twin = DigitalTwin(current_log=log, selected_product=product)
    return SimulationEngine(
        digital_twin=twin,
        optimizer=OptimizationEngine(),
        cut_planner=CutPlanner(sawing_strategy=strategy),
        state_machine=StateMachine(),
        conveyor=ConveyorActuator(speed=10.0),
        rotator=RotatorActuator(rotation_speed=360.0),
        clamp=ClampActuator(),
        saw=SawActuator(movement_speed=10.0, cutting_time=1.0),
    )


def run_to_terminal(engine: SimulationEngine, limit: int = 2000) -> None:
    """Advance a test engine until it completes or errors."""
    for _ in range(limit):
        engine.update(0.1)
        if engine.state_machine.get_current_state() in (ProcessingState.COMPLETED, ProcessingState.ERROR):
            return
    raise AssertionError("test engine did not reach a terminal state")


def test_breakdown_cuts_execute_sequentially_and_commit_once() -> None:
    """Each pending plan cut reaches saw completion before one CutEvent commit."""
    engine = make_engine(MultiBoardBreakdownStrategy())
    engine.start()

    while engine.state_machine.get_current_state() != ProcessingState.CUTTING:
        engine.update(0.1)
    assert engine.active_breakdown_plan is not None
    planned_count = len(engine.active_breakdown_plan.breakdown_cuts)
    assert planned_count > 1
    assert engine.digital_twin.cuts_completed == 0

    engine.update(0.1)
    assert engine.state_machine.get_current_state() == ProcessingState.CUTTING
    assert engine.digital_twin.cuts_completed == 0

    run_to_terminal(engine)
    assert engine.state_machine.get_current_state() == ProcessingState.COMPLETED
    assert engine.digital_twin.cuts_completed == planned_count
    assert len(engine.digital_twin.current_log.cut_history) == planned_count
    assert engine.active_breakdown_plan is None
    assert len(engine.digital_twin.get_recovered_products()) == planned_count
    assert engine.get_status()["operation_statistics"]["optimization_cycles"] == 1


def test_empty_breakdown_plan_completes_without_saw_operation() -> None:
    """An empty planning result completes without creating a cut event."""

    class EmptyBreakdownStrategy(SawingStrategy, BreakdownPlanningStrategy):
        strategy_type = None
        name = "empty"
        description = "test"

        def generate_candidate_positions(self, timber_log, product):
            raise NotImplementedError

        def generate_breakdown_plan(self, timber_log, product):
            return BreakdownPlan(
                strategy_type="MULTI_BOARD_BREAKDOWN",
                product_type=product.product_type,
            )

    engine = make_engine(EmptyBreakdownStrategy())
    engine.start()
    run_to_terminal(engine)

    assert engine.state_machine.get_current_state() == ProcessingState.COMPLETED
    assert engine.digital_twin.cuts_completed == 0
    assert engine.saw.is_retracted()


def test_stale_breakdown_cut_enters_error_without_accounting_mutation() -> None:
    """An unavailable planned interval fails before any CutEvent is committed."""

    class StaleBreakdownStrategy(SawingStrategy, BreakdownPlanningStrategy):
        strategy_type = None
        name = "stale"
        description = "test"

        def generate_candidate_positions(self, timber_log, product):
            raise NotImplementedError

        def generate_breakdown_plan(self, timber_log, product):
            recovery = BoardRecovery(
                recovery_id="stale-board",
                sequence=0,
                product_type=product.product_type,
                source_interval_start=10.0,
                source_interval_end=11.0,
                product_length=product.product_length,
                product_width=product.product_width,
                product_thickness=product.product_thickness,
                cross_section_slot=CrossSectionSlot("stale-slot", 0.0, 0.0, product.product_width, product.product_thickness),
                usable_volume=0.0,
                defect_loss_volume=0.0,
            )
            cut = BreakdownCut(
                sequence=0,
                cut_position=10.5,
                cut_width=product.product_length,
                source_interval_start=10.0,
                source_interval_end=11.0,
                board_recovery_id="stale-board",
                rotation_angle=0.0,
            )
            return BreakdownPlan(
                strategy_type="MULTI_BOARD_BREAKDOWN",
                product_type=product.product_type,
                board_recoveries=(recovery,),
                breakdown_cuts=(cut,),
            )

    engine = make_engine(StaleBreakdownStrategy())
    initial_volume = engine.digital_twin.current_log.remaining_volume
    engine.start()
    run_to_terminal(engine)

    assert engine.state_machine.get_current_state() == ProcessingState.ERROR
    assert engine.digital_twin.cuts_completed == 0
    assert engine.digital_twin.current_log.remaining_volume == initial_volume
    assert engine.digital_twin.current_log.cut_history == []


if __name__ == "__main__":
    test_breakdown_cuts_execute_sequentially_and_commit_once()
    test_empty_breakdown_plan_completes_without_saw_operation()
    test_stale_breakdown_cut_enters_error_without_accounting_mutation()
    print("MULTIBOARD RUNTIME TEST PASSED")
