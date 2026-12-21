import { useEffect, useState } from 'react';
import { calculateSizing, fetchPresets, runTransientSim } from './api';
import { AmfPanel } from './components/AmfPanel';
import { SizingPanel } from './components/SizingPanel';
import { TransientPanel } from './components/TransientPanel';
import type {
  AllFaultScenariosResponse,
  LoadItem,
  SiteParameters,
  SitePreset,
  SizingResponse,
  TransientRequest,
  TransientResponse,
} from './types';

type TabId = 'sizing' | 'transient' | 'amf';

const DEFAULT_TRANSIENT_REQ: TransientRequest = {
  scenario: 'step_load',
  dg_kva: 625,
  voltage_v: 415,
  frequency_hz: 50,
  altitude_m: 220,
  base_load_pu: 0.25,
  step_load_kw_pu: 0.35,
  step_load_pf: 0.8,
  step_time_s: 2.0,
  second_step_kw_pu: 0.25,
  second_step_pf: 0.75,
  second_step_time_s: 6.0,
  duration_s: 14.0,
  dt_s: 0.01,
  xd_subtransient_pu: 0.14,
  xd_transient_pu: 0.22,
  t_d0_prime_s: 1.1,
  t_exciter_s: 0.12,
  inertia_h_s: 1.18,
  t_actuator_s: 0.28,
  droop_pct: 0.0,
  avr_kp: 14.0,
  avr_ki: 10.0,
  avr_kd: 1.2,
  gov_kp: 8.5,
  gov_ki: 4.5,
  gov_kd: 0.8,
};

