# Oberheim OB-Xa — Revision 1 Validation Report

**Offline Reference Script:** `references/hardware/offline/obxa_ref.py` (Python 3 stdlib, coupled KCL + trapezoidal `TrapCap` + damped Newton-Raphson)
**Blood Implementation:** `instruments/obxa.blood` & `instruments/obxa_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Oberheim OB-Xa audio or internal oscilloscope captures exist in this repository. Offline simulation results below verify numerical convergence, 2-pole vs 4-pole transfer physics, resonance behavior, large-signal saturation, and deterministic voice-card trim spread only; they do **not** constitute `Hardware-validated` proof.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Switchable CEM3320 2-pole (12 dB/oct) & 4-pole (24 dB/oct) external RC network (`4× 300 pF`, `100 kOhm`, `±15 V`) | `Circuit-derived` | `unverified` |
| CEM3320 internal gain-cell compliance & Pin 8 resonance OTA differential pair | `Approximation` | `unverified` |
| Dual CEM3340 VCOs (saw/pulse/PWM, VCO 1 -> VCO 2 hard sync, Filter EG -> VCO 2, X-Mod) | `Circuit-derived` (routing) / `Approximation` (PolyBLEP core) | `unverified` |
| Dual CEM3310 exponential ADSR envelopes (5.0 V peak, 6.65 V attack rail, partial-charge retrigger) | `Circuit-derived` (RC charge) / `Approximation` (pot taper) | `unverified` |
| Voice VCA & Motherboard Per-Voice Pan-Pot Stereo Bus | `Circuit-derived` (bus layout) / `Approximation` (VCA knee) | `unverified` |
| Retake host gain & soft-knee safety limiter | `Approximation` | N/A (host stage) |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/obxa_ref.py
blood check instruments
blood test instruments --release -k obxa
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at VCF input.**

---

## 3. Offline Circuit Reference Measurements (`obxa_ref.py`)

### 3.1 Small-Signal Transfer Slopes (`fc = 1000 Hz`, `k_res = 0.0`, `0.02 Vpk`, 4× OS = 192 kHz)

| Frequency | 2-Pole (12 dB/oct) Gain | 4-Pole (24 dB/oct) Gain | Difference (4p − 2p) |
|---|---|---|---|
| `100 Hz` | `-0.105 dB` | `-0.209 dB` | `-0.104 dB` |
| `500 Hz` | `-1.953 dB` | `-3.906 dB` | `-1.953 dB` |
| `1000 Hz` (`fc`) | `-6.031 dB` | `-12.061 dB` | `-6.030 dB` |
| `2000 Hz` | `-13.988 dB` | `-27.976 dB` | `-13.988 dB` |
| `4000 Hz` | `-24.633 dB` | `-49.267 dB` | `-24.634 dB` |
| `8000 Hz` | `-36.357 dB` | `-72.713 dB` | `-36.356 dB` |
| **Slope (`4k -> 8k Hz`)** | **`-11.724 dB/oct`** | **`-23.446 dB/oct`** | **`2.00×` steeper** |

### 3.2 Resonance Peak & Passband Bass Retention (`fc = 1000 Hz`, `0.02 Vpk`, 4× OS)

- **2-Pole Mode (bandpass feedback `(v0 - v1)` into Pin 8 OTA):**
  - `k = 0.0`: passband `125 Hz = -0.153 dB`, cutoff `1 kHz = -6.031 dB`
  - `k = 1.0`: passband `125 Hz = +0.058 dB`, cutoff `1 kHz = -0.019 dB`
  - `k = 1.5`: passband `125 Hz = +0.114 dB`, cutoff `1 kHz = +5.982 dB`
  - `k = 1.8`: passband `125 Hz = +0.132 dB`, cutoff `1 kHz = +13.863 dB`
  - Self-oscillation onset: **`k = 2.05`** (bounded tail peak `0.9185 V`)
  - **Key physical signature:** Unity DC passband retention (no bass drop as resonance rises).
- **4-Pole Mode (negative feedback `-v3` into Pin 8 OTA):**
  - `k = 0.0`: passband `125 Hz = -0.306 dB`, cutoff `1 kHz = -12.061 dB`
  - `k = 1.0`: passband `125 Hz = -5.904 dB`, cutoff `1 kHz = -9.569 dB`
  - `k = 2.0`: passband `125 Hz = -9.403 dB`, cutoff `1 kHz = -6.061 dB`
  - `k = 3.0`: passband `125 Hz = -11.913 dB`, cutoff `1 kHz = -0.082 dB`
  - `k = 3.6`: passband `125 Hz = -13.136 dB`, cutoff `1 kHz = +7.718 dB`
  - Self-oscillation onset: **`k = 4.15`** (bounded tail peak `0.2748 V`)
  - **Key physical signature:** Natural `1/(1+k)` passband attenuation with zero artificial bass compensation.

### 3.3 Large-Signal Saturation (`f0 = 250 Hz`, `fc = 1000 Hz`, 4× OS)

| Mode & Drive | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `THD` (%) | Max Newton Iters | Retries / Failures |
|---|---|---|---|---|---|---|
| 2-Pole `0.05 V` (`k=1.2`) | `-25.66` | `-104.51` | `-121.98` | `0.001%` | 1 | `0 / 0` |
| 2-Pole `1.00 V` (`k=1.2`) | `+0.36` | `-78.42` | `-69.93` | `0.034%` | 1 | `0 / 0` |
| 2-Pole `3.50 V` (`k=1.2`) | `+11.24` | `-66.81` | `-48.09` | `0.397%` | 2 | `0 / 0` |
| 4-Pole `0.05 V` (`k=2.4`) | `-36.06` | `-111.75` | `-110.52` | `0.000%` | 1 | `0 / 0` |
| 4-Pole `1.00 V` (`k=2.4`) | `-10.02` | `-85.69` | `-58.47` | `0.119%` | 1 | `0 / 0` |
| 4-Pole `3.50 V` (`k=2.4`) | `+1.01` | `-74.23` | `-36.64` | `1.472%` | 2 | `0 / 0` |

### 3.4 Step-Size Convergence (`fc = 1200 Hz`, `f0 = 300 Hz`, `0.05 Vpk`)

| Mode | 2× (96 kHz) | 4× (192 kHz) | 8× (384 kHz) | Delta 4× vs 8× | Budget (`< 0.1 dB`) |
|---|---|---|---|---|---|
| 2-Pole (`k = 1.0`) | `+0.25357 dB` | `+0.25356 dB` | `+0.25356 dB` | `0.00000 dB` | PASS (offline) |
| 4-Pole (`k = 2.0`) | `-8.92647 dB` | `-8.92650 dB` | `-8.92651 dB` | `0.00001 dB` | PASS (offline) |

---

## 4. Open Items & Unresolved Assumptions

1. **Physical OB-Xa bench captures (`unverified`):** No WAV/oscilloscope captures from a real OB-Xa exist in this repo. Held-out 2-pole/4-pole sweeps, hard-sync spectra, and X-Mod captures remain `unverified` until recorded per `captures.json`.
2. **CEM3320 internal saturation & Pin 8 OTA knee:** Macro-model parameters (`I_comp = 40 uA`, `res_atten = 0.015`) should be cross-checked against physical THD curves across drive levels.
