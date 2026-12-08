"""Integration test: Verify GUI-Backend connectivity without display."""

from models import ProductDefinition, TimberLog
from ui.simulation_controller import SimulationController


def test_controller_creation():
    """Test that SimulationController can be created with backend."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    # Verify controller has backend references
    assert controller.engine is not None
    assert controller.engine.digital_twin is not None
    assert controller.engine.state_machine is not None
    print("✓ SimulationController created successfully")


def test_controller_initial_state():
    """Test that controller starts in IDLE state."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    assert controller.is_idle()
    assert not controller.is_running()
    assert not controller.is_paused()
    print("✓ Controller initial state is IDLE")


def test_controller_start_stop():
    """Test that controller can start and stop."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    # Start simulation
    assert controller.start(log, prod)
    assert controller.is_running()
    assert controller.engine.running
    print("✓ Controller start() works")
    
    # Stop simulation
    assert controller.stop()
    assert not controller.is_running()
    assert controller.engine._stopped
    print("✓ Controller stop() works")


def test_controller_pause_resume():
    """Test that controller can pause and resume."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    # Start
    assert controller.start(log, prod)
    assert controller.is_running()
    
    # Pause
    assert controller.pause()
    assert controller.is_paused()
    print("✓ Controller pause() works")
    
    # Resume
    assert controller.resume()
    assert controller.is_running()
    assert not controller.is_paused()
    print("✓ Controller resume() works")
    
    # Stop
    controller.stop()


def test_controller_reset():
    """Test that controller can reset."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    # Start and do some work
    controller.start(log, prod)
    controller.update(0.016)
    assert controller.engine.running or controller.engine._stopped
    
    # Reset
    assert controller.reset()
    assert controller.is_idle()
    assert not controller.engine.running
    print("✓ Controller reset() works")


def test_controller_update():
    """Test that controller update advances simulation."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    initial_status = controller.get_status()
    
    controller.start(log, prod)
    
    # Update simulation
    controller.update(0.016)
    
    # Status should reflect current state
    status = controller.get_status()
    assert status is not None
    assert "digital_twin" in status
    print("✓ Controller update() works and returns status")


def test_status_snapshot():
    """Test that status snapshot contains expected data."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    status = controller.get_status()
    
    assert "state" in status
    assert "running" in status
    assert "paused" in status
    assert "digital_twin" in status
    assert "error" in status
    print("✓ Status snapshot has expected fields")


def test_ui_listener():
    """Test that UI listeners can subscribe and receive updates."""
    log = TimberLog("test", "pine", 6.0, 0.42, 1.0)
    prod = ProductDefinition("Construction Timber", 0.05, 0.05, 0.05, 0.003)
    
    controller = SimulationController(log, prod)
    
    # Track callback invocations
    updates = []
    
    def on_update(status):
        updates.append(status)
    
    controller.subscribe(on_update)
    controller.start(log, prod)
    
    # Simulate some updates
    controller.update(0.016)
    controller.update(0.016)
    
    assert len(updates) > 0
    print(f"✓ UI listeners work: received {len(updates)} updates")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("INTEGRATION TEST: GUI-Backend Connectivity (Headless)")
    print("="*60 + "\n")
    
    try:
        test_controller_creation()
        test_controller_initial_state()
        test_controller_start_stop()
        test_controller_pause_resume()
        test_controller_reset()
        test_controller_update()
        test_status_snapshot()
        test_ui_listener()
        
        print("\n" + "="*60)
        print("ALL INTEGRATION TESTS PASSED")
        print("="*60)
        print("\nThe GUI is properly integrated with the backend.")
        print("Ready to launch main.py for visual testing.")
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        raise
    except Exception as e:
        print(f"\n✗ UNEXPECTED ERROR: {e}")
        raise
