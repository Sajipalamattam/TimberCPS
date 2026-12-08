"""Decision-making and optimization logic for TimberCPS."""

from .cut_planner import CutCandidate, CutPlan, CutPlanner
from .breakdown_layout import CrossSectionSlotAllocator
from .parallel_breakdown_layout import (
    ParallelBreakdownLayout,
    chord_length,
    generate_parallel_offsets,
    kerf_bands,
    rectangular_product_fits,
    region_can_fit_product,
    validate_cross_section_offset,
    validate_parallel_offsets,
)
from .longitudinal_accounting import (
    calculate_longitudinal_accounting,
    longitudinal_chord_length,
    longitudinal_cut_length,
    longitudinal_kerf_volume,
    product_region_volume,
)
from .optimization_engine import OptimizationEngine, ScoringWeights
from .sawing_strategy import (
    FurniturePlankStrategy,
    BreakdownPlanningStrategy,
    LongitudinalPlanningStrategy,
    MultiBoardBreakdownStrategy,
    ParallelLongitudinalSawingStrategy,
    ParallelLongitudinalStrategyType,
    create_sawing_strategy,
    SawingStrategy,
    SawingStrategyType,
    StandardCrosscutStrategy,
)
from .strategy_candidate import StrategyCandidate
from .waste_calculator import WasteCalculationResult, WasteCalculator, WasteCalculatorSettings

__all__ = [
    "CutCandidate",
    "CutPlan",
    "CutPlanner",
    "CrossSectionSlotAllocator",
    "ParallelBreakdownLayout",
    "chord_length",
    "generate_parallel_offsets",
    "kerf_bands",
    "rectangular_product_fits",
    "region_can_fit_product",
    "validate_cross_section_offset",
    "validate_parallel_offsets",
    "calculate_longitudinal_accounting",
    "longitudinal_chord_length",
    "longitudinal_cut_length",
    "longitudinal_kerf_volume",
    "product_region_volume",
    "OptimizationEngine",
    "ScoringWeights",
    "SawingStrategy",
    "SawingStrategyType",
    "StandardCrosscutStrategy",
    "FurniturePlankStrategy",
    "BreakdownPlanningStrategy",
    "LongitudinalPlanningStrategy",
    "MultiBoardBreakdownStrategy",
    "ParallelLongitudinalSawingStrategy",
    "ParallelLongitudinalStrategyType",
    "create_sawing_strategy",
    "StrategyCandidate",
    "WasteCalculationResult",
    "WasteCalculator",
    "WasteCalculatorSettings",
]
