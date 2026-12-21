"""Unit tests verifying coupled RK4 AVR + Governor transient physics and ISO 8528-5 checks."""

from __future__ import annotations

from backend.schemas import TransientRequest, TransientScenarioType
from backend.transient import run_transient_simulation


def test_step_load_produces_realistic_dip_and_recovery() -> None:
    res = run_transient_simulation(
        TransientRequest(
            scenario=TransientScenarioType.STEP_LOAD,
            base_load_pu=0.25,
            step_load_kw_pu=0.35,
            step_load_pf=0.80,
            step_time_s=2.0,
            duration_s=14.0,
            droop_pct=0.0,
        )
    )
    # Initial steady state at t=0 must be exact nominal 50 Hz / 1.0 pu
    assert abs(res.freq_hz[0] - 50.0) < 0.01
    assert abs(res.volt_pu[0] - 1.0) < 0.01

    # Step load must cause measurable frequency droop & voltage dip, then recover close to nominal
    assert res.metrics.min_freq_hz < 49.5
    assert res.metrics.min_volt_pu < 0.96
    assert abs(res.metrics.steady_state_freq_offset_hz) < 0.25
    assert abs(res.metrics.steady_state_volt_offset_pct) < 1.5
    assert res.metrics.g2_pass


def test_load_rejection_produces_voltage_swell_and_overspeed() -> None:
    res = run_transient_simulation(
        TransientRequest(
            scenario=TransientScenarioType.LOAD_REJECTION,
            base_load_pu=0.35,
            step_load_kw_pu=0.55,
            step_load_pf=0.82,
            step_time_s=2.0,
            duration_s=12.0,
        )
    )
    assert res.metrics.max_freq_hz > 50.8
    assert res.metrics.max_volt_pu > 1.04
    assert abs(res.metrics.steady_state_freq_offset_hz) < 0.4


def test_speed_droop_mode_settles_below_nominal_on_load_increase() -> None:
    iso = run_transient_simulation(TransientRequest(base_load_pu=0.2, step_load_kw_pu=0.45, step_load_pf=0.85, droop_pct=0.0, duration_s=16.0))
    droop = run_transient_simulation(TransientRequest(base_load_pu=0.2, step_load_kw_pu=0.45, step_load_pf=0.85, droop_pct=4.0, duration_s=16.0))
    assert droop.metrics.steady_state_freq_offset_hz < iso.metrics.steady_state_freq_offset_hz - 0.5


def test_high_altitude_adds_turbo_derate_note_and_deeper_droop() -> None:
    sea = run_transient_simulation(TransientRequest(altitude_m=100, base_load_pu=0.25, step_load_kw_pu=0.40, step_load_pf=0.85))
    leh = run_transient_simulation(TransientRequest(altitude_m=3500, base_load_pu=0.25, step_load_kw_pu=0.40, step_load_pf=0.85))
    assert "3500" in leh.altitude_derate_note
    assert leh.metrics.min_freq_hz <= sea.metrics.min_freq_hz
