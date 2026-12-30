# MOOGX D — Minimoog Model D Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/moogx.blood`, biased ADAA tanh `cp3` mixer + `MoogLadder.tick_sub` with `filter_bass_comp`)
**Offline Reference Script:** `references/hardware/offline/moogx_ladder_ref.py` (exact Ebers-Moll Q1 CE + Q2 EF BJT mixer + coupled 4-stage NPN transistor ladder solver)
**Hardware Validation Status:** **`unverified`** — no physical Minimoog Model D recordings exist in this repository. Offline results verify exact Ebers-Moll DC operating points, asymmetric mixer clipping, ladder step-size convergence, natural bass loss vs emphasis, and multi-oscillator overload harmonics.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Board 4 discrete Q1 CE + Q2 EF BJT mixer (`±10 V`, Ebers-Moll 2N3904/2N3392) | `Circuit-derived` | `unverified` on physical Board 4 |
| Ladder input attenuator (`10 kΩ / 220 Ω`) & 4-stage `0.068 uF` NPN ladder | `Circuit-derived` | `unverified` |
| Optional External Input feedback loop (`V_clip = 2.2 V`, `R_ext_in = 47 kΩ`) | `Circuit-derived` / `Approximation` | `unverified` |
| 304B VCO waveshaping & Board 2 dual ADS contours | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/moogx_ladder_ref.py
python3 references/hardware/offline/run_all.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at VCA output.**

---

## 3. Offline Circuit Reference Measurements (Minimoog Model D Board 4)

### 3.1 Q1 CE + Q2 EF Discrete Mixer Ebers-Moll DC Operating Point (`+10 V` Rail, `T = 300 K`)

Nominal parts: `R_c = 4.7 kΩ`, `R_e = 470 Ω`, `R_f = 82 kΩ`, `R_b2 = 33 kΩ`, `R_e2 = 4.7 kΩ`, `R_sum = 33 kΩ`, `I_s = 1e-14 A`, `β_F = 200`, `β_R = 4`, `V_T = 25.852 mV`.

| Node / Quantity | Exact Ebers-Moll DC Solution |
|---|---|
| `V_b1` (Q1 Base) | `+1.1815 V` |
| `V_e1` (Q1 Emitter) | `+0.5240 V` |
| `V_c1` (Q1 Collector) | `+4.5721 V` |
| `V_out_e2` (Q2 Emitter Output) | `+3.9221 V` |
| `I_c1` (Q1 Quiescent Collector Current) | `1.1094 mA` |
| `I_b1` (Q1 Base Current) | `5.5468 uA` |

### 3.2 Mixer Q2 Static Asymmetric Transfer Curve (`V_ac_out` relative to DC vs `V_in` via `33 kΩ`)

| `V_in` | `-3.00 V` | `-2.00 V` | `-1.25 V` | `-0.50 V` | `0.00 V` | `+0.50 V` | `+1.25 V` | `+2.00 V` | `+3.00 V` |
|---|---|---|---|---|---|---|---|---|---|
| `V_q2_ac` | `+4.1119 V` | `+2.7759 V` | `+1.7417 V` | `+0.6983 V` | `0.0000 V` | `-0.6993 V` | `-1.7482 V` | `-2.7926 V` | `-3.5075 V` |

*Inverting CE topology exhibits clear polarity asymmetry at high drive (`+4.112 V` vs `-3.507 V` at `±3.00 V`) as Q1 enters collector saturation earlier on positive input swings.*

### 3.3 4-Stage Ladder Step-Size Convergence & Natural Bass Loss

- **Control current at `fc = 1000 Hz` (`C = 0.068 uF`, `V_T = 25.852 mV`):** `I_bias = 44.182 uA`.
- **Step-size convergence (`fc = 1000 Hz`, `k_emp = 2.0`, `250 Hz` @ `5 mV` ladder input):**
  - `2×` (96 kHz): `-8.91606 dB`
  - `4×` (192 kHz): `-8.91608 dB`
  - `8×` (384 kHz): `-8.91609 dB` → **`delta(4× vs 8×) = 0.00001 dB`** (budget `< 0.1 dB`: PASS offline).
- **Natural bass loss vs emphasis (`100 Hz` sine, `fc = 1500 Hz`, uncompensated):**

| Emphasis `k` | Measured `100 Hz` Gain (norm, dB) | Theoretical DC `20 log10(1/(1+k))` |
|---|---|---|
| `0.0` | `-0.092 dB` | `0.000 dB` |
| `1.0` | `-5.988 dB` | `-6.021 dB` |
| `2.0` | `-9.504 dB` | `-9.542 dB` |
| `3.0` | `-12.006 dB` | `-12.041 dB` |
| `3.8` | `-13.592 dB` | `-13.625 dB` |

### 3.4 Combined Mixer + Attenuator + Ladder Overload Harmonics (`200 Hz`, `fc = 1000 Hz`, `k = 2.0`, 4× OS)

| Drive Case | `V_osc` Peak | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `H4` (dBc) | `H5` (dBc) | THD (%) | Max Newton Iters | Retries / Failures |
|---|---|---|---|---|---|---|---|---|---|
| 1 Osc (`1.25 V`) | `1.25 V` | `-10.81` | `-59.57` | `-39.72` | `-80.97` | `-63.78` | `1.040%` | 1 | `0 / 0` |
| 2 Coherent (`2.50 V`) | `2.50 V` | `-4.84` | `-58.51` | `-26.10` | `-59.16` | `-40.53` | `5.048%` | 2 | `0 / 0` |
| 3 Osc Overload (`3.75 V`) | `3.75 V` | `-2.43` | `-19.96` | `-26.07` | `-23.03` | `-33.83` | `13.398%` | 2 | `0 / 0` |

*At 1–2 oscillators the symmetric ladder dominates (`H3 > H2`), while at 3-oscillator overload Q1 enters asymmetric collector saturation and `H2` surges from `-58.5 dBc` to `-20.0 dBc`!*

### 3.5 External Feedback Loop Sweep (`200 Hz` @ `1.25 Vpk`, `fc = 900 Hz`, `k = 1.5`, Inverting Q1 Return)

| Ext-FB Pot | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | THD (%) | Finite |
|---|---|---|---|---|---|
| `0.00` (unpatched) | `-9.13` | `-59.52` | `-32.86` | `2.283%` | `true` |
| `0.35` | `-9.68` | `-60.62` | `-33.85` | `2.035%` | `true` |
| `0.70` | `-10.19` | `-61.70` | `-34.92` | `1.799%` | `true` |
| `1.00` | `-10.61` | `-62.60` | `-35.89` | `1.609%` | `true` |

*(Note: With inverting Q1 mixer return and non-inverting VCA output, external feedback acts negatively in passband—lowering `H1` and linearizing—unless the output jack/return polarity is non-inverting or phase-shifted near `fc`. Confirm exact headphone-out polarity on physical hardware.)*

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Minimoog Model D captures (`unverified`):** Two-tone IMD, burst saturation recovery, self-oscillation pitch tracking, and headphone-jack return polarity remain `unverified` pending bench recordings.
2. **Blood Cross-Check:** `instruments/moogx_frontend.blood` and `instruments/moogx_circuit_tests.blood` should match the Q1/Q2 DC operating point (`Vb1 ≈ 1.18 V, Vc1 ≈ 4.57 V, Vout ≈ 3.92 V`), asymmetric transfer, `1/(1+k)` natural bass loss, and `H2` surge under 3-oscillator overload.
