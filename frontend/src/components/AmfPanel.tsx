import React, { useEffect, useState } from 'react';
import {
  fetchAllFaultScenarios,
  getLiveAmf,
  resetLiveAmfSession,
  sendLiveAmfCommand,
  tickLiveAmf,
  updateLiveAmfInputs,
} from '../api';
import type {
  AllFaultScenariosResponse,
  AmfSnapshot,
  AmfState,
  FaultScenarioSummary,
} from '../types';
import { SingleLineDiagram } from './SingleLineDiagram';

interface AmfPanelProps {
  dgModelLabel?: string;
  onReportSuite?: (summary: AllFaultScenariosResponse) => void;
}

const FSM_SEQUENCE: { id: AmfState; code: string; label: string }[] = [
  { id: 'MAINS_HEALTHY', code: 'S0', label: 'Mains Healthy' },
  { id: 'MAINS_FAIL_CONFIRM', code: 'S1', label: 'Fail Debounce' },
  { id: 'CRANK_DELAY', code: 'S2', label: 'Crank Delay' },
  { id: 'DG_WARMUP', code: 'S3', label: 'DG Warm-Up' },
  { id: 'DEAD_TIME_TO_DG', code: 'S4', label: 'Dead Time → DG' },
  { id: 'TRANSFER_TO_DG', code: 'S5', label: 'On DG Supply' },
  { id: 'MAINS_RESTORE_STABLE', code: 'S6', label: 'Mains Stabilize' },
  { id: 'DEAD_TIME_TO_MAINS', code: 'S7', label: 'Dead Time → Grid' },
  { id: 'COOLDOWN', code: 'S8', label: 'DG Cooldown' },
  { id: 'FAULT_LOCKOUT', code: 'FL', label: 'Fault Lockout' },
];

