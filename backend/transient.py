"""Coupled AVR & Governor Closed-Loop PID Transient Simulator (RK4 Integration).

Models:
1. Synchronous alternator simplified 1-axis d-q transient EMF dynamics (E_q', X_d', T_d0')
   with exact quadratic terminal voltage solution under sudden reactive motor-starting step loads.
2. Brushless PMG/AREP exciter + anti-windup filtered PID AVR controller with ceiling limits.
3. Diesel engine rotor swing equation (2H * dω/dt = P_m - P_e - D*(ω-1))
   with voltage-dependent load blend, turbocharger actuator lag, altitude air-density derating,
   and Isochronous / Speed-Droop PID governor.
4. ISO 8528-5 Class G2 / G3 transient performance envelope verification.
"""

from __future__ import annotations

import math

from .schemas import TransientMetrics, TransientRequest, TransientResponse, TransientScenarioType


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _solve_terminal_voltage(eq_p: float, p_load: float, q_load: float, xd_p: float) -> float:
    """Solve quadratic terminal voltage equation for a salient-less simplified 1-axis machine."""
    # E_eff accounts for small armature resistance / quadrature axis droop
    e_eff = eq_p - 0.055 * xd_p * p_load
    b = xd_p * q_load
    if e_eff <= 0.05:
        return 0.35
    disc = e_eff * e_eff - 4.0 * b
    if disc >= 0.09:
        v_t = 0.5 * (e_eff + math.sqrt(disc))
    else:
        # Smooth collapse floor for severely oversized reactive steps (avoids NaN while showing deep dip)
        v_t = max(0.32, 0.5 * (e_eff + math.sqrt(max(0.0, disc))))
    return _clamp(v_t, 0.30, 1.45)


def _load_profile(t: float, req: TransientRequest) -> tuple[float, float]:
    """Return (P_pu, Q_pu) load demand on generator kVA base at time t (seconds)."""
    base_pf = 0.85
    p_base = req.base_load_pu
    q_base = p_base * math.tan(math.acos(base_pf))

    if req.scenario == TransientScenarioType.LOAD_REJECTION:
        # High steady load suddenly rejected down to light base load
        p_init = max(0.75, req.base_load_pu + req.step_load_kw_pu * 0.8)
        p_init = min(p_init, 0.92)
        q_init = p_init * math.tan(math.acos(max(0.4, req.step_load_pf)))
        if t < req.step_time_s:
            return p_init, q_init
        # Drop to 15% resistive-mixed load
        p_after = 0.12
        q_after = p_after * 0.45
        return p_after, q_after

    # Step load or multi-step motor starting
    p_cmd = p_base
    q_cmd = q_base

    if t >= req.step_time_s:
        p_s1 = req.step_load_kw_pu
        q_s1 = p_s1 * math.tan(math.acos(req.step_load_pf))
        # Optional motor acceleration decay over ~1.8 s so starting inrush realistically transitions to running!
        if req.step_load_pf < 0.55:
            elapsed = t - req.step_time_s
            decay = math.exp(-elapsed / 1.4)
            # Inrush decays from full starting kVA down to ~35% running kW & lower reactive demand
            p_eff = p_s1 * (0.45 + 0.55 * decay)
            q_eff = q_s1 * (0.20 + 0.80 * decay)
            p_cmd += p_eff
            q_cmd += q_eff
        else:
            p_cmd += p_s1
            q_cmd += q_s1

    if req.scenario == TransientScenarioType.MULTI_STEP_START and t >= req.second_step_time_s:
        p_s2 = req.second_step_kw_pu
        q_s2 = p_s2 * math.tan(math.acos(req.second_step_pf))
        p_cmd += p_s2
        q_cmd += q_s2

    return p_cmd, q_cmd


