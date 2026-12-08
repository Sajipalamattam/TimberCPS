# TimberCPS

TimberCPS is a Python desktop prototype for simulating timber handling and cutting optimization. It combines a digital-twin state model, a discrete simulation workflow, cutting-plan optimization, and a PySide6 interface.

This is a software simulation prototype. It is not connected to production machinery, and its calculations have not been established as production-validated results.

## Current capabilities

- Model timber logs, defects, product definitions, breakdown plans, and production summaries.
- Generate and score cutting strategies using geometry, product suitability, defects, utilization, and waste.
- Simulate machine workflow and actuator behavior, including conveyor, clamp, rotator, and saw operations.
- Exercise parallel and longitudinal breakdown workflows and track recovered material.
- Run configured experiments and compare strategy results.
- Use a PySide6 desktop interface to control the simulation and view machine, log, cut, and production information.

## Architecture

- `DigitalTwin` stores the operational state exposed to the rest of the application.
- `SimulationEngine` advances the workflow and actuators, manages state transitions, and synchronizes the digital-twin snapshot.
- `OptimizationEngine` evaluates candidate cutting strategies independently of the UI.
- The UI uses a `SimulationController` to issue commands and receive updates; it does not own simulation or optimization logic.
- Dataclasses in `models/` represent domain entities and results.

## Getting started

Use Python 3.10 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

The application starts with a sample timber log and product definition. The source data under `data/` also includes sample product definitions and timber logs.

## Tests

Install pytest in the active environment if it is not already available, then run:

```powershell
python -m pip install pytest
python -m pytest -q
```

## Project layout

- `models/` — domain models and accounting data
- `digital_twin/` — operational state representation
- `optimization/` — cutting strategies, planning, and waste calculations
- `simulation/` — workflow state machine and simulated actuators
- `actuators/` — deprecated compatibility imports for the implementations in `simulation/actuators/`
- `ui/` — PySide6 window, dashboard, controller, and visual components
- `experiments/` — experiment configuration, execution, and comparison
- `data/`, `config/` — sample inputs and application settings
- `reports/` — reserved for the planned report feature; report export is not implemented yet
- `test_*.py` — project tests

## Limitations

- Actuator behavior and production results are simulated; no physical machine or PLC integration is included.
- Sample inputs and optimization results should be validated against operational requirements and real production data before being used for production decisions.
- Text and PDF production report export are not implemented yet.
- The GUI is a development interface, not a certified industrial control system.
