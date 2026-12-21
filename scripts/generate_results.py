"""Generate reproducible engineering plots, CSV logs, JSON metrics, and verification report under results/.

Usage:
    PYTHONPATH=. python3 scripts/generate_results.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from backend.amf_fsm import run_all_fault_scenarios
from backend.catalog import SITE_PRESETS
from backend.schemas import (
    LoadCategory,
    LoadItem,
    SiteParameters,
    SizingRequest,
    StarterType,
    TransientRequest,
    TransientScenarioType,
)
from backend.sizing import calculate_dg_sizing, compute_derating
from backend.transient import run_transient_simulation

RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Consistent publication-style Matplotlib theme (matches the UI palette)
plt.rcParams.update({
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FAFBFD",
    "axes.edgecolor": "#CBD5E1",
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.7,
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.2,
    "savefig.dpi": 160,
})

C_DARK = "#14191E"
C_BLUE = "#1D5B8E"
C_AMBER = "#C98A00"
C_GREEN = "#0F7B55"
C_RED = "#B91C1C"
C_OCHRE = "#B45309"
C_SLATE = "#64748B"


def generate_sizing_outputs() -> list[dict]:
    """Generate sizing summary CSV + 3-panel engineering plot."""
    rows: list[dict] = []
    for preset in SITE_PRESETS:
        req = SizingRequest(
            site=SiteParameters(**preset["site"]),
            loads=[LoadItem(**l) for l in preset["loads"]],
        )
        res = calculate_dg_sizing(req)
        rows.append({
            "preset_id": preset["id"],
            "site_name": res.site.site_name,
            "altitude_m": res.site.altitude_m,
            "ambient_temp_c": res.site.ambient_temp_c,
            "duty": res.site.duty_type.value,
            "running_kw": res.total_running_kw,
            "running_kvar": res.total_running_kvar,
            "running_kva": res.total_running_kva,
            "system_pf": res.system_power_factor,
            "derating_factor": res.derating.combined_factor,
            "derating_loss_pct": res.derating.total_loss_pct,
            "recommended_dg": res.recommended_dg.model,
            "iso_kva": res.recommended_dg.iso_rated_kva_for_duty,
            "site_derated_kva": res.recommended_dg.site_derated_kva,
            "loading_pct": res.recommended_dg.loading_pct_at_site,
            "start_dip_pct": res.recommended_dg.voltage_dip_on_start_pct,
            "cable": res.dg_cable.designation,
            "cable_vdrop_pct": res.dg_cable.voltage_drop_pct,
            "dg_breaker": f"{res.dg_breaker.frame_rating_a}A {res.dg_breaker.device_type} {res.dg_breaker.recommended_icu_ka}kA",
            "apfc_kvar": res.apfc_required_kvar,
        })

    csv_path = RESULTS_DIR / "sizing_summary.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # 3-panel plot
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))
    fig.suptitle("3-Phase DG Sizing: High-Altitude Derating, Motor Starters & Site Comparison (ISO 8528-1)", fontsize=12, fontweight="bold", y=1.01)

    # Panel A: Altitude & Temperature Derating Curves
    ax = axes[0]
    alts = list(range(0, 4600, 100))
    df_turbo_25 = [compute_derating(SiteParameters(altitude_m=a, ambient_temp_c=25, turbocharged=True)).combined_factor * 100 for a in alts]
    df_turbo_45 = [compute_derating(SiteParameters(altitude_m=a, ambient_temp_c=45, turbocharged=True)).combined_factor * 100 for a in alts]
    df_na_25 = [compute_derating(SiteParameters(altitude_m=a, ambient_temp_c=25, turbocharged=False)).combined_factor * 100 for a in alts]

    ax.plot(alts, df_turbo_25, color=C_BLUE, lw=2.1, label="Turbocharged (25 °C ISO)")
    ax.plot(alts, df_turbo_45, color=C_AMBER, lw=2.1, linestyle="--", label="Turbocharged (45 °C Summer)")
    ax.plot(alts, df_na_25, color=C_RED, lw=1.7, linestyle=":", label="Naturally Aspirated (25 °C)")

    landmarks = [
        ("Noida (220 m)", 220, 42, (240, 80.5)),
        ("Shimla (2.2 km)", 2200, 28, (2550, 91.0)),
        ("Leh (3.5 km)", 3500, 22, (3450, 82.0)),
    ]
    for lbl, alt, temp, xy_text in landmarks:
        val = compute_derating(SiteParameters(altitude_m=alt, ambient_temp_c=temp, turbocharged=True)).combined_factor * 100
        ax.scatter([alt], [val], color=C_DARK, s=36, zorder=5)
        ax.annotate(
            f"{lbl}\n{val:.1f}%",
            xy=(alt, val),
            xytext=xy_text,
            fontsize=7.6,
            color=C_DARK,
            fontweight="bold",
            arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.8),
        )

    ax.set_title("A. ISO 8528-1 Site Derating vs Altitude")
    ax.set_xlabel("Site Altitude (m ASL)")
    ax.set_ylabel("Available Rated Capacity (%)")
    ax.set_ylim(48, 104)
    ax.legend(loc="lower left", framealpha=0.92)

    # Panel B: Motor-Starting kVA & Voltage Dip (75 kW motor on 320 kVA DG)
    ax = axes[1]
    starters = [("DOL", StarterType.DOL), ("Soft Starter", StarterType.SOFT_STARTER), ("Star-Delta", StarterType.STAR_DELTA), ("VFD", StarterType.VFD)]
    labels_b, skva_b, dips_b = [], [], []
    base_site = SiteParameters(altitude_m=100, ambient_temp_c=25, headroom_pct=15)
    for lbl, st in starters:
        motor = LoadItem(id="m", name="75 kW Motor", category=LoadCategory.MOTOR, rated_kw=75, efficiency=0.93, power_factor=0.85, starter_type=st, dol_multiplier=6.0)
        res = calculate_dg_sizing(SizingRequest(site=base_site, loads=[motor]))
        # Compare dip on fixed 320 kVA alternator (Xd' = 0.22 pu) so starter effect is isolated
        skva = res.largest_starting_kva_single
        dip_320 = 100.0 * (skva * 0.22) / (320.0 + skva * 0.22)
        labels_b.append(lbl)
        skva_b.append(skva)
        dips_b.append(dip_320)

    bars = ax.bar(labels_b, dips_b, color=[C_RED, C_OCHRE, C_AMBER, C_GREEN], width=0.58, edgecolor=C_DARK, linewidth=0.6)
    ax.axhline(20, color=C_RED, linestyle="--", lw=1.2, label="ISO 8528-5 G2 Limit (20%)")
    ax.axhline(15, color=C_OCHRE, linestyle="--", lw=1.2, label="ISO 8528-5 G3 Limit (15%)")
    for bar, dip, sk in zip(bars, dips_b, skva_b):
        ax.text(bar.get_x() + bar.get_width() / 2, dip + 0.7, f"{dip:.1f}%\n({sk:.0f} kVA)", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=C_DARK)

    ax.set_title("B. 75 kW Motor Start Dip on 320 kVA Alternator")
    ax.set_ylabel("Transient Voltage Dip (%)")
    ax.set_ylim(0, 34)
    ax.legend(loc="upper right", framealpha=0.92)

    # Panel C: Site Running kVA vs ISO Nameplate vs Site-Derated Capacity
    ax = axes[2]
    site_short = ["Noida\n220m", "Leh\n3.5km", "Shimla\n2.2km", "Baddi\n430m", "Guwahati\n55m"]
    x = list(range(len(rows)))
    w = 0.26
    ax.bar([i - w for i in x], [r["running_kva"] for r in rows], width=w, color=C_BLUE, label="Running Load (kVA)")
    ax.bar(x, [r["site_derated_kva"] for r in rows], width=w, color=C_AMBER, label="DG Site-Derated (kVA)")
    ax.bar([i + w for i in x], [r["iso_kva"] for r in rows], width=w, color=C_DARK, alpha=0.85, label="DG ISO Nameplate (kVA)")
    ax.set_xticks(x)
    ax.set_xticklabels(site_short, fontsize=8.3)
    ax.set_title("C. Load vs Selected Cat® DG Across 5 Sites")
    ax.set_ylabel("Apparent Power (kVA)")
    ax.legend(loc="upper left", fontsize=7.6, framealpha=0.92)

    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "dg_sizing_altitude_and_starters.png", bbox_inches="tight")
    plt.close(fig)
    return rows


def generate_transient_outputs() -> dict:
    """Generate 4-panel AVR/Governor PID transient plot + telemetry CSV."""
    std_req = TransientRequest(scenario=TransientScenarioType.STEP_LOAD, base_load_pu=0.25, step_load_kw_pu=0.35, step_load_pf=0.80, duration_s=14.0)
    soft_req = std_req.model_copy(update={"avr_kp": 3.5, "avr_ki": 2.0, "avr_kd": 0.3, "gov_kp": 2.5, "gov_ki": 0.9, "gov_kd": 0.2})
    fast_req = std_req.model_copy(update={"avr_kp": 28.0, "avr_ki": 18.0, "avr_kd": 2.4, "gov_kp": 16.0, "gov_ki": 9.5, "gov_kd": 1.6})

    sim_std = run_transient_simulation(std_req)
    sim_soft = run_transient_simulation(soft_req)
    sim_fast = run_transient_simulation(fast_req)

    # Droop & altitude comparison
    sim_droop = run_transient_simulation(std_req.model_copy(update={"droop_pct": 4.0}))
    sim_leh = run_transient_simulation(std_req.model_copy(update={"altitude_m": 3500.0}))

    # Load rejection & multi-step
    sim_rej = run_transient_simulation(TransientRequest(scenario=TransientScenarioType.LOAD_REJECTION, base_load_pu=0.35, step_load_kw_pu=0.55, step_load_pf=0.82, duration_s=12.0))

    # Write CSV telemetry log of baseline step response
    csv_path = RESULTS_DIR / "transient_telemetry_log.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "freq_hz", "volt_pu", "volt_v", "p_elec_pu", "p_mech_pu", "q_load_pu", "exciter_pu", "fuel_rack_pu"])
        for i in range(len(sim_std.t)):
            w.writerow([
                sim_std.t[i], sim_std.freq_hz[i], sim_std.volt_pu[i], sim_std.volt_v[i],
                sim_std.p_elec_pu[i], sim_std.p_mech_pu[i], sim_std.q_load_pu[i],
                sim_std.exciter_pu[i], sim_std.fuel_rack_pu[i],
            ])

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.2))
    fig.suptitle("AVR & Governor Coupled RK4 Transient Response (500 kVA, 415 V, 50 Hz)", fontsize=12.5, fontweight="bold", y=1.005)

    # A. Voltage response comparing Soft / Std / Fast PID
    ax = axes[0, 0]
    ax.plot(sim_soft.t, sim_soft.volt_v, color=C_SLATE, ls="--", lw=1.7, label=f"Soft PID (dip {sim_soft.metrics.volt_dip_pct:.1f}%, rec {sim_soft.metrics.volt_recovery_time_s:.2f}s)")
    ax.plot(sim_std.t, sim_std.volt_v, color=C_AMBER, lw=2.2, label=f"Standard PID (dip {sim_std.metrics.volt_dip_pct:.1f}%, rec {sim_std.metrics.volt_recovery_time_s:.2f}s)")
    ax.plot(sim_fast.t, sim_fast.volt_v, color=C_GREEN, ls="-.", lw=1.6, label=f"Fast PID (dip {sim_fast.metrics.volt_dip_pct:.1f}%, rec {sim_fast.metrics.volt_recovery_time_s:.2f}s)")
    ax.axhline(415, color=C_DARK, ls=":", lw=1.0, alpha=0.6)
    ax.axhline(415 * 0.85, color=C_OCHRE, ls="--", lw=1.0, label="ISO G3 (-15%)")
    ax.axhline(415 * 0.80, color=C_RED, ls="--", lw=1.0, label="ISO G2 (-20%)")
    ax.axvline(2.0, color=C_SLATE, ls=":", lw=1.0)
    ax.set_title("A. AVR Terminal Voltage Dip & Recovery (Step 0.35 pu @ 0.8 PF)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("RMS Line Voltage (V)")
    ax.set_ylim(322, 432)
    ax.legend(loc="lower right", framealpha=0.92, fontsize=7.8)

    # B. Frequency droop: Isochronous vs 4% Droop vs Leh 3,500 m
    ax = axes[0, 1]
    ax.plot(sim_std.t, sim_std.freq_hz, color=C_BLUE, lw=2.2, label=f"Isochronous 100 m (min {sim_std.metrics.min_freq_hz:.2f} Hz)")
    ax.plot(sim_droop.t, sim_droop.freq_hz, color=C_AMBER, ls="--", lw=2.0, label=f"4% Speed Droop (offset {sim_droop.metrics.steady_state_freq_offset_hz:+.2f} Hz)")
    ax.plot(sim_leh.t, sim_leh.freq_hz, color=C_RED, ls="-.", lw=1.7, label=f"Isochronous 3,500 m Leh (min {sim_leh.metrics.min_freq_hz:.2f} Hz)")
    ax.axhline(50.0, color=C_DARK, ls=":", lw=1.0, alpha=0.6)
    ax.axhline(46.5, color=C_OCHRE, ls="--", lw=1.0, label="ISO G3 (-7%)")
    ax.axvline(2.0, color=C_SLATE, ls=":", lw=1.0)
    ax.set_title("B. Governor Frequency Droop: Mode & Altitude Effect")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Frequency (Hz)")
    ax.set_ylim(45.8, 50.6)
    ax.legend(loc="lower right", framealpha=0.92, fontsize=7.8)

    # C. Mechanical power vs Electrical power & Reactive Q
    ax = axes[1, 0]
    ax.plot(sim_std.t, sim_std.p_elec_pu, color=C_DARK, lw=1.9, label="Pe — Electrical Load (pu)")
    ax.plot(sim_std.t, sim_std.p_mech_pu, color=C_GREEN, lw=2.2, label="Pm — Diesel Shaft Power (pu)")
    ax.plot(sim_std.t, sim_std.q_load_pu, color=C_AMBER, ls="--", lw=1.6, label="Q — Reactive Demand (pu)")
    ax.axvline(2.0, color=C_SLATE, ls=":", lw=1.0)
    ax.set_title("C. Active/Reactive Load Step & Diesel Actuator Lag")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Per-Unit (DG kVA Base)")
    ax.set_ylim(0, 0.85)
    ax.legend(loc="lower right", framealpha=0.92)

    # D. Load Rejection Overspeed & Voltage Swell (twin axis)
    ax = axes[1, 1]
    l1 = ax.plot(sim_rej.t, sim_rej.freq_hz, color=C_BLUE, lw=2.1, label=f"Frequency (peak {sim_rej.metrics.max_freq_hz:.2f} Hz)")
    ax.axhline(50.0, color=C_DARK, ls=":", lw=0.9, alpha=0.5)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Frequency (Hz)", color=C_BLUE)
    ax.tick_params(axis="y", labelcolor=C_BLUE)
    ax2 = ax.twinx()
    l2 = ax2.plot(sim_rej.t, sim_rej.volt_v, color=C_AMBER, lw=2.0, ls="--", label=f"Voltage (peak {sim_rej.metrics.max_volt_v:.0f} V)")
    ax2.set_ylabel("Terminal Voltage (V)", color=C_AMBER)
    ax2.tick_params(axis="y", labelcolor=C_AMBER)
    ax2.grid(False)
    lines = l1 + l2
    ax.legend(lines, [l.get_label() for l in lines], loc="upper right", framealpha=0.92, fontsize=8.0)
    ax.axvline(2.0, color=C_SLATE, ls=":", lw=1.0)
    ax.set_title("D. Sudden Load Rejection (Overspeed & Voltage Swell)")

    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "avr_governor_transient_response.png", bbox_inches="tight")
    plt.close(fig)

    return {
        "standard_step": sim_std.metrics.model_dump(),
        "soft_pid_step": sim_soft.metrics.model_dump(),
        "fast_pid_step": sim_fast.metrics.model_dump(),
        "droop_4pct": sim_droop.metrics.model_dump(),
        "leh_3500m": sim_leh.metrics.model_dump(),
        "load_rejection": sim_rej.metrics.model_dump(),
    }


def generate_amf_outputs() -> dict:
    """Run all 12 AMF fault scenarios and produce timing plot, CSV, JSON, and markdown report."""
    suite = run_all_fault_scenarios()
    by_id = {s.id: s for s in suite.scenarios}

    # CSV matrix
    csv_path = RESULTS_DIR / "amf_fault_matrix.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "category", "assertions_passed", "assertions_total", "blocked_unsafe_commands", "interlock_violations", "final_state", "passed"])
        for s in suite.scenarios:
            w.writerow([s.id, s.name, s.category, s.assertions_passed, s.assertions_total, s.blocked_unsafe_commands, s.interlock_violations, s.final_state.value, s.passed])

    # 4-panel representative timing waveforms
    picks = [
        ("FS-01", "FS-01: Blackout, Dead-Time & Normal Restore"),
        ("FS-05", "FS-05: 4x Simultaneous DUAL_CLOSE Attacks Blocked"),
        ("FS-07", "FS-07: Mains ACB Welded Closed → Fault Lockout"),
        ("FS-10", "FS-10: Rapid Grid Flicker Hold (Zero Chattering)"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 7.2))
    fig.suptitle("AMF Break-Before-Make Breaker Timing Across Key Fault Scenarios (0 Simultaneous Closures)", fontsize=12.2, fontweight="bold", y=1.01)

    for ax, (sid, title) in zip(axes.flat, picks):
        sc = by_id[sid]
        t = [snap.t_s for snap in sc.timeline]
        mains_ok = [1.0 if snap.mains_healthy else 0.0 for snap in sc.timeline]
        q1 = [1.0 if snap.mains_breaker_closed else 0.0 for snap in sc.timeline]
        q2 = [1.0 if snap.dg_breaker_closed else 0.0 for snap in sc.timeline]
        dg_run = [1.0 if snap.dg_running else 0.0 for snap in sc.timeline]

        ax.step(t, [v * 0.72 + 2.6 for v in mains_ok], where="post", color=C_BLUE, lw=1.8, label="Mains Healthy")
        ax.step(t, [v * 0.72 + 1.7 for v in q1], where="post", color=C_DARK, lw=2.1, label="Q1 Mains ACB")
        ax.step(t, [v * 0.72 + 0.8 for v in q2], where="post", color=C_AMBER, lw=2.1, label="Q2 DG ACB")
        ax.step(t, [v * 0.60 + 0.05 for v in dg_run], where="post", color=C_GREEN, lw=1.6, label="DG Running")

        # Mark blocked interlock events
        interlock_ts = [e.t_s for e in sc.events if e.severity == "interlock" or "BREAKER_WELD" in e.event]
        for idx, it in enumerate(interlock_ts):
            ax.axvline(it, color=C_RED, ls="--", lw=1.2, alpha=0.85, label="Blocked / Weld Fault" if idx == 0 else None)

        ax.set_yticks([0.35, 1.15, 2.05, 2.95])
        ax.set_yticklabels(["DG Run", "Q2 (DG)", "Q1 (Mains)", "Mains OK"], fontsize=8.3)
        ax.set_ylim(-0.08, 4.15)
        ax.set_xlabel("Time (s)")
        ax.set_title(title, fontsize=9.8)
        ax.legend(loc="upper center", fontsize=7.2, framealpha=0.95, ncol=3)

    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "amf_fault_scenarios_timeline.png", bbox_inches="tight")
    plt.close(fig)

    # Markdown report
    report_lines = [
        "# AMF Changeover Safety Verification Report",
        "",
        f"- **Total scenarios:** {suite.total_scenarios}",
        f"- **Passed:** {suite.passed_scenarios} / {suite.total_scenarios}",
        f"- **Interlock violations (`Q1 AND Q2`):** {suite.total_interlock_violations}",
        f"- **Blocked unsafe commands / weld lockouts:** {suite.total_blocked_unsafe_commands}",
        "",
        "| ID | Scenario | Category | Assertions | Blocked | Violations | Final State | Verdict |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :---: |",
    ]
    for s in suite.scenarios:
        report_lines.append(
            f"| `{s.id}` | {s.name} | {s.category} | {s.assertions_passed}/{s.assertions_total} | "
            f"{s.blocked_unsafe_commands} | {s.interlock_violations} | `{s.final_state.value}` | "
            f"{'**PASS**' if s.passed else '**FAIL**'} |"
        )
    report_lines.append("")
    report_lines.append("## Sample Event Trace (`FS-05`: Simultaneous Dual-Close Attack)")
    report_lines.append("")
    report_lines.append("```text")
    for ev in by_id["FS-05"].events[:14]:
        report_lines.append(f"[{ev.t_s:5.1f}s] {ev.severity.upper():9s} {ev.event:36s} | {ev.detail}")
    report_lines.append("```")
    (RESULTS_DIR / "amf_verification_report.md").write_text("\n".join(report_lines) + "\n")

    return {
        "total_scenarios": suite.total_scenarios,
        "passed_scenarios": suite.passed_scenarios,
        "total_interlock_violations": suite.total_interlock_violations,
        "total_blocked_unsafe_commands": suite.total_blocked_unsafe_commands,
        "fs05_events_sample": [e.model_dump() for e in by_id["FS-05"].events[:12]],
    }


def main() -> None:
    sizing_rows = generate_sizing_outputs()
    transient_metrics = generate_transient_outputs()
    amf_summary = generate_amf_outputs()

    summary = {
        "sizing_presets": sizing_rows,
        "transient_metrics": transient_metrics,
        "amf_summary": amf_summary,
    }
    (RESULTS_DIR / "test_results.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Generated artifacts in {RESULTS_DIR}:")
    for p in sorted(RESULTS_DIR.iterdir()):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
