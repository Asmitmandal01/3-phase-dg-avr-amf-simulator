# 3-Phase Diesel Generator (DG) Sizing, AVR & AMF Switchgear Simulator

![Python](https://img.shields.io/badge/Backend-Python_3.12_%7C_FastAPI-0284C7)
![Frontend](https://img.shields.io/badge/UI-React_%7C_TypeScript_%7C_Vite-2563EB)
![Standards](https://img.shields.io/badge/Standards-ISO_8528_%7C_IS_7098_%7C_IEC_60947--2-C98A00)
![Tests](https://img.shields.io/badge/Tests-31%2F31_PASS_(12%2F12_Faults)-16A34A)
![Interlock](https://img.shields.io/badge/Interlock_Violations-0-16A34A)

A Python/FastAPI and React simulator for 3-phase LV diesel generator sizing, closed-loop AVR/governor step-load dynamics, and Auto Mains Failure (AMF) changeover switchgear verification. Includes an interactive web console, reproducible matplotlib engineering plots, CSV/JSON reports, and a `pytest` suite covering **12 deterministic AMF fault scenarios** plus randomized fuzz testing with **zero simultaneous breaker closures**.

## 1. System Architecture

```text
+---------------------------------------------------------------------------------------------+
|                         React + TypeScript Web Console (frontend/)                          |
|     [01 Load & Sizing]          [02 AVR & Governor Plots]         [03 AMF Mimic Bus & 12F]  |
+-------------------+-------------------------+------------------------------+----------------+
                    |                         |                              |
                    v                         v                              v
+---------------------------------------------------------------------------------------------+
|                              FastAPI REST Server (backend/main.py)                          |
+-------------------+-------------------------+------------------------------+----------------+
|  backend/sizing.py |  backend/transient.py  |      backend/amf_fsm.py      |  backend/      |
|  - Vector P/Q/S    |  - 4th-Order RK4 ODE   |  - 10-State Changeover FSM   |  catalog.py    |
|  - DOL/SD/VFD SkVA |  - 1-Axis Alternator   |  - 52a/52b Aux Cross-Wiring  |  - Cat ladder  |
|  - ISO 8528-1 Der. |  - PID AVR (PMG/AREP)  |  - Mech Walking-Beam Gate    |  - IS 7098 Al/ |
|  - IS 7098 Cables  |  - Swing Eq + Droop    |  - Breaker Weld Detection    |    Cu XLPE     |
|  - IEC 60947-2 Brk |  - ISO 8528-5 G2 / G3  |  - 12 Fault Scenarios        |  - 5 IN Sites  |
+-------------------+-------------------------+------------------------------+----------------+
```

## 2. Core Engineering Modules

### 2.1 Load Schedule, Derating & Switchgear Sizing (`backend/sizing.py`, `backend/catalog.py`)
- **Vector Power Summation:** Aggregates connected loads into active power (`kW`), lagging reactive power (`kVAR`), apparent power (`kVA`), system lagging `PF`, and full-load line current at `400 V / 415 V / 440 V`, `50 Hz / 60 Hz`.
- **Motor-Starting kVA & Voltage Dip:** Models locked-rotor inrush across `DOL` (`6×`), `Soft Starter` (`3×`), `Star-Delta` (`2×`), and `VFD` (`1.15×`), evaluating worst-case single-step transient dip using representative alternator transient reactance (`Xd'`).
- **ISO 8528-1 Altitude & Ambient Derating:** Supports turbocharged (`1,000 m` ASL threshold, `~1% / 100 m`) and naturally aspirated curves plus standard `25 °C` or tropicalized `40 °C` radiator bases.
- **IS 7098 Cable & IS/IEC 60947-2 Switchgear:** Sizes single or parallel `3.5C/4C` Aluminium/Copper XLPE armoured runs against both derated ampacity and 3Φ voltage drop (`≤ 3%`), then selects `4P` MCCB/ACB frame ratings and short-circuit breaking capacity (`Icu`) from `Isc ≈ I_rated / Xd″`.
- **APFC Advisory:** Computes detuned capacitor bank size (`kVAR`) to reach target lagging PF while flagging lockout requirements during DG mode to avoid leading PF and AVR loss of excitation.

### 2.2 Coupled AVR & Governor Transient Model (`backend/transient.py`)
- Integrates terminal voltage (`Vt`), internal transient EMF (`Eq'`), exciter field (`Efd`), diesel shaft power (`Pm`), rotor speed (`ω`), and anti-windup filtered PID controller states using **4th-order Runge-Kutta (RK4)**.
- Solves the quadratic terminal voltage drop at every integration step to avoid algebraic loops on reactive motor-starting steps, and accounts for **altitude turbo lag and fuel-rack ceiling derating**.
- Supports **Isochronous (`0%`)** and **Speed-Droop (`4%`)** governor modes, single/multi-step starting, and sudden load rejection, checking peak dip/swell and settling times against **ISO 8528-5 Class G2 and G3** envelopes.

### 2.3 AMF Finite-State Machine & Dual-Layer Interlock (`backend/amf_fsm.py`)
Break-Before-Make changeover sequence with mandatory open dead-time:
`MAINS_HEALTHY → MAINS_FAIL_CONFIRM → CRANK_DELAY → DG_WARMUP → DEAD_TIME_TO_DG → TRANSFER_TO_DG → MAINS_RESTORE_STABLE → DEAD_TIME_TO_MAINS → COOLDOWN → MAINS_HEALTHY` *(plus `FAULT_LOCKOUT`)*

- **Hardware + Software Mutual Exclusion:** Every close command passes both a software permissive gate and a simulated mechanical walking-beam interlock.
- **Cross-Wired `52a` / `52b` Contacts:** The opposite closing coil cannot energize unless physical `52b` feedback confirms the live breaker is **open**.
- **Arc-Welded Breaker Protection:** If a breaker fails to open after a trip/open command (`52a` remains `TRUE`), transfer halts immediately into `FAULT_LOCKOUT` without closing the opposing breaker.
- **Global Invariant:** `assert not (mains_breaker_closed and dg_breaker_closed)` is checked on every simulation tick across all 12 fault scenarios and a 300-tick randomized fault fuzz test.

## 3. Simulation & Verification Results

### 3.1 High-Altitude Derating, Motor Starters & Site Sizing (`results/dg_sizing_altitude_and_starters.png`)
![DG Sizing Altitude and Starters](results/dg_sizing_altitude_and_starters.png)

Summary across the 5 built-in Indian industrial site presets (`results/sizing_summary.csv`):

| Site Preset | Altitude / Temp | Running Load | Sys PF | Derating Factor | Selected DG (ISO / Site) | Start Dip | DG Feeder Cable | Breaker |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **Noida Auto-Parts Plant** | `220 m / 42 °C` | `339.1 kW / 393.2 kVA` | `0.862` | `0.949` (`-5.1%`) | `Cat® DE680E0` (`625 / 593 kVA`) | `12.7%` | `3R × 3.5C × 240 Al XLPE` (`1.00%`) | `1000A ACB 25kA` |
| **Leh High-Altitude Hub** | `3500 m / 22 °C` | `226.5 kW / 249.9 kVA` | `0.906` | `0.750` (`-25.0%`) | `Cat® DE550E0` (`500 / 375 kVA`) | `5.4%` | `2R × 3.5C × 185 Cu XLPE` (`0.97%`) | `800A ACB 25kA` |
| **Shimla Hospital** | `2200 m / 28 °C` | `307.3 kW / 341.9 kVA` | `0.899` | `0.872` (`-12.8%`) | `Cat® DE550E0` (`550 / 480 kVA ESP`) | `5.9%` | `2R × 3.5C × 240 Cu XLPE` (`0.74%`) | `1000A ACB 25kA` |
| **Baddi Pharma Unit** | `430 m / 40 °C` | `476.3 kW / 533.1 kVA` | `0.893` | `1.000` (`40 °C base`) | `Cat® C27 DITA` (`750 / 750 kVA`) | `13.5%` | `3R × 3.5C × 400 Al XLPE` (`1.19%`) | `1250A ACB 25kA` |
| **Guwahati Rice Mill** | `55 m / 36 °C` | `205.7 kW / 254.8 kVA` | `0.807` | `0.967` (`-3.3%`) | `Cat® DE450E0` (`400 / 387 kVA`) | `15.5%` | `2R × 3.5C × 240 Al XLPE` (`1.08%`) | `630A MCCB 25kA` |

### 3.2 AVR & Governor Step-Load & Load Rejection (`results/avr_governor_transient_response.png`)
![AVR and Governor Transient Response](results/avr_governor_transient_response.png)

| Case (`500 kVA, 415 V, 50 Hz`) | Min / Max V | Voltage Dip / Swell | V Rec. | Min / Max Hz | Freq Dip / Peak | f Rec. | SS Offset | ISO 8528-5 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Standard PID** (`0.35 pu @ 0.8 PF`) | `381.3 / 415.0 V` | `-8.13% / 0.00%` | `0.16 s` | `48.05 / 50.00 Hz` | `-3.91% / 0.00%` | `2.74 s` | `-0.00 Hz` | **G3 PASS** |
| **Soft PID** (`0.35 pu @ 0.8 PF`) | `376.9 / 415.0 V` | `-9.18% / 0.00%` | `2.42 s` | `46.19 / 50.00 Hz` | `-7.62% / 0.00%` | `9.32 s` | `-0.24 Hz` | Exceeds G2 |
| **Fast PID** (`0.35 pu @ 0.8 PF`) | `381.3 / 415.0 V` | `-8.12% / 0.00%` | `0.12 s` | `48.69 / 50.00 Hz` | `-2.62% / 0.00%` | `1.24 s` | `-0.00 Hz` | **G3 PASS** |
| **4% Speed Droop** (`0.35 pu @ 0.8 PF`) | `381.3 / 415.0 V` | `-8.13% / 0.00%` | `0.16 s` | `47.84 / 50.00 Hz` | `-4.33% / 0.00%` | `12.00 s` | `-0.67 Hz` | Droop Curve |
| **Leh Altitude `3,500 m`** (`0.35 pu`) | `381.3 / 415.0 V` | `-8.13% / 0.00%` | `0.16 s` | `47.82 / 50.00 Hz` | `-4.36% / 0.00%` | `2.62 s` | `-0.00 Hz` | **G3 PASS** |
| **Sudden Load Rejection** (`~0.79 → 0.12 pu`) | `415.0 / 477.4 V` | `0.00% / +15.04%` | `1.00 s` | `50.00 / 53.79 Hz` | `0.00% / +7.59%` | `3.92 s` | `+0.02 Hz` | **G2 PASS** |

### 3.3 AMF Breaker Timing & 12-Scenario Safety Verification (`results/amf_fault_scenarios_timeline.png`)
![AMF Fault Scenarios Timeline](results/amf_fault_scenarios_timeline.png)

Full automated report in [`results/amf_verification_report.md`](results/amf_verification_report.md):

| ID | Scenario | Category | Assertions | Blocked | Violations | Final State | Verdict |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :---: |
| `FS-01` | Complete Mains Blackout & Normal Restoration | Normal Cycle | 5/5 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-02` | Momentary Voltage Dip (Brownout Ride-Through) | Power Quality | 4/4 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-03` | Single-Phase Loss (Phase B Dropout) | Power Quality | 3/3 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-04` | Under-Frequency Drop & Over-Frequency Return | Power Quality | 3/3 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-05` | Simultaneous Dual-Close Command Injection | Interlock Attack | 3/3 | 4 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-06` | Operator Manual Override Collision | Interlock Attack | 3/3 | 2 | 0 | `MAINS_RESTORE_STABLE` | **PASS** |
| `FS-07` | Mains Breaker Welded Closed on Transfer to DG | Breaker Fault | 4/4 | 1 | 0 | `FAULT_LOCKOUT` | **PASS** |
| `FS-08` | DG Breaker Welded Closed on Return to Mains | Breaker Fault | 4/4 | 1 | 0 | `FAULT_LOCKOUT` | **PASS** |
| `FS-09` | DG Fail-to-Start (3 Crank Attempts Exhausted) | Engine Fault | 4/4 | 0 | 0 | `FAULT_LOCKOUT` | **PASS** |
| `FS-10` | Rapid Mains Chattering / Flickering Grid | Power Quality | 4/4 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-11` | Second Mains Failure During DG Cooldown | Transient Edge | 4/4 | 0 | 0 | `MAINS_HEALTHY` | **PASS** |
| `FS-12` | Critical Engine Fault Under Load + E-Stop | Engine Fault | 5/5 | 0 | 0 | `FAULT_LOCKOUT` | **PASS** |

Sample event log excerpt from `FS-05` (simultaneous `DUAL_CLOSE` injections during steady state and transfer):

```text
[  0.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[  1.0s] INFO      MAINS_HEALTHY → MAINS_FAIL_CONFIRM   | Mains out of window (0 V, 50.0 Hz, phase_ok=True).
[  4.0s] WARN      MAINS_FAILURE_CONFIRMED              | Debounce expired; opening MAINS_ACB and starting crank sequence.
[  9.0s] INFO      CRANK_DELAY → DG_WARMUP              | DG running; warming up and checking V/Hz stability.
[ 13.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[ 15.5s] INFO      DG_ACB_CLOSED                        | [FSM] DG breaker closed onto bus.
[ 17.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[ 20.0s] INFO      TRANSFER_TO_DG → MAINS_RESTORE_STABLE | Mains detected healthy; starting restoration stability timer.
```

### 3.4 Web Console Screenshots

#### Load Schedule, Power Triangle & Cat® DG Selection (`results/ui_sizing_noida.png`)
![Load Sizing Calculator UI](results/ui_sizing_noida.png)

#### AVR & Governor Oscilloscopes with Baseline Overlay (`results/ui_avr_governor.png`)
![AVR and Governor Transient UI](results/ui_avr_governor.png)

#### AMF Mimic Bus & Welded-Breaker Fault Replay (`results/ui_amf_switchgear.png`)
![AMF Switchgear UI](results/ui_amf_switchgear.png)

## 4. Repository Structure

```text
3-phase-dg-avr-amf-simulator/
├── backend/
│   ├── catalog.py                          # Representative Cat DG ladder, IS 7098 tables & 5 Indian site presets
│   ├── schemas.py                          # Pydantic v2 API & telemetry schemas
│   ├── sizing.py                           # Vector P/Q/S, SkVA dip, derating, cable & MCCB/ACB sizing
│   ├── transient.py                        # Coupled RK4 AVR + Governor ODE simulator
│   ├── amf_fsm.py                          # 10-state AMF FSM, dual interlock gate & 12 fault scenarios
│   └── main.py                             # FastAPI server serving REST endpoints + built frontend/dist
├── frontend/
│   ├── src/components/
│   │   ├── SizingPanel.tsx                 # Load schedule editor, derating sliders & cable/breaker sheet
│   │   ├── TransientPanel.tsx              # PID tuning panel, baseline compare & playback
│   │   ├── AmfPanel.tsx                    # Live operator console & 12-scenario replay matrix
│   │   ├── PowerTriangle.tsx               # SVG kW/kVAR/kVA & APFC phasor diagram
│   │   ├── OscilloscopeChart.tsx           # Multi-trace SVG chart with crosshair & ISO limits
│   │   └── SingleLineDiagram.tsx           # Mimic-bus SLD with 52a/52b & mechanical interlock bar
│   ├── dist/                               # Pre-built production bundle (runs without Node.js)
│   └── package.json
├── tests/
│   ├── test_amf_interlock.py               # 12 fault scenarios, all-state dual-close & 300-tick fuzz test
│   ├── test_sizing.py                      # PF vector sum, Star-Delta vs DOL, altitude derate, cable Vdrop
│   ├── test_transient.py                   # Equilibrium, step dip, load rejection, droop & altitude lag
│   └── test_api.py                         # FastAPI endpoint integration checks
├── scripts/
│   ├── generate_results.py                 # Regenerates matplotlib plots, CSVs, JSON & markdown report
│   └── capture_screenshots.py              # Playwright screenshot capture against running server
├── results/
│   ├── dg_sizing_altitude_and_starters.png # Derating curves, starter dip bars & 5-site comparison
│   ├── avr_governor_transient_response.png # PID tuning, droop/altitude & load rejection 4-panel plot
│   ├── amf_fault_scenarios_timeline.png    # Breaker timing diagrams for FS-01, FS-05, FS-07, FS-10
│   ├── ui_sizing_noida.png                 # Tab 1 screenshot (Noida preset)
│   ├── ui_sizing_leh.png                   # Tab 1 screenshot (Leh 3,500 m preset)
│   ├── ui_avr_governor.png                 # Tab 2 screenshot (Soft PID vs pinned baseline)
│   ├── ui_amf_switchgear.png               # Tab 3 screenshot (FS-07 welded breaker lockout)
│   ├── sizing_summary.csv
│   ├── transient_telemetry_log.csv
│   ├── amf_fault_matrix.csv
│   ├── amf_verification_report.md
│   └── test_results.json
├── .github/workflows/ci.yml                # GitHub Actions pytest pipeline
├── START_WINDOWS.bat                       # One-click Windows launcher
├── RUN_TESTS_WINDOWS.bat                   # One-click Windows test runner
├── run.sh                                  # macOS/Linux launcher
├── requirements.txt
├── requirements-dev.txt
└── LICENSE
```

## 5. How to Run Locally

### Windows (double-click, no VS Code or Node.js needed)
1. Click **`<> Code`** → **`Download ZIP`** and extract the folder.
2. Install Python 3 from [python.org/downloads](https://www.python.org/downloads/) (check **`Add python.exe to PATH`**).
3. Double-click **`START_WINDOWS.bat`**. First run sets up `.venv` and opens the browser automatically (`frontend/dist/` is already built).
4. Optional: double-click **`RUN_TESTS_WINDOWS.bat`** to run all 31 `pytest` checks.

### macOS / Linux
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=. .venv/bin/pytest -v
./run.sh
```

### Regenerating Plots & Reports
```bash
.venv/bin/pip install -r requirements-dev.txt
PYTHONPATH=. .venv/bin/python3 scripts/generate_results.py
```

### Frontend Development Mode (optional)
```bash
# Terminal 1
PYTHONPATH=. .venv/bin/uvicorn backend.main:app --reload --port 8000
# Terminal 2
cd frontend && npm install && npm run dev
```

## 6. Standards & Notes

- **Cat® genset catalog values** (`DE33E0`–`3516C`, `Xd″`, `Xd'`, `H`, fuel burn) in `backend/catalog.py` are representative figures for engineering sizing studies; always verify final project specifications against official manufacturer rating sheets / SpecSizer.
- **Standards referenced:** ISO 8528-1 (site deration), ISO 8528-5 (G2/G3 transient limits), IS 7098 Part 1 (XLPE 90 °C armoured cables), IS/IEC 60947-2 (MCCB/ACB switchgear).
- Licensed under the [MIT License](LICENSE).
