# SOLINA — ARP / Eminent Solina String Ensemble (Rev 1) Validation Report

**Offline Reference Script:** `references/hardware/offline/solina_ref.py`
**Blood Engine & Circuit Tests:** `instruments/solina.blood`, `instruments/solina_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical ARP Solina / Eminent 310 audio recordings exist in this repository. All metrics below are deterministic offline circuit/DSP verification results.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| MK50240 Top-Octave Generator & CD4024 binary divide-down chains | `Circuit-derived` | `unverified` on physical board |
| R-2R-4R-8R resistor-ladder 16-step sawtooth shaper (PolyBLEP band-limited) | `Circuit-derived` / `Approximation` | `unverified` |
| Per-key RC Crescendo/Sustain keying gates (`CapCompanion` SI units) | `Circuit-derived` | `unverified` |
| 6-Voice Formant Filter Banks (Violin, Viola, Trumpet, Horn, Cello, Contrabass) | `Circuit-derived` (topology) / `Approximation` (component values) | `unverified` |
| 3-Phase TDA1022 512-Stage BBD Ensemble ($t_D = 256 / f_{\text{clk}}$, 0°/120°/240° dual LFOs) | `Circuit-derived` (BBD & LFO topology) / `Approximation` (CTE, noise, stereo pan) | `unverified` |
| Pre-/De-emphasis & 3rd-order Sallen-Key Anti-Alias / Reconstruction LPFs | `Circuit-derived` | `unverified` |

---

## 2. Reproducible Verification Commands

```sh
python3 references/hardware/offline/solina_ref.py
blood check instruments
blood test instruments --release -k solina
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at formant bus / ensemble output.**

---

## 3. Offline Reference Verification Results (`solina_ref.py`)

### 3.1 MK50240 Top-Octave Generator & CD4024 Divide-Down (`f_master = 2,000,240 Hz`)

- Max absolute tuning error across all 12 pitch classes vs 12-TET: **`1.194 cents`** (E4: `+1.194 cents`, D4: `-1.193 cents`, A4: `440.1937 Hz` / `+0.762 cents`, C4: `261.5377 Hz` / `-0.582 cents`).
- CD4024 divide-down chain for A (`D = 284`): exact integer powers of 2 from A8 (`7043.099 Hz`) down through A6 (`÷4 = 1760.7746 Hz`), A5 (`÷8 = 880.3873 Hz`), A4 (`÷16 = 440.1937 Hz`), A3 (`÷32 = 220.0968 Hz`), A2 (`÷64 = 110.0484 Hz`).

### 3.2 Formant Filter Bank Magnitude Responses (dB)

| Registration | 120 Hz | 240 Hz | 500 Hz | 1150 Hz | 1850 Hz | 3100 Hz | 6000 Hz |
|---|---|---|---|---|---|---|---|
| Violin (4') | `-14.43` | `-8.38` | `-2.60` | `+6.05` | `+3.90` | `+7.03` | `-2.40` |
| Viola (8') | `-8.50` | `-1.78` | `+6.03` | `+4.23` | `+3.09` | `-2.23` | `-10.91` |
| Cello (8') | `-0.99` | `+6.52` | `+3.55` | `+1.91` | `-2.01` | `-8.32` | `-20.24` |
| Contrabass (16') | `+3.14` | `+2.17` | `-0.10` | `-14.41` | `-23.53` | `-32.97` | `-44.71` |
| Horn (8') | `-8.43` | `-3.24` | `+5.39` | `-1.02` | `-7.45` | `-17.81` | `-30.76` |
| Trumpet (4') | `-18.91` | `-12.52` | `-6.38` | `+1.03` | `+7.90` | `+5.75` | `-2.33` |

*2× trapezoidal `SallenKeyLP2` time-domain verification vs continuous-time s-domain at 550 Hz: **`0.0027 dB`** error.*

### 3.3 Philips TDA1022 512-Stage Fixed-Clock Delay Verification (`t_D = 256 / f_clk`)

| Clock `f_clk` (Hz) | Theoretical `256 / f_clk` (ms) | Measured BBD Delay (ms) | Error (ms) | 60 Hz Gain (dB) |
|---|---|---|---|---|
| `45,000.0` | `5.6889` | `5.6889` | `0.0000` | `0.0000` |
| `64,000.0` | `4.0000` | `4.0000` | `0.0000` | `0.0000` |
| `96,000.0` | `2.6667` | `2.6667` | `0.0000` | `0.0000` |
| `128,000.0` | `2.0000` | `2.0000` | `0.0000` | `0.0000` |

### 3.4 Dual-LFO 3-Phase (0° / 120° / 240°) Ensemble Trajectory

- **Slow LFO:** `0.60 Hz`, depth `±1.35 ms`; **Fast LFO:** `6.00 Hz`, depth `±0.28 ms`; **Center delay:** `4.00 ms`.
- **Per-line delay excursion (Lines A, B, C):** `2.3859 ms – 5.6141 ms` (`f_clk` sweep `45,599.1 Hz – 107,298.8 Hz`).
- **3-phase mean invariance error** $|\frac{1}{3}(t_{D,A} + t_{D,B} + t_{D,C}) - t_{D,0}|$: **`1.33e-15 ms`** (exact zero-mean cancellation).
- **Stereo correlation (440 Hz tone, 3-phase L/C/R matrix):** **`+0.7345`** (vs `+1.0000` dry).

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Solina captures (`unverified`):** Direct dry formant recordings for all 6 registrations, ensemble wet-only spectra, BBD clock extrema, and quiet-input noise floor remain `unverified` until captured from hardware.
2. **Continuous polyphonic performance:** Current `play` / `play_model` render isolated triggers with shared chord divide-down phase locking and shared 3-phase ensemble bus; continuous free-running phase across separate sequential triggers awaits Retake's continuous lane processor.
