# Korg MS-20 — Rev 1 (Korg35) & Rev 2 (LM13600 OTA) Validation Report

**Offline Reference Script:** `references/hardware/offline/ms20_ref.py` (independent coupled nodal KCL solver with trapezoidal `TrapCap` and damped Newton-Raphson in SI units)
**Blood Implementation:** `instruments/ms20.blood` & `instruments/ms20_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Korg MS-20 Rev 1 or Rev 2 unit captures exist in this repository. All metrics below verify numerical agreement, filter slope/resonance physics, solver convergence, and Rev 1 vs Rev 2 nonlinear distinction against the independent offline circuit simulator.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Rev 1 Korg35 6 dB/oct HPF (`C=10 nF`) & 12 dB/oct LPF (`C=3.3 nF`) Sallen-Key + antiparallel 1S1588/1N4148 feedback diodes | `Circuit-derived` | `unverified` |
| Rev 2 LM13600 OTA 6 dB/oct HPF (`C=10 nF`) & 12 dB/oct LPF (`C=3.3 nF`) Sallen-Key + smooth OTA saturation | `Circuit-derived` | `unverified` |
| Dual VCOs (VCO1 tri/saw/PWM/noise, VCO2 saw/sq/narrow-pulse/XOR ring-mod) | `Approximation` | `unverified` |
| EG1 (Delay/Attack/Release) & EG2 (Hold/Attack/Decay/Sustain/Release) | `Approximation` | `unverified` |
| VCA & Mixer Headroom | `Approximation` | `unverified` |
| Retake Host Stage (gain, pan, soft-knee limiter) | `Approximation` | N/A (host boundary) |

---

## 2. Reproducible Verification Commands

```sh
python3 references/hardware/offline/ms20_ref.py
blood check instruments
blood test instruments --release -k ms20
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at VCF input / VCA output.**

---

## 3. Offline Circuit Reference Measurements (`ms20_ref.py`, 4× OS = 192 kHz)

### 3.1 Small-Signal LPF (12 dB/oct, `fc = 1000 Hz`) & HPF (6 dB/oct, `fc = 400 Hz`)

| Filter & Setting | 100 Hz | 200 Hz | 400 Hz | 500 Hz | 1000 Hz | 2000 Hz | 4000 Hz |
|---|---|---|---|---|---|---|---|
| Rev 1 LPF (`k = 0.0`) | `-0.095 dB` | — | — | `-1.946 dB` | `-6.027 dB` | `-13.989 dB` | `-24.636 dB` |
| Rev 1 LPF (`k = 1.5`) | `+0.067 dB` | — | — | `+2.001 dB` | `+5.709 dB` | `-10.040 dB` | `-23.633 dB` |
| Rev 2 LPF (`k = 0.0`) | `-0.095 dB` | — | — | `-1.945 dB` | `-6.026 dB` | `-13.986 dB` | `-24.633 dB` |
| Rev 2 LPF (`k = 1.5`) | `+0.068 dB` | — | — | `+2.030 dB` | `+6.000 dB` | `-10.008 dB` | `-23.625 dB` |
| Rev 1 HPF (`k = 0.0`) | `-12.306 dB` | `-6.991 dB` | `-3.011 dB` | — | `-0.645 dB` | — | `-0.043 dB` |
| Rev 1 HPF (`k = 1.5`) | `-11.296 dB` | `-3.038 dB` | `+8.728 dB` | — | `+1.903 dB` | — | `+0.118 dB` |
| Rev 2 HPF (`k = 0.0`) | `-12.308 dB` | `-6.992 dB` | `-3.012 dB` | — | `-0.645 dB` | — | `-0.043 dB` |
| Rev 2 HPF (`k = 1.5`) | `-11.293 dB` | `-3.011 dB` | `+9.017 dB` | — | `+1.919 dB` | — | `+0.119 dB` |

