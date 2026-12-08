"""Temporary manual demonstration of the implemented longitudinal feature."""

from __future__ import annotations

from digital_twin import DigitalTwin
from models import ProductDefinition, TimberLog
from optimization import (
    CutPlanner,
    OptimizationEngine,
    ParallelLongitudinalSawingStrategy,
)
from simulation.simulation_engine import SimulationEngine


def main() -> None:
    log = TimberLog("demo-longitudinal", "pine", 6.0, 0.42, 1.0)
    product = ProductDefinition.get_product("Furniture Plank")
    strategy = ParallelLongitudinalSawingStrategy()
    planner = CutPlanner(sawing_strategy=strategy)
    digital_twin = DigitalTwin()
    optimizer = OptimizationEngine()
    engine = SimulationEngine(
        digital_twin=digital_twin,
        optimizer=optimizer,
        cut_planner=planner,
        timber_log=log,
        product=product,
    )

    plan = planner.generate_parallel_breakdown_plan(log, product)

    print("PARALLEL LONGITUDINAL SAWING DEMO")
    print(f"log_length={log.length:.1f} m")
    print(f"diameter={log.diameter:.2f} m")
    print(f"product={product.product_type}")
    print(f"longitudinal_cuts={len(plan.longitudinal_cuts)}")
    print(f"product_regions={len(plan.product_regions)}")
    print(f"kerf_width={plan.longitudinal_cuts[0].kerf_width:.4f} m")
    print("PLANNED CUTS")
    for cut in plan.longitudinal_cuts:
        print(
            f"sequence={cut.sequence} offset={cut.cross_section_offset:.4f} m "
            f"start={cut.longitudinal_start_position:.1f} m "
            f"end={cut.longitudinal_end_position:.1f} m "
            f"direction={cut.cut_direction.value}"
        )
    print("RECOVERY IDS")
    print(", ".join(recovery.recovery_id for recovery in plan.board_recoveries) or "None")

    engine.execute_parallel_breakdown(plan)
    previous_completed_count = 0
    guard = 0
    while engine.is_parallel_breakdown_active():
        active_cut = engine.get_active_longitudinal_cut()
        engine.update(6.0)
        state = engine.get_longitudinal_material_state()
        completed_count = len(state.committed_transactions)
        if completed_count > previous_completed_count:
            completed_cut = state.committed_transactions[-1].cut
            print(
                f"COMPLETED sequence={completed_cut.sequence} "
                f"offset={completed_cut.cross_section_offset:.4f} m "
                f"completion=1.0 "
                f"committed_kerf_volume={state.committed_waste_volume:.8f} m3 "
                f"completed_longitudinal_cuts={len(engine.digital_twin.get_longitudinal_completed_cuts())} "
                f"recovery_count={len(engine.digital_twin.get_longitudinal_recoveries())}"
            )
            previous_completed_count = completed_count
        guard += 1
        if guard > len(plan.longitudinal_cuts) + 1:
            raise RuntimeError("demo did not finish within the expected number of updates")

    state = engine.get_longitudinal_material_state()
    recoveries = engine.digital_twin.get_longitudinal_recoveries()
    logical_product_volume = sum(recovery.usable_volume for recovery in recoveries)
    conservation_residual = (
        state.initial_volume
        - state.committed_product_volume
        - state.committed_waste_volume
        - state.remaining_volume
    )

    print("FINAL")
    print(f"longitudinal_status={engine.digital_twin.longitudinal_status}")
    print(f"completed_cuts={len(state.committed_transactions)}")
    print(f"recoveries={', '.join(recovery.recovery_id for recovery in recoveries) or 'None'}")
    print(f"logical_recovered_product_volume={logical_product_volume:.8f} m3")
    print(f"committed_kerf_volume={state.committed_waste_volume:.8f} m3")
    print(f"remaining_longitudinal_volume={state.remaining_volume:.8f} m3")
    print(f"conservation_residual={conservation_residual:.12f} m3")


if __name__ == "__main__":
    main()
