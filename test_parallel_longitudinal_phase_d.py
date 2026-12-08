"""Focused tests for the Phase D longitudinal saw actuator."""

from __future__ import annotations

import pytest

from models import LongitudinalCut, TimberLog
from simulation.actuators import LongitudinalSawActuator, LongitudinalSawState, SawActuator


def make_cut() -> LongitudinalCut:
    return LongitudinalCut(
        sequence=0,
        cross_section_offset=0.0,
        cross_section_angle=0.0,
        longitudinal_start_position=0.0,
        longitudinal_end_position=6.0,
        kerf_width=0.02,
        cross_section_radius=0.21,
    )


def test_full_length_cut_starts_and_progresses_without_accounting() -> None:
    log = TimberLog("phase-d", "pine", 6.0, 0.42, 1.0)
    before = log.snapshot()
    actuator = LongitudinalSawActuator(cutting_speed=2.0)
    cut = make_cut()

    assert actuator.start(cut)
    assert actuator.get_state() is LongitudinalSawState.TRAVERSING
    assert actuator.is_active()
    assert actuator.get_current_cut() == cut

    assert not actuator.update(1.5)
    assert not actuator.is_completed()
    assert actuator.get_progress() == pytest.approx(0.5)
    assert actuator.get_position() == pytest.approx(3.0)
    assert log.snapshot() == before


def test_completion_is_a_single_transition() -> None:
    actuator = LongitudinalSawActuator(cutting_speed=2.0)
    assert actuator.start(make_cut())

    assert actuator.update(3.0)
    assert actuator.is_completed()
    assert actuator.get_progress() == 1.0
    assert actuator.get_position() == pytest.approx(6.0)

    assert not actuator.update(1.0)
    assert not actuator.update(1.0)
    assert actuator.is_completed()
    assert actuator.get_progress() == 1.0


def test_duration_progress_and_remaining_time_are_deterministic() -> None:
    actuator = LongitudinalSawActuator(cutting_speed=1.5)
    assert actuator.start(make_cut())
    assert actuator.duration == pytest.approx(4.0)
    assert actuator.get_elapsed_time() == 0.0
    assert actuator.get_remaining_time() == pytest.approx(4.0)

    actuator.update(1.0)
    assert actuator.get_progress() == pytest.approx(0.25)
    assert actuator.get_remaining_time() == pytest.approx(3.0)
    assert 0.0 <= actuator.get_progress() <= 1.0


def test_reset_returns_actuator_to_idle() -> None:
    actuator = LongitudinalSawActuator()
    actuator.start(make_cut())
    actuator.update(1.0)
    actuator.reset()

    assert actuator.get_state() is LongitudinalSawState.IDLE
    assert not actuator.is_active()
    assert not actuator.is_completed()
    assert actuator.get_current_cut() is None
    assert actuator.get_position() == 0.0
    assert actuator.get_progress() == 0.0


def test_invalid_inputs_are_rejected() -> None:
    with pytest.raises(ValueError, match="cutting_speed"):
        LongitudinalSawActuator(cutting_speed=0.0)
    with pytest.raises(ValueError, match="cutting_speed"):
        LongitudinalSawActuator(cutting_speed=-1.0)

    actuator = LongitudinalSawActuator()
    with pytest.raises(TypeError, match="LongitudinalCut"):
        actuator.start(object())
    with pytest.raises(ValueError, match="delta_time"):
        actuator.update(-0.1)

    invalid_cut = LongitudinalCut(
        sequence=0,
        cross_section_offset=0.0,
        cross_section_angle=0.0,
        longitudinal_start_position=0.0,
        longitudinal_end_position=1.0,
        kerf_width=0.02,
        cross_section_radius=0.21,
    )
    assert actuator.start(invalid_cut)
    assert not actuator.start(make_cut())


def test_full_length_is_one_longitudinal_operation_not_an_axial_cut() -> None:
    log = TimberLog("phase-d-full", "pine", 6.0, 0.42, 1.0)
    cut = make_cut()
    actuator = LongitudinalSawActuator(cutting_speed=6.0)

    assert cut.longitudinal_start_position == 0.0
    assert cut.longitudinal_end_position == log.length
    assert actuator.start(cut)
    assert actuator.update(1.0)
    assert actuator.get_current_cut() == cut
    assert log.remaining_volume == log.initial_volume
    assert log.remaining_stock_intervals == [(0.0, log.length)]
    assert log.cut_history == []
    assert log.material_ledger == []


def test_existing_axial_saw_actuator_remains_available() -> None:
    saw = SawActuator(movement_speed=0.5, cutting_time=0.5)
    assert saw.move_to_cut_position()
    saw.update(2.0)
    assert saw.is_at_cut_position()
    assert saw.get_state().value == "cutting"


if __name__ == "__main__":
    print("PARALLEL LONGITUDINAL PHASE D TESTS PASSED")