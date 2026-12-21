"""Unit tests verifying 3-phase DG sizing math, motor starting kVA, derating, cables & switchgear."""

from __future__ import annotations

import math

from backend.catalog import SITE_PRESETS
from backend.schemas import (
    CableMaterial,
    DutyType,
    LoadCategory,
    LoadItem,
    SiteParameters,
    SizingRequest,
    StarterType,
)
from backend.sizing import calculate_dg_sizing, compute_derating


def test_vector_power_summation_and_power_factor() -> None:
    req = SizingRequest(
        site=SiteParameters(altitude_m=100, ambient_temp_c=25, headroom_pct=0),
        loads=[
            LoadItem(id="a", name="Motor A", category=LoadCategory.MOTOR, rated_kw=90, efficiency=0.90, power_factor=0.80, starter_type=StarterType.VFD),
            LoadItem(id="b", name="Heater B", category=LoadCategory.RESISTIVE, rated_kw=100, efficiency=1.0, power_factor=1.0, starter_type=StarterType.NONE),
        ],
    )
    res = calculate_dg_sizing(req)
    # Motor A elec kW = 100, kVAR = 75; Heater B kW = 100, kVAR = 0 -> Total P=200, Q=75
    assert math.isclose(res.total_running_kw, 200.0, rel_tol=1e-3)
    assert math.isclose(res.total_running_kvar, 75.0, rel_tol=1e-3)
    expected_s = math.hypot(200.0, 75.0)
    assert math.isclose(res.total_running_kva, expected_s, rel_tol=1e-3)
    assert math.isclose(res.system_power_factor, 200.0 / expected_s, rel_tol=1e-3)


def test_star_delta_cuts_starting_kva_by_two_thirds_vs_dol() -> None:
    base_site = SiteParameters(altitude_m=100, ambient_temp_c=25, headroom_pct=10, max_voltage_dip_pct=15)
    motor_dol = LoadItem(id="m1", name="Comp", category=LoadCategory.MOTOR, rated_kw=90, efficiency=0.92, power_factor=0.85, starter_type=StarterType.DOL, dol_multiplier=6.0)
    motor_sd = motor_dol.model_copy(update={"starter_type": StarterType.STAR_DELTA})

    res_dol = calculate_dg_sizing(SizingRequest(site=base_site, loads=[motor_dol]))
    res_sd = calculate_dg_sizing(SizingRequest(site=base_site, loads=[motor_sd]))

    ratio = res_sd.largest_starting_kva_single / res_dol.largest_starting_kva_single
    assert math.isclose(ratio, 1.0 / 3.0, rel_tol=1e-2)
    assert res_sd.recommended_dg.iso_rated_kva_for_duty <= res_dol.recommended_dg.iso_rated_kva_for_duty


def test_leh_high_altitude_derating_reduces_capacity() -> None:
    sea = compute_derating(SiteParameters(altitude_m=100, ambient_temp_c=25, turbocharged=True))
    leh = compute_derating(SiteParameters(altitude_m=3500, ambient_temp_c=25, turbocharged=True))
    assert sea.combined_factor == 1.0
    # Turbocharged above 1000 m: 2500 m excess * 1%/100m = 25% loss -> 0.75 factor
    assert math.isclose(leh.altitude_factor, 0.75, rel_tol=1e-3)
    assert leh.total_loss_pct >= 24.9


def test_cable_voltage_drop_triggers_upsizing_on_long_run() -> None:
    loads = [LoadItem(id="m1", name="Main Load", category=LoadCategory.RESISTIVE, rated_kw=120, efficiency=1.0, power_factor=0.85, starter_type=StarterType.NONE)]
    short_res = calculate_dg_sizing(SizingRequest(site=SiteParameters(cable_length_m=15, cable_material=CableMaterial.ALUMINIUM, max_cable_vdrop_pct=2.0), loads=loads))
    long_res = calculate_dg_sizing(SizingRequest(site=SiteParameters(cable_length_m=160, cable_material=CableMaterial.ALUMINIUM, max_cable_vdrop_pct=2.0), loads=loads))

    assert long_res.dg_cable.parallel_runs >= short_res.dg_cable.parallel_runs
    assert long_res.dg_cable.upsized_for_vdrop or long_res.dg_cable.size_sqmm > short_res.dg_cable.size_sqmm
    assert long_res.dg_cable.vdrop_ok


def test_all_presets_size_cleanly_with_valid_breakers_and_apfc() -> None:
    for preset in SITE_PRESETS:
        req = SizingRequest(site=SiteParameters(**preset["site"]), loads=[LoadItem(**l) for l in preset["loads"]])
        res = calculate_dg_sizing(req)
        assert res.recommended_dg.iso_rated_kva_for_duty >= 30
        assert res.dg_breaker.frame_rating_a >= res.dg_breaker.design_current_a
        assert res.load_feeder_breaker.frame_rating_a >= res.load_feeder_breaker.design_current_a
        assert res.dg_cable.derated_ampacity_total_a >= res.dg_cable.design_current_a
        assert 0.0 < res.system_power_factor <= 1.0


def test_standby_duty_picks_esp_rating() -> None:
    loads = [LoadItem(id="r1", name="Load", category=LoadCategory.RESISTIVE, rated_kw=300, efficiency=1.0, power_factor=0.85, starter_type=StarterType.NONE)]
    res = calculate_dg_sizing(SizingRequest(site=SiteParameters(duty_type=DutyType.STANDBY), loads=loads))
    assert res.recommended_dg.iso_rated_kva_for_duty == res.recommended_dg.iso_standby_kva
