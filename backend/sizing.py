"""3-Phase Diesel Generator Load, Derating, Motor-Starting, Cable & Switchgear Sizing Engine.

References:
- ISO 8528-1: Reciprocating internal combustion engine driven AC generating sets (site deration)
- ISO 8528-5: Transient performance limits (voltage dip considerations)
- IS 7098 (Part 1): XLPE insulated armoured cables (ampacity & voltage drop)
- IS/IEC 60947-2: Low-voltage switchgear (MCCB / ACB selection & Icu)
"""

from __future__ import annotations

import math

from .catalog import (
    BREAKER_FRAMES_A,
    CAT_GENSET_CATALOG,
    ICU_RATINGS_KA,
    LAYING_DERATING,
    XLPE_CABLES_AL,
    XLPE_CABLES_CU,
)
from .schemas import (
    BreakerRecommendation,
    CableMaterial,
    CableRecommendation,
    CatGensetSpec,
    DeratingResult,
    DutyType,
    LoadBreakdown,
    LoadCategory,
    SiteParameters,
    SizingRequest,
    SizingResponse,
    StarterType,
)


def _starting_params(load_category: LoadCategory, starter: StarterType, dol_mult: float, run_pf: float) -> tuple[float, float]:
    """Return (starting_kva_multiplier, starting_power_factor) relative to single unit electrical kVA."""
    if load_category in (LoadCategory.LIGHTING, LoadCategory.RESISTIVE, LoadCategory.UPS):
        return 1.0, run_pf
    if starter == StarterType.DOL:
        return dol_mult, 0.30
    if starter == StarterType.STAR_DELTA:
        return round(max(1.2, dol_mult / 3.0), 3), 0.32
    if starter == StarterType.SOFT_STARTER:
        return round(min(dol_mult, 3.0), 3), 0.35
    if starter == StarterType.VFD:
        return 1.15, 0.92
    # NONE on motor/hvac defaults to modest locked-rotor/inrush factor unless resistive
    return (1.0 if load_category != LoadCategory.MOTOR else 2.5), (run_pf if load_category != LoadCategory.MOTOR else 0.45)


def compute_derating(site: SiteParameters) -> DeratingResult:
    """Compute ISO 8528-1 / Cat representative altitude and ambient temperature derating factors."""
    # Turbocharged Cat gensets typically hold rated output up to 1000 m ASL, then derate ~1% per 100 m (3% per 300 m).
    # Naturally aspirated engines derate above 100 m ASL at ~1.2% per 100 m.
    alt_thresh = 1000.0 if site.turbocharged else 100.0
    if site.altitude_m > alt_thresh:
        excess_m = site.altitude_m - alt_thresh
        slope_per_100m = 0.01 if site.turbocharged else 0.012
        alt_factor = max(0.55, 1.0 - (excess_m / 100.0) * slope_per_100m)
    else:
        alt_factor = 1.0

    # Ambient temperature reference: 25°C (ISO 8528-1 standard) or 40°C (tropicalized Indian radiator spec).
    temp_thresh = 40.0 if site.tropical_base_40c else 25.0
    if site.ambient_temp_c > temp_thresh:
        excess_c = site.ambient_temp_c - temp_thresh
        slope_per_c = 0.004 if site.tropical_base_40c else 0.003
        temp_factor = max(0.75, 1.0 - excess_c * slope_per_c)
    else:
        temp_factor = 1.0

    combined = max(0.45, round(alt_factor * temp_factor, 4))
    basis = (
        f"ISO 8528-1 {'turbocharged' if site.turbocharged else 'naturally aspirated'} "
        f"(alt ref {int(alt_thresh)} m, temp ref {int(temp_thresh)} °C)"
    )
    return DeratingResult(
        altitude_m=site.altitude_m,
        altitude_threshold_m=alt_thresh,
        altitude_factor=round(alt_factor, 4),
        altitude_loss_pct=round((1.0 - alt_factor) * 100.0, 2),
        ambient_temp_c=site.ambient_temp_c,
        temp_threshold_c=temp_thresh,
        temp_factor=round(temp_factor, 4),
        temp_loss_pct=round((1.0 - temp_factor) * 100.0, 2),
        combined_factor=combined,
        total_loss_pct=round((1.0 - combined) * 100.0, 2),
        basis_note=basis,
    )