export const AmfPanel: React.FC<AmfPanelProps> = ({ dgModelLabel = 'Cat® DG Set', onReportSuite }) => {
  const [liveSnap, setLiveSnap] = useState<AmfSnapshot | null>(null);
  const [autoRun, setAutoRun] = useState(false);
  const [suite, setSuite] = useState<AllFaultScenariosResponse | null>(null);
  const [suiteLoading, setSuiteLoading] = useState(false);
  const [selectedScenario, setSelectedScenario] = useState<FaultScenarioSummary | null>(null);
  const [replayIdx, setReplayIdx] = useState<number | null>(null);
  const [replaying, setReplaying] = useState(false);
  const [mainsWeld, setMainsWeld] = useState(false);
  const [dgWeld, setDgWeld] = useState(false);
  const [failToStart, setFailToStart] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Initial load of live AMF + run the 12-scenario matrix automatically on mount so badge is populated!
  useEffect(() => {
    void getLiveAmf()
      .then(setLiveSnap)
      .catch((err) => setError(String(err)));
    void runSuite();
  }, []);

  // Auto-tick loop for live operator mode
  useEffect(() => {
    if (!autoRun || selectedScenario) return;
    const id = window.setInterval(() => {
      void tickLiveAmf(0.5, 1)
        .then(setLiveSnap)
        .catch((err) => {
          setError(String(err));
          setAutoRun(false);
        });
    }, 350);
    return () => window.clearInterval(id);
  }, [autoRun, selectedScenario]);

  // Replay animation loop when inspecting a fault scenario timeline
  useEffect(() => {
    if (!replaying || !selectedScenario) return;
    const len = selectedScenario.timeline.length;
    if (len === 0) return;
    const id = window.setInterval(() => {
      setReplayIdx((prev) => {
        const next = prev === null ? 0 : prev + 1;
        if (next >= len - 1) {
          setReplaying(false);
          return len - 1;
        }
        return next;
      });
    }, 280);
    return () => window.clearInterval(id);
  }, [replaying, selectedScenario]);

  const runSuite = async () => {
    setSuiteLoading(true);
    setError(null);
    try {
      const res = await fetchAllFaultScenarios();
      setSuite(res);
      onReportSuite?.(res);
    } catch (err) {
      setError(String(err));
    } finally {
      setSuiteLoading(false);
    }
  };

  const applyInput = async (patch: Parameters<typeof updateLiveAmfInputs>[0]) => {
    setSelectedScenario(null);
    setReplaying(false);
    setReplayIdx(null);
    try {
      const snap = await updateLiveAmfInputs(patch);
      setLiveSnap(snap);
    } catch (err) {
      setError(String(err));
    }
  };

  const fireCmd = async (action: Parameters<typeof sendLiveAmfCommand>[0]) => {
    setSelectedScenario(null);
    setReplaying(false);
    setReplayIdx(null);
    try {
      const snap = await sendLiveAmfCommand(action);
      setLiveSnap(snap);
      if (action === 'RESET') {
        setMainsWeld(false);
        setDgWeld(false);
        setFailToStart(false);
      }
    } catch (err) {
      setError(String(err));
    }
  };

  const handleResetSession = async () => {
    setAutoRun(false);
    setSelectedScenario(null);
    setReplaying(false);
    setReplayIdx(null);
    setMainsWeld(false);
    setDgWeld(false);
    setFailToStart(false);
    try {
      const snap = await resetLiveAmfSession();
      setLiveSnap(snap);
    } catch (err) {
      setError(String(err));
    }
  };

  const activeSnap: AmfSnapshot | null =
    selectedScenario && replayIdx !== null
      ? selectedScenario.timeline[replayIdx] ?? selectedScenario.timeline[0]
      : liveSnap;

  const activeEvents = selectedScenario ? selectedScenario.events : liveSnap?.events ?? [];

  return (
    <div>
      <div className="workspace-toolbar">
        <div className="workspace-heading">
          <h2>AMF Changeover Logic &amp; Safety Interlock Verifier</h2>
          <p>
            Break-Before-Make finite-state machine with 52a/52b auxiliary cross-wiring, mechanical
            walking-beam interlock, weld detection, and 12 automated fault scenarios.
          </p>
        </div>
        <div className="toolbar-actions">
          {selectedScenario ? (
            <button
              type="button"
              className="btn"
              onClick={() => {
                setSelectedScenario(null);
                setReplaying(false);
                setReplayIdx(null);
              }}
            >
              ← Return to Live Console
            </button>
          ) : (
            <>
              <button
                id="amf-autorun-btn"
                type="button"
                className={`btn ${autoRun ? 'amber' : 'primary'}`}
                onClick={() => setAutoRun((v) => !v)}
              >
                {autoRun ? 'Pause Live Clock' : '▶ Run Live AMF Clock'}
              </button>
              <button
                id="amf-step-btn"
                type="button"
                className="btn"
                onClick={() => void tickLiveAmf(0.5, 2).then(setLiveSnap)}
              >
                Step +1.0 s
              </button>
              <button type="button" className="btn" onClick={() => void handleResetSession()}>
                Reset Live
              </button>
            </>
          )}
          <button
            id="run-all-faults-btn"
            type="button"
            className="btn blue"
            onClick={() => void runSuite()}
            disabled={suiteLoading}
          >
            {suiteLoading ? 'Running 12 Scenarios…' : 'Verify All 12 Fault Scenarios'}
          </button>
        </div>
      </div>

      {error && (
        <div className="notice fault" style={{ marginBottom: 14 }}>
          {error}
        </div>
      )}

      {/* Suite Summary KPI Strip */}
      {suite && (
        <div className="kpi-strip">
          <div className="kpi-box featured">
            <span className="kpi-label">Fault Suite Verification</span>
            <span className="kpi-value" style={{ color: suite.passed_scenarios === 12 ? '#5eead4' : '#fca5a5' }}>
              {suite.passed_scenarios} / {suite.total_scenarios} PASS
            </span>
            <span className="kpi-sub">Deterministic pytest-backed scenarios</span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Interlock Violations</span>
            <span className={`kpi-value ${suite.total_interlock_violations === 0 ? 'ok' : 'fault'}`}>
              {suite.total_interlock_violations}
            </span>
            <span className="kpi-sub">Mutual exclusion Q1 ∧ Q2 = FALSE</span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Unsafe Cmds Blocked</span>
            <span className="kpi-value blue">{suite.total_blocked_unsafe_commands}</span>
            <span className="kpi-sub">Dual-close, overrides &amp; welds caught</span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Active Console Time</span>
            <span className="kpi-value">{activeSnap ? `${activeSnap.t_s.toFixed(1)} s` : '—'}</span>
            <span className="kpi-sub mono">
              {selectedScenario ? `Replaying ${selectedScenario.id}` : 'Interactive Live Session'}
            </span>
          </div>
        </div>
      )}

      {/* FSM Progression Strip */}
      {activeSnap && (
        <div className="panel" style={{ marginBottom: 16 }}>
          <div className="panel-header">
            <h3 className="panel-title">
              Finite-State Machine Progression
              {selectedScenario && <span className="tag blue">{selectedScenario.id} REPLAY</span>}
            </h3>
            <span className="panel-meta">
              State: <strong>{activeSnap.state}</strong>
              {activeSnap.state_target_s > 0
                ? ` · ${activeSnap.state_timer_s.toFixed(1)} / ${activeSnap.state_target_s.toFixed(1)} s`
                : ''}
            </span>
          </div>
          <div className="panel-body tight">
            <div className="fsm-strip">
              {FSM_SEQUENCE.map((s) => {
                const isActive = activeSnap.state === s.id;
                const pct =
                  isActive && activeSnap.state_target_s > 0
                    ? Math.min(100, (activeSnap.state_timer_s / activeSnap.state_target_s) * 100)
                    : 0;
                return (
                  <div
                    key={s.id}
                    className={`fsm-node ${isActive ? 'active' : ''} ${s.id === 'FAULT_LOCKOUT' ? 'lockout' : ''}`}
                  >
                    <span className="fsm-node-code">{s.code}</span>
                    <span className="fsm-node-label">{s.label}</span>
                    {isActive && activeSnap.state_target_s > 0 && (
                      <div className="timer-bar">
                        <div className="timer-bar-fill" style={{ width: `${pct}%` }} />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* Top Row: Single-Line Diagram + Operator Control / Scenario Inspector */}
      <div className="grid-amf-top" style={{ marginBottom: 16 }}>
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">Interactive Mimic-Bus Single-Line Diagram</h3>
            {selectedScenario && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <button
                  type="button"
                  className="btn sm primary"
                  onClick={() => {
                    if (replayIdx !== null && replayIdx >= selectedScenario.timeline.length - 1) {
                      setReplayIdx(0);
                    }
                    setReplaying((v) => !v);
                  }}
                >
                  {replaying ? 'Pause Replay' : '▶ Replay'}
                </button>
                <input
                  type="range"
                  aria-label="Scenario timeline scrubber"
                  min={0}
                  max={Math.max(0, selectedScenario.timeline.length - 1)}
                  value={replayIdx ?? 0}
                  onChange={(e) => {
                    setReplaying(false);
                    setReplayIdx(Number(e.target.value));
                  }}
                  style={{ width: 120, accentColor: 'var(--mains-blue)' }}
                />
              </div>
            )}
          </div>
          <div className="panel-body tight">
            {activeSnap && <SingleLineDiagram snap={activeSnap} dgModelLabel={dgModelLabel} />}
            {activeSnap && activeSnap.active_faults.length > 0 && (
              <div className="notice fault" style={{ marginTop: 10 }}>
                <strong>Active Latched Faults:</strong> {activeSnap.active_faults.join(', ')}
              </div>
            )}
          </div>
        </div>

        {/* Right Panel: Live EMCP Operator Controls OR Selected Scenario Assertions */}
        {selectedScenario ? (
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">{selectedScenario.id} Verification Report</h3>
              <span className={`tag ${selectedScenario.passed ? 'ok' : 'fault'}`}>
                {selectedScenario.assertions_passed}/{selectedScenario.assertions_total} PASS
              </span>
            </div>
            <div className="panel-body stack" style={{ gap: 10 }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 3 }}>
                  {selectedScenario.name}
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                  {selectedScenario.description}
                </div>
              </div>
              <div className="notice info">
                <strong>Expected:</strong> {selectedScenario.expected_outcome}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                {selectedScenario.details.map((d, i) => (
                  <div
                    key={i}
                    className="mono"
                    style={{
                      fontSize: 11.2,
                      padding: '5px 8px',
                      borderRadius: 3,
                      background: d.startsWith('PASS') ? 'var(--ok-green-soft)' : 'var(--fault-red-soft)',
                      color: d.startsWith('PASS') ? 'var(--ok-green)' : 'var(--fault-red)',
                      border: `1px solid ${d.startsWith('PASS') ? 'var(--ok-green-line)' : 'var(--fault-red-line)'}`,
                    }}
                  >
                    {d}
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">Operator Fault &amp; Interlock Panel</h3>
              <span className="tag neutral">LIVE</span>
            </div>
            <div className="panel-body stack" style={{ gap: 12 }}>
              <div>
                <div className="kpi-label" style={{ marginBottom: 6 }}>
                  1. Utility Grid Conditions
                </div>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <button
                    id="cut-mains-btn"
                    type="button"
                    className="btn sm danger-outline"
                    onClick={() => void applyInput({ mains_voltage_v: 0, mains_freq_hz: 0 })}
                  >
                    Blackout (0 V)
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() => void applyInput({ mains_voltage_v: 330, mains_freq_hz: 49.5 })}
                  >
                    Brownout (330 V)
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() => void applyInput({ mains_phase_ok: false })}
                  >
                    Phase Loss
                  </button>
                  <button
                    id="restore-mains-btn"
                    type="button"
                    className="btn sm ok-outline"
                    onClick={() => void applyInput({ mains_voltage_v: 415, mains_freq_hz: 50, mains_phase_ok: true })}
                  >
                    Restore 415V/50Hz
                  </button>
                </div>
              </div>

              <div>
                <div className="kpi-label" style={{ marginBottom: 6 }}>
                  2. Interlock Attack Injection (Proves Safety)
                </div>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <button
                    id="inject-dual-close-btn"
                    type="button"
                    className="btn sm danger-outline"
                    onClick={() => void fireCmd('DUAL_CLOSE')}
                  >
                    Inject DUAL_CLOSE
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() => void fireCmd('CLOSE_DG')}
                  >
                    Force Close Q2 (DG)
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() => void fireCmd('CLOSE_MAINS')}
                  >
                    Force Close Q1 (Mains)
                  </button>
                </div>
              </div>

              <div>
                <div className="kpi-label" style={{ marginBottom: 6 }}>
                  3. Hardware &amp; Engine Fault Latches
                </div>
                <div className="two-col" style={{ gap: 6 }}>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={mainsWeld}
                      onChange={(e) => {
                        setMainsWeld(e.target.checked);
                        void applyInput({ mains_welded_closed: e.target.checked });
                      }}
                    />
                    Weld Mains ACB
                  </label>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={dgWeld}
                      onChange={(e) => {
                        setDgWeld(e.target.checked);
                        void applyInput({ dg_welded_closed: e.target.checked });
                      }}
                    />
                    Weld DG ACB
                  </label>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={failToStart}
                      onChange={(e) => {
                        setFailToStart(e.target.checked);
                        void applyInput({ inject_fail_to_start: e.target.checked });
                      }}
                    />
                    DG Fail-to-Start
                  </label>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() => void applyInput({ inject_engine_fault: 'LOW_OIL_PRESSURE' })}
                  >
                    Trip Low Oil
                  </button>
                </div>
              </div>

              <div style={{ display: 'flex', gap: 8, paddingTop: 4 }}>
                <button
                  id="estop-btn"
                  type="button"
                  className="btn danger"
                  style={{ flex: 1 }}
                  onClick={() => void fireCmd('ESTOP')}
                >
                  E-STOP
                </button>
                <button
                  id="reset-faults-btn"
                  type="button"
                  className="btn primary"
                  style={{ flex: 1 }}
                  onClick={() => void fireCmd('RESET')}
                >
                  Reset Faults
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Bottom: 12 Fault Scenarios Matrix + Sequence Event Log */}
      <div className="grid-amf-top">
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">12 Automated Fault Verification Matrix</h3>
            <span className="panel-meta">Click any row to inspect &amp; replay on SLD</span>
          </div>
          <div className="panel-body flush">
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Fault Scenario</th>
                    <th>Category</th>
                    <th className="num">Blocked</th>
                    <th className="num">Viol.</th>
                    <th>Result</th>
                  </tr>
                </thead>
                <tbody>
                  {suite?.scenarios.map((sc) => {
                    const isSel = selectedScenario?.id === sc.id;
                    return (
                      <tr
                        key={sc.id}
                        className={isSel ? 'selected' : ''}
                        style={{ cursor: 'pointer' }}
                        onClick={() => {
                          setAutoRun(false);
                          setSelectedScenario(sc);
                          setReplayIdx(0);
                          setReplaying(true);
                        }}
                      >
                        <td className="mono" style={{ fontWeight: 700 }}>
                          {sc.id}
                        </td>
                        <td style={{ fontWeight: 500 }}>{sc.name}</td>
                        <td>
                          <span className="tag neutral">{sc.category}</span>
                        </td>
                        <td className="num">{sc.blocked_unsafe_commands}</td>
                        <td className="num" style={{ color: sc.interlock_violations === 0 ? 'var(--ok-green)' : 'var(--fault-red)', fontWeight: 700 }}>
                          {sc.interlock_violations}
                        </td>
                        <td>
                          <span className={`tag ${sc.passed ? 'ok' : 'fault'}`}>
                            {sc.passed ? 'PASS' : 'FAIL'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">Switchgear Sequence &amp; Interlock Log</h3>
            <span className="panel-meta">{activeEvents.length} entries</span>
          </div>
          <div className="panel-body flush">
            <div className="event-log">
              {activeEvents.length === 0 ? (
                <div style={{ padding: 14, color: 'var(--text-muted)' }}>
                  No events logged yet. Run the live AMF clock, inject a fault, or click a scenario row.
                </div>
              ) : (
                [...activeEvents].reverse().map((ev, idx) => (
                  <div key={`${ev.t_s}-${idx}`} className={`event-item ${ev.severity}`}>
                    <span className="event-time">{ev.t_s.toFixed(1)}s</span>
                    <span
                      className={`tag ${
                        ev.severity === 'fault'
                          ? 'fault'
                          : ev.severity === 'interlock' || ev.severity === 'warn'
                            ? 'warn'
                            : 'blue'
                      }`}
                      style={{ justifyContent: 'center' }}
                    >
                      {ev.severity.toUpperCase()}
                    </span>
                    <div className="event-msg">
                      <strong>{ev.event}</strong>
                      {ev.detail}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
