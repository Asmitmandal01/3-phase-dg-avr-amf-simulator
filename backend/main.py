"""FastAPI backend for 3-Phase DG Sizing, AVR/Governor Transient & AMF Switchgear Simulator."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .amf_fsm import AmfController, get_fault_scenario_catalog, run_all_fault_scenarios
from .catalog import CAT_GENSET_CATALOG, SITE_PRESETS
from .schemas import (
    AllFaultScenariosResponse,
    AmfSnapshot,
    FaultScenarioSummary,
    SizingRequest,
    SizingResponse,
    TransientRequest,
    TransientResponse,
)
from .sizing import calculate_dg_sizing
from .transient import run_transient_simulation

app = FastAPI(
    title="3-Phase DG Sizing, AVR & AMF Switchgear Simulator",
    version="1.0.0",
    description="Industrial power systems simulator targeting Cat® gensets, ISO 8528 sizing/transients, and IEC AMF interlock verification.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Live interactive AMF controller instance for the web panel
_live_amf = AmfController()


class AmfTickRequest(BaseModel):
    dt_s: float = Field(0.5, gt=0.0, le=5.0)
    steps: int = Field(1, ge=1, le=20)


class AmfInputUpdate(BaseModel):
    mains_voltage_v: float | None = Field(None, ge=0.0, le=600.0)
    mains_freq_hz: float | None = Field(None, ge=0.0, le=65.0)
    mains_phase_ok: bool | None = None
    mains_welded_closed: bool | None = None
    dg_welded_closed: bool | None = None
    inject_fail_to_start: bool | None = None
    inject_engine_fault: str | None = None


class AmfForceCommand(BaseModel):
    action: Literal["CLOSE_MAINS", "CLOSE_DG", "OPEN_MAINS", "OPEN_DG", "DUAL_CLOSE", "ESTOP", "RESET"]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "dg-simulator", "version": "1.0.0"}


@app.get("/api/presets")
def get_presets() -> dict:
    return {"presets": SITE_PRESETS}


@app.get("/api/catalog")
def get_catalog() -> dict:
    return {"gensets": CAT_GENSET_CATALOG}


@app.post("/api/sizing", response_model=SizingResponse)
def post_sizing(req: SizingRequest) -> SizingResponse:
    return calculate_dg_sizing(req)


@app.post("/api/transient", response_model=TransientResponse)
def post_transient(req: TransientRequest) -> TransientResponse:
    return run_transient_simulation(req)


@app.get("/api/amf/scenarios", response_model=AllFaultScenariosResponse)
def get_all_amf_scenarios() -> AllFaultScenariosResponse:
    return run_all_fault_scenarios()


@app.get("/api/amf/scenarios/{scenario_id}", response_model=FaultScenarioSummary)
def get_amf_scenario(scenario_id: str) -> FaultScenarioSummary:
    catalog = get_fault_scenario_catalog()
    key = scenario_id.upper()
    if key not in catalog:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return catalog[key]()


@app.get("/api/amf/live", response_model=AmfSnapshot)
def get_live_amf() -> AmfSnapshot:
    return _live_amf.snapshot()


@app.post("/api/amf/live/reset-session", response_model=AmfSnapshot)
def reset_live_amf_session() -> AmfSnapshot:
    global _live_amf
    _live_amf = AmfController()
    return _live_amf.snapshot()


@app.post("/api/amf/live/inputs", response_model=AmfSnapshot)
def update_live_amf_inputs(body: AmfInputUpdate) -> AmfSnapshot:
    if body.mains_voltage_v is not None:
        _live_amf.mains_voltage_v = body.mains_voltage_v
    if body.mains_freq_hz is not None:
        _live_amf.mains_freq_hz = body.mains_freq_hz
    if body.mains_phase_ok is not None:
        _live_amf.mains_phase_ok = body.mains_phase_ok
    if body.mains_welded_closed is not None:
        _live_amf.mains_breaker.welded_closed = body.mains_welded_closed
    if body.dg_welded_closed is not None:
        _live_amf.dg_breaker.welded_closed = body.dg_welded_closed
    if body.inject_fail_to_start is not None:
        _live_amf.inject_fail_to_start = body.inject_fail_to_start
    if body.inject_engine_fault is not None:
        _live_amf.inject_engine_fault = body.inject_engine_fault or None
    return _live_amf.snapshot()


@app.post("/api/amf/live/command", response_model=AmfSnapshot)
def command_live_amf(body: AmfForceCommand) -> AmfSnapshot:
    if body.action == "ESTOP":
        _live_amf.trigger_estop(True)
    elif body.action == "RESET":
        _live_amf.reset_faults()
    else:
        _live_amf.force_command(body.action)
    return _live_amf.snapshot()


@app.post("/api/amf/live/tick", response_model=AmfSnapshot)
def tick_live_amf(body: AmfTickRequest) -> AmfSnapshot:
    snap = _live_amf.snapshot()
    for _ in range(body.steps):
        snap = _live_amf.step(body.dt_s)
    return snap


# Serve built React frontend if available
_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _DIST_DIR.exists():
    assets_dir = _DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target = _DIST_DIR / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(_DIST_DIR / "index.html"))
