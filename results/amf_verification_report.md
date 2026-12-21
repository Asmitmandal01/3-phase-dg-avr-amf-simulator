# AMF Changeover Safety Verification Report

- **Total scenarios:** 12
- **Passed:** 12 / 12
- **Interlock violations (`Q1 AND Q2`):** 0
- **Blocked unsafe commands / weld lockouts:** 8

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

## Sample Event Trace (`FS-05`: Simultaneous Dual-Close Attack)

```text
[  0.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[  1.0s] INFO      MAINS_HEALTHY → MAINS_FAIL_CONFIRM   | Mains out of window (0 V, 50.0 Hz, phase_ok=True).
[  4.0s] WARN      MAINS_FAILURE_CONFIRMED              | Debounce expired; opening MAINS_ACB and starting crank sequence.
[  4.0s] INFO      MAINS_FAIL_CONFIRM → CRANK_DELAY     | Initiating DG crank delay.
[  6.0s] INFO      DG_CRANK_START                       | Crank attempt 1/3.
[  9.0s] INFO      CRANK_DELAY → DG_WARMUP              | DG running; warming up and checking V/Hz stability.
[ 13.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[ 14.0s] INFO      DG_WARMUP → DEAD_TIME_TO_DG          | DG warm-up complete; observing Break-Before-Make dead-time.
[ 15.5s] INFO      DG_ACB_CLOSED                        | [FSM] DG breaker closed onto bus.
[ 15.5s] INFO      DEAD_TIME_TO_DG → TRANSFER_TO_DG     | Load transferred to DG.
[ 17.5s] INTERLOCK INTERLOCK_BLOCK_DUAL_CLOSE           | [FAULT_INJECT] Simultaneous MAINS + DG close command rejected by mechanical & software interlock.
[ 20.0s] INFO      TRANSFER_TO_DG → MAINS_RESTORE_STABLE | Mains detected healthy; starting restoration stability timer.
[ 30.0s] INFO      MAINS_STABLE                         | Mains stable; opening DG_ACB for Break-Before-Make return transfer.
[ 30.0s] INFO      MAINS_RESTORE_STABLE → DEAD_TIME_TO_MAINS | Observing Break-Before-Make dead-time before Mains close.
```
