# HammondX B-3 — B-3 (AO-28) & Leslie 122 Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/hammondx.blood`, 91-wheel aggregated trigger with fixed 60 ms tail, biquad+Hermite `ScannerVibrato`, ADAA tanh `TubePreamp`, and `Leslie`)
**Offline Reference Script:** `references/hardware/offline/hammondx_b3_ref.py` (exact ABCD 18-section LC delay line solver, Koren AO-28 triode load-line DC bias solver, passive 800 Hz Leslie 122 crossover, and 60 Hz tonewheel gear audit)
**Hardware Validation Status:** **`unverified`** — no physical Hammond B-3 line-out captures or Leslie 122 microphone captures exist in this repository. Electrical and acoustic errors must be reported separately once hardware captures are recorded.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| 91-wheel 60 Hz synchronous gear ratios & foldback | `Circuit-derived` | Mechanical exact (mains-locked); pickup harmonics `unverified` |
| 18-section LC vibrato delay line tap group delay & cutoff | `Circuit-derived` / `Approximation` | `unverified` on physical line box |
| AO-28 12AX7 / 12AU7 DC operating points | `Circuit-derived` (Koren load-line) | `unverified` on physical AO-28 |
| Leslie 122 6550 Class AB1 bias & 800 Hz `16 Ω` crossover | `Circuit-derived` | `unverified` on physical Leslie 122 |
| Supply sag, transformer hysteresis, key-click stats, & Leslie rotor acoustics | `Approximation` (explicitly provisional) | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/hammondx_b3_ref.py
python3 references/hardware/offline/run_all.py
```

---

## 3. Offline Circuit & Mechanical Reference Measurements

### 3.1 18-Section LC Vibrato Delay Line (`L = 145 mH`, `C = 20 nF`, `R_coil = 22 Ω`, `Z0 = 2692.6 Ω`, `f_Bragg = 5910.9 Hz`, `6.89 Hz` Scanner)

| Section Tap | Group Delay @ 500 Hz (µs) | Mag @ 500 Hz (dB) | Mag @ 2 kHz (dB) | Mag @ 4 kHz (dB) | Mag @ 6 kHz (dB) |
|---|---|---|---|---|---|
| Tap 0 (input) | `0.25 us` | `-6.041 dB` | `-6.075 dB` | `-8.786 dB` | `-15.389 dB` |
| Tap 2 | `94.43 us` | `-6.172 dB` | `-6.614 dB` | `-8.778 dB` | `-21.429 dB` |
| Tap 4 | `194.74 us` | `-6.281 dB` | `-6.221 dB` | `-8.626 dB` | `-27.469 dB` |
| Tap 6 | `303.55 us` | `-6.349 dB` | `-6.698 dB` | `-8.372 dB` | `-33.508 dB` |
| Tap 8 | `418.73 us` | `-6.376 dB` | `-6.491 dB` | `-8.071 dB` | `-39.542 dB` |
| Tap 10 | `535.47 us` | `-6.382 dB` | `-6.676 dB` | `-7.772 dB` | `-45.558 dB` |
| Tap 12 | `649.56 us` | `-6.395 dB` | `-6.833 dB` | `-7.517 dB` | `-51.502 dB` |
| Tap 14 | `759.42 us` | `-6.442 dB` | `-6.644 dB` | `-7.334 dB` | `-57.167 dB` |
| Tap 16 | `866.15 us` | `-6.533 dB` | `-7.143 dB` | `-7.244 dB` | `-61.865 dB` |
| Tap 18 (end) | `972.28 us` | `-6.661 dB` | `-6.701 dB` | `-7.259 dB` | `-63.964 dB` |

*(Nominal double-terminated insertion loss is `-6.02 dB` at DC; group delay increases monotonically across all 9 scanner taps up to `0.972 ms`, with sharp Bragg stopband attenuation above `5.9 kHz`.)*

### 3.2 AO-28 Tube Preamp DC Operating Points (`B+ = 265.0 V`, Koren Triode Model)

| Stage | `R_p` | `R_k` | `I_p` (mA) | `V_p` (V) | `V_k` (V) | `g_m` (mS) | `r_p` (kΩ) | Bypassed `|A_v|` |
|---|---|---|---|---|---|---|---|---|
| AO-28 `12AX7` gain stage | `100 kΩ` | `1.5 kΩ` | `0.8502 mA` | `178.70 V` | `1.275 V` | `1.781 mS` | `51.95 kΩ` | `60.87 V/V` (`35.69 dB`) |
| AO-28 `12AU7` driver stage | `47 kΩ` | `1.5 kΩ` | `3.0280 mA` | `118.14 V` | `4.542 V` | `1.672 mS` | `10.39 kΩ` | `14.23 V/V` (`23.06 dB`) |

### 3.3 Leslie 122 Power Stage & 800 Hz Passive Crossover (`R_load = 16 Ω`, `L = 4.5 mH`, `C = 8.8 uF`)

- **6550 push-pull Class AB1 nominal DC operating point:** `B+ = 430 V`, `V_g2 = 425 V`, `V_g1 = -42 V` fixed bias, `I_q = 45 mA/tube`, `Z_aa = 4.3 kΩ`, `40 W` rated into `16 Ω`.
- **Crossover response (`f_design = 799.8 Hz`):**

| Frequency | Woofer LP (dB) | Horn HP (dB) | Power Sum (dB) |
|---|---|---|---|
| `100 Hz` | `-0.215` | `-36.248` | `-0.214` |
| `250 Hz` | `-0.253` | `-20.440` | `-0.211` |
| `500 Hz` | `-0.801` | `-8.958` | `-0.183` |
| `800 Hz` | `-3.117` | `-3.110` | `-0.103` |
| `1200 Hz` | `-7.863` | `-0.814` | `-0.032` |
| `2000 Hz` | `-16.036` | `-0.113` | `-0.004` |
| `4000 Hz` | `-27.970` | `-0.007` | `0.000` |
| `8000 Hz` | `-40.005` | `0.000` | `0.000` |

- **Rotor Doppler geometry:** Horn (`r = 0.185 m`, `0.81 / 6.82 Hz`) peak-to-peak Doppler delay `1.0787 ms`, fast max pitch shift `±39.56 cents`; Drum (`r = 0.215 m`, `0.69 / 5.92 Hz`) peak-to-peak Doppler delay `1.2536 ms`.

### 3.4 60 Hz Tonewheel Gear Ratio Audit (Octave 4 vs 12-TET `A4 = 440 Hz`)

`C4 = 261.5385 Hz (-0.576 c)`, `C#4 = 277.0732 Hz (-0.684 c)`, `D4 = 293.6986 Hz (+0.200 c)`, `D#4 = 311.1111 Hz (-0.088 c)`, `E4 = 329.6000 Hz (-0.145 c)`, `F4 = 349.0909 Hz (-0.681 c)`, `F#4 = 370.0000 Hz (+0.026 c)`, `G4 = 392.0000 Hz (+0.020 c)`, `G#4 = 415.1351 Hz (-0.707 c)`, `A4 = 440.0000 Hz (0.000 c)`, `A#4 = 466.0870 Hz (-0.285 c)`, `B4 = 493.7143 Hz (-0.593 c)`.

---

## 4. Open Items & Unresolved Assumptions

1. **Physical B-3 & Leslie 122 captures (`unverified`):** Dry organ drawbar levels, key-click repeat distributions, AO-28/6550 burst sag, and stationary multi-angle Leslie horn/drum radiation remain `unverified`.
2. **Blood Cross-Check:** `instruments/hammondx_scanner.blood` and `instruments/hammondx_amp.blood` should cross-check per-tap monotonic LC group delay (`0..~1 ms`), AO-28/122 DC operating points, 800 Hz crossover `-3 dB` alignment, and mono-up-to-mics signal separation.