def _select_cable(
    design_current_a: float,
    system_pf: float,
    site: SiteParameters,
) -> CableRecommendation:
    """Select IS 7098 XLPE armoured cable satisfying both ampacity and 3-phase voltage drop limit."""
    table = XLPE_CABLES_AL if site.cable_material == CableMaterial.ALUMINIUM else XLPE_CABLES_CU
    laying_df = LAYING_DERATING[site.laying_method.value]
    # Extra ambient derating above 40°C air reference (IS 7098 XLPE 90°C)
    if site.ambient_temp_c > 40.0:
        ambient_cable_df = max(0.78, 1.0 - (site.ambient_temp_c - 40.0) * 0.012)
    else:
        ambient_cable_df = 1.0
    total_cable_df = round(laying_df * ambient_cable_df, 3)

    sin_phi = math.sqrt(max(0.0, 1.0 - system_pf * system_pf))
    freq_scale = site.frequency_hz / 50.0
    length_km = site.cable_length_m / 1000.0

    # Try single run up to max practical cable size, then parallel runs (2..12)
    ampacity_candidate = None
    final_candidate = None

    for runs in range(1, 13):
        # Avoid tiny parallel runs: for runs > 1, start from 95 sq.mm practical feeder size
        for entry in table:
            if runs > 1 and entry["size"] < 95:
                continue
            derated_amp = entry["amp_air"] * total_cable_df * runs
            if derated_amp < design_current_a:
                continue

            r_eff = entry["r"] / runs
            x_eff = (entry["x"] * freq_scale) / runs
            vdrop_v = math.sqrt(3.0) * design_current_a * length_km * (r_eff * system_pf + x_eff * sin_phi)
            vdrop_pct = (vdrop_v / site.voltage_v) * 100.0

            candidate = (entry, runs, derated_amp, vdrop_v, vdrop_pct)
            if ampacity_candidate is None:
                ampacity_candidate = candidate
            if vdrop_pct <= site.max_cable_vdrop_pct:
                final_candidate = candidate
                break
        if final_candidate is not None:
            break

    upsized = False
    if final_candidate is None:
        # Fallback to maximum parallel run available and flag vdrop_ok=False
        entry = table[-1]
        runs = 12
        derated_amp = entry["amp_air"] * total_cable_df * runs
        r_eff = entry["r"] / runs
        x_eff = (entry["x"] * freq_scale) / runs
        vdrop_v = math.sqrt(3.0) * design_current_a * length_km * (r_eff * system_pf + x_eff * sin_phi)
        vdrop_pct = (vdrop_v / site.voltage_v) * 100.0
        final_candidate = (entry, runs, derated_amp, vdrop_v, vdrop_pct)
    elif ampacity_candidate is not None:
        upsized = (
            final_candidate[1] != ampacity_candidate[1]
            or final_candidate[0]["size"] != ampacity_candidate[0]["size"]
        )

    entry, runs, derated_amp, vdrop_v, vdrop_pct = final_candidate
    mat_short = "Al" if site.cable_material == CableMaterial.ALUMINIUM else "Cu"
    designation = f"{runs}R × {entry['cores']} × {entry['size']} sq.mm {mat_short} XLPE Armoured"

    return CableRecommendation(
        material=site.cable_material,
        laying_method=site.laying_method,
        laying_derating_factor=total_cable_df,
        design_current_a=round(design_current_a, 1),
        size_sqmm=entry["size"],
        cores=entry["cores"],
        parallel_runs=runs,
        designation=designation,
        derated_ampacity_total_a=round(derated_amp, 1),
        resistance_ohm_per_km=entry["r"],
        reactance_ohm_per_km=round(entry["x"] * freq_scale, 4),
        voltage_drop_v=round(vdrop_v, 2),
        voltage_drop_pct=round(vdrop_pct, 2),
        vdrop_ok=vdrop_pct <= site.max_cable_vdrop_pct,
        upsized_for_vdrop=upsized,
    )


