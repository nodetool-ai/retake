# CR78 — Roland CR-78 CompuRhythm Validation Report

**Offline Reference Script:** `references/hardware/offline/cr78_ref.py` (3-node nonlinear active Bridged-T KCL solver with trapezoidal `TrapCap` companions + 2SC945 BJT envelope VCA model)
**Hardware Validation Status:** **`unverified`** — no physical Roland CR-78 recordings exist in this repository. Offline results verify exact analytical vs simulated Bridged-T resonant frequencies (`< 0.55%` error across all 10 resonators), step-size convergence (`1x/2x/4x`), op-amp `±13.5 V` accent rail clamping, and BJT VCA exponential decay envelopes across the full voice bank.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Active Bridged-T resonators (`C1, C2, R1, R2, R_in`, uPC4558C `±13.5 V` rails) | `Circuit-derived` | `unverified` on physical VG-11 |
| 2SC945 BJT envelope-gated VCA stages (RC discharge + `0.58 V` `V_be` knee) | `Circuit-derived` / `Approximation` | `unverified` |
| 3-oscillator Metallic Square Cluster & Cowbell Dual Oscillators | `Approximation` | `unverified` |
| Avalanche BJT White Noise & Guiro Scrape Oscillator | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/cr78_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `10.0 V` at VG-11 summing bus output.**

---

## 3. Offline Circuit Reference Measurements (VG-11 Voice Board, 96 kHz / 2× OS)

### 3.1 Active Bridged-T Resonator Voice Bank (`V_trig = 12 V`, `tau_trig = 0.12 ms`)

| Voice / Stage | `f0` Theory (Hz) | `f0` Measured (Hz) | Freq Error (%) | `Q` Theory | `tau` Theory (ms) | Peak (V) | Max Newton Iters | Retries / Failures |
|---|---|---|---|---|---|---|---|---|
| `bass_drum` | `62.602` | `62.742` | `0.224%` | `12.294` | `62.510` | `7.2860` | 2 | `0 / 0` |
| `snare_body` | `199.118` | `199.373` | `0.128%` | `16.514` | `26.400` | `13.5151` | 4 | `0 / 0` |
| `rimshot_hi` | `1714.707` | `1712.924` | `0.104%` | `25.318` | `4.700` | `13.5672` | 6 | `0 / 0` |
| `rimshot_lo` | `476.899` | `475.870` | `0.216%` | `7.416` | `4.950` | `7.0353` | 2 | `0 / 0` |
| `low_conga` | `187.039` | `187.428` | `0.208%` | `28.440` | `48.400` | `13.5315` | 5 | `0 / 0` |
| `low_bongo` | `329.966` | `330.471` | `0.153%` | `34.208` | `33.000` | `13.5538` | 4 | `0 / 0` |
| `high_bongo` | `547.186` | `547.610` | `0.077%` | `30.943` | `18.000` | `13.5618` | 5 | `0 / 0` |
| `clave` | `2469.755` | `2465.125` | `0.187%` | `37.553` | `4.840` | `13.5985` | 12 | `0 / 0` |
| `metal_beat_bp` | `3707.225` | `3687.156` | `0.541%` | `14.349` | `1.232` | `13.5566` | 10 | `0 / 0` |
| `guiro_wood_bp` | `1430.963` | `1428.871` | `0.146%` | `11.832` | `2.632` | `13.5524` | 6 | `0 / 0` |

### 3.2 Bass Drum Step-Size Convergence & Hard Accent Saturation

- **Step-size convergence (`bass_drum`):**
  - `1×` (48 kHz): `62.742 Hz`, `peak = 7.6011 V`, `tau = 52.712 ms`
  - `2×` (96 kHz): `62.742 Hz`, `peak = 7.2860 V`, `tau = 52.732 ms`
  - `4×` (192 kHz): `62.742 Hz`, `peak = 7.1309 V`, `tau = 52.741 ms`
  - **`delta_f0(2× vs 4×) = 0.000%`** (PASS offline).
- **Accent rail soft-saturation (`R_in = 10 kOhm`, `V_trig = 15 V`, `tau_trig = 0.6 ms`):**
  - Output smoothly clamps at `14.8862 V` (within `±15 V` supply rail) with `max_newton_iters = 5`, `0` retries, `0` failures, and natural upward pitch chirp (`62.6 Hz -> 64.7 Hz`).

### 3.3 2SC945 BJT Envelope VCA & Metallic / Noise Voice Decays

| Voice Stage | `tau` (ms) | Oscillator Frequencies (Hz) | Early Peak (V) | Attenuation @ 300 ms (dB) |
|---|---|---|---|---|
| `cowbell_vca` | `56.0` | `540.0, 800.0` | `2.8536` | `-189.11` |
| `metal_beat_vca` | `56.0` | `312.5, 540.0, 795.0` | `2.8536` | `-189.11` |
| `hihat_closed_vca` | `24.0` | `312.5, 540.0, 795.0` | `2.8360` | `-189.05` |
| `hihat_open_vca` | `180.0` | `312.5, 540.0, 795.0` | `2.8627` | `-16.23` |
| `cymbal_vca` | `330.0` | `312.5, 540.0, 795.0` | `2.8646` | `-8.24` |
| `tambourine_vca` | `72.0` | `312.5, 540.0, 795.0` | `2.8565` | `-189.12` |
| `maracas_vca` | `18.0` | *(white noise)* | `2.8257` | `-189.02` |
| `guiro_short_gate` | `110.0` | `36.0` *(scrape rate)* | `2.8601` | `-34.60` |
| `guiro_long_gate` | `330.0` | `30.0` *(scrape rate)* | `2.8646` | `-8.24` |

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Roland CR-78 bench captures (`unverified`):** Individual voice impulse responses, exact metallic cluster FFT peaks, and VG-11 accent rail waveforms remain `unverified` pending physical unit recordings.
2. **Blood Cross-Check:** `instruments/cr78.blood` and `instruments/cr78_circuit_tests.blood` cross-check exact bridged-T resonator frequencies, decay ratios, metallic/tambourine/guiro character, and zero NaN/Inf/solver failures against this offline reference.
