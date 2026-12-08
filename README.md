# TimberCPS

This repository contains the initial architecture skeleton for the Intelligent Cyber-Physical Digital Twin for Timber Handling and Cutting Optimization project.

## Scope of this phase

This is a structural scaffold only. The implementation does not yet include:

- optimization algorithms
- simulation behavior
- runtime machine logic
- PySide6 view implementation
- animation or rendering logic
- real production calculations

## Architectural principles

The project follows the approved separation of responsibilities:

1. DigitalTwin owns the live system state.
2. SimulationEngine owns the workflow.
3. OptimizationEngine owns decision-making.
4. Actuators own machine behavior.
5. UI only observes and controls the system.
6. Optimization does not import PySide6.
7. Core simulation does not depend on UI code.
8. System state is not duplicated across modules.
9. Dataclasses are used for domain data structures.

## Project structure

- models/
- digital_twin/
- optimization/
- simulation/
- actuators/
- ui/
- reports/
- data/
- config/
- tests/

## Next step

The next stage will add actual runtime behavior and implementation details while preserving the architecture defined in this skeleton.
