export type LoadCategory = 'motor' | 'hvac' | 'lighting' | 'resistive' | 'ups';
export type StarterType = 'none' | 'dol' | 'star_delta' | 'soft_starter' | 'vfd';
export type DutyType = 'PRP' | 'ESP';
export type CableMaterial = 'aluminium' | 'copper';
export type LayingMethod = 'air' | 'tray' | 'duct' | 'buried';
export type TransientScenarioType = 'step_load' | 'multi_step_start' | 'load_rejection';
export type AmfState =
  | 'MAINS_HEALTHY'
  | 'MAINS_FAIL_CONFIRM'
  | 'CRANK_DELAY'
  | 'DG_WARMUP'
  | 'DEAD_TIME_TO_DG'
  | 'TRANSFER_TO_DG'
  | 'MAINS_RESTORE_STABLE'
  | 'DEAD_TIME_TO_MAINS'
  | 'COOLDOWN'
  | 'FAULT_LOCKOUT';

export interface LoadItem {
  id: string;
  name: string;
  category: LoadCategory;
  rated_kw: number;
  quantity: number;
  efficiency: number;
  power_factor: number;
  starter_type: StarterType;
  dol_multiplier: number;
  diversity: number;
  is_essential: boolean;
}

export interface SiteParameters {
  site_name: string;
  voltage_v: number;
  frequency_hz: 50 | 60;
  altitude_m: number;
  ambient_temp_c: number;
  turbocharged: boolean;
  tropical_base_40c: boolean;
  duty_type: DutyType;
  headroom_pct: number;
  max_voltage_dip_pct: number;
  cable_material: CableMaterial;
  laying_method: LayingMethod;
  cable_length_m: number;
  max_cable_vdrop_pct: number;
  target_apfc_pf: number;
}

export interface SitePreset {
  id: string;
  label: string;
  site: SiteParameters;
  loads: LoadItem[];
}

export interface LoadBreakdown {
  id: string;
  name: string;
  category: LoadCategory;
  quantity: number;
  unit_elec_kw: number;
  running_kw: number;
  running_kvar: number;
  running_kva: number;
  power_factor: number;
  starter_type: StarterType;
  starting_multiplier: number;
  starting_pf: number;
  starting_kva_single: number;
  starting_kw_single: number;
  starting_kvar_single: number;
  running_current_a: number;
  starting_current_single_a: number;
}

export interface DeratingResult {
  altitude_m: number;
  altitude_threshold_m: number;
  altitude_factor: number;
  altitude_loss_pct: number;
  ambient_temp_c: number;
  temp_threshold_c: number;
  temp_factor: number;
  temp_loss_pct: number;
  combined_factor: number;
  total_loss_pct: number;
  basis_note: string;
}

export interface CatGensetSpec {
  model: string;
  series: string;
  iso_prime_kva: number;
  iso_standby_kva: number;
  iso_rated_kva_for_duty: number;
  site_derated_kva: number;
  site_derated_kw: number;
  loading_pct_at_site: number;
  xd_subtransient_pu: number;
  xd_transient_pu: number;
  inertia_h_s: number;
  fuel_lph_75: number;
  fuel_lph_100: number;
  voltage_dip_on_start_pct: number;
  dip_within_limit: boolean;
  note: string;
}

export interface CableRecommendation {
  material: CableMaterial;
  laying_method: LayingMethod;
  laying_derating_factor: number;
  design_current_a: number;
  size_sqmm: number;
  cores: string;
  parallel_runs: number;
  designation: string;
  derated_ampacity_total_a: number;
  resistance_ohm_per_km: number;
  reactance_ohm_per_km: number;
  voltage_drop_v: number;
  voltage_drop_pct: number;
  vdrop_ok: boolean;
  upsized_for_vdrop: boolean;
}

export interface BreakerRecommendation {
  application: string;
  device_type: 'MCCB' | 'ACB';
  frame_rating_a: number;
  poles: string;
  trip_unit: string;
  estimated_fault_ka: number;
  recommended_icu_ka: number;
  design_current_a: number;
}

