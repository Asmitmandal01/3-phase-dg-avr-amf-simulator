"""Pydantic schemas for DG Sizing, Transient Simulation, and AMF Switchgear APIs."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LoadCategory(str, Enum):
    MOTOR = "motor"
    HVAC = "hvac"
    LIGHTING = "lighting"
    RESISTIVE = "resistive"
    UPS = "ups"


class StarterType(str, Enum):
    NONE = "none"
    DOL = "dol"
    STAR_DELTA = "star_delta"
    SOFT_STARTER = "soft_starter"
    VFD = "vfd"


class DutyType(str, Enum):
    PRIME = "PRP"
    STANDBY = "ESP"


class CableMaterial(str, Enum):
    ALUMINIUM = "aluminium"
    COPPER = "copper"


class LayingMethod(str, Enum):
    AIR = "air"
    TRAY = "tray"
    DUCT = "duct"
    BURIED = "buried"


class LoadItem(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    category: LoadCategory = LoadCategory.MOTOR
    rated_kw: float = Field(..., gt=0, le=5000, description="Shaft kW for motors; electrical kW otherwise")
    quantity: int = Field(1, ge=1, le=200)
    efficiency: float = Field(0.92, gt=0.4, le=1.0)
    power_factor: float = Field(0.85, gt=0.2, le=1.0)
    starter_type: StarterType = StarterType.DOL
    dol_multiplier: float = Field(6.0, ge=1.0, le=10.0)
    diversity: float = Field(1.0, gt=0.0, le=1.0)
    is_essential: bool = True

    @field_validator("starter_type")
    @classmethod
    def validate_starter_for_non_motor(cls, v: StarterType) -> StarterType:
        return v


class SiteParameters(BaseModel):
    site_name: str = "Industrial Plant"
    voltage_v: float = Field(415.0, ge=200.0, le=1100.0)
    frequency_hz: Literal[50, 60] = 50
    altitude_m: float = Field(100.0, ge=0.0, le=5500.0)
    ambient_temp_c: float = Field(25.0, ge=-20.0, le=60.0)
    turbocharged: bool = True
    tropical_base_40c: bool = False
    duty_type: DutyType = DutyType.PRIME
    headroom_pct: float = Field(20.0, ge=0.0, le=60.0)
    max_voltage_dip_pct: float = Field(15.0, ge=5.0, le=35.0)
    cable_material: CableMaterial = CableMaterial.ALUMINIUM
    laying_method: LayingMethod = LayingMethod.TRAY
    cable_length_m: float = Field(35.0, ge=1.0, le=500.0)
    max_cable_vdrop_pct: float = Field(3.0, ge=0.5, le=8.0)
    target_apfc_pf: float = Field(0.95, ge=0.85, le=0.99)


class SizingRequest(BaseModel):
    site: SiteParameters
    loads: list[LoadItem] = Field(..., min_length=1)


class LoadBreakdown(BaseModel):
    id: str
    name: str
    category: LoadCategory
    quantity: int
    unit_elec_kw: float
    running_kw: float
    running_kvar: float
    running_kva: float
    power_factor: float
    starter_type: StarterType
    starting_multiplier: float
    starting_pf: float
    starting_kva_single: float
    starting_kw_single: float
    starting_kvar_single: float
    running_current_a: float
    starting_current_single_a: float


class DeratingResult(BaseModel):
    altitude_m: float
    altitude_threshold_m: float
    altitude_factor: float
    altitude_loss_pct: float
    ambient_temp_c: float
    temp_threshold_c: float
    temp_factor: float
    temp_loss_pct: float
    combined_factor: float
    total_loss_pct: float
    basis_note: str


class CatGensetSpec(BaseModel):
    model: str
    series: str
    iso_prime_kva: float
    iso_standby_kva: float
    iso_rated_kva_for_duty: float
    site_derated_kva: float
    site_derated_kw: float
    loading_pct_at_site: float
    xd_subtransient_pu: float
    xd_transient_pu: float
    inertia_h_s: float
    fuel_lph_75: float
    fuel_lph_100: float
    voltage_dip_on_start_pct: float
    dip_within_limit: bool
    note: str


class CableRecommendation(BaseModel):
    material: CableMaterial
    laying_method: LayingMethod
    laying_derating_factor: float
    design_current_a: float
    size_sqmm: int
    cores: str
    parallel_runs: int
    designation: str
    derated_ampacity_total_a: float
    resistance_ohm_per_km: float
    reactance_ohm_per_km: float
    voltage_drop_v: float
    voltage_drop_pct: float
    vdrop_ok: bool
    upsized_for_vdrop: bool


class BreakerRecommendation(BaseModel):
    application: str
    device_type: Literal["MCCB", "ACB"]
    frame_rating_a: int
    poles: str
    trip_unit: str
    estimated_fault_ka: float
    recommended_icu_ka: int
    design_current_a: float


class SizingResponse(BaseModel):
    site: SiteParameters
    load_breakdown: list[LoadBreakdown]
    total_connected_kw: float
    total_running_kw: float
    total_running_kvar: float
    total_running_kva: float
    system_power_factor: float
    full_load_current_a: float
    largest_starting_load_name: str
    largest_starting_kva_single: float
    peak_running_plus_start_kva: float
    peak_start_pf: float
    derating: DeratingResult
    required_site_kva_continuous: float
    required_site_kva_with_headroom: float
    required_site_kva_for_skva: float
    governing_criterion: str
    required_iso_nameplate_kva: float
    recommended_dg: CatGensetSpec
    next_larger_dg: CatGensetSpec | None
    dg_cable: CableRecommendation
    dg_breaker: BreakerRecommendation
    load_feeder_breaker: BreakerRecommendation
    apfc_required_kvar: float
    apfc_advisory: str
    ups_share_pct: float
    warnings: list[str]
    recommendations: list[str]


class TransientScenarioType(str, Enum):
    STEP_LOAD = "step_load"
    MULTI_STEP_START = "multi_step_start"
    LOAD_REJECTION = "load_rejection"


class TransientRequest(BaseModel):
    scenario: TransientScenarioType = TransientScenarioType.STEP_LOAD
    dg_kva: float = Field(500.0, gt=10.0, le=5000.0)
    voltage_v: float = Field(415.0, ge=200.0, le=1100.0)
    frequency_hz: Literal[50, 60] = 50
    altitude_m: float = Field(100.0, ge=0.0, le=5500.0)
    base_load_pu: float = Field(0.25, ge=0.0, le=1.0)
    step_load_kw_pu: float = Field(0.45, ge=0.0, le=1.2)
    step_load_pf: float = Field(0.35, gt=0.15, le=1.0)
    step_time_s: float = Field(2.0, ge=0.5, le=8.0)
    second_step_kw_pu: float = Field(0.25, ge=0.0, le=0.8)
    second_step_pf: float = Field(0.75, gt=0.15, le=1.0)
    second_step_time_s: float = Field(6.0, ge=2.0, le=12.0)
    duration_s: float = Field(14.0, ge=6.0, le=25.0)
    dt_s: float = Field(0.01, ge=0.002, le=0.05)

    # Alternator & Diesel physical params
    xd_subtransient_pu: float = Field(0.15, ge=0.08, le=0.30)
    xd_transient_pu: float = Field(0.25, ge=0.12, le=0.45)
    t_d0_prime_s: float = Field(1.1, ge=0.3, le=4.0)
    t_exciter_s: float = Field(0.12, ge=0.03, le=0.5)
    inertia_h_s: float = Field(0.95, ge=0.3, le=4.0)
    t_actuator_s: float = Field(0.28, ge=0.08, le=1.2)
    droop_pct: float = Field(0.0, ge=0.0, le=8.0, description="0 = Isochronous EMCP, 3-5% = Speed Droop")

    # Closed-loop PID gains: AVR
    avr_kp: float = Field(14.0, ge=0.5, le=60.0)
    avr_ki: float = Field(10.0, ge=0.0, le=40.0)
    avr_kd: float = Field(1.2, ge=0.0, le=10.0)

    # Closed-loop PID gains: Governor
    gov_kp: float = Field(8.5, ge=0.5, le=40.0)
    gov_ki: float = Field(4.5, ge=0.0, le=25.0)
    gov_kd: float = Field(0.8, ge=0.0, le=10.0)


class TransientMetrics(BaseModel):
    min_freq_hz: float
    max_freq_hz: float
    freq_dip_pct: float
    freq_overshoot_pct: float
    freq_recovery_time_s: float
    steady_state_freq_offset_hz: float
    min_volt_pu: float
    max_volt_pu: float
    min_volt_v: float
    max_volt_v: float
    volt_dip_pct: float
    volt_swell_pct: float
    volt_recovery_time_s: float
    steady_state_volt_offset_pct: float
    g2_pass: bool
    g3_pass: bool
    iso_notes: list[str]


class TransientResponse(BaseModel):
    t: list[float]
    freq_hz: list[float]
    volt_pu: list[float]
    volt_v: list[float]
    p_elec_pu: list[float]
    p_mech_pu: list[float]
    q_load_pu: list[float]
    exciter_pu: list[float]
    fuel_rack_pu: list[float]
    metrics: TransientMetrics
    altitude_derate_note: str


class AmfState(str, Enum):
    MAINS_HEALTHY = "MAINS_HEALTHY"
    MAINS_FAIL_CONFIRM = "MAINS_FAIL_CONFIRM"
    CRANK_DELAY = "CRANK_DELAY"
    DG_WARMUP = "DG_WARMUP"
    DEAD_TIME_TO_DG = "DEAD_TIME_TO_DG"
    TRANSFER_TO_DG = "TRANSFER_TO_DG"
    MAINS_RESTORE_STABLE = "MAINS_RESTORE_STABLE"
    DEAD_TIME_TO_MAINS = "DEAD_TIME_TO_MAINS"
    COOLDOWN = "COOLDOWN"
    FAULT_LOCKOUT = "FAULT_LOCKOUT"


class AmfEventEntry(BaseModel):
    t_s: float
    severity: Literal["info", "warn", "fault", "interlock"]
    event: str
    detail: str
    state: AmfState


class AmfSnapshot(BaseModel):
    t_s: float
    state: AmfState
    state_timer_s: float
    state_target_s: float
    mains_healthy: bool
    mains_voltage_v: float
    mains_freq_hz: float
    mains_phase_ok: bool
    dg_running: bool
    dg_healthy: bool
    dg_voltage_v: float
    dg_freq_hz: float
    crank_attempt: int
    max_crank_attempts: int
    mains_breaker_cmd: bool
    dg_breaker_cmd: bool
    mains_breaker_closed: bool  # Physical 52a auxiliary feedback
    dg_breaker_closed: bool     # Physical 52a auxiliary feedback
    mains_52b_open: bool        # NC auxiliary contact
    dg_52b_open: bool           # NC auxiliary contact
    bus_source: Literal["MAINS", "DG", "DEAD"]
    mechanical_interlock_engaged: bool
    emergency_stop: bool
    active_faults: list[str]
    interlock_violations: int
    blocked_unsafe_commands: int
    events: list[AmfEventEntry]


class FaultScenarioSummary(BaseModel):
    id: str
    name: str
    category: str
    description: str
    expected_outcome: str
    passed: bool
    final_state: AmfState
    interlock_violations: int
    blocked_unsafe_commands: int
    assertions_passed: int
    assertions_total: int
    timeline: list[AmfSnapshot]
    events: list[AmfEventEntry]
    details: list[str]


class AllFaultScenariosResponse(BaseModel):
    total_scenarios: int
    passed_scenarios: int
    total_interlock_violations: int
    total_blocked_unsafe_commands: int
    scenarios: list[FaultScenarioSummary]
