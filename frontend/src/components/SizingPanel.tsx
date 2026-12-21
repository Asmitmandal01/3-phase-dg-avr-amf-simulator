import React from 'react';
import type {
  CableMaterial,
  DutyType,
  LayingMethod,
  LoadCategory,
  LoadItem,
  SiteParameters,
  SitePreset,
  SizingResponse,
  StarterType,
} from '../types';
import { PowerTriangle } from './PowerTriangle';

interface SizingPanelProps {
  presets: SitePreset[];
  selectedPresetId: string;
  onSelectPreset: (id: string) => void;
  site: SiteParameters;
  onChangeSite: (patch: Partial<SiteParameters>) => void;
  loads: LoadItem[];
  onChangeLoads: (next: LoadItem[]) => void;
  result: SizingResponse | null;
  loading: boolean;
  error: string | null;
  onSendToTransient: () => void;
}

const STARTER_LABELS: Record<StarterType, string> = {
  none: 'Static / None',
  dol: 'DOL (6×)',
  star_delta: 'Star-Delta (2×)',
  soft_starter: 'Soft Starter (3×)',
  vfd: 'VFD (1.15×)',
};

const CATEGORY_LABELS: Record<LoadCategory, string> = {
  motor: '3Φ Motor',
  hvac: 'HVAC / Chiller',
  lighting: 'Lighting',
  resistive: 'Resistive',
  ups: 'UPS / IT',
};