export function App() {
  const [tab, setTab] = useState<TabId>('sizing');
  const [presets, setPresets] = useState<SitePreset[]>([]);
  const [selectedPresetId, setSelectedPresetId] = useState<string>('noida_auto');
  const [site, setSite] = useState<SiteParameters | null>(null);
  const [loads, setLoads] = useState<LoadItem[]>([]);

  const [sizingResult, setSizingResult] = useState<SizingResponse | null>(null);
  const [sizingLoading, setSizingLoading] = useState(false);
  const [sizingError, setSizingError] = useState<string | null>(null);

  const [transientReq, setTransientReq] = useState<TransientRequest>(DEFAULT_TRANSIENT_REQ);
  const [transientSim, setTransientSim] = useState<TransientResponse | null>(null);
  const [transientBaseline, setTransientBaseline] = useState<TransientResponse | null>(null);
  const [transientLoading, setTransientLoading] = useState(false);
  const [transientError, setTransientError] = useState<string | null>(null);

  const [faultSuiteSummary, setFaultSuiteSummary] = useState<AllFaultScenariosResponse | null>(null);

  // Load initial presets from FastAPI
  useEffect(() => {
    void fetchPresets()
      .then((list) => {
        setPresets(list);
        if (list.length > 0) {
          setSelectedPresetId(list[0].id);
          setSite(list[0].site);
          setLoads(list[0].loads);
        }
      })
      .catch((err) => setSizingError(`Failed to load presets from FastAPI backend: ${String(err)}`));
  }, []);

  // Recompute sizing whenever site or loads change (debounced slightly for smooth sliders)
  useEffect(() => {
    if (!site || loads.length === 0) return;
    const timer = window.setTimeout(() => {
      setSizingLoading(true);
      setSizingError(null);
      void calculateSizing(site, loads)
        .then(setSizingResult)
        .catch((err) => setSizingError(String(err)))
        .finally(() => setSizingLoading(false));
    }, 100);
    return () => window.clearTimeout(timer);
  }, [site, loads]);

  // Recompute transient simulation whenever parameters change
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setTransientLoading(true);
      setTransientError(null);
      void runTransientSim(transientReq)
        .then(setTransientSim)
        .catch((err) => setTransientError(String(err)))
        .finally(() => setTransientLoading(false));
    }, 90);
    return () => window.clearTimeout(timer);
  }, [transientReq]);

  const handleSelectPreset = (id: string) => {
    const found = presets.find((p) => p.id === id);
    if (!found) return;
    setSelectedPresetId(id);
    setSite(found.site);
    setLoads(found.loads.map((l) => ({ ...l })));
  };

  const handleSendToTransient = () => {
    if (!sizingResult) return;
    const dg = sizingResult.recommended_dg;
    const maxStartItem = [...sizingResult.load_breakdown].sort(
      (a, b) => b.starting_kva_single - a.starting_kva_single,
    )[0];
    const startKwPu = maxStartItem
      ? Math.min(0.65, Math.max(0.15, maxStartItem.starting_kw_single / dg.iso_rated_kva_for_duty))
      : 0.35;
    const startPf = maxStartItem && maxStartItem.starting_multiplier > 1.05 ? maxStartItem.starting_pf : 0.8;

    setTransientBaseline(null);
    setTransientReq((prev) => ({
      ...prev,
      scenario: 'step_load',
      dg_kva: dg.iso_rated_kva_for_duty,
      voltage_v: sizingResult.site.voltage_v,
      frequency_hz: sizingResult.site.frequency_hz,
      altitude_m: sizingResult.site.altitude_m,
      base_load_pu: Math.min(0.55, Math.max(0.1, sizingResult.total_running_kw / dg.iso_rated_kva_for_duty * 0.6)),
      step_load_kw_pu: Number(startKwPu.toFixed(2)),
      step_load_pf: Number(Math.max(0.28, startPf).toFixed(2)),
      xd_subtransient_pu: dg.xd_subtransient_pu,
      xd_transient_pu: dg.xd_transient_pu,
      inertia_h_s: dg.inertia_h_s,
    }));
    setTab('transient');
  };

  return (
    <div className="app-shell">
      <header className="top-fascia">
        <div className="fascia-inner">
          <div className="brand-row">
            <div className="brand-title-group">
              <div className="brand-mark" aria-hidden="true">
                DG3
              </div>
              <div>
                <h1>3-Phase DG Sizing, AVR &amp; AMF Switchgear Simulator</h1>
                <p className="brand-subtitle">
                  ISO 8528-1 / 8528-5 · IS 7098 XLPE · IS/IEC 60947-2 · Energy &amp; Power Systems Workbench
                </p>
              </div>
            </div>

            <div className="header-status-strip">
              {sizingResult && (
                <div className="header-metric amber">
                  <span>SIZED</span>
                  <strong>
                    {sizingResult.recommended_dg.model} ({sizingResult.recommended_dg.iso_rated_kva_for_duty.toFixed(0)} kVA)
                  </strong>
                </div>
              )}
              {faultSuiteSummary && (
                <div className="header-metric ok">
                  <span>AMF SUITE</span>
                  <strong>
                    {faultSuiteSummary.passed_scenarios}/12 PASS · {faultSuiteSummary.total_interlock_violations} VIOL.
                  </strong>
                </div>
              )}
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Simulator modules">
            <button
              id="tab-sizing"
              type="button"
              className={`nav-tab ${tab === 'sizing' ? 'active' : ''}`}
              onClick={() => setTab('sizing')}
            >
              <span className="nav-index">01</span>
              Load &amp; Sizing Calculator
            </button>
            <button
              id="tab-transient"
              type="button"
              className={`nav-tab ${tab === 'transient' ? 'active' : ''}`}
              onClick={() => setTab('transient')}
            >
              <span className="nav-index">02</span>
              AVR &amp; Governor Transient
            </button>
            <button
              id="tab-amf"
              type="button"
              className={`nav-tab ${tab === 'amf' ? 'active' : ''}`}
              onClick={() => setTab('amf')}
            >
              <span className="nav-index">03</span>
              AMF Switchgear &amp; 12 Faults
            </button>
          </nav>
        </div>
      </header>

      <main className="main-content">
        {tab === 'sizing' && site && (
          <SizingPanel
            presets={presets}
            selectedPresetId={selectedPresetId}
            onSelectPreset={handleSelectPreset}
            site={site}
            onChangeSite={(patch) => setSite((prev) => (prev ? { ...prev, ...patch } : prev))}
            loads={loads}
            onChangeLoads={setLoads}
            result={sizingResult}
            loading={sizingLoading}
            error={sizingError}
            onSendToTransient={handleSendToTransient}
          />
        )}

        {tab === 'transient' && (
          <TransientPanel
            req={transientReq}
            onChangeReq={(patch) => setTransientReq((prev) => ({ ...prev, ...patch }))}
            sim={transientSim}
            baseline={transientBaseline}
            onPinBaseline={() => transientSim && setTransientBaseline(transientSim)}
            onClearBaseline={() => setTransientBaseline(null)}
            loading={transientLoading}
            error={transientError}
          />
        )}

        {tab === 'amf' && (
          <AmfPanel
            dgModelLabel={
              sizingResult
                ? `${sizingResult.recommended_dg.model} (${sizingResult.recommended_dg.iso_rated_kva_for_duty} kVA)`
                : 'Cat® DE680E0 (625 kVA)'
            }
            onReportSuite={setFaultSuiteSummary}
          />
        )}
      </main>

      <footer className="app-footer">
        <div className="footer-inner">
          <span>
            Representative Cat® genset ratings for engineering study &amp; portfolio simulation — verify final tenders against official SpecSizer datasheets.
          </span>
          <span className="mono">FastAPI + React + pytest · 0 Interlock Violations Verified</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