def _select_breaker(
    application: str,
    design_current_a: float,
    est_fault_ka: float,
    for_amf: bool = True,
) -> BreakerRecommendation:
    """Select standard IS/IEC 60947-2 MCCB (<=1250 A) or motorized EDO ACB (>1250 A)."""
    frame = next((r for r in BREAKER_FRAMES_A if r >= design_current_a), BREAKER_FRAMES_A[-1])
    device_type = "ACB" if frame >= 1600 else "MCCB"
    if for_amf and frame >= 800:
        device_type = "ACB"
    recommended_icu = next((k for k in ICU_RATINGS_KA if k >= est_fault_ka * 1.25), ICU_RATINGS_KA[-1])
    trip_unit = (
        "Microprocessor LSI Release (adjustable Ir/Isd/Ii)"
        if frame >= 400
        else "Thermal-Magnetic / Microprocessor LSIG"
    )
    poles = "4P (Switched Neutral)" if for_amf else "3P/4P"
    return BreakerRecommendation(
        application=application,
        device_type=device_type,
        frame_rating_a=frame,
        poles=poles,
        trip_unit=trip_unit,
        estimated_fault_ka=round(est_fault_ka, 2),
        recommended_icu_ka=recommended_icu,
        design_current_a=round(design_current_a, 1),
    )


def _build_genset_spec(
    entry: dict,
    site: SiteParameters,
    derating: DeratingResult,
    total_running_kva: float,
    starting_kva_single: float,
) -> CatGensetSpec:
    iso_kva = entry["iso_prime_kva"] if site.duty_type == DutyType.PRIME else entry["iso_standby_kva"]
    # High altitude cools alternator windings slightly less effectively above 1000 m (~0.5% per 100 m conservative).
    site_derated_kva = round(iso_kva * derating.combined_factor, 1)
    site_derated_kw = round(site_derated_kva * 0.8, 1)
    loading_pct = round((total_running_kva / site_derated_kva) * 100.0, 1) if site_derated_kva > 0 else 999.0

    # Transient voltage dip approximation using generator transient reactance Xd'
    xd_p = entry["xd_p"]
    alt_elec_factor = 1.0 if site.altitude_m <= 1000 else max(0.85, 1.0 - (site.altitude_m - 1000.0) / 100.0 * 0.004)
    effective_alt_kva = iso_kva * alt_elec_factor
    if starting_kva_single > 0:
        dip_pct = round(100.0 * (starting_kva_single * xd_p) / (effective_alt_kva + starting_kva_single * xd_p), 2)
    else:
        dip_pct = 0.0

    dip_ok = dip_pct <= site.max_voltage_dip_pct
    note = (
        f"{site.duty_type.value} rating at 0.8 PF; site derated {derating.total_loss_pct:.1f}% "
        f"({site.altitude_m:.0f} m, {site.ambient_temp_c:.0f} °C)"
    )
    return CatGensetSpec(
        model=f"Cat® {entry['model']}",
        series=entry["series"],
        iso_prime_kva=entry["iso_prime_kva"],
        iso_standby_kva=entry["iso_standby_kva"],
        iso_rated_kva_for_duty=iso_kva,
        site_derated_kva=site_derated_kva,
        site_derated_kw=site_derated_kw,
        loading_pct_at_site=loading_pct,
        xd_subtransient_pu=entry["xd_pp"],
        xd_transient_pu=xd_p,
        inertia_h_s=entry["H"],
        fuel_lph_75=entry["fuel_75"],
        fuel_lph_100=entry["fuel_100"],
        voltage_dip_on_start_pct=dip_pct,
        dip_within_limit=dip_ok,
        note=note,
    )


