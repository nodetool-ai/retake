# Prophet-X 5 — Revision 3 (CEM3320) Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/prophetx.blood`, single shared `ProphetFilter.tick` with `bass_c = 0.02 * res_curve`)
**Offline Reference Script:** `references/hardware/offline/prophetx_filters_ref.py` (Python 3.15 stdlib, KCL + trapezoidal capacitor companion + damped Newton-Raphson)
**Hardware Validation Status:** **`unverified`** — no physical Prophet-5 Rev 3 recordings or internal oscilloscope captures exist in this repository. Offline simulation results below verify numerical convergence, small-signal pole physics, and relative harmonic behavior of the circuit-derived/macro-model network only; they do **not** constitute `Hardware-validated` proof.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| 4-pole external RC topology ($4 \times 300\text{ pF}$, $100\text{ k}\Omega$ summing/feedback, ±15 V) | `Circuit-derived` | `unverified` on physical unit |
| CEM3320 linearized OTA gain cells & saturation knee | `Approximation` | `unverified` |
| Pin 8/9 resonance VCA & feedback compliance | `Approximation` | `unverified` |
| Voice VCO / Poly-Mod / CEM3310 EG / VCA | `Circuit-derived` (routing) / `Approximation` (IC internals) | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/prophetx_filters_ref.py
python3 references/hardware/offline/run_all.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at VCF input.**

---

## 3. Offline Circuit Reference Measurements (Rev 3 CEM3320)

### 3.1 Single Loaded Pole (`C_P = 300 pF`, `R_leak = 20 MOhm`, `fc = 1000 Hz`, 4× OS = 192 kHz)

| Metric | Offline Reference Value | Theoretical Unloaded / Note |
|---|---|---|
| DC bias at `v_in = 0.0 V` | `0.000000000 V` | Exact zero quiescent offset |
| DC bias at `v_in = +0.010 V` | `+0.0097416 V` | Loaded DC attenuation from `R_leak = 20 MOhm` (`-0.227 dB`) |
| 10–90% step rise time | `343.75 us` | Unloaded `ln(9)/(2*pi*1000) = 349.70 us` (shorter due to parallel `R_leak`) |
| AC gain @ 200 Hz | `-0.3892 dB` (`-101.03 deg`) | Passband |
| AC gain @ 1000 Hz | `-3.1262 dB` (`-134.25 deg`) | `-3.01 dB` unloaded + `-0.12 dB` loading |
| AC gain @ 4000 Hz | `-12.3307 dB` (`-165.63 deg`) | `-12.30 dB` unloaded |

### 3.2 4-Pole Step-Size Convergence (`fc = 1200 Hz`, `k_res = 2.0`, `300 Hz` @ `0.01 Vpk`)

| Internal Rate | Passband Gain (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-9.19957 dB` | `0.00003 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-9.19960 dB` | `0.00001 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-9.19961 dB` | reference | PASS (offline) |

### 3.3 Swept AC Gain at Cutoff `f = fc` (5 Cutoffs × 5 Resonances, `0.005 Vpk`, 4× OS)

| `fc` (Hz) | `k = 0.0` | `k = 1.0` | `k = 2.0` | `k = 3.0` | `k = 3.6` |
|---|---|---|---|---|---|
| 250 Hz | `-13.885 dB` | `-11.978 dB` | `-9.580 dB` | `-6.410 dB` | `-4.058 dB` |
| 600 Hz | `-12.810 dB` | `-10.566 dB` | `-7.547 dB` | `-2.964 dB` | `+1.471 dB` |
| 1200 Hz | `-12.428 dB` | `-10.058 dB` | `-6.794 dB` | `-1.538 dB` | `+4.278 dB` |
| 2500 Hz | `-12.236 dB` | `-9.802 dB` | `-6.411 dB` | `-0.786 dB` | `+5.935 dB` |
| 5000 Hz | `-12.173 dB` | `-9.718 dB` | `-6.284 dB` | `-0.533 dB` | `+6.515 dB` |

*(Note: Unloaded 4-pole gain at `f = fc` with `k = 0` is `-12.041 dB`; lower `fc` shows increasing shunt damping from `R_leak = 20 MOhm` as `g_m = 2*pi*fc*C_P` decreases.)*

### 3.4 Nonlinear Overdrive Harmonics (`f0 = 250 Hz`, `fc = 1000 Hz`, `k_res = 2.5`, 4× OS)

| Input Drive | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `H4` (dBc) | `H5` (dBc) | THD (%) | Max Newton Iters | Retries / Failures |
|---|---|---|---|---|---|---|---|---|
| Low (`0.01 Vpk`) | `-50.57` | `-108.26` | `-126.14` | `-204.20` | `-233.65` | `0.000%` | 1 | `0 / 0` |
| Mid (`0.15 Vpk`) | `-27.05` | `-84.71` | `-79.04` | `-133.62` | `-139.53` | `0.013%` | 1 | `0 / 0` |
| High (`0.60 Vpk`) | `-14.99` | `-72.13` | `-54.18` | `-97.35` | `-90.79` | `0.197%` | 2 | `0 / 0` |

- **Loaded self-oscillation onset at `fc = 1000 Hz`:** `k_osc ≈ 4.60` (settled tail peak `0.0849 V` at `k = 4.60`), reflecting finite `R_leak = 20 MOhm` shunt damping vs ideal lossless `k = 4.0` (with higher active FET/Darlington buffer impedance `R_leak = 500 MOhm` as used in `prophetx_filters.blood`, `k_osc` tracks `≈ 4.0` down to `20 Hz` without artificial feedback compensation).

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Rev 3 bench captures (`unverified`):** No WAV/oscilloscope captures from a real Prophet-5 Rev 3 exist in this repo. Held-out drive, cutoff, resonance, and Poly-Mod comparisons remain `unverified` until captures are recorded per `captures.json`.
2. **CEM3320 internal saturation knee (`V_lin = 0.28 V`):** Fitted macro-model parameter; must be re-calibrated against physical THD curves (H2–H5 at `-30 / -12 / -2 dBu`).
3. **Blood vs Offline Cross-Check:** Blood `instruments/prophetx_filters.blood` and `instruments/prophetx_circuit_tests.blood` should cross-check single-pole step rise time, 4× vs 8× convergence (`< 0.1 dB`), zero artificial bass compensation, and clean odd-dominant Rev 3 vs asymmetric Rev 2 harmonic separation.
