import React, { useEffect, useState } from 'react';
import type { TransientRequest, TransientResponse, TransientScenarioType } from '../types';
import { OscilloscopeChart } from './OscilloscopeChart';

interface TransientPanelProps {
  req: TransientRequest;
  onChangeReq: (patch: Partial<TransientRequest>) => void;
  sim: TransientResponse | null;
  baseline: TransientResponse | null;
  onPinBaseline: () => void;
  onClearBaseline: () => void;
  loading: boolean;
  error: string | null;
}

export const TransientPanel: React.FC<TransientPanelProps> = ({
  req,
  onChangeReq,
  sim,
  baseline,
  onPinBaseline,
  onClearBaseline,
  loading,
  error,
}) => {
  const [playing, setPlaying] = useState(false);
  const [cursorIdx, setCursorIdx] = useState<number | null>(null);

  useEffect(() => {
    if (!playing || !sim || sim.t.length === 0) return;
    const id = window.setInterval(() => {
      setCursorIdx((prev) => {
        const next = prev === null ? 0 : prev + 5;
        if (next >= sim.t.length - 1) {
          setPlaying(false);
          return sim.t.length - 1;
        }
        return next;
      });
    }, 30);
    return () => window.clearInterval(id);
  }, [playing, sim]);

  const handleTogglePlay = () => {
    if (!sim) return;
    if (playing) {
      setPlaying(false);
    } else {
      if (cursorIdx === null || cursorIdx >= sim.t.length - 2) {
        setCursorIdx(0);
      }
      setPlaying(true);
    }
  };

  const applyPresetTuning = (profile: 'balanced' | 'sluggish' | 'aggressive') => {
    if (profile === 'balanced') {
      onChangeReq({ avr_kp: 14, avr_ki: 10, avr_kd: 1.2, gov_kp: 8.5, gov_ki: 4.5, gov_kd: 0.8 });
    } else if (profile === 'sluggish') {
      onChangeReq({ avr_kp: 3.5, avr_ki: 2.0, avr_kd: 0.3, gov_kp: 2.5, gov_ki: 0.9, gov_kd: 0.2 });
    } else {
      onChangeReq({ avr_kp: 28, avr_ki: 18, avr_kd: 2.4, gov_kp: 16, gov_ki: 9.5, gov_kd: 1.6 });
    }
  };

  const eventMarkers = [
    { time: req.step_time_s, label: req.scenario === 'load_rejection' ? 'Load Reject' : 'Step 1' },
    ...(req.scenario === 'multi_step_start' ? [{ time: req.second_step_time_s, label: 'Step 2' }] : []),
  ];

  const vNominal = req.voltage_v;
  const fNominal = req.frequency_hz;

  return (
    <div>
      <div className="workspace-toolbar">
        <div className="workspace-heading">
          <h2>AVR &amp; Governor Step-Load Transient Simulator</h2>
          <p>
            Coupled RK4 1-axis synchronous alternator + PMG exciter PID AVR + diesel swing equation
            &amp; turbocharger lag checked against ISO 8528-5 Class G2 / G3 limits.
          </p>
        </div>
        <div className="toolbar-actions">
          <button
            id="transient-play-btn"
            type="button"
            className="btn primary"
            onClick={handleTogglePlay}
            disabled={!sim}
          >
            {playing ? 'Pause Playback' : '▶ Animate Trace'}
          </button>
          <button
            id="transient-pin-btn"
            type="button"
            className="btn"
            onClick={onPinBaseline}
            disabled={!sim}
          >
            Pin Baseline Curve
          </button>
          {baseline && (
            <button type="button" className="btn sm" onClick={onClearBaseline}>
              Clear Baseline
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="notice fault" style={{ marginBottom: 14 }}>
          {error}
        </div>
      )}

      {/* KPI Metrics & ISO 8528-5 Envelope Status */}
      {sim && (
        <div className="kpi-strip">
          <div className="kpi-box featured">
            <span className="kpi-label">ISO 8528-5 Compliance</span>
            <span
              className="kpi-value"
              style={{
                color: sim.metrics.g3_pass ? '#5eead4' : sim.metrics.g2_pass ? '#f0b000' : '#fca5a5',
              }}
            >
              {sim.metrics.g3_pass ? 'CLASS G3 PASS' : sim.metrics.g2_pass ? 'CLASS G2 PASS' : 'EXCEEDS G2'}
            </span>
            <span className="kpi-sub">
              {req.droop_pct === 0 ? 'Isochronous (EMCP)' : `${req.droop_pct.toFixed(1)}% Speed Droop`}
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Voltage Dip / Swell</span>
            <span className={`kpi-value ${sim.metrics.volt_dip_pct > 20 ? 'fault' : sim.metrics.volt_dip_pct > 15 ? 'warn' : 'ok'}`}>
              -{sim.metrics.volt_dip_pct.toFixed(1)}% / +{sim.metrics.volt_swell_pct.toFixed(1)}%
            </span>
            <span className="kpi-sub mono">
              Min {sim.metrics.min_volt_v.toFixed(0)} V · Rec {sim.metrics.volt_recovery_time_s.toFixed(2)} s
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Frequency Droop / Peak</span>
            <span className={`kpi-value ${sim.metrics.freq_dip_pct > 10 ? 'fault' : sim.metrics.freq_dip_pct > 7 ? 'warn' : 'ok'}`}>
              -{sim.metrics.freq_dip_pct.toFixed(2)}% / +{sim.metrics.freq_overshoot_pct.toFixed(2)}%
            </span>
            <span className="kpi-sub mono">
              Min {sim.metrics.min_freq_hz.toFixed(2)} Hz · Rec {sim.metrics.freq_recovery_time_s.toFixed(2)} s
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Steady-State Offset</span>
            <span className="kpi-value blue">
              {sim.metrics.steady_state_freq_offset_hz >= 0 ? '+' : ''}
              {sim.metrics.steady_state_freq_offset_hz.toFixed(2)} Hz
            </span>
            <span className="kpi-sub mono">
              Voltage err: {sim.metrics.steady_state_volt_offset_pct >= 0 ? '+' : ''}
              {sim.metrics.steady_state_volt_offset_pct.toFixed(2)}%
            </span>
          </div>
        </div>
      )}

      <div className="grid-transient-main">
        {/* LEFT CONTROL SIDEBAR */}
        <div className="stack">
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">Step-Load Disturbance</h3>
              <span className="panel-meta">{loading ? 'Solving…' : `${req.dg_kva} kVA`}</span>
            </div>
            <div className="panel-body stack" style={{ gap: 12 }}>
              <div className="field">
                <label htmlFor="transient-scenario">Scenario</label>
                <select
                  id="transient-scenario"
                  className="select"
                  value={req.scenario}
                  onChange={(e) => onChangeReq({ scenario: e.target.value as TransientScenarioType })}
                >
                  <option value="step_load">Single Step Load / Motor Start</option>
                  <option value="multi_step_start">Multi-Step Sequential Start</option>
                  <option value="load_rejection">Sudden Load Rejection (Overspeed)</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="tr-base">
                  Base Load (pu) <span className="val">{(req.base_load_pu * 100).toFixed(0)}%</span>
                </label>
                <input
                  id="tr-base"
                  type="range"
                  min={0}
                  max={0.6}
                  step={0.05}
                  className="range-slider"
                  value={req.base_load_pu}
                  onChange={(e) => onChangeReq({ base_load_pu: Number(e.target.value) })}
                />
              </div>

              <div className="field">
                <label htmlFor="tr-step-kw">
                  Step Load kW (pu) <span className="val">{(req.step_load_kw_pu * 100).toFixed(0)}%</span>
                </label>
                <input
                  id="tr-step-kw"
                  type="range"
                  min={0.1}
                  max={0.75}
                  step={0.05}
                  className="range-slider amber"
                  value={req.step_load_kw_pu}
                  onChange={(e) => onChangeReq({ step_load_kw_pu: Number(e.target.value) })}
                />
              </div>

              <div className="field">
                <label htmlFor="tr-step-pf">
                  Step Load PF (0.35 = DOL motor) <span className="val">{req.step_load_pf.toFixed(2)}</span>
                </label>
                <input
                  id="tr-step-pf"
                  type="range"
                  min={0.28}
                  max={1.0}
                  step={0.02}
                  className="range-slider amber"
                  value={req.step_load_pf}
                  onChange={(e) => onChangeReq({ step_load_pf: Number(e.target.value) })}
                />
              </div>

              <div className="field">
                <label htmlFor="tr-alt">
                  Site Altitude <span className="val">{req.altitude_m} m</span>
                </label>
                <input
                  id="tr-alt"
                  type="range"
                  min={0}
                  max={4000}
                  step={100}
                  className="range-slider"
                  value={req.altitude_m}
                  onChange={(e) => onChangeReq({ altitude_m: Number(e.target.value) })}
                />
              </div>

              <div className="field">
                <label>Governor Mode</label>
                <div className="seg-group" style={{ width: '100%' }}>
                  <button
                    type="button"
                    className={`seg-btn ${req.droop_pct === 0 ? 'active' : ''}`}
                    style={{ flex: 1 }}
                    onClick={() => onChangeReq({ droop_pct: 0 })}
                  >
                    Isochronous (0%)
                  </button>
                  <button
                    type="button"
                    className={`seg-btn ${req.droop_pct > 0 ? 'active' : ''}`}
                    style={{ flex: 1 }}
                    onClick={() => onChangeReq({ droop_pct: 4.0 })}
                  >
                    Droop (4%)
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">Closed-Loop PID Tuning</h3>
              <div style={{ display: 'flex', gap: 4 }}>
                <button type="button" className="btn sm" onClick={() => applyPresetTuning('sluggish')}>
                  Soft
                </button>
                <button type="button" className="btn sm" onClick={() => applyPresetTuning('balanced')}>
                  Std
                </button>
                <button type="button" className="btn sm" onClick={() => applyPresetTuning('aggressive')}>
                  Fast
                </button>
              </div>
            </div>
            <div className="panel-body stack" style={{ gap: 10 }}>
              <span className="tag amber" style={{ alignSelf: 'flex-start' }}>
                AVR (EXCITATION) PID
              </span>
              <div className="field">
                <label htmlFor="avr-kp">
                  AVR Kp <span className="val">{req.avr_kp.toFixed(1)}</span>
                </label>
                <input
                  id="avr-kp"
                  type="range"
                  min={1}
                  max={35}
                  step={0.5}
                  className="range-slider amber"
                  value={req.avr_kp}
                  onChange={(e) => onChangeReq({ avr_kp: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="avr-ki">
                  AVR Ki <span className="val">{req.avr_ki.toFixed(1)}</span>
                </label>
                <input
                  id="avr-ki"
                  type="range"
                  min={0}
                  max={25}
                  step={0.5}
                  className="range-slider amber"
                  value={req.avr_ki}
                  onChange={(e) => onChangeReq({ avr_ki: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="avr-kd">
                  AVR Kd <span className="val">{req.avr_kd.toFixed(1)}</span>
                </label>
                <input
                  id="avr-kd"
                  type="range"
                  min={0}
                  max={5}
                  step={0.1}
                  className="range-slider amber"
                  value={req.avr_kd}
                  onChange={(e) => onChangeReq({ avr_kd: Number(e.target.value) })}
                />
              </div>

              <span className="tag blue" style={{ alignSelf: 'flex-start', marginTop: 4 }}>
                GOVERNOR (FUEL RACK) PID
              </span>
              <div className="field">
                <label htmlFor="gov-kp">
                  Gov Kp <span className="val">{req.gov_kp.toFixed(1)}</span>
                </label>
                <input
                  id="gov-kp"
                  type="range"
                  min={1}
                  max={25}
                  step={0.5}
                  className="range-slider"
                  value={req.gov_kp}
                  onChange={(e) => onChangeReq({ gov_kp: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="gov-ki">
                  Gov Ki <span className="val">{req.gov_ki.toFixed(1)}</span>
                </label>
                <input
                  id="gov-ki"
                  type="range"
                  min={0}
                  max={15}
                  step={0.2}
                  className="range-slider"
                  value={req.gov_ki}
                  onChange={(e) => onChangeReq({ gov_ki: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="gov-kd">
                  Gov Kd <span className="val">{req.gov_kd.toFixed(1)}</span>
                </label>
                <input
                  id="gov-kd"
                  type="range"
                  min={0}
                  max={4}
                  step={0.1}
                  className="range-slider"
                  value={req.gov_kd}
                  onChange={(e) => onChangeReq({ gov_kd: Number(e.target.value) })}
                />
              </div>

              <div className="field" style={{ marginTop: 2 }}>
                <label htmlFor="inertia-h">
                  Rotor Inertia H <span className="val">{req.inertia_h_s.toFixed(2)} s</span>
                </label>
                <input
                  id="inertia-h"
                  type="range"
                  min={0.5}
                  max={2.5}
                  step={0.05}
                  className="range-slider"
                  value={req.inertia_h_s}
                  onChange={(e) => onChangeReq({ inertia_h_s: Number(e.target.value) })}
                />
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT OSCILLOSCOPE STACK */}
        {sim && (
          <div className="stack">
            <OscilloscopeChart
              title="AVR Terminal Voltage Response"
              unit="V"
              times={sim.t}
              yMin={Math.min(vNominal * 0.72, Math.floor(sim.metrics.min_volt_v / 10) * 10 - 15)}
              yMax={Math.max(vNominal * 1.16, Math.ceil(sim.metrics.max_volt_v / 10) * 10 + 15)}
              yFormat={(v) => v.toFixed(0)}
              cursorIndex={cursorIdx}
              eventMarkers={eventMarkers}
              thresholds={[
                { value: vNominal, label: `Nominal ${vNominal}V`, color: '#64748b', dashed: true },
                { value: vNominal * 0.85, label: 'G3 -15%', color: '#b45309', dashed: true },
                { value: vNominal * 0.8, label: 'G2 -20%', color: '#b91c1c', dashed: true },
              ]}
              series={[
                ...(baseline
                  ? [
                      {
                        label: 'Baseline Vt',
                        color: '#94a3b8',
                        data: baseline.volt_v,
                        dashed: true,
                        strokeWidth: 1.6,
                      },
                    ]
                  : []),
                {
                  label: 'Vt (RMS L-L)',
                  color: '#c78a00',
                  data: sim.volt_v,
                  strokeWidth: 2.3,
                },
              ]}
            />

            <OscilloscopeChart
              title="Governor Frequency Droop &amp; Recovery"
              unit="Hz"
              times={sim.t}
              yMin={Math.min(fNominal - 4.5, Math.floor(sim.metrics.min_freq_hz) - 0.5)}
              yMax={Math.max(fNominal + 3.0, Math.ceil(sim.metrics.max_freq_hz) + 0.5)}
              yFormat={(v) => v.toFixed(2)}
              cursorIndex={cursorIdx}
              eventMarkers={eventMarkers}
              thresholds={[
                { value: fNominal, label: `${fNominal.toFixed(1)} Hz`, color: '#64748b', dashed: true },
                { value: fNominal * 0.93, label: 'G3 -7%', color: '#b45309', dashed: true },
                { value: fNominal * 0.9, label: 'G2 -10%', color: '#b91c1c', dashed: true },
              ]}
              series={[
                ...(baseline
                  ? [
                      {
                        label: 'Baseline Hz',
                        color: '#94a3b8',
                        data: baseline.freq_hz,
                        dashed: true,
                        strokeWidth: 1.6,
                      },
                    ]
                  : []),
                {
                  label: 'Frequency (Hz)',
                  color: '#1d5b8e',
                  data: sim.freq_hz,
                  strokeWidth: 2.3,
                },
              ]}
            />

            <OscilloscopeChart
              title="Mechanical Power vs Electrical Load &amp; Exciter"
              unit="pu"
              times={sim.t}
              yMin={0}
              yMax={Math.max(1.25, Math.ceil(Math.max(...sim.p_elec_pu, ...sim.p_mech_pu) * 5) / 5 + 0.1)}
              height={175}
              yFormat={(v) => v.toFixed(2)}
              cursorIndex={cursorIdx}
              eventMarkers={eventMarkers}
              series={[
                { label: 'Pe (Load)', color: '#14191e', data: sim.p_elec_pu, strokeWidth: 1.8 },
                { label: 'Pm (Diesel)', color: '#0f7b55', data: sim.p_mech_pu, strokeWidth: 2.1 },
                { label: 'Q (Reactive)', color: '#b45309', data: sim.q_load_pu, dashed: true, strokeWidth: 1.5 },
              ]}
            />

            <div className="notice-list">
              <div className="notice info">
                <strong>Altitude Dynamics:</strong> {sim.altitude_derate_note}
              </div>
              {sim.metrics.iso_notes.map((n, i) => (
                <div key={i} className={`notice ${sim.metrics.g2_pass ? 'ok' : 'warn'}`}>
                  {n}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
