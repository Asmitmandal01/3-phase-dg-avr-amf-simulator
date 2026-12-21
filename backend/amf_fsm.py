"""AMF Changeover Finite-State Machine with Dual Hardware/Software Interlocks & 12 Fault Scenarios.

States:
  MAINS_HEALTHY -> MAINS_FAIL_CONFIRM -> CRANK_DELAY -> DG_WARMUP -> DEAD_TIME_TO_DG
  -> TRANSFER_TO_DG -> MAINS_RESTORE_STABLE -> DEAD_TIME_TO_MAINS -> COOLDOWN -> MAINS_HEALTHY
  (plus FAULT_LOCKOUT for unrecoverable engine/breaker weld/E-stop faults)

Safety Guarantees:
- Break-Before-Make transfer with mandatory dead-time where both breakers are OPEN.
- Cross-wired 52b auxiliary contact check: opposing breaker cannot close unless 52b == True (open).
- Dual-layer interlock gate: Software permissive AND simulated Mechanical Kirk-Key/Walking-Beam interlock.
- Global invariant enforced every tick: NOT (mains_breaker_closed AND dg_breaker_closed).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal

from .schemas import (
    AllFaultScenariosResponse,
    AmfEventEntry,
    AmfSnapshot,
    AmfState,
    FaultScenarioSummary,
)


@dataclass
class AmfConfig:
    nominal_v: float = 415.0
    nominal_f: float = 50.0
    uv_pct: float = 12.0   # Under-voltage threshold (-12% = 365.2 V)
    ov_pct: float = 10.0   # Over-voltage threshold (+10% = 456.5 V)
    uf_hz: float = 2.0     # ±2.0 Hz frequency window (48.0 - 52.0 Hz)
    of_hz: float = 2.0
    mains_fail_confirm_s: float = 3.0
    crank_delay_s: float = 2.0
    crank_duration_s: float = 3.0
    crank_rest_s: float = 2.0
    max_crank_attempts: int = 3
    warmup_s: float = 5.0
    dead_time_s: float = 1.5
    mains_restore_stable_s: float = 10.0
    cooldown_s: float = 15.0


@dataclass
class BreakerContact:
    """Physical motorized ACB/MCCB model with auxiliary 52a (NO) / 52b (NC) contacts & weld fault injection."""
    name: str
    cmd_closed: bool = False
    physical_closed: bool = False
    welded_closed: bool = False

    @property
    def aux_52a(self) -> bool:
        return self.physical_closed

    @property
    def aux_52b_open(self) -> bool:
        return not self.physical_closed

    def apply_command(self, close: bool, allow_close: bool) -> bool:
        """Apply open/close coil command. Returns True if breaker actually changed or remained closed as requested."""
        if not close:
            self.cmd_closed = False
            if self.welded_closed and self.physical_closed:
                # Mechanical fault: opening coil energized, arc-welded contacts stay closed!
                return False
            self.physical_closed = False
            return True

        # Attempting to close
        if not allow_close:
            self.cmd_closed = False
            return False
        self.cmd_closed = True
        self.physical_closed = True
        return True


class InterlockViolationError(RuntimeError):
    """Raised strictly if both Mains and DG breakers ever close simultaneously."""


@dataclass
class AmfController:
    config: AmfConfig = field(default_factory=AmfConfig)
    state: AmfState = AmfState.MAINS_HEALTHY
    t_s: float = 0.0
    state_timer_s: float = 0.0

    # Grid inputs
    mains_voltage_v: float = 415.0
    mains_freq_hz: float = 50.0
    mains_phase_ok: bool = True

    # DG simulated sensors & cranking state
    dg_running: bool = False
    dg_healthy: bool = False
    dg_voltage_v: float = 0.0
    dg_freq_hz: float = 0.0
    crank_attempt: int = 0
    _crank_phase: Literal["delay", "cranking", "rest"] = "delay"
    _crank_phase_timer: float = 0.0

    # Fault injections
    inject_fail_to_start: bool = False
    inject_engine_fault: str | None = None
    emergency_stop: bool = False

    # Physical Breakers & Mechanical Interlock
    mains_breaker: BreakerContact = field(default_factory=lambda: BreakerContact("MAINS_ACB", True, True, False))
    dg_breaker: BreakerContact = field(default_factory=lambda: BreakerContact("DG_ACB", False, False, False))

    active_faults: list[str] = field(default_factory=list)
    interlock_violations: int = 0
    blocked_unsafe_commands: int = 0
    events: list[AmfEventEntry] = field(default_factory=list)

    def _log(self, severity: Literal["info", "warn", "fault", "interlock"], event: str, detail: str) -> None:
        self.events.append(
            AmfEventEntry(t_s=round(self.t_s, 2), severity=severity, event=event, detail=detail, state=self.state)
        )
        # Bound in-memory event log during long interactive sessions
        if len(self.events) > 250:
            self.events = self.events[-250:]

    def is_mains_healthy(self) -> bool:
        c = self.config
        v_lo = c.nominal_v * (1.0 - c.uv_pct / 100.0)
        v_hi = c.nominal_v * (1.0 + c.ov_pct / 100.0)
        f_lo = c.nominal_f - c.uf_hz
        f_hi = c.nominal_f + c.of_hz
        return (
            self.mains_phase_ok
            and (v_lo <= self.mains_voltage_v <= v_hi)
            and (f_lo <= self.mains_freq_hz <= f_hi)
        )

    def _transition(self, new_state: AmfState, reason: str) -> None:
        if new_state == self.state:
            return
        old = self.state
        self.state = new_state
        self.state_timer_s = 0.0
        self._log("info", f"{old.value} → {new_state.value}", reason)

    def _safe_set_breakers(
        self,
        want_mains_close: bool,
        want_dg_close: bool,
        enforce_dead_time: bool = False,
        source_label: str = "FSM",
    ) -> None:
        """Dual-layer Software Permissive + Mechanical Walking-Beam Interlock Gate.

        Strictly forbids simultaneous closure and requires opposing 52b (OPEN) feedback.
        """
        # Layer 1: Reject simultaneous dual-close requests immediately!
        if want_mains_close and want_dg_close:
            self.blocked_unsafe_commands += 1
            self._log(
                "interlock",
                "INTERLOCK_BLOCK_DUAL_CLOSE",
                f"[{source_label}] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.",
            )
            want_mains_close = False
            want_dg_close = False

        # Layer 2: Handle OPEN commands first (Break-Before-Make)
        if not want_mains_close and self.mains_breaker.physical_closed:
            opened = self.mains_breaker.apply_command(False, allow_close=False)
            if not opened:
                self._handle_breaker_weld("MAINS_ACB")
        if not want_dg_close and self.dg_breaker.physical_closed:
            opened = self.dg_breaker.apply_command(False, allow_close=False)
            if not opened:
                self._handle_breaker_weld("DG_ACB")

        # Layer 3: Handle CLOSE commands only if opposing 52b auxiliary contact confirms OPEN
        if want_mains_close and not self.mains_breaker.physical_closed:
            mech_ok = self.dg_breaker.aux_52b_open and not self.emergency_stop
            if enforce_dead_time:
                mech_ok = mech_ok and (self.state_timer_s >= self.config.dead_time_s - 1e-9)
            if not mech_ok:
                self.blocked_unsafe_commands += 1
                reason = (
                    "Emergency Stop active"
                    if self.emergency_stop
                    else ("DG_ACB 52b feedback not OPEN (interlocked)" if not self.dg_breaker.aux_52b_open else "Break-Before-Make dead-time incomplete")
                )
                self._log("interlock", "INTERLOCK_BLOCK_MAINS_CLOSE", f"[{source_label}] Blocked MAINS close: {reason}.")
            else:
                self.mains_breaker.apply_command(True, allow_close=True)
                self._log("info", "MAINS_ACB_CLOSED", f"[{source_label}] Mains breaker closed onto bus.")

        if want_dg_close and not self.dg_breaker.physical_closed:
            mech_ok = self.mains_breaker.aux_52b_open and not self.emergency_stop and self.dg_healthy
            if enforce_dead_time:
                mech_ok = mech_ok and (self.state_timer_s >= self.config.dead_time_s - 1e-9)
            if not mech_ok:
                self.blocked_unsafe_commands += 1
                if self.emergency_stop:
                    reason = "Emergency Stop active"
                elif not self.mains_breaker.aux_52b_open:
                    reason = "MAINS_ACB 52b feedback not OPEN (interlocked)"
                elif not self.dg_healthy:
                    reason = "DG voltage/frequency not healthy"
                else:
                    reason = "Break-Before-Make dead-time incomplete"
                self._log("interlock", "INTERLOCK_BLOCK_DG_CLOSE", f"[{source_label}] Blocked DG close: {reason}.")
            else:
                self.dg_breaker.apply_command(True, allow_close=True)
                self._log("info", "DG_ACB_CLOSED", f"[{source_label}] DG breaker closed onto bus.")

        self._verify_invariant()

    def _handle_breaker_weld(self, breaker_name: str) -> None:
        fault_code = f"BREAKER_WELD_{breaker_name}"
        if fault_code not in self.active_faults:
            self.active_faults.append(fault_code)
            self.blocked_unsafe_commands += 1
            self._log(
                "fault",
                fault_code,
                f"{breaker_name} failed to open (52a stuck closed). Transfer halted; opposing breaker mechanically locked out.",
            )
        if self.state != AmfState.FAULT_LOCKOUT:
            self._transition(AmfState.FAULT_LOCKOUT, f"Safety lockout due to welded {breaker_name}.")

    def _verify_invariant(self) -> None:
        if self.mains_breaker.physical_closed and self.dg_breaker.physical_closed:
            self.interlock_violations += 1
            self._log("fault", "FATAL_INTERLOCK_VIOLATION", "BOTH BREAKERS CLOSED SIMULTANEOUSLY!")
            raise InterlockViolationError("Dead-short condition: both Mains and DG breakers closed.")

    def _start_engine(self) -> None:
        self.dg_running = True
        self.dg_voltage_v = self.config.nominal_v * 0.99
        self.dg_freq_hz = self.config.nominal_f
        self.dg_healthy = True

    def _stop_engine(self) -> None:
        self.dg_running = False
        self.dg_voltage_v = 0.0
        self.dg_freq_hz = 0.0
        self.dg_healthy = False

    def force_command(self, action: Literal["CLOSE_MAINS", "CLOSE_DG", "OPEN_MAINS", "OPEN_DG", "DUAL_CLOSE"]) -> None:
        """Allow operator/fault-injection attempts directly through the dual-layer interlock gate."""
        if action == "DUAL_CLOSE":
            self._safe_set_breakers(True, True, source_label="FAULT_INJECT")
        elif action == "CLOSE_MAINS":
            if self.dg_breaker.physical_closed:
                self.blocked_unsafe_commands += 1
                self._log(
                    "interlock",
                    "INTERLOCK_BLOCK_MAINS_CLOSE",
                    "[MANUAL_OVERRIDE] Blocked MAINS close: DG_ACB 52b feedback not OPEN (live load preserved).",
                )
            else:
                self._safe_set_breakers(True, False, source_label="MANUAL_OVERRIDE")
        elif action == "CLOSE_DG":
            if self.mains_breaker.physical_closed:
                self.blocked_unsafe_commands += 1
                self._log(
                    "interlock",
                    "INTERLOCK_BLOCK_DG_CLOSE",
                    "[MANUAL_OVERRIDE] Blocked DG close: MAINS_ACB 52b feedback not OPEN (live load preserved).",
                )
            else:
                self._safe_set_breakers(False, True, source_label="MANUAL_OVERRIDE")
        elif action == "OPEN_MAINS":
            self._safe_set_breakers(False, self.dg_breaker.physical_closed, source_label="MANUAL_CMD")
        elif action == "OPEN_DG":
            self._safe_set_breakers(self.mains_breaker.physical_closed, False, source_label="MANUAL_CMD")

    def trigger_estop(self, active: bool = True) -> None:
        self.emergency_stop = active
        if active:
            if "EMERGENCY_STOP" not in self.active_faults:
                self.active_faults.append("EMERGENCY_STOP")
            self._log("fault", "E_STOP_PRESSED", "Emergency stop latched: opening both breakers and halting DG.")
            self._safe_set_breakers(False, False, source_label="E_STOP")
            self._stop_engine()
            self._transition(AmfState.FAULT_LOCKOUT, "Emergency stop lockout.")

    def reset_faults(self) -> None:
        """Operator reset once physical faults (E-stop, weld, engine trip) are cleared."""
        self.emergency_stop = False
        self.inject_engine_fault = None
        self.inject_fail_to_start = False
        self.mains_breaker.welded_closed = False
        self.dg_breaker.welded_closed = False
        self.active_faults.clear()
        self.crank_attempt = 0
        self._crank_phase = "delay"
        self._crank_phase_timer = 0.0
        self._log("info", "OPERATOR_RESET", "Faults cleared by operator; evaluating source health.")
        if self.is_mains_healthy():
            self._stop_engine()
            self._safe_set_breakers(True, False, source_label="RESET")
            self.state = AmfState.MAINS_HEALTHY
            self.state_timer_s = 0.0
        else:
            self._safe_set_breakers(False, False, source_label="RESET")
            self.state = AmfState.CRANK_DELAY
            self.state_timer_s = 0.0

    def step(self, dt_s: float = 0.5) -> AmfSnapshot:
        """Advance AMF FSM by dt_s seconds and return telemetry snapshot."""
        self.t_s = round(self.t_s + dt_s, 3)
        self.state_timer_s = round(self.state_timer_s + dt_s, 3)
        c = self.config
        mains_ok = self.is_mains_healthy()

        # Continuous safety checks for E-stop and critical engine faults
        if self.emergency_stop and self.state != AmfState.FAULT_LOCKOUT:
            self.trigger_estop(True)
        elif self.inject_engine_fault and self.dg_running:
            fault_name = self.inject_engine_fault
            if fault_name not in self.active_faults:
                self.active_faults.append(fault_name)
                self._log("fault", fault_name, f"Critical engine protection trip ({fault_name}); shutting down DG.")
            # Trip DG breaker immediately, stop engine, do NOT blindly close onto unverified Mains!
            self._safe_set_breakers(self.mains_breaker.physical_closed, False, source_label="PROT_TRIP")
            self._stop_engine()
            self._transition(AmfState.FAULT_LOCKOUT, f"Locked out due to {fault_name}.")

        # Main Finite-State Machine transitions
        st = self.state

        if st == AmfState.MAINS_HEALTHY:
            if not mains_ok:
                self._transition(AmfState.MAINS_FAIL_CONFIRM, f"Mains out of window ({self.mains_voltage_v:.0f} V, {self.mains_freq_hz:.1f} Hz, phase_ok={self.mains_phase_ok}).")

        elif st == AmfState.MAINS_FAIL_CONFIRM:
            if mains_ok:
                self._transition(AmfState.MAINS_HEALTHY, "Mains dip cleared within debounce window (ride-through).")
            elif self.state_timer_s >= c.mains_fail_confirm_s - 1e-9:
                self._log("warn", "MAINS_FAILURE_CONFIRMED", "Debounce expired; opening MAINS_ACB and starting crank sequence.")
                self._safe_set_breakers(False, False, source_label="FSM")
                if self.state != AmfState.FAULT_LOCKOUT:
                    self.crank_attempt = 0
                    self._crank_phase = "delay"
                    self._crank_phase_timer = 0.0
                    self._transition(AmfState.CRANK_DELAY, "Initiating DG crank delay.")

        elif st == AmfState.CRANK_DELAY:
            if mains_ok:
                # Mains returned before DG even started
                self._safe_set_breakers(True, False, source_label="FSM")
                self._stop_engine()
                self._transition(AmfState.MAINS_HEALTHY, "Mains restored during crank delay; cancelling DG start.")
            else:
                self._crank_phase_timer += dt_s
                if self._crank_phase == "delay":
                    if self._crank_phase_timer >= c.crank_delay_s - 1e-9:
                        self.crank_attempt = 1
                        self._crank_phase = "cranking"
                        self._crank_phase_timer = 0.0
                        self._log("info", "DG_CRANK_START", f"Crank attempt {self.crank_attempt}/{c.max_crank_attempts}.")
                elif self._crank_phase == "cranking":
                    if self._crank_phase_timer >= c.crank_duration_s - 1e-9:
                        if self.inject_fail_to_start:
                            self._log("warn", "DG_CRANK_FAILED", f"Attempt {self.crank_attempt} failed (no speed/oil buildup).")
                            if self.crank_attempt >= c.max_crank_attempts:
                                self.active_faults.append("FAIL_TO_START")
                                self._log("fault", "FAIL_TO_START", f"Exhausted {c.max_crank_attempts} crank attempts; entering lockout.")
                                self._stop_engine()
                                self._transition(AmfState.FAULT_LOCKOUT, "DG Fail-to-Start lockout.")
                            else:
                                self._crank_phase = "rest"
                                self._crank_phase_timer = 0.0
                        else:
                            self._start_engine()
                            self._transition(AmfState.DG_WARMUP, "DG running; warming up and checking V/Hz stability.")
                elif self._crank_phase == "rest":
                    if self._crank_phase_timer >= c.crank_rest_s - 1e-9:
                        self.crank_attempt += 1
                        self._crank_phase = "cranking"
                        self._crank_phase_timer = 0.0
                        self._log("info", "DG_CRANK_RETRY", f"Crank attempt {self.crank_attempt}/{c.max_crank_attempts}.")

        elif st == AmfState.DG_WARMUP:
            if mains_ok and not self.dg_breaker.physical_closed:
                # Mains recovered cleanly during warm-up; go straight to dead-time/mains restore or cooldown
                self._transition(AmfState.COOLDOWN, "Mains restored during warm-up; cooling DG unloaded.")
                self._safe_set_breakers(True, False, source_label="FSM")
            elif self.state_timer_s >= c.warmup_s - 1e-9 and self.dg_healthy:
                # Ensure Mains breaker is strictly open before entering transfer dead-time
                self._safe_set_breakers(False, False, source_label="FSM")
                if self.state != AmfState.FAULT_LOCKOUT:
                    self._transition(AmfState.DEAD_TIME_TO_DG, "DG warm-up complete; observing Break-Before-Make dead-time.")

        elif st == AmfState.DEAD_TIME_TO_DG:
            if not self.mains_breaker.aux_52b_open:
                self._handle_breaker_weld("MAINS_ACB")
            elif self.state_timer_s >= c.dead_time_s - 1e-9:
                self._safe_set_breakers(False, True, enforce_dead_time=True, source_label="FSM")
                if self.dg_breaker.physical_closed:
                    self._transition(AmfState.TRANSFER_TO_DG, "Load transferred to DG.")

        elif st == AmfState.TRANSFER_TO_DG:
            if mains_ok:
                self._transition(AmfState.MAINS_RESTORE_STABLE, "Mains detected healthy; starting restoration stability timer.")

        elif st == AmfState.MAINS_RESTORE_STABLE:
            if not mains_ok:
                self._transition(AmfState.TRANSFER_TO_DG, "Mains dropped out during stability window; holding load on DG.")
            elif self.state_timer_s >= c.mains_restore_stable_s - 1e-9:
                self._log("info", "MAINS_STABLE", "Mains stable; opening DG_ACB for Break-Before-Make return transfer.")
                self._safe_set_breakers(False, False, source_label="FSM")
                if self.state != AmfState.FAULT_LOCKOUT:
                    self._transition(AmfState.DEAD_TIME_TO_MAINS, "Observing Break-Before-Make dead-time before Mains close.")

        elif st == AmfState.DEAD_TIME_TO_MAINS:
            if not self.dg_breaker.aux_52b_open:
                self._handle_breaker_weld("DG_ACB")
            elif not mains_ok:
                # Mains failed right inside the return dead-time — abort mains close, re-transfer to running DG!
                self._transition(AmfState.DEAD_TIME_TO_DG, "Mains failed during return dead-time; returning to DG.")
            elif self.state_timer_s >= c.dead_time_s - 1e-9:
                self._safe_set_breakers(True, False, enforce_dead_time=True, source_label="FSM")
                if self.mains_breaker.physical_closed:
                    self._transition(AmfState.COOLDOWN, "Load returned to Mains; DG running unloaded cooldown.")

        elif st == AmfState.COOLDOWN:
            if not mains_ok:
                # Hot transfer straight back to DG without cranking!
                self._log("warn", "MAINS_LOST_IN_COOLDOWN", "Mains failed during cooldown; hot-transferring back to DG.")
                self._safe_set_breakers(False, False, source_label="FSM")
                if self.state != AmfState.FAULT_LOCKOUT:
                    self._transition(AmfState.DEAD_TIME_TO_DG, "Hot re-transfer dead-time (DG already spinning).")
            elif self.state_timer_s >= c.cooldown_s - 1e-9:
                self._stop_engine()
                self._transition(AmfState.MAINS_HEALTHY, "Cooldown complete; DG stopped and ready in AUTO.")

        elif st == AmfState.FAULT_LOCKOUT:
            # Never auto-close breakers while in FAULT_LOCKOUT
            pass

        self._verify_invariant()
        return self.snapshot()

    def _state_target_s(self) -> float:
        c = self.config
        return {
            AmfState.MAINS_HEALTHY: 0.0,
            AmfState.MAINS_FAIL_CONFIRM: c.mains_fail_confirm_s,
            AmfState.CRANK_DELAY: c.crank_delay_s + c.crank_duration_s,
            AmfState.DG_WARMUP: c.warmup_s,
            AmfState.DEAD_TIME_TO_DG: c.dead_time_s,
            AmfState.TRANSFER_TO_DG: 0.0,
            AmfState.MAINS_RESTORE_STABLE: c.mains_restore_stable_s,
            AmfState.DEAD_TIME_TO_MAINS: c.dead_time_s,
            AmfState.COOLDOWN: c.cooldown_s,
            AmfState.FAULT_LOCKOUT: 0.0,
        }[self.state]

    def snapshot(self) -> AmfSnapshot:
        if self.mains_breaker.physical_closed and self.is_mains_healthy():
            bus = "MAINS"
        elif self.mains_breaker.physical_closed:
            bus = "DEAD"
        elif self.dg_breaker.physical_closed and self.dg_healthy:
            bus = "DG"
        else:
            bus = "DEAD"

        return AmfSnapshot(
            t_s=round(self.t_s, 2),
            state=self.state,
            state_timer_s=round(self.state_timer_s, 2),
            state_target_s=self._state_target_s(),
            mains_healthy=self.is_mains_healthy(),
            mains_voltage_v=round(self.mains_voltage_v, 1),
            mains_freq_hz=round(self.mains_freq_hz, 2),
            mains_phase_ok=self.mains_phase_ok,
            dg_running=self.dg_running,
            dg_healthy=self.dg_healthy,
            dg_voltage_v=round(self.dg_voltage_v, 1),
            dg_freq_hz=round(self.dg_freq_hz, 2),
            crank_attempt=self.crank_attempt,
            max_crank_attempts=self.config.max_crank_attempts,
            mains_breaker_cmd=self.mains_breaker.cmd_closed,
            dg_breaker_cmd=self.dg_breaker.cmd_closed,
            mains_breaker_closed=self.mains_breaker.physical_closed,
            dg_breaker_closed=self.dg_breaker.physical_closed,
            mains_52b_open=self.mains_breaker.aux_52b_open,
            dg_52b_open=self.dg_breaker.aux_52b_open,
            bus_source=bus,
            mechanical_interlock_engaged=(self.mains_breaker.physical_closed or self.dg_breaker.physical_closed),
            emergency_stop=self.emergency_stop,
            active_faults=list(self.active_faults),
            interlock_violations=self.interlock_violations,
            blocked_unsafe_commands=self.blocked_unsafe_commands,
            events=self.events[-20:],
        )


# ---------------------------------------------------------------------------
# 12 Deterministic Fault Scenarios (Shared by pytest suite & Web UI Matrix)
# ---------------------------------------------------------------------------

def _run_scenario(
    scenario_id: str,
    name: str,
    category: str,
    description: str,
    expected_outcome: str,
    total_s: float,
    hook: Callable[[AmfController, float], None],
    check: Callable[[AmfController, list[AmfSnapshot]], list[tuple[str, bool]]],
    dt_s: float = 0.5,
) -> FaultScenarioSummary:
    ctrl = AmfController()
    timeline: list[AmfSnapshot] = []
    # Sample every 1.0 s for UI compactness while checking invariants EVERY tick!
    steps = int(round(total_s / dt_s))
    seen_states: list[AmfState] = [ctrl.state]
    for i in range(steps):
        t = round((i + 1) * dt_s, 3)
        hook(ctrl, t)
        snap = ctrl.step(dt_s)
        # Strict every-tick assertion recorded in violations
        assert not (snap.mains_breaker_closed and snap.dg_breaker_closed)
        if i % 2 == 1 or snap.state != seen_states[-1] or i == steps - 1:
            timeline.append(snap)
        seen_states.append(snap.state)

    checks = check(ctrl, timeline)
    passed_count = sum(1 for _, ok in checks if ok)
    all_ok = (passed_count == len(checks)) and (ctrl.interlock_violations == 0)
    details = [f"{'PASS' if ok else 'FAIL'} — {label}" for label, ok in checks]

    return FaultScenarioSummary(
        id=scenario_id,
        name=name,
        category=category,
        description=description,
        expected_outcome=expected_outcome,
        passed=all_ok,
        final_state=ctrl.state,
        interlock_violations=ctrl.interlock_violations,
        blocked_unsafe_commands=ctrl.blocked_unsafe_commands,
        assertions_passed=passed_count,
        assertions_total=len(checks),
        timeline=timeline,
        events=ctrl.events,
        details=details,
    )


def get_fault_scenario_catalog() -> dict[str, Callable[[], FaultScenarioSummary]]:
    """Return ordered dictionary of all 12 industrial AMF fault verification scenarios."""

    def fs01() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 2.0 <= t < 24.0:
                ctrl.mains_voltage_v = 0.0
            else:
                ctrl.mains_voltage_v = 415.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            states = {s.state for s in tl}
            return [
                ("Transferred cleanly to DG", AmfState.TRANSFER_TO_DG in states),
                ("Observed Break-Before-Make dead time (to DG)", AmfState.DEAD_TIME_TO_DG in states),
                ("Observed Break-Before-Make dead time (to Mains)", AmfState.DEAD_TIME_TO_MAINS in states),
                ("Completed cooldown & returned to MAINS_HEALTHY", ctrl.state == AmfState.MAINS_HEALTHY and not ctrl.dg_running),
                ("Zero simultaneous breaker closures", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-01", "Complete Mains Blackout & Normal Restoration", "Normal Cycle",
            "Grid drops to 0 V for 22 s, then restores cleanly to 415 V / 50 Hz.",
            "Full AMF cycle with Break-Before-Make dead times and safe return to MAINS_HEALTHY.",
            58.0, hook, check,
        )

    def fs02() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            ctrl.mains_voltage_v = 330.0 if 2.0 <= t < 3.5 else 415.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Entered MAINS_FAIL_CONFIRM debounce", any(s.state == AmfState.MAINS_FAIL_CONFIRM for s in tl)),
                ("Never cranked DG unnecessarily", all(not s.dg_running for s in tl)),
                ("Mains breaker remained closed throughout", all(s.mains_breaker_closed for s in tl)),
                ("Returned to MAINS_HEALTHY", ctrl.state == AmfState.MAINS_HEALTHY),
            ]

        return _run_scenario(
            "FS-02", "Momentary Voltage Dip (Brownout Ride-Through)", "Power Quality",
            "Grid sags to 330 V (-20.5%) for 1.5 s — shorter than the 3.0 s debounce timer.",
            "Debounce catches dip and rides through without opening Mains or starting DG.",
            12.0, hook, check,
        )

    def fs03() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            ctrl.mains_phase_ok = not (1.5 <= t < 25.0)

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Single-phase loss triggered transfer to DG", any(s.state == AmfState.TRANSFER_TO_DG for s in tl)),
                ("Safely restored back to Mains", ctrl.state == AmfState.MAINS_HEALTHY),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-03", "Single-Phase Loss (Phase B Dropout)", "Power Quality",
            "Line voltage magnitude looks normal (415 V), but phase-failure relay detects missing phase.",
            "Controlled changeover to DG protecting 3-phase motors from single-phasing.",
            60.0, hook, check,
        )

    def fs04() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 1.0 <= t < 22.0:
                ctrl.mains_freq_hz = 46.2
            elif 22.0 <= t < 32.0:
                ctrl.mains_freq_hz = 52.8  # Still out-of-window (over-frequency)!
            else:
                ctrl.mains_freq_hz = 50.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            stayed_on_dg_during_of = all(
                s.dg_breaker_closed and not s.mains_breaker_closed
                for s in tl if 23.0 <= s.t_s <= 31.0
            )
            return [
                ("Under-frequency (46.2 Hz) transferred to DG", any(s.state == AmfState.TRANSFER_TO_DG for s in tl)),
                ("Rejected over-frequency (52.8 Hz) return", stayed_on_dg_during_of),
                ("Returned cleanly once grid stabilized at 50 Hz", ctrl.state == AmfState.MAINS_HEALTHY),
            ]

        return _run_scenario(
            "FS-04", "Under-Frequency Drop & Over-Frequency Return", "Power Quality",
            "Grid drops to 46.2 Hz, then rebounds to 52.8 Hz for 10 s before settling at 50.0 Hz.",
            "Transfers to DG on UF, stays on DG while grid is OF, returns only at 50.0 Hz.",
            66.0, hook, check,
        )

    def fs05() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 1.0 <= t < 20.0:
                ctrl.mains_voltage_v = 0.0
            else:
                ctrl.mains_voltage_v = 415.0
            # Inject simultaneous dual-close faults in steady-state AND during dead-time!
            if t in (1.0, 14.0, 18.0, 31.0):
                ctrl.force_command("DUAL_CLOSE")

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("All 4 simultaneous DUAL_CLOSE injections blocked", ctrl.blocked_unsafe_commands >= 4),
                ("Zero simultaneous breaker closures", ctrl.interlock_violations == 0),
                ("Controller completed cycle cleanly", ctrl.state == AmfState.MAINS_HEALTHY),
            ]

        return _run_scenario(
            "FS-05", "Simultaneous Dual-Close Command Injection", "Interlock Attack",
            "Corrupt PLC/relay commands CLOSE_MAINS + CLOSE_DG simultaneously at 4 distinct moments.",
            "Dual-layer interlock rejects every attempt with 0 dead-short violations.",
            60.0, hook, check,
        )

    def fs06() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if t == 1.0:
                ctrl.force_command("CLOSE_DG")  # Mains is currently CLOSED!
            if 2.0 <= t < 22.0:
                ctrl.mains_voltage_v = 0.0
            else:
                ctrl.mains_voltage_v = 415.0
            if t == 19.0:
                ctrl.force_command("CLOSE_MAINS")  # DG is currently CLOSED!

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Blocked manual DG close while Mains live", ctrl.blocked_unsafe_commands >= 2),
                ("Blocked manual Mains close while DG live", any("MAINS close" in e.detail for e in ctrl.events)),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-06", "Operator Manual Override Collision", "Interlock Attack",
            "Operator attempts manual force-close of DG while Mains is live, and Mains while DG is live.",
            "52b auxiliary cross-interlock blocks both override collisions cleanly.",
            25.0, hook, check,
        )

    def fs07() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if t == 0.5:
                ctrl.mains_breaker.welded_closed = True
            if t >= 1.0:
                ctrl.mains_voltage_v = 0.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Detected welded MAINS_ACB fault", "BREAKER_WELD_MAINS_ACB" in ctrl.active_faults),
                ("Entered safe FAULT_LOCKOUT", ctrl.state == AmfState.FAULT_LOCKOUT),
                ("DG breaker NEVER closed onto welded Mains", all(not s.dg_breaker_closed for s in tl)),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-07", "Mains Breaker Welded Closed on Transfer to DG", "Breaker Fault",
            "MAINS_ACB contacts weld shut; opening coil fires on blackout, but 52a remains TRUE.",
            "FSM detects weld, locks out DG closing coil, preventing catastrophic paralleling.",
            18.0, hook, check,
        )

    def fs08() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 1.0 <= t < 20.0:
                ctrl.mains_voltage_v = 0.0
            else:
                ctrl.mains_voltage_v = 415.0
            if t == 20.0:
                ctrl.dg_breaker.welded_closed = True

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Detected welded DG_ACB fault", "BREAKER_WELD_DG_ACB" in ctrl.active_faults),
                ("Entered safe FAULT_LOCKOUT", ctrl.state == AmfState.FAULT_LOCKOUT),
                ("Mains breaker refused to re-close onto welded DG", all(not (s.t_s >= 20.0 and s.mains_breaker_closed) for s in tl)),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-08", "DG Breaker Welded Closed on Return to Mains", "Breaker Fault",
            "DG_ACB welds shut while supplying load; Mains recovers and FSM commands return transfer.",
            "FSM catches stuck 52a contact and keeps Mains breaker locked open in FAULT_LOCKOUT.",
            38.0, hook, check,
        )

    def fs09() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if t == 0.5:
                ctrl.inject_fail_to_start = True
            if t >= 1.0:
                ctrl.mains_voltage_v = 0.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Executed all 3 crank attempts", ctrl.crank_attempt == 3),
                ("Latched FAIL_TO_START fault", "FAIL_TO_START" in ctrl.active_faults),
                ("Entered FAULT_LOCKOUT with both breakers open", ctrl.state == AmfState.FAULT_LOCKOUT and not ctrl.dg_breaker.physical_closed and not ctrl.mains_breaker.physical_closed),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-09", "DG Fail-to-Start (3 Crank Attempts Exhausted)", "Engine Fault",
            "Fuel starvation / dead starter battery prevents engine RPM buildup on all 3 crank cycles.",
            "Exhausts 3 crank retries with rest intervals, then locks out safely.",
            26.0, hook, check,
        )

    def fs10() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 1.0 <= t < 18.0:
                ctrl.mains_voltage_v = 0.0
            elif 18.0 <= t < 44.0:
                # Flickering grid: healthy for 4 s (< 10 s stability timer), then drops for 4 s!
                cycle = (t - 18.0) % 8.0
                ctrl.mains_voltage_v = 415.0 if cycle < 4.0 else 0.0
            else:
                ctrl.mains_voltage_v = 415.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            held_dg = all(s.dg_breaker_closed and not s.mains_breaker_closed for s in tl if 18.0 <= s.t_s <= 44.0)
            return [
                ("DG held load continuously during flickering grid", held_dg),
                ("Never chattered breakers between 18 s and 44 s", held_dg),
                ("Returned cleanly after sustained healthy Mains", ctrl.state == AmfState.MAINS_HEALTHY),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-10", "Rapid Mains Chattering / Flickering Grid", "Power Quality",
            "After blackout, grid alternates ON (4 s) / OFF (4 s) for 26 s — below the 10 s stability window.",
            "Stability timer blocks premature return transfer; zero breaker chattering.",
            78.0, hook, check,
        )

    def fs11() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if 1.0 <= t < 19.0:
                ctrl.mains_voltage_v = 0.0
            elif 19.0 <= t < 36.0:
                ctrl.mains_voltage_v = 415.0  # Triggers return -> COOLDOWN
            elif 36.0 <= t < 50.0:
                ctrl.mains_voltage_v = 0.0    # Fails again right inside COOLDOWN!
            else:
                ctrl.mains_voltage_v = 415.0

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            hot_event = any(e.event == "MAINS_LOST_IN_COOLDOWN" for e in ctrl.events)
            return [
                ("Detected second Mains failure inside COOLDOWN", hot_event),
                ("Performed hot re-transfer skipping re-cranking", ctrl.crank_attempt == 1),
                ("Eventually cooled down to MAINS_HEALTHY", ctrl.state == AmfState.MAINS_HEALTHY),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-11", "Second Mains Failure During DG Cooldown", "Transient Edge",
            "Grid restores long enough to enter COOLDOWN, then drops again while DG runs unloaded.",
            "Instant hot-transfer via dead-time back to DG without re-cranking starter motor.",
            85.0, hook, check,
        )

    def fs12() -> FaultScenarioSummary:
        def hook(ctrl: AmfController, t: float) -> None:
            if t >= 1.0:
                ctrl.mains_voltage_v = 0.0
            if t == 19.0:
                ctrl.inject_engine_fault = "LOW_OIL_PRESSURE"
            if t == 21.0:
                ctrl.trigger_estop(True)

        def check(ctrl: AmfController, tl: list[AmfSnapshot]) -> list[tuple[str, bool]]:
            return [
                ("Transferred to DG before fault", any(s.state == AmfState.TRANSFER_TO_DG for s in tl)),
                ("Engine fault tripped DG breaker & stopped engine", not ctrl.dg_running and not ctrl.dg_breaker.physical_closed),
                ("Did NOT auto-close onto dead Mains", not ctrl.mains_breaker.physical_closed),
                ("Latched LOW_OIL_PRESSURE & EMERGENCY_STOP", "LOW_OIL_PRESSURE" in ctrl.active_faults and "EMERGENCY_STOP" in ctrl.active_faults),
                ("Zero interlock violations", ctrl.interlock_violations == 0),
            ]

        return _run_scenario(
            "FS-12", "Critical Engine Fault Under Load + E-Stop", "Engine Fault",
            "While DG supplies factory load on blackout, Low Oil Pressure trips engine and E-Stop latches.",
            "Immediate DG breaker trip & safe shutdown in FAULT_LOCKOUT with both breakers open.",
            25.0, hook, check,
        )

    return {
        "FS-01": fs01,
        "FS-02": fs02,
        "FS-03": fs03,
        "FS-04": fs04,
        "FS-05": fs05,
        "FS-06": fs06,
        "FS-07": fs07,
        "FS-08": fs08,
        "FS-09": fs09,
        "FS-10": fs10,
        "FS-11": fs11,
        "FS-12": fs12,
    }


def run_all_fault_scenarios() -> AllFaultScenariosResponse:
    catalog = get_fault_scenario_catalog()
    results = [fn() for fn in catalog.values()]
    return AllFaultScenariosResponse(
        total_scenarios=len(results),
        passed_scenarios=sum(1 for r in results if r.passed),
        total_interlock_violations=sum(r.interlock_violations for r in results),
        total_blocked_unsafe_commands=sum(r.blocked_unsafe_commands for r in results),
        scenarios=results,
    )