export const SizingPanel: React.FC<SizingPanelProps> = ({
  presets,
  selectedPresetId,
  onSelectPreset,
  site,
  onChangeSite,
  loads,
  onChangeLoads,
  result,
  loading,
  error,
  onSendToTransient,
}) => {
  const updateLoad = (idx: number, patch: Partial<LoadItem>) => {
    const next = loads.map((item, i) => (i === idx ? { ...item, ...patch } : item));
    onChangeLoads(next);
  };

  const addLoad = () => {
    const id = `l_${Date.now().toString(36)}`;
    onChangeLoads([
      ...loads,
      {
        id,
        name: 'Auxiliary Process Motor',
        category: 'motor',
        rated_kw: 30,
        quantity: 1,
        efficiency: 0.91,
        power_factor: 0.84,
        starter_type: 'star_delta',
        dol_multiplier: 6.0,
        diversity: 0.9,
        is_essential: true,
      },
    ]);
  };

  const removeLoad = (idx: number) => {
    if (loads.length <= 1) return;
    onChangeLoads(loads.filter((_, i) => i !== idx));
  };

  const breakdownMap = new Map(result?.load_breakdown.map((b) => [b.id, b]) ?? []);

  return (
    <div>
      <div className="workspace-toolbar">
        <div className="workspace-heading">
          <h2>Load Schedule, Derating &amp; Cat® DG Sizing</h2>
          <p>
            Vector kW/kVAR/kVA aggregation, DOL vs Star-Delta starting dip, ISO 8528-1 North India
            high-altitude derating, IS 7098 XLPE cable &amp; IS/IEC 60947-2 switchgear.
          </p>
        </div>
        <div className="toolbar-actions">
          <select
            id="site-preset-select"
            aria-label="Select site preset"
            className="select"
            style={{ width: 270 }}
            value={selectedPresetId}
            onChange={(e) => onSelectPreset(e.target.value)}
          >
            {presets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
          <button
            id="send-to-transient-btn"
            type="button"
            className="btn amber"
            onClick={onSendToTransient}
            disabled={!result}
          >
            Simulate in AVR/Governor →
          </button>
        </div>
      </div>

      {error && (
        <div className="notice fault" style={{ marginBottom: 14 }}>
          {error}
        </div>
      )}

      {/* Top KPI Summary Strip */}
      {result && (
        <div className="kpi-strip">
          <div className="kpi-box featured">
            <span className="kpi-label">Recommended DG</span>
            <span className="kpi-value">{result.recommended_dg.model}</span>
            <span className="kpi-sub mono">
              {result.recommended_dg.iso_rated_kva_for_duty.toFixed(0)} kVA ISO ({site.duty_type}) ·{' '}
              {result.recommended_dg.series}
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Total Running Load</span>
            <span className="kpi-value">
              {result.total_running_kva.toFixed(1)} <small style={{ fontSize: 12 }}>kVA</small>
            </span>
            <span className="kpi-sub mono">
              {result.total_running_kw.toFixed(1)} kW · {result.full_load_current_a.toFixed(0)} A
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">System Power Factor</span>
            <span className={`kpi-value ${result.system_power_factor < 0.8 ? 'warn' : 'ok'}`}>
              {result.system_power_factor.toFixed(3)}
            </span>
            <span className="kpi-sub">
              Lagging · {result.total_running_kvar.toFixed(0)} kVAR
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Site Derating Factor</span>
            <span
              className={`kpi-value ${
                result.derating.total_loss_pct >= 15
                  ? 'fault'
                  : result.derating.total_loss_pct >= 8
                    ? 'warn'
                    : 'blue'
              }`}
            >
              {(result.derating.combined_factor * 100).toFixed(1)}%
            </span>
            <span className="kpi-sub mono">
              -{result.derating.total_loss_pct.toFixed(1)}% ({result.recommended_dg.site_derated_kva.toFixed(0)} kVA @ site)
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">Motor Start Dip</span>
            <span className={`kpi-value ${result.recommended_dg.dip_within_limit ? 'ok' : 'fault'}`}>
              {result.recommended_dg.voltage_dip_on_start_pct.toFixed(1)}%
            </span>
            <span className="kpi-sub mono">
              Limit ≤ {site.max_voltage_dip_pct}% · SkVA {result.largest_starting_kva_single.toFixed(0)}
            </span>
          </div>
          <div className="kpi-box">
            <span className="kpi-label">DG Feeder Breaker</span>
            <span className="kpi-value">
              {result.dg_breaker.frame_rating_a} A
            </span>
            <span className="kpi-sub mono">
              {result.dg_breaker.device_type} · 4P · Icu {result.dg_breaker.recommended_icu_ka} kA
            </span>
          </div>
        </div>
      )}

      <div className="grid-sizing-main">
        {/* LEFT COLUMN: Site Parameters + Load Schedule Table */}
        <div className="stack">
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">Site Conditions &amp; ISO 8528-1 Derating</h3>
              <span className="panel-meta">
                {loading ? 'Recalculating…' : result?.derating.basis_note}
              </span>
            </div>
            <div className="panel-body">
              <div className="three-col" style={{ marginBottom: 14 }}>
                <div className="field">
                  <label htmlFor="site-voltage">Line Voltage (V)</label>
                  <select
                    id="site-voltage"
                    className="select"
                    value={site.voltage_v}
                    onChange={(e) => onChangeSite({ voltage_v: Number(e.target.value) })}
                  >
                    <option value={400}>400 V (IEC)</option>
                    <option value={415}>415 V (IS 12360 India)</option>
                    <option value={440}>440 V (Industrial)</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="site-duty">Rating Duty</label>
                  <select
                    id="site-duty"
                    className="select"
                    value={site.duty_type}
                    onChange={(e) => onChangeSite({ duty_type: e.target.value as DutyType })}
                  >
                    <option value="PRP">Prime Power (PRP)</option>
                    <option value="ESP">Standby Power (ESP)</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="site-headroom">
                    Headroom Margin <span className="val">{site.headroom_pct}%</span>
                  </label>
                  <input
                    id="site-headroom"
                    type="range"
                    min={0}
                    max={50}
                    step={5}
                    className="range-slider"
                    value={site.headroom_pct}
                    onChange={(e) => onChangeSite({ headroom_pct: Number(e.target.value) })}
                  />
                </div>
              </div>

              <div className="two-col" style={{ marginBottom: 14 }}>
                <div className="field">
                  <label htmlFor="site-altitude">
                    Site Altitude (m ASL) <span className="val">{site.altitude_m} m</span>
                  </label>
                  <input
                    id="site-altitude"
                    type="range"
                    min={0}
                    max={4500}
                    step={50}
                    className="range-slider amber"
                    value={site.altitude_m}
                    onChange={(e) => onChangeSite({ altitude_m: Number(e.target.value) })}
                  />
                  <div className="alt-marks">
                    <span>0m Sea</span>
                    <span>220m Noida</span>
                    <span>2200m Shimla</span>
                    <span>3500m Leh</span>
                    <span>4500m</span>
                  </div>
                </div>
                <div className="field">
                  <label htmlFor="site-temp">
                    Ambient Air Temp (°C) <span className="val">{site.ambient_temp_c} °C</span>
                  </label>
                  <input
                    id="site-temp"
                    type="range"
                    min={0}
                    max={55}
                    step={1}
                    className="range-slider amber"
                    value={site.ambient_temp_c}
                    onChange={(e) => onChangeSite({ ambient_temp_c: Number(e.target.value) })}
                  />
                  <div className="alt-marks">
                    <span>0°C</span>
                    <span>25°C ISO</span>
                    <span>40°C Tropical</span>
                    <span>55°C</span>
                  </div>
                </div>
              </div>

              <div className="three-col" style={{ marginBottom: 12 }}>
                <div className="field">
                  <label htmlFor="cable-mat">Cable Conductor</label>
                  <select
                    id="cable-mat"
                    className="select"
                    value={site.cable_material}
                    onChange={(e) => onChangeSite({ cable_material: e.target.value as CableMaterial })}
                  >
                    <option value="aluminium">Aluminium XLPE</option>
                    <option value="copper">Copper XLPE</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="cable-lay">Laying Method</label>
                  <select
                    id="cable-lay"
                    className="select"
                    value={site.laying_method}
                    onChange={(e) => onChangeSite({ laying_method: e.target.value as LayingMethod })}
                  >
                    <option value="air">Free Air (1.00)</option>
                    <option value="tray">Cable Tray (0.85)</option>
                    <option value="buried">Direct Buried (0.80)</option>
                    <option value="duct">Conduit / Duct (0.72)</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="cable-len">
                    Cable Run Length <span className="val">{site.cable_length_m} m</span>
                  </label>
                  <input
                    id="cable-len"
                    type="range"
                    min={5}
                    max={250}
                    step={5}
                    className="range-slider"
                    value={site.cable_length_m}
                    onChange={(e) => onChangeSite({ cable_length_m: Number(e.target.value) })}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', gap: 18, flexWrap: 'wrap', paddingTop: 4 }}>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={site.turbocharged}
                    onChange={(e) => onChangeSite({ turbocharged: e.target.checked })}
                  />
                  Turbocharged engine (1000 m alt ref)
                </label>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={site.tropical_base_40c}
                    onChange={(e) => onChangeSite({ tropical_base_40c: e.target.checked })}
                  />
                  40 °C tropicalized radiator base
                </label>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginLeft: 'auto' }}>
                  <span style={{ fontSize: 11.5, fontWeight: 600, color: 'var(--text-secondary)' }}>
                    Max Dip ΔV:
                  </span>
                  <select
                    id="max-dip-select"
                    className="select compact"
                    style={{ width: 124 }}
                    value={site.max_voltage_dip_pct}
                    onChange={(e) => onChangeSite({ max_voltage_dip_pct: Number(e.target.value) })}
                  >
                    <option value={10}>≤ 10%</option>
                    <option value={12}>≤ 12%</option>
                    <option value={15}>≤ 15% (G3)</option>
                    <option value={20}>≤ 20% (G2)</option>
                  </select>
                </div>
              </div>
            </div>
          </div>

          {/* Interactive Load Schedule Table */}
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">Factory Connected Load Schedule</h3>
              <button id="add-load-btn" type="button" className="btn sm primary" onClick={addLoad}>
                + Add Load
              </button>
            </div>
            <div className="panel-body flush">
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th style={{ minWidth: 165 }}>Load Description</th>
                      <th style={{ minWidth: 112 }}>Type</th>
                      <th className="num" style={{ minWidth: 68 }}>kW</th>
                      <th className="num" style={{ minWidth: 52 }}>Qty</th>
                      <th className="num" style={{ minWidth: 66 }}>PF</th>
                      <th style={{ minWidth: 132 }}>Starter</th>
                      <th className="num" style={{ minWidth: 62 }}>Div.</th>
                      <th className="num" style={{ minWidth: 66 }}>Run kVA</th>
                      <th className="num" style={{ minWidth: 66 }}>Start kVA</th>
                      <th style={{ width: 32 }}></th>
                    </tr>
                  </thead>
                  <tbody>
                    {loads.map((load, idx) => {
                      const bd = breakdownMap.get(load.id);
                      const isMotorLike = load.category === 'motor' || load.category === 'hvac';
                      return (
                        <tr key={load.id}>
                          <td>
                            <input
                              type="text"
                              aria-label={`Load name ${idx + 1}`}
                              className="input compact"
                              value={load.name}
                              onChange={(e) => updateLoad(idx, { name: e.target.value })}
                            />
                          </td>
                          <td>
                            <select
                              aria-label={`Load type ${idx + 1}`}
                              className="select compact"
                              style={{ width: 108 }}
                              value={load.category}
                              onChange={(e) => {
                                const cat = e.target.value as LoadCategory;
                                updateLoad(idx, {
                                  category: cat,
                                  starter_type:
                                    cat === 'motor' || cat === 'hvac'
                                      ? load.starter_type === 'none'
                                        ? 'star_delta'
                                        : load.starter_type
                                      : 'none',
                                  power_factor: cat === 'resistive' ? 1.0 : cat === 'ups' ? 0.96 : load.power_factor,
                                  efficiency: cat === 'resistive' || cat === 'lighting' ? 1.0 : load.efficiency,
                                });
                              }}
                            >
                              {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              type="number"
                              aria-label={`Rated kW ${idx + 1}`}
                              className="input compact mono"
                              min={1}
                              max={2000}
                              step={1}
                              value={load.rated_kw}
                              onChange={(e) => updateLoad(idx, { rated_kw: Math.max(0.5, Number(e.target.value) || 0) })}
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              aria-label={`Quantity ${idx + 1}`}
                              className="input compact mono"
                              min={1}
                              max={50}
                              step={1}
                              value={load.quantity}
                              onChange={(e) => updateLoad(idx, { quantity: Math.max(1, Math.round(Number(e.target.value) || 1)) })}
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              aria-label={`Power factor ${idx + 1}`}
                              className="input compact mono"
                              min={0.5}
                              max={1.0}
                              step={0.01}
                              value={load.power_factor}
                              onChange={(e) =>
                                updateLoad(idx, { power_factor: Math.min(1, Math.max(0.4, Number(e.target.value) || 0.8)) })
                              }
                            />
                          </td>
                          <td>
                            <select
                              aria-label={`Starter type ${idx + 1}`}
                              className="select compact"
                              disabled={!isMotorLike}
                              value={isMotorLike ? load.starter_type : 'none'}
                              onChange={(e) => updateLoad(idx, { starter_type: e.target.value as StarterType })}
                            >
                              {Object.entries(STARTER_LABELS).map(([k, v]) => (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              type="number"
                              aria-label={`Diversity factor ${idx + 1}`}
                              className="input compact mono"
                              min={0.1}
                              max={1.0}
                              step={0.05}
                              value={load.diversity}
                              onChange={(e) =>
                                updateLoad(idx, { diversity: Math.min(1, Math.max(0.1, Number(e.target.value) || 1)) })
                              }
                            />
                          </td>
                          <td className="num">{bd ? bd.running_kva.toFixed(1) : '—'}</td>
                          <td className="num" style={{ color: bd && bd.starting_kva_single > 200 ? 'var(--warn-ochre)' : undefined, fontWeight: bd && bd.starting_kva_single > 200 ? 600 : 400 }}>
                            {bd ? bd.starting_kva_single.toFixed(0) : '—'}
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn icon-only"
                              title="Remove load"
                              aria-label={`Remove ${load.name}`}
                              disabled={loads.length <= 1}
                              onClick={() => removeLoad(idx)}
                            >
                              ×
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: Sizing Recommendation, Power Triangle, Cable & Breaker Schedule */}
        {result && (
          <div className="stack">
            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">Power Triangle &amp; APFC Advisory</h3>
                <span className={`tag ${result.system_power_factor >= 0.9 ? 'ok' : 'warn'}`}>
                  PF {result.system_power_factor.toFixed(3)} LAG
                </span>
              </div>
              <div className="panel-body">
                <PowerTriangle
                  kw={result.total_running_kw}
                  kvar={result.total_running_kvar}
                  kva={result.total_running_kva}
                  pf={result.system_power_factor}
                  targetPf={site.target_apfc_pf}
                  apfcKvar={result.apfc_required_kvar}
                />
                <div className="notice info" style={{ marginTop: 10 }}>
                  {result.apfc_advisory}
                </div>
              </div>
            </div>

            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">Recommended Cat® Genset Selection</h3>
                <span className="tag amber">{site.duty_type} DUTY</span>
              </div>
              <div className="panel-body">
                <dl className="spec-list">
                  <div className="spec-row">
                    <dt>Selected Frame (Representative)</dt>
                    <dd>{result.recommended_dg.model}</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Governing Criterion</dt>
                    <dd style={{ fontSize: 11.5 }}>{result.governing_criterion}</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Site-Derated Capacity</dt>
                    <dd>
                      {result.recommended_dg.site_derated_kva.toFixed(1)} kVA (
                      {result.recommended_dg.site_derated_kw.toFixed(0)} kW)
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>Steady-State Site Loading</dt>
                    <dd>{result.recommended_dg.loading_pct_at_site.toFixed(1)}%</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Largest Starting Step</dt>
                    <dd style={{ fontSize: 11 }}>{result.largest_starting_load_name}</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Alternator Xd″ / Xd′ / H</dt>
                    <dd>
                      {result.recommended_dg.xd_subtransient_pu} / {result.recommended_dg.xd_transient_pu} pu ·{' '}
                      {result.recommended_dg.inertia_h_s} s
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>Est. Fuel Burn (75% / 100%)</dt>
                    <dd>
                      {result.recommended_dg.fuel_lph_75} / {result.recommended_dg.fuel_lph_100} L/hr
                    </dd>
                  </div>
                  {result.next_larger_dg && (
                    <div className="spec-row">
                      <dt>Next Frame Up (Expansion)</dt>
                      <dd style={{ color: 'var(--text-secondary)' }}>
                        {result.next_larger_dg.model} ({result.next_larger_dg.iso_rated_kva_for_duty} kVA)
                      </dd>
                    </div>
                  )}
                </dl>
              </div>
            </div>

            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">Cable &amp; Switchgear Schedule</h3>
                <span className="panel-meta">IS 7098 · IEC 60947-2</span>
              </div>
              <div className="panel-body">
                <dl className="spec-list">
                  <div className="spec-row">
                    <dt>DG-to-AMF Power Cable</dt>
                    <dd style={{ fontSize: 11.5 }}>{result.dg_cable.designation}</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Derated Ampacity / Design I</dt>
                    <dd>
                      {result.dg_cable.derated_ampacity_total_a.toFixed(0)} A /{' '}
                      {result.dg_cable.design_current_a.toFixed(0)} A
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>3Φ Voltage Drop ({site.cable_length_m} m)</dt>
                    <dd style={{ color: result.dg_cable.vdrop_ok ? 'var(--ok-green)' : 'var(--fault-red)' }}>
                      {result.dg_cable.voltage_drop_v.toFixed(2)} V ({result.dg_cable.voltage_drop_pct.toFixed(2)}%)
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>DG Output Breaker (AMF)</dt>
                    <dd>
                      {result.dg_breaker.frame_rating_a} A {result.dg_breaker.device_type} · 4P ·{' '}
                      {result.dg_breaker.recommended_icu_ka} kA
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>Est. Subtransient Fault Isc</dt>
                    <dd>{result.dg_breaker.estimated_fault_ka.toFixed(1)} kA</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Essential Load Feeder</dt>
                    <dd>
                      {result.load_feeder_breaker.frame_rating_a} A {result.load_feeder_breaker.device_type} ·{' '}
                      {result.load_feeder_breaker.recommended_icu_ka} kA
                    </dd>
                  </div>
                </dl>

                {(result.warnings.length > 0 || result.recommendations.length > 0) && (
                  <div className="notice-list" style={{ marginTop: 12 }}>
                    {result.warnings.map((w, i) => (
                      <div key={`w-${i}`} className="notice warn">
                        <strong>Advisory:</strong> {w}
                      </div>
                    ))}
                    {result.recommendations.map((rec, i) => (
                      <div key={`r-${i}`} className="notice ok">
                        <strong>Engineering Tip:</strong> {rec}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
