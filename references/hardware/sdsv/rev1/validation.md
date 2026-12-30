# Simmons SDS-V (1981) — Revision 1 Validation Report

**Offline Reference Script:** `references/hardware/offline/sdsv_ref.py` (Python 3 stdlib, KCL + trapezoidal capacitor companion + damped Newton-Raphson)
**Blood Implementation:** `instruments/sdsv.blood` & `instruments/sdsv_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Simmons SDS-V recordings or oscilloscope captures exist in this repository. Offline simulation and Blood circuit tests verify numerical convergence, RC envelope physics, CEM3320 4-pole filter response, CR click differentiation, and dual-VCA balance only; they do **not** constitute `Hardware-validated` proof.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| ±15 V rails & module signal-chain routing | `Circuit-derived` | `unverified` |
| Pitch-bend & filter-sweep RC decay envelopes (`CapCompanion`) | `Circuit-derived` | `unverified` |
| Triangle-core VCO + BJT differential-pair sine shaper | `Approximation` | `unverified` |
| CEM3320 4-pole VCF (`4 × 300 pF`, `100 kΩ`, Pin 8/9 resonance) | `Circuit-derived` (external) / `Approximation` (internal OTA) | `unverified` |
| Click transient CR differentiator (`10 nF`, `22 kΩ`, `τ = 220 µs`) | `Circuit-derived` (CR) / `Approximation` (shaping) | `unverified` |
| Dual OTA VCA (Tone + Noise) & Cymbal 6-oscillator cluster | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/sdsv_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at module output / VCF input.**

---

## 3. Offline Circuit Reference Measurements

### 3.1 VCO Pitch-Bend RC Envelope & BJT Sine Shaper (`C = 1.0 µF`, `R = 47 kΩ`, `τ = 47.0 ms`, `f_base = 80 Hz`)

| Time (ms) | `v_env` (V) | Exact `5·exp(-t/τ)` (V) | Instantaneous `f` (Hz) |
|---|---|---|---|
| `0.0 ms` | `5.00000` | `5.00000` | `452.548 Hz` |
| `10.0 ms` | `4.04173` | `4.04173` | `324.661 Hz` |
| `47.0 ms` (`1τ`) | `1.83940` | `1.83940` | `151.338 Hz` |
| `94.0 ms` (`2τ`) | `0.67668` | `0.67668` | `101.144 Hz` |
| `188.0 ms` (`4τ`) | `0.09158` | `0.09158` | `82.580 Hz` |

- Maximum trapezoidal RC envelope error across 200 ms: **`< 1e-6 V`** (`0.0000000 V` rounded to 7 decimals).
- Steady-state BJT triangle-to-sine shaper at `80 Hz`: `H1 = +5.81 dBV`, `H3 = -42.39 dBc`, `H5 = -39.48 dBc`, `THD = 1.306%` (warm odd-harmonic rounding characteristic of analog triangle-to-sine drum VCOs).

### 3.2 CEM3320 4-Pole Drum VCF Step-Size Convergence (`fc = 1500 Hz`, `k_res = 2.2`, `400 Hz` @ `0.02 Vpk`)

| Internal Rate | Passband Gain (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-9.60844 dB` | `0.00006 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-9.60850 dB` | `0.00001 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-9.60851 dB` | reference | PASS (offline) |

### 3.3 CEM3320 Cutoff × Resonance Matrix (Gain at `f = fc`, 4× OS)

| `fc` (Hz) | `k = 0.0` | `k = 1.5` | `k = 2.8` | `k = 3.6` |
|---|---|---|---|---|
| 400 Hz | `-13.193 dB` | `-9.787 dB` | `-5.231 dB` | `-0.828 dB` |
| 1200 Hz | `-12.428 dB` | `-8.577 dB` | `-2.868 dB` | `+4.281 dB` |
| 3000 Hz | `-12.209 dB` | `-8.228 dB` | `-2.148 dB` | `+6.177 dB` |
| 6000 Hz | `-12.174 dB` | `-8.172 dB` | `-2.029 dB` | `+6.504 dB` |

- **Dynamic filter sweep (`5500 Hz → 450 Hz`, `τ = 33 ms`, `k = 2.5`):** early RMS `0.03740 V` vs late RMS `0.00163 V` (**`27.22 dB`** sweep attenuation), `max_newton_iters = 2`, `0` retries, `0` failures.

### 3.4 Click Transient CR Differentiator (`C = 10 nF`, `R = 22 kΩ`, `τ = 220 µs`, `+10 V` trigger)

| Metric | Offline Reference Value |
|---|---|
| Peak voltage | `9.0783 V` |
| Peak time | `41.67 µs` |
| Voltage at `1.0 ms` | `0.11644 V` (`< 1.3%` of peak) |

### 3.5 Dual OTA VCA Tone / Noise Balance Sweep

| Balance (`0 = Tone`, `1 = Noise`) | `tone_rms_v` | `noise_rms_v` | `mix_rms_v` |
|---|---|---|---|
| `0.00` | `0.37914 V` | `0.00000 V` | `0.37914 V` |
| `0.25` | `0.28436 V` | `0.07934 V` | `0.29440 V` |
| `0.50` | `0.18957 V` | `0.15868 V` | `0.24592 V` |
| `0.75` | `0.09479 V` | `0.23802 V` | `0.25526 V` |
| `1.00` | `0.00000 V` | `0.31736 V` | `0.31736 V` |

---

## 4. Open Items

1. Physical Simmons SDS-V hardware captures (`unverified`) are required before upgrading any block to `Hardware-validated`.
2. Panel pot tapers and piezo pad velocity curves remain nominal approximations until measured on a physical SDS-V brain.
