# 3-Phase Diesel Generator (DG) Sizing, AVR & AMF Switchgear Simulator

An industrial electrical power systems engineering simulator targeting **Gainwell Energy & Power Systems (Cat® Gensets)** workflows:

1. **Load & Sizing Calculator (`ISO 8528-1`, `IS 7098`, `IS/IEC 60947-2`)** — Vector power summation (`kW`, `kVAR`, `kVA`, lagging `PF`), DOL / Star-Delta / Soft-Starter / VFD motor-starting kVA, North India high-altitude & ambient derating (e.g., Leh 3,500 m, Shimla 2,200 m, Noida 42 °C), Cat® Prime/Standby rating selection, XLPE cable sizing with 3-phase voltage drop check, MCCB/ACB rating with `Icu` fault coordination, and APFC advisory.
2. **AVR & Governor Transient Simulation (`ISO 8528-5`)** — Coupled **4th-order Runge-Kutta (RK4)** dynamic model combining a simplified 1-axis synchronous alternator (`Xd'`, `Td0'`), brushless PMG/AREP exciter PID AVR with anti-windup, diesel rotor swing equation (`2H dω/dt = Pm - Pe - DΔω`), turbocharger lag with altitude derating, and Isochronous / Speed-Droop PID governor.
3. **AMF Changeover FSM & Dual-Layer Safety Interlock Verification** — Break-Before-Make finite-state machine (`MAINS_HEALTHY → MAINS_FAIL_CONFIRM → CRANK_DELAY → DG_WARMUP → DEAD_TIME_TO_DG → TRANSFER_TO_DG → MAINS_RESTORE_STABLE → DEAD_TIME_TO_MAINS → COOLDOWN`) with `52a/52b` auxiliary feedback, mechanical walking-beam interlock, breaker weld detection, and **12 automated pytest fault scenarios** + randomized adversarial fuzzing proving **0 interlock violations**.

## Resume Bullet (X–Y–Z Format)

> Automated 3-phase diesel generator sizing and AMF changeover verification with zero interlock violations across 12 fault scenarios by building a Python/web simulator modeling power factor, motor-starting kVA, altitude derating, and AVR/governor step-load recovery.

## Quick Start

### Windows (No Coding / No VS Code Needed)
1. Click the green **`<> Code`** button above → **`Download ZIP`**.
2. Right-click the downloaded ZIP → **Extract All...** → **Extract**.
3. Install **Python 3** from [python.org/downloads](https://www.python.org/downloads/) *(first time only — **tick `Add python.exe to PATH`** on the first screen)*.
4. Open the extracted folder and **double-click `START_WINDOWS.bat`**.
   - First run installs the free Python packages automatically (~30–60 s).
   - Your browser opens straight to the simulator (no Node.js needed — `frontend/dist/` is pre-built!).
5. Optional: **double-click `RUN_TESTS_WINDOWS.bat`** to run all **31 automated tests** (proving all 12 AMF fault scenarios pass with **0 interlock violations**).

### Developer / macOS / Linux Setup

#### 1. Run Automated Verification (`pytest`)
```bash
PYTHONPATH=. .venv/bin/pytest -v
```
Tests include:
- All **12 AMF fault scenarios** (`FS-01` through `FS-12`) + dual-close attacks across every state + 300-tick randomized fuzz test
- Vector `kVA` / `PF`, Star-Delta vs DOL starting ratio, Leh 3,500 m derating, IS 7098 cable voltage-drop upsizing, and Cat® preset sizing
- RK4 steady-state invariance, step-load dip/recovery, load rejection overspeed/swell, isochronous vs speed droop, and altitude turbo lag
- FastAPI integration tests

### 2. Build & Launch Web Console
```bash
chmod +x run.sh
./run.sh
```
For active frontend development with hot reload:
```bash
# Terminal 1 (API)
PYTHONPATH=. .venv/bin/python3 -m uvicorn backend.main:app --reload --port 8000
# Terminal 2 (Vite dev server)
cd frontend && npm run dev
```

## 12 Verified AMF Fault Scenarios

| ID | Scenario | Category | Key Safety Assertion |
|---|---|---|---|
| `FS-01` | Complete Mains Blackout & Normal Restoration | Normal Cycle | Break-Before-Make dead times + full return to `MAINS_HEALTHY` |
| `FS-02` | Momentary Voltage Dip (Brownout Ride-Through) | Power Quality | 1.5 s sag rides through 3.0 s debounce without cranking |
| `FS-03` | Single-Phase Loss (Phase B Dropout) | Power Quality | Controlled transfer protects 3-phase motors |
| `FS-04` | Under-Frequency Drop & Over-Frequency Return | Power Quality | Rejects 52.8 Hz grid return; waits for 50 Hz window |
| `FS-05` | Simultaneous Dual-Close Command Injection | Interlock Attack | Blocks all 4 `DUAL_CLOSE` injections; 0 violations |
| `FS-06` | Operator Manual Override Collision | Interlock Attack | `52b` blocks override without nuisance-tripping live breaker |
| `FS-07` | Mains Breaker Welded Closed on Transfer to DG | Breaker Fault | Detects stuck `52a`; locks out DG breaker in `FAULT_LOCKOUT` |
| `FS-08` | DG Breaker Welded Closed on Return to Mains | Breaker Fault | Detects stuck `52a`; keeps Mains locked open |
| `FS-09` | DG Fail-to-Start (3 Crank Attempts Exhausted) | Engine Fault | Exhausts 3 retries + rest cycles; locks out safely |
| `FS-10` | Rapid Mains Chattering / Flickering Grid | Power Quality | Stability timer holds DG steady; zero breaker chattering |
| `FS-11` | Second Mains Failure During DG Cooldown | Transient Edge | Hot re-transfer via dead-time skipping crank cycle |
| `FS-12` | Critical Engine Fault Under Load + E-Stop | Engine Fault | Immediate DG trip; refuses unsafe close onto dead Mains |

## Engineering Notes & Disclaimer

- Cat® genset ratings (`DE33E0`–`3516C`) and subtransient/transient parameters are **representative catalog values** for educational & portfolio engineering sizing studies. Always validate final project tenders against official Caterpillar® Electric Power SpecSizer / Gas & Diesel rating sheets and Gainwell application engineering guides.
- Cable sizing references **IS 7098 (Part 1)** XLPE 90 °C armoured cable ampacity and AC impedance tables; switchgear frames follow **IS/IEC 60947-2**.
