"""Automated pytest verification proving zero AMF interlock violations across all 12 fault scenarios + fuzzing."""

from __future__ import annotations

import random

import pytest

from backend.amf_fsm import (
    AmfController,
    get_fault_scenario_catalog,
    run_all_fault_scenarios,
)
from backend.schemas import AmfState


SCENARIO_IDS = list(get_fault_scenario_catalog().keys())


def test_exactly_12_fault_scenarios_exist() -> None:
    assert len(SCENARIO_IDS) == 12
    assert SCENARIO_IDS == [f"FS-{i:02d}" for i in range(1, 13)]


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_fault_scenario_passes_with_zero_violations(scenario_id: str) -> None:
    catalog = get_fault_scenario_catalog()
    result = catalog[scenario_id]()

    assert result.interlock_violations == 0, f"{scenario_id} had interlock violations!"
    assert result.passed, f"{scenario_id} failed assertions: {result.details}"
    assert result.assertions_passed == result.assertions_total
    # Double-check every sampled state independently
    for snap in result.timeline:
        assert not (snap.mains_breaker_closed and snap.dg_breaker_closed), (
            f"Simultaneous closure detected in {scenario_id} at t={snap.t_s}s"
        )


def test_aggregate_suite_reports_zero_violations() -> None:
    summary = run_all_fault_scenarios()
    assert summary.total_scenarios == 12
    assert summary.passed_scenarios == 12
    assert summary.total_interlock_violations == 0
    assert summary.total_blocked_unsafe_commands > 0


def test_direct_dual_close_blocked_in_every_state() -> None:
    """Attempt malicious simultaneous closure from every major AMF lifecycle state."""
    for start_state in AmfState:
        ctrl = AmfController()
        ctrl.state = start_state
        ctrl.mains_breaker.physical_closed = (start_state == AmfState.MAINS_HEALTHY)
        ctrl.dg_breaker.physical_closed = (start_state == AmfState.TRANSFER_TO_DG)
        if ctrl.dg_breaker.physical_closed:
            ctrl._start_engine()
        ctrl.force_command("DUAL_CLOSE")
        assert ctrl.interlock_violations == 0
        assert not (ctrl.mains_breaker.physical_closed and ctrl.dg_breaker.physical_closed)
        assert ctrl.blocked_unsafe_commands >= 1


def test_randomized_adversarial_fuzz_zero_violations() -> None:
    """Run 300 ticks of chaotic mains dips, weld injections, E-stops, and override attacks."""
    rng = random.Random(42)
    ctrl = AmfController()
    for _ in range(300):
        choice = rng.random()
        if choice < 0.15:
            ctrl.mains_voltage_v = rng.choice([0.0, 290.0, 380.0, 415.0, 480.0])
        elif choice < 0.25:
            ctrl.mains_freq_hz = rng.choice([45.0, 47.5, 50.0, 52.8])
        elif choice < 0.30:
            ctrl.mains_phase_ok = rng.choice([True, False])
        elif choice < 0.42:
            ctrl.force_command(rng.choice(["CLOSE_MAINS", "CLOSE_DG", "DUAL_CLOSE", "OPEN_MAINS", "OPEN_DG"]))
        elif choice < 0.45:
            ctrl.mains_breaker.welded_closed = rng.choice([True, False])
        elif choice < 0.47:
            ctrl.dg_breaker.welded_closed = rng.choice([True, False])
        elif choice < 0.50:
            ctrl.inject_engine_fault = rng.choice([None, "OVERSPEED", "HIGH_COOLANT_TEMP"])
        elif choice < 0.52:
            ctrl.trigger_estop(True)
        elif choice < 0.56 and ctrl.state == AmfState.FAULT_LOCKOUT:
            ctrl.reset_faults()

        snap = ctrl.step(0.5)
        assert snap.interlock_violations == 0
        assert not (snap.mains_breaker_closed and snap.dg_breaker_closed)