- **Zero passband bass loss:** Increasing LPF resonance from `k = 0` to `k = 1.5` leaves 100 Hz gain at `~0.0 dB` (`-0.095` -> `+0.067 dB`), matching the Sallen-Key topology.
- **Serial HPF(200 Hz) -> LPF(2000 Hz) (`k = 0`):** `50 Hz = -12.32 dB`, `200 Hz = -3.10 dB`, `630 Hz = -1.24 dB` (passband), `2000 Hz = -6.07 dB`, `8000 Hz = -24.71 dB` on both revisions.

### 3.2 Nonlinear Overdrive Harmonics (`f0 = 250 Hz`, `fc = 1000 Hz`, `k = 1.6`, 4× OS)

| Drive | Revision | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `H5` (dBc) | THD (%) | Max Iters / Retries / Fails |
|---|---|---|---|---|---|---|---|
| `0.05 Vpk` | Rev 1 (Korg35) | `-25.52` | `-79.56` | `-66.25` | `-93.23` | `0.050%` | `1 / 0 / 0` |
| `0.05 Vpk` | Rev 2 (LM13600) | `-25.52` | `-274.48` | `-77.74` | `-143.64` | `0.013%` | `1 / 0 / 0` |
| `0.50 Vpk` | Rev 1 (Korg35) | `-5.80` | `-51.33` | `-18.88` | `-26.03` | `12.431%` | `2 / 0 / 0` |
| `0.50 Vpk` | Rev 2 (LM13600) | `-5.52` | `-294.48` | `-38.41` | `-65.11` | `1.202%` | `2 / 0 / 0` |
| `1.50 Vpk` | Rev 1 (Korg35) | `+3.37` | `-62.02` | `-25.09` | `-30.38` | `6.334%` | `3 / 0 / 0` |
| `1.50 Vpk` | Rev 2 (LM13600) | `+3.96` | `-303.96` | `-23.87` | `-37.12` | `6.553%` | `2 / 0 / 0` |

At moderate resonant drive (`0.50 Vpk`), Rev 1's antiparallel 1S1588 diode clipper bites sharply (`12.43%` THD, `+19.53 dB` higher H3 and `+39.08 dB` higher H5 than Rev 2's smooth LM13600 OTA). At high drive (`1.50 Vpk`), Rev 1 retains `+6.74 dB` stronger H5 and audible even-order asymmetry (`H2 = -62 dBc`).

### 3.3 Self-Oscillation Threshold & Settled Limit Cycle (`fc = 1000 Hz`, 4× OS)

| Revision | Onset `k` | Settled Freq (`k=2.35`) | Settled Peak | `H2` (dBc) | `H3` (dBc) | THD (%) | Failures |
|---|---|---|---|---|---|---|---|
| Rev 1 (Korg35) | `2.04` | `987.08 Hz` | `0.1983 V` | `-42.15` | `-25.49` | `5.390%` | `0` |
| Rev 2 (LM13600) | `2.02` | `809.62 Hz` | `1.4499 V` | `-95.58` | `-28.37` | `3.820%` | `0` |

### 3.4 Step-Size Convergence (`fc = 1200 Hz`, `k = 1.4`, `f_probe = 300 Hz`)

| Revision | `2×` (96 kHz) | `4×` (192 kHz) | `8×` (384 kHz) | `|4× - 8×|` | Budget (`< 0.1 dB`) |
|---|---|---|---|---|---|
| Rev 1 (Korg35) | `+0.43769 dB` | `+0.43767 dB` | `+0.43766 dB` | `0.00001 dB` | PASS (offline) |
| Rev 2 (LM13600) | `+0.44327 dB` | `+0.44324 dB` | `+0.44324 dB` | `0.00000 dB` | PASS (offline) |

---

## 4. Open Items

1. Physical bench recordings of both a KLM-126 (Rev 1 Korg35) and KLM-304 (Rev 2 LM13600) MS-20 unit are required before upgrading any block to `Hardware-validated`.
2. Measure exact VCO Hz/V reset pulse width, EG1/EG2 transistor switch thresholds, and ESP external-input gain staging on hardware.
