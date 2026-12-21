import type {
  AllFaultScenariosResponse,
  AmfSnapshot,
  LoadItem,
  SiteParameters,
  SitePreset,
  SizingResponse,
  TransientRequest,
  TransientResponse,
} from './types';

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchPresets(): Promise<SitePreset[]> {
  const data = await requestJson<{ presets: SitePreset[] }>('/api/presets');
  return data.presets;
}

export async function calculateSizing(site: SiteParameters, loads: LoadItem[]): Promise<SizingResponse> {
  return requestJson<SizingResponse>('/api/sizing', {
    method: 'POST',
    body: JSON.stringify({ site, loads }),
  });
}

export async function runTransientSim(req: TransientRequest): Promise<TransientResponse> {
  return requestJson<TransientResponse>('/api/transient', {
    method: 'POST',
    body: JSON.stringify(req),
  });
}

export async function fetchAllFaultScenarios(): Promise<AllFaultScenariosResponse> {
  return requestJson<AllFaultScenariosResponse>('/api/amf/scenarios');
}

export async function getLiveAmf(): Promise<AmfSnapshot> {
  return requestJson<AmfSnapshot>('/api/amf/live');
}

export async function resetLiveAmfSession(): Promise<AmfSnapshot> {
  return requestJson<AmfSnapshot>('/api/amf/live/reset-session', { method: 'POST' });
}

export async function updateLiveAmfInputs(payload: {
  mains_voltage_v?: number;
  mains_freq_hz?: number;
  mains_phase_ok?: boolean;
  mains_welded_closed?: boolean;
  dg_welded_closed?: boolean;
  inject_fail_to_start?: boolean;
  inject_engine_fault?: string | null;
}): Promise<AmfSnapshot> {
  return requestJson<AmfSnapshot>('/api/amf/live/inputs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function sendLiveAmfCommand(
  action: 'CLOSE_MAINS' | 'CLOSE_DG' | 'OPEN_MAINS' | 'OPEN_DG' | 'DUAL_CLOSE' | 'ESTOP' | 'RESET',
): Promise<AmfSnapshot> {
  return requestJson<AmfSnapshot>('/api/amf/live/command', {
    method: 'POST',
    body: JSON.stringify({ action }),
  });
}

export async function tickLiveAmf(dt_s = 0.5, steps = 1): Promise<AmfSnapshot> {
  return requestJson<AmfSnapshot>('/api/amf/live/tick', {
    method: 'POST',
    body: JSON.stringify({ dt_s, steps }),
  });
}