def calculate_dg_sizing(req: SizingRequest) -> SizingResponse:
    """Perform full 3-phase vector load aggregation, motor-starting, derating, DG, cable & switchgear sizing."""
    site = req.site
    sqrt3_v = math.sqrt(3.0) * site.voltage_v

    breakdown: list[LoadBreakdown] = []
    total_connected_kw = 0.0
    total_running_kw = 0.0
    total_running_kvar = 0.0
    ups_kw = 0.0

    # Track worst-case motor start
    largest_start_item: LoadBreakdown | None = None
    peak_running_plus_start_kva = 0.0
    peak_start_pf = 0.8

    for load in req.loads:
        # Motor shaft kW converts to electrical input kW via efficiency; lighting/resistive have eff=1.0 usually.
        unit_elec_kw = load.rated_kw / load.efficiency
        total_connected_kw += unit_elec_kw * load.quantity

        run_kw = unit_elec_kw * load.quantity * load.diversity
        phi = math.acos(min(1.0, max(0.01, load.power_factor)))
        run_kvar = run_kw * math.tan(phi)
        run_kva = math.hypot(run_kw, run_kvar)

        if load.category == LoadCategory.UPS:
            ups_kw += run_kw

        k_start, pf_start = _starting_params(load.category, load.starter_type, load.dol_multiplier, load.power_factor)
        unit_kva = unit_elec_kw / load.power_factor
        start_kva_single = unit_kva * k_start
        start_kw_single = start_kva_single * pf_start
        start_kvar_single = start_kva_single * math.sqrt(max(0.0, 1.0 - pf_start * pf_start))

        run_curr = (run_kva * 1000.0) / sqrt3_v
        start_curr_single = (start_kva_single * 1000.0) / sqrt3_v

        item = LoadBreakdown(
            id=load.id,
            name=load.name,
            category=load.category,
            quantity=load.quantity,
            unit_elec_kw=round(unit_elec_kw, 2),
            running_kw=round(run_kw, 2),
            running_kvar=round(run_kvar, 2),
            running_kva=round(run_kva, 2),
            power_factor=load.power_factor,
            starter_type=load.starter_type,
            starting_multiplier=k_start,
            starting_pf=pf_start,
            starting_kva_single=round(start_kva_single, 2),
            starting_kw_single=round(start_kw_single, 2),
            starting_kvar_single=round(start_kvar_single, 2),
            running_current_a=round(run_curr, 1),
            starting_current_single_a=round(start_curr_single, 1),
        )
        breakdown.append(item)
        total_running_kw += run_kw
        total_running_kvar += run_kvar

    total_running_kva = math.hypot(total_running_kw, total_running_kvar)
    system_pf = (total_running_kw / total_running_kva) if total_running_kva > 0 else 1.0
    full_load_current_a = (total_running_kva * 1000.0) / sqrt3_v

    # Evaluate worst-case single-step starting event (largest starting kVA added onto remaining running load)
    for item in breakdown:
        if item.starting_multiplier <= 1.01:
            continue
        # Subtract one running unit's share (capped at running_kw/kvar) to represent that unit transitioning to start
        unit_share = min(1.0, 1.0 / item.quantity)
        base_kw = max(0.0, total_running_kw - item.running_kw * unit_share)
        base_kvar = max(0.0, total_running_kvar - item.running_kvar * unit_share)
        p_peak = base_kw + item.starting_kw_single
        q_peak = base_kvar + item.starting_kvar_single
        s_peak = math.hypot(p_peak, q_peak)
        if largest_start_item is None or item.starting_kva_single > largest_start_item.starting_kva_single:
            largest_start_item = item
            peak_running_plus_start_kva = s_peak
            peak_start_pf = p_peak / s_peak if s_peak > 0 else 0.8

    if largest_start_item is None:
        largest_start_name = "None (Static / Non-motor loads)"
        largest_start_kva = 0.0
        peak_running_plus_start_kva = total_running_kva
        peak_start_pf = system_pf
    else:
        largest_start_name = f"{largest_start_item.name} ({largest_start_item.starter_type.value.upper()})"
        largest_start_kva = largest_start_item.starting_kva_single

    derating = compute_derating(site)

    # Continuous sizing (power factor check: if sys PF < 0.8, kVA governs; if sys PF > 0.8, engine kW governs!)
    # Genset engines are rated at 0.8 PF (e.g. 500 kVA = 400 kW engine).
    req_kva_by_apparent = total_running_kva
    req_kva_by_active_engine = total_running_kw / 0.80
    req_site_kva_cont = max(req_kva_by_apparent, req_kva_by_active_engine)
    req_site_kva_headroom = req_site_kva_cont * (1.0 + site.headroom_pct / 100.0)
    req_iso_for_cont = req_site_kva_headroom / derating.combined_factor

    # Transient motor-starting voltage dip sizing (representative Xd' = 0.22 pu)
    dv_lim = site.max_voltage_dip_pct / 100.0
    rep_xd_p = 0.22
    req_iso_for_skva = (
        largest_start_kva * rep_xd_p * (1.0 - dv_lim) / dv_lim if largest_start_kva > 0 else 0.0
    )
    req_site_kva_for_skva = req_iso_for_skva * derating.combined_factor

    # UPS harmonic consideration: warn & check modest oversizing if UPS > 30% of running kW
    ups_share_pct = (ups_kw / total_running_kw * 100.0) if total_running_kw > 0 else 0.0

    if req_iso_for_skva > req_iso_for_cont:
        governing = f"Motor Starting Dip (≤ {site.max_voltage_dip_pct:.0f}% ΔV)"
        required_iso_kva = req_iso_for_skva
    elif req_kva_by_active_engine > req_kva_by_apparent:
        governing = f"Active Engine Power (kW at 0.8 PF) + {site.headroom_pct:.0f}% headroom & derating"
        required_iso_kva = req_iso_for_cont
    else:
        governing = f"Apparent Power (kVA) + {site.headroom_pct:.0f}% headroom & derating"
        required_iso_kva = req_iso_for_cont

    # Select smallest Cat® DG satisfying BOTH continuous site-derated kVA AND voltage dip limit
    selected_idx = len(CAT_GENSET_CATALOG) - 1
    found_fit = False
    for idx, entry in enumerate(CAT_GENSET_CATALOG):
        spec = _build_genset_spec(entry, site, derating, total_running_kva, largest_start_kva)
        if spec.site_derated_kva >= req_site_kva_headroom and spec.dip_within_limit:
            selected_idx = idx
            found_fit = True
            break

    recommended_dg = _build_genset_spec(
        CAT_GENSET_CATALOG[selected_idx], site, derating, total_running_kva, largest_start_kva
    )
    next_larger_dg = (
        _build_genset_spec(CAT_GENSET_CATALOG[selected_idx + 1], site, derating, total_running_kva, largest_start_kva)
        if selected_idx + 1 < len(CAT_GENSET_CATALOG)
        else None
    )

    # Cable sizing (from DG output terminals to AMF panel): use max(1.10 * DG site-rated I, 1.25 * load I)
    dg_site_current_a = (recommended_dg.site_derated_kva * 1000.0) / sqrt3_v
    cable_design_current_a = max(dg_site_current_a * 1.10, full_load_current_a * 1.25)
    dg_cable = _select_cable(cable_design_current_a, system_pf, site)

    # Short-circuit current estimate at DG terminals: Isc ≈ I_iso_rated / Xd''
    dg_iso_current_a = (recommended_dg.iso_rated_kva_for_duty * 1000.0) / sqrt3_v
    est_fault_ka = (dg_iso_current_a / recommended_dg.xd_subtransient_pu) / 1000.0

    # AMF switchgear breakers
    dg_breaker = _select_breaker(
        application="DG Output Incomer (AMF Panel)",
        design_current_a=dg_iso_current_a * 1.05,
        est_fault_ka=max(est_fault_ka, 18.0),  # Floor for upstream utility grid fault rating coordination
        for_amf=True,
    )
    load_feeder_breaker = _select_breaker(
        application="Essential Factory Main Feeder",
        design_current_a=full_load_current_a * 1.25,
        est_fault_ka=max(est_fault_ka, 18.0),
        for_amf=True,
    )

    # APFC Capacitor bank calculation
    apfc_required_kvar = 0.0
    if system_pf < site.target_apfc_pf:
        phi_now = math.acos(min(1.0, max(0.01, system_pf)))
        phi_tgt = math.acos(min(1.0, max(0.01, site.target_apfc_pf)))
        apfc_required_kvar = max(0.0, total_running_kw * (math.tan(phi_now) - math.tan(phi_tgt)))
        apfc_advisory = (
            f"Add ~{apfc_required_kvar:.0f} kVAR detuned (7% reactor) APFC to lift grid PF from "
            f"{system_pf:.2f} to {site.target_apfc_pf:.2f}. Lock out capacitor steps during DG mode to avoid leading PF / AVR instability."
        )
    else:
        apfc_advisory = (
            f"System PF ({system_pf:.2f}) already meets target ({site.target_apfc_pf:.2f}). "
            "Ensure any utility APFC bank is interlocked OFF during DG operation."
        )

    warnings: list[str] = []
    recommendations: list[str] = []

    if not found_fit:
        warnings.append(
            "Single largest catalog DG (Cat® 3516C) does not satisfy headroom or dip limit; "
            "consider N+1 multi-set paralleling with Cat® EMCP 4.4 synchronizing switchgear."
        )
    if derating.total_loss_pct >= 10.0:
        warnings.append(
            f"Severe site deration of {derating.total_loss_pct:.1f}% ({site.altitude_m:.0f} m ASL, {site.ambient_temp_c:.0f} °C) "
            "— verify Cat® high-altitude turbocharger trim and radiator ambient rating (50 °C ATB)."
        )
    if system_pf < 0.80:
        warnings.append(
            f"Lagging system PF ({system_pf:.2f}) is below standard 0.80 DG alternator rating; kVA capacity is derated relative to kW."
        )
    if ups_share_pct >= 25.0:
        warnings.append(
            f"Non-linear UPS load is {ups_share_pct:.1f}% of running kW; specify PMG/AREP excitation and oversized alternator (2/3 pitch) to manage THD."
        )
    if not dg_cable.vdrop_ok:
        warnings.append(
            f"Cable voltage drop ({dg_cable.voltage_drop_pct:.2f}%) exceeds {site.max_cable_vdrop_pct:.1f}% limit even with parallel runs."
        )
    if largest_start_item and largest_start_item.starter_type == StarterType.DOL and largest_start_item.starting_kva_single > 0.6 * recommended_dg.iso_rated_kva_for_duty:
        recommendations.append(
            f"Switching '{largest_start_item.name}' from DOL to Star-Delta or Soft Starter cuts starting kVA by 50–67% and may downsize the DG by 1–2 frames."
        )
    if dg_cable.upsized_for_vdrop:
        recommendations.append(
            f"Feeder cable was upsized to {dg_cable.designation} to satisfy the {site.max_cable_vdrop_pct:.1f}% voltage drop limit over {site.cable_length_m:.0f} m."
        )
    if recommended_dg.loading_pct_at_site < 40.0:
        recommendations.append(
            "Steady-state DG loading is below 40% — monitor for wet-stacking during prolonged light-load runs; schedule periodic load-bank testing."
        )
    if recommended_dg.loading_pct_at_site > 85.0 and found_fit:
        recommendations.append(
            "Site loading exceeds 85% of derated rating — evaluate the next frame up for future plant expansion."
        )

    return SizingResponse(
        site=site,
        load_breakdown=breakdown,
        total_connected_kw=round(total_connected_kw, 2),
        total_running_kw=round(total_running_kw, 2),
        total_running_kvar=round(total_running_kvar, 2),
        total_running_kva=round(total_running_kva, 2),
        system_power_factor=round(system_pf, 3),
        full_load_current_a=round(full_load_current_a, 1),
        largest_starting_load_name=largest_start_name,
        largest_starting_kva_single=round(largest_start_kva, 1),
        peak_running_plus_start_kva=round(peak_running_plus_start_kva, 1),
        peak_start_pf=round(peak_start_pf, 3),
        derating=derating,
        required_site_kva_continuous=round(req_site_kva_cont, 1),
        required_site_kva_with_headroom=round(req_site_kva_headroom, 1),
        required_site_kva_for_skva=round(req_site_kva_for_skva, 1),
        governing_criterion=governing,
        required_iso_nameplate_kva=round(required_iso_kva, 1),
        recommended_dg=recommended_dg,
        next_larger_dg=next_larger_dg,
        dg_cable=dg_cable,
        dg_breaker=dg_breaker,
        load_feeder_breaker=load_feeder_breaker,
        apfc_required_kvar=round(apfc_required_kvar, 1),
        apfc_advisory=apfc_advisory,
        ups_share_pct=round(ups_share_pct, 1),
        warnings=warnings,
        recommendations=recommendations,
    )
