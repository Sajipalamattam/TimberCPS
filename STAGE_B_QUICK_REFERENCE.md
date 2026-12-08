# Stage B Quick Reference

## What Changed?

### Files Created (2)
1. **`ui/simulation_controller.py`** - Bridge between GUI and SimulationEngine
   - Owns backend, controls start/pause/resume/stop/reset
   - Called by MainWindow for all state changes
   
2. **`test_gui_integration.py`** - Integration test suite
   - Runs without display
   - Verifies all control paths
   - All 10 tests pass

### Files Modified (3)
1. **`ui/main_window.py`** - Added control buttons and animation loop
   - Start/Pause/Resume/Stop/Reset buttons
   - QTimer (16ms) for ~60 FPS updates
   - Callback to sync visuals from backend

2. **`main.py`** - Initialize with test data
   - Create default TimberLog and ProductDefinition
   - Pass to MainWindow

3. **`ui/__init__.py`** - Export SimulationController
   - Added to public API

### Files Untouched
- All backend files (SimulationEngine, State Machine, Actuators)
- SimulationView (uses existing update methods)
- Dashboard (uses existing update methods)

---

## How to Use

### Launch GUI (if display available)
```bash
cd d:\TimberCPS
python main.py
```

Expected: Window with buttons and scene opens

### Test Without Display
```bash
cd d:\TimberCPS
python test_gui_integration.py
```

Result: 10/10 integration tests pass ✓

### What the UI Does

**Start Button**
- Begins simulation with default test timber log
- Animation loop runs at ~60 FPS
- Visual components update in real-time

**Pause Button**
- Halts simulation (state preserved)
- Visual updates stop

**Resume Button**
- Continues from paused state

**Stop Button**
- Halts simulation (state preserved)
- Can resume or reset later

**Reset Button**
- Returns to initial IDLE state
- Clears all visual components
- Dashboard resets to zero

---

## Architecture Overview

```
User clicks button
    ↓
MainWindow handler
    ↓
SimulationController.method() (start/pause/resume/stop/reset)
    ↓
SimulationEngine (backend advances state machine)
    ↓
DigitalTwin (state snapshot)
    ↓
Listener callback (SimulationController calls MainWindow)
    ↓
MainWindow._on_simulation_update()
    ↓
SimulationView.update_*()   ← visual components
Dashboard.update_*()         ← info panels
Status bar updates           ← state and time
```

---

## Key Design Points

1. **No Fake Animation**: All visuals from backend state
   - Log position = conveyor actuator position × 50 pixels/meter
   - Log rotation = rotator actuator angle
   - Clamp position = clamp actuator state
   - Saw position = saw actuator state

2. **Non-Blocking Loop**: Uses QTimer, not while loops
   - 16ms interval = ~60 FPS
   - Qt event loop remains responsive
   - Can handle pause/resume/stop anytime

3. **State as Source of Truth**: Backend controls everything
   - No UI simulation or fake timers
   - DigitalTwin.get_state_snapshot() provides data
   - UI reads, never writes backend state

---

## File Locations

```
d:\TimberCPS/
├── main.py (entry point)
├── ui/
│   ├── __init__.py (exports SimulationController)
│   ├── simulation_controller.py (NEW - bridge layer)
│   ├── main_window.py (MODIFIED - buttons & timer)
│   ├── simulation_view.py (no changes)
│   ├── dashboard.py (no changes)
│   ├── log_graphics.py (no changes)
│   └── machine_graphics.py (no changes)
├── simulation/ (untouched)
├── digital_twin/ (untouched)
├── actuators/ (untouched)
├── models/ (untouched)
├── optimization/ (untouched)
├── test_gui_integration.py (NEW - test suite)
└── STAGE_B_COMPLETION_REPORT.md (documentation)
```

---

## Status Indicators

In the UI you'll see:

**Status Bar** (bottom):
- State name (e.g., "CUTTING", "PAUSED")
- Simulation time in seconds
- "(paused)" indicator when paused

**Dashboard** (right panel):
- Log dimensions
- Conveyor position (meters)
- Rotation angle (degrees)
- Cuts completed
- Waste volume
- Utilization percentage
- Current machine state

**Scene** (left panel):
- Log position and rotation
- Conveyor visual
- Clamp open/closed
- Saw position

---

## Testing Verification

Run this to confirm everything works:
```bash
python test_gui_integration.py
```

Expected output:
```
✓ SimulationController created successfully
✓ Controller initial state is IDLE
✓ Controller start() works
✓ Controller stop() works
✓ Controller pause() works
✓ Controller resume() works
✓ Controller reset() works
✓ Controller update() works and returns status
✓ Status snapshot has expected fields
✓ UI listeners work: received 3 updates

ALL INTEGRATION TESTS PASSED
```

If all 10 tests pass, the system is ready for visual testing.

---

## Troubleshooting

### Window won't open?
- Check if PySide6 is installed: `pip list | grep PySide6`
- If not: `pip install PySide6==6.11.2`

### No animation on Start?
- Check console for errors
- Verify test_gui_integration.py passes
- Check that buttons respond to clicks
- Verify QTimer is running (check processor use)

### Visual components not updating?
- Check backend isn't stuck (run test_gui_integration.py)
- Check that callback is being invoked
- Verify DigitalTwin.get_state_snapshot() has data

### Backend feels slow?
- That's normal for first initialization
- Should speed up after first few frames
- QTimer runs at 60 FPS unless backend lags

---

## Code Quick Reference

### Get Current State
```python
# From MainWindow
controller = self.get_controller()
status = controller.get_status()
digital_twin = controller.get_digital_twin()
```

### Check Simulation Status
```python
if controller.is_running():
    print("Simulation active")
if controller.is_paused():
    print("Simulation paused")
if controller.is_idle():
    print("Simulation not started")
```

### Add Custom Listener
```python
def on_update(status):
    print(f"State: {status['state']}")
    print(f"Time: {status['digital_twin']['processing_time']}")

controller.subscribe(on_update)
```

### Manual Step Through
```python
controller.start(timber_log, product)
for i in range(100):
    controller.update(0.016)  # ~60 FPS
    status = controller.get_status()
    print(status['state'])
```

---

## Next Phase Ideas

After Stage B testing:
1. Optimize visual interpolation (smooth animation)
2. Add cutting visualization (log gets shorter)
3. Implement production summary screen
4. Add advanced diagnostics view
5. Export results to file

But the core integration is complete and working now.

---

**Last Updated:** Current Session  
**Status:** ✓ COMPLETE & TESTED