def _recovery_time(
    t_arr: list[float],
    val_arr: list[float],
    nominal: float,
    band_pct: float,
    event_time: float,
) -> float:
    """Find settling time after event_time to permanently stay within ±band_pct% of nominal."""
    tol = nominal * (band_pct / 100.0)
    last_out_idx = -1
    for i, t in enumerate(t_arr):
        if t < event_time:
            continue
        if abs(val_arr[i] - nominal) > tol:
            last_out_idx = i
    if last_out_idx == -1:
        return 0.0
    if last_out_idx >= len(t_arr) - 1:
        return round(t_arr[-1] - event_time, 2)
    return round(t_arr[last_out_idx + 1] - event_time, 2)


def run_transient_simulation(req: TransientRequest) -> TransientResponse:
    """Integrate coupled AVR + Governor + Alternator + Diesel ODEs via 4th-order Runge-Kutta."""
    dt = req.dt_s
    steps = int(round(req.duration_s / dt))

    # Altitude effect on diesel turbocharger max torque & actuator lag
    if req.altitude_m > 1000.0:
        alt_factor = max(0.55, 1.0 - ((req.altitude_m - 1000.0) / 100.0) * 0.01)
        alt_lag_mult = 1.0 + ((req.altitude_m - 1000.0) / 1000.0) * 0.14
        alt_note = (
            f"Altitude {req.altitude_m:.0f} m: fuel rack ceiling derated to {alt_factor * 1.10:.2f} pu, "
            f"turbo lag ×{alt_lag_mult:.2f}."
        )
    else:
        alt_factor = 1.0
        alt_lag_mult = 1.0
        alt_note = f"Altitude {req.altitude_m:.0f} m: standard sea-level air density (no turbo derating)."

    xd_p = req.xd_transient_pu
    x_d = xd_p * 5.2  # Representative synchronous reactance X_d (~1.2–1.5 pu)
    t_d0_p = req.t_d0_prime_s
    t_exc = req.t_exciter_s
    e_fd_max = 3.8  # PMG/AREP exciter ceiling pu

    inertia_h = req.inertia_h_s
    t_act = req.t_actuator_s * alt_lag_mult
    p_max_pu = 1.10 * alt_factor
    damping_d = 1.35  # Mechanical/load speed damping
    droop = req.droop_pct / 100.0
    tau_d_avr = 0.05
    tau_d_gov = 0.05

    # Steady-state initialization at t = 0
    p0, q0 = _load_profile(0.0, req)
    v_init = 1.0
    i_q0 = q0 / v_init
    eq_p0 = v_init + 0.055 * xd_p * p0 + xd_p * i_q0
    # Flux equation uses incremental (i_q - i_q0), so steady-state equilibrium requires e_fd0 = eq_p0.
    e_fd0 = eq_p0

    # State: [omega, eq_p, e_fd, p_m, x_gov_i, x_avr_i, v_filt, w_filt]
    omega = 1.0
    eq_p = eq_p0
    e_fd = e_fd0
    p_m = p0
    x_gov_i = 0.0
    x_avr_i = 0.0
    v_filt = 1.0
    w_filt = 1.0

    def derivatives(state: tuple[float, ...], t_curr: float) -> tuple[float, ...]:
        w, eq, efd, pm, xgi, xai, vf, wf = state
        p_cmd, q_cmd = _load_profile(t_curr, req)
        v_t = _solve_terminal_voltage(eq, p_cmd, q_cmd, xd_p)
        # Voltage-dependent active power (mix of constant-power & constant-impedance)
        p_e = p_cmd * (0.45 + 0.55 * (v_t ** 1.4))
        i_q = q_cmd / max(v_t, 0.35)

        # AVR PID (derivative on filtered measurement to avoid step kick!)
        e_v = 1.0 - v_t
        dv_dt = (v_t - vf) / tau_d_avr
        u_avr_raw = e_fd0 + req.avr_kp * e_v + xai - req.avr_kd * dv_dt
        u_avr = _clamp(u_avr_raw, 0.0, e_fd_max)
        # Conditional integration anti-windup
        if (u_avr_raw == u_avr) or (e_v * (u_avr - u_avr_raw) > 0):
            dxai = req.avr_ki * e_v
        else:
            dxai = 0.0

        d_efd = (u_avr - efd) / t_exc
        # Alternator d-axis flux decay
        d_eq = (efd - eq - (x_d - xd_p) * (i_q - i_q0)) / t_d0_p - (eq - eq_p0) * 0.02

        # Governor PID (isochronous if droop=0, else droop anchored at p0)
        w_ref = 1.0 - droop * (pm - p0)
        e_f = w_ref - w
        dw_dt = (w - wf) / tau_d_gov
        u_gov_raw = p0 + req.gov_kp * e_f + xgi - req.gov_kd * dw_dt
        u_gov = _clamp(u_gov_raw, 0.0, p_max_pu)
        if (u_gov_raw == u_gov) or (e_f * (u_gov - u_gov_raw) > 0):
            dxgi = req.gov_ki * e_f
        else:
            dxgi = 0.0

        d_pm = (u_gov - pm) / t_act
        d_w = (pm - p_e - damping_d * (w - 1.0)) / (2.0 * inertia_h)

        return (d_w, d_eq, d_efd, d_pm, dxgi, dxai, dv_dt, dw_dt)

    # Downsample output slightly if step count is huge (keep crisp <= 700 pts)
    sample_stride = max(1, steps // 560)

    t_out: list[float] = []
    f_out: list[float] = []
    v_pu_out: list[float] = []
    v_v_out: list[float] = []
    pe_out: list[float] = []
    pm_out: list[float] = []
    q_out: list[float] = []
    efd_out: list[float] = []
    rack_out: list[float] = []

    for step in range(steps + 1):
        t_curr = step * dt
        p_cmd, q_cmd = _load_profile(t_curr, req)
        v_t = _solve_terminal_voltage(eq_p, p_cmd, q_cmd, xd_p)
        p_e = p_cmd * (0.45 + 0.55 * (v_t ** 1.4))

        if step % sample_stride == 0 or step == steps:
            t_out.append(round(t_curr, 3))
            f_out.append(round(omega * req.frequency_hz, 4))
            v_pu_out.append(round(v_t, 4))
            v_v_out.append(round(v_t * req.voltage_v, 2))
            pe_out.append(round(p_e, 4))
            pm_out.append(round(p_m, 4))
            q_out.append(round(q_cmd, 4))
            efd_out.append(round(e_fd, 4))
            rack_out.append(round(_clamp(p_m / max(p_max_pu, 0.1), 0.0, 1.0), 4))

        if step == steps:
            break

        # RK4 integration
        s = (omega, eq_p, e_fd, p_m, x_gov_i, x_avr_i, v_filt, w_filt)
        k1 = derivatives(s, t_curr)
        s2 = tuple(s[i] + 0.5 * dt * k1[i] for i in range(8))
        k2 = derivatives(s2, t_curr + 0.5 * dt)
        s3 = tuple(s[i] + 0.5 * dt * k2[i] for i in range(8))
        k3 = derivatives(s3, t_curr + 0.5 * dt)
        s4 = tuple(s[i] + dt * k3[i] for i in range(8))
        k4 = derivatives(s4, t_curr + dt)

        omega = _clamp(omega + (dt / 6.0) * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]), 0.65, 1.35)
        eq_p = _clamp(eq_p + (dt / 6.0) * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]), 0.35, 2.8)
        e_fd = _clamp(e_fd + (dt / 6.0) * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]), 0.0, e_fd_max)
        p_m = _clamp(p_m + (dt / 6.0) * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3]), 0.0, p_max_pu)
        x_gov_i = _clamp(x_gov_i + (dt / 6.0) * (k1[4] + 2 * k2[4] + 2 * k3[4] + k4[4]), -1.5, 1.8)
        x_avr_i = _clamp(x_avr_i + (dt / 6.0) * (k1[5] + 2 * k2[5] + 2 * k3[5] + k4[5]), -1.5, 3.5)
        v_filt = v_filt + (dt / 6.0) * (k1[6] + 2 * k2[6] + 2 * k3[6] + k4[6])
        w_filt = w_filt + (dt / 6.0) * (k1[7] + 2 * k2[7] + 2 * k3[7] + k4[7])

    min_f = min(f_out)
    max_f = max(f_out)
    f_dip_pct = max(0.0, (req.frequency_hz - min_f) / req.frequency_hz * 100.0)
    f_over_pct = max(0.0, (max_f - req.frequency_hz) / req.frequency_hz * 100.0)
    f_rec_s = _recovery_time(t_out, f_out, req.frequency_hz, 1.0, req.step_time_s)
    f_ss_off = f_out[-1] - req.frequency_hz

    min_v = min(v_pu_out)
    max_v = max(v_pu_out)
    v_dip_pct = max(0.0, (1.0 - min_v) * 100.0)
    v_swell_pct = max(0.0, (max_v - 1.0) * 100.0)
    v_rec_s = _recovery_time(t_out, v_pu_out, 1.0, 2.5, req.step_time_s)
    v_ss_off_pct = (v_pu_out[-1] - 1.0) * 100.0

    # ISO 8528-5 Class G2 / G3 transient checks
    g2_pass = (f_dip_pct <= 10.0) and (f_over_pct <= 12.0) and (f_rec_s <= 5.0) and (v_dip_pct <= 20.0) and (v_swell_pct <= 25.0) and (v_rec_s <= 6.0)
    g3_pass = (f_dip_pct <= 7.0) and (f_over_pct <= 8.0) and (f_rec_s <= 3.0) and (v_dip_pct <= 15.0) and (v_swell_pct <= 20.0) and (v_rec_s <= 4.0)

    iso_notes: list[str] = []
    if f_dip_pct > 10.0:
        iso_notes.append(f"Frequency dip ({f_dip_pct:.1f}%) exceeds ISO 8528-5 G2 limit (10%).")
    if v_dip_pct > 20.0:
        iso_notes.append(f"Voltage dip ({v_dip_pct:.1f}%) exceeds ISO 8528-5 G2 limit (20%); consider Star-Delta/VFD or larger DG.")
    if f_rec_s > 5.0:
        iso_notes.append(f"Frequency recovery ({f_rec_s:.2f} s) exceeds G2 limit (5.0 s); increase Governor Kp/Ki.")
    if v_rec_s > 6.0:
        iso_notes.append(f"Voltage recovery ({v_rec_s:.2f} s) exceeds G2 limit (6.0 s); increase AVR Kp/Ki.")
    if g3_pass:
        iso_notes.append("Meets stringent ISO 8528-5 Class G3 envelope (telecom, UPS & precision industrial plants).")
    elif g2_pass:
        iso_notes.append("Meets ISO 8528-5 Class G2 envelope (general industrial manufacturing).")

    metrics = TransientMetrics(
        min_freq_hz=round(min_f, 3),
        max_freq_hz=round(max_f, 3),
        freq_dip_pct=round(f_dip_pct, 2),
        freq_overshoot_pct=round(f_over_pct, 2),
        freq_recovery_time_s=f_rec_s,
        steady_state_freq_offset_hz=round(f_ss_off, 3),
        min_volt_pu=round(min_v, 4),
        max_volt_pu=round(max_v, 4),
        min_volt_v=round(min_v * req.voltage_v, 1),
        max_volt_v=round(max_v * req.voltage_v, 1),
        volt_dip_pct=round(v_dip_pct, 2),
        volt_swell_pct=round(v_swell_pct, 2),
        volt_recovery_time_s=v_rec_s,
        steady_state_volt_offset_pct=round(v_ss_off_pct, 2),
        g2_pass=g2_pass,
        g3_pass=g3_pass,
        iso_notes=iso_notes,
    )

    return TransientResponse(
        t=t_out,
        freq_hz=f_out,
        volt_pu=v_pu_out,
        volt_v=v_v_out,
        p_elec_pu=pe_out,
        p_mech_pu=pm_out,
        q_load_pu=q_out,
        exciter_pu=efd_out,
        fuel_rack_pu=rack_out,
        metrics=metrics,
        altitude_derate_note=alt_note,
    )