export interface SizingResponse {
  site: SiteParameters;
  load_breakdown: LoadBreakdown[];
  total_connected_kw: number;
  total_running_kw: number;
  total_running_kvar: number;
  total_running_kva: number;
  system_power_factor: number;
  full_load_current_a: number;
  largest_starting_load_name: string;
  largest_starting_kva_single: number;
  peak_running_plus_start_kva: number;
  peak_start_pf: number;
  derating: DeratingResult;
  required_site_kva_continuous: number;
  required_site_kva_with_headroom: number;
  required_site_kva_for_skva: number;
  governing_criterion: string;
  required_iso_nameplate_kva: number;
  recommended_dg: CatGensetSpec;
  next_larger_dg: CatGensetSpec | null;
  dg_cable: CableRecommendation;
  dg_breaker: BreakerRecommendation;
  load_feeder_breaker: BreakerRecommendation;
  apfc_required_kvar: number;
  apfc_advisory: string;
  ups_share_pct: number;
  warnings: string[];
  recommendations: string[];
}

export interface TransientRequest {
  scenario: TransientScenarioType;
  dg_kva: number;
  voltage_v: number;
  frequency_hz: 50 | 60;
  altitude_m: number;
  base_load_pu: number;
  step_load_kw_pu: number;
  step_load_pf: number;
  step_time_s: number;
  second_step_kw_pu: number;
  second_step_pf: number;
  second_step_time_s: number;
  duration_s: number;
  dt_s: number;
  xd_subtransient_pu: number;
  xd_transient_pu: number;
  t_d0_prime_s: number;
  t_exciter_s: number;
  inertia_h_s: number;
  t_actuator_s: number;
  droop_pct: number;
  avr_kp: number;
  avr_ki: number;
  avr_kd: number;
  gov_kp: number;
  gov_ki: number;
  gov_kd: number;
}

export interface TransientMetrics {
  min_freq_hz: number;
  max_freq_hz: number;
  freq_dip_pct: number;
  freq_overshoot_pct: number;
  freq_recovery_time_s: number;
  steady_state_freq_offset_hz: number;
  min_volt_pu: number;
  max_volt_pu: number;
  min_volt_v: number;
  max_volt_v: number;
  volt_dip_pct: number;
  volt_swell_pct: number;
  volt_recovery_time_s: number;
  steady_state_volt_offset_pct: number;
  g2_pass: boolean;
  g3_pass: boolean;
  iso_notes: string[];
}

export interface TransientResponse {
  t: number[];
  freq_hz: number[];
  volt_pu: number[];
  volt_v: number[];
  p_elec_pu: number[];
  p_mech_pu: number[];
  q_load_pu: number[];
  exciter_pu: number[];
  fuel_rack_pu: number[];
  metrics: TransientMetrics;
  altitude_derate_note: string;
}

export interface AmfEventEntry {
  t_s: number;
  severity: 'info' | 'warn' | 'fault' | 'interlock';
  event: string;
  detail: string;
  state: AmfState;
}

export interface AmfSnapshot {
  t_s: number;
  state: AmfState;
  state_timer_s: number;
  state_target_s: number;
  mains_healthy: boolean;
  mains_voltage_v: number;
  mains_freq_hz: number;
  mains_phase_ok: boolean;
  dg_running: boolean;
  dg_healthy: boolean;
  dg_voltage_v: number;
  dg_freq_hz: number;
  crank_attempt: number;
  max_crank_attempts: number;
  mains_breaker_cmd: boolean;
  dg_breaker_cmd: boolean;
  mains_breaker_closed: boolean;
  dg_breaker_closed: boolean;
  mains_52b_open: boolean;
  dg_52b_open: boolean;
  bus_source: 'MAINS' | 'DG' | 'DEAD';
  mechanical_interlock_engaged: boolean;
  emergency_stop: boolean;
  active_faults: string[];
  interlock_violations: number;
  blocked_unsafe_commands: number;
  events: AmfEventEntry[];
}

export interface FaultScenarioSummary {
  id: string;
  name: string;
  category: string;
  description: string;
  expected_outcome: string;
  passed: boolean;
  final_state: AmfState;
  interlock_violations: number;
  blocked_unsafe_commands: number;
  assertions_passed: number;
  assertions_total: number;
  timeline: AmfSnapshot[];
  events: AmfEventEntry[];
  details: string[];
}

export interface AllFaultScenariosResponse {
  total_scenarios: number;
  passed_scenarios: number;
  total_interlock_violations: number;
  total_blocked_unsafe_commands: number;
  scenarios: FaultScenarioSummary[];
}
