# TR-808 — Roland TR-808 Rhythm Composer Validation Report

**Offline Reference Script:** `references/hardware/offline/tr808_ref.py` (2-capacitor nodal Bridged-T op-amp solver with ±13.5 V rail saturation & positive-feedback decay, dual-resonator SD, 6-oscillator Schmitt-trigger metallic bank, 4-burst Hand Clap, and Toms/Congas/RS/CL tuning verification)
**Hardware Validation Status:** **`unverified`** — no physical Roland TR-808 recordings exist in this repository. Offline results verify exact Bridged-T nodal step-size convergence, resonant frequencies across all tuned voices, decay-pot T60 expansion, accent amplitude & pitch-sweep response, and 4-burst clap timing.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Bridged-T nodal resonators (`BD`, `SD`, `LT..HC`, `RS`, `CL`) on ±15 V rails (`±13.5 V` op-amp clip) | `Circuit-derived` | `unverified` on physical TR-808 |
| Common Trigger / Accent bus (`+4.0 V` .. `+14.0 V`) & BD pitch-sweep transient | `Circuit-derived` / `Approximation` | `unverified` |
| 6-oscillator Schmitt-trigger metallic bank (`205.3..800.0 Hz`) & Cowbell 540/800 Hz tap | `Circuit-derived` / `Approximation` | `unverified` |
| 4-burst Hand Clap (`100 Hz` sawtooth × 3 + 95 ms tail) & BA662 OTA VCA (`ota_iv`) | `Circuit-derived` / `Approximation` | `unverified` |
| 2SC828-R avalanche noise & swing-type transistor VCAs (`SD`, `MA`, `CB`, `CH`, `OH`, `CY`) | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/tr808_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at individual voice output bus.**

---

## 3. Offline Circuit Reference Measurements (TR-808 Rev 1 Voice Board)

### 3.1 Bass Drum (`BD`) Bridged-T Step-Size Convergence (`C = 15 nF`, `R1 = 10 kΩ`, `R2 = 3.6 MΩ`)

- **Nominal theoretical resonance:** $f_0 = 1 / (2\pi \cdot 15\text{ nF} \cdot \sqrt{10\text{ k}\Omega \cdot 3.6\text{ M}\Omega}) = 55.95\text{ Hz}$.
- **Step-size convergence (`decay = 0.5`, `accent = 0.5`, pitch sweep disabled):**
  - `2×` (96 kHz): peak `7.13367 dBV`, $f_0 = 55.90\text{ Hz}$
  - `4×` (192 kHz): peak `7.09896 dBV`, $f_0 = 55.90\text{ Hz}$
  - `8×` (384 kHz): peak `7.08159 dBV`, $f_0 = 55.90\text{ Hz}$
  - **`delta(4× vs 8×) = 0.01737 dB`** (budget `< 0.1 dB`: PASS offline; `0` solver failures).

### 3.2 Bass Drum (`BD`) Decay Sweep & Accent Response (`4×` OS)

| Decay Setting | Measured T60 (ms) | Steady $f_0$ (Hz) | Peak Output (V) | Solver Failures |
|---|---|---|---|---|
| `min_0.0` | `420.0 ms` | `55.93 Hz` | `2.0480 V` | `0` |
| `mid_0.5` | `720.0 ms` | `55.98 Hz` | `2.1508 V` | `0` |
| `max_1.0` | `3807.6 ms` | `56.00 Hz` | `2.2585 V` | `0` |

| Accent Case | Trigger Voltage | Peak Output (V) | Early Pitch (Hz) | Steady Pitch (Hz) | Solver Failures |
|---|---|---|---|---|---|
| `unaccented_4V` | `+4.0 V` | `0.9599 V` | `64.67 Hz` | `55.92 Hz` | `0` |
| `accented_14V` | `+14.0 V` | `3.3354 V` | `69.85 Hz` | `55.95 Hz` | `0` |

### 3.3 Snare Drum (`SD`), Toms, Congas, Rimshot & Claves Bridged-T Tuning Verification

| Voice / Resonator | Nominal $f_0$ (Hz) | Measured $f_0$ (Hz) | Error (%) | Solver Failures |
|---|---|---|---|---|
| `SD_low` | `180.21 Hz` | `180.09 Hz` | `0.067%` | `0` |
| `SD_high` | `330.14 Hz` | `329.84 Hz` | `0.091%` | `0` |
| `LT` (Low Tom) | `79.98 Hz` | `79.96 Hz` | `0.022%` | `0` |
| `MT` (Mid Tom) | `119.98 Hz` | `119.91 Hz` | `0.066%` | `0` |
| `HT` (High Tom) | `165.04 Hz` | `164.92 Hz` | `0.071%` | `0` |
| `LC` (Low Conga) | `165.04 Hz` | `164.97 Hz` | `0.037%` | `0` |
| `MC` (Mid Conga) | `250.21 Hz` | `250.09 Hz` | `0.047%` | `0` |
| `HC` (High Conga) | `370.14 Hz` | `369.93 Hz` | `0.057%` | `0` |
| `RS_lo` (Rimshot Low) | `460.43 Hz` | `459.56 Hz` | `0.189%` | `0` |
| `RS_hi` (Rimshot High) | `1700.99 Hz` | `1696.28 Hz` | `0.277%` | `0` |
| `CL` (Claves) | `2501.14 Hz` | `2495.26 Hz` | `0.235%` | `0` |

### 3.4 Metallic Bank (`CH`/`OH`/`CY`/`CB`) & 4-Burst Hand Clap (`CP`)

- **6-oscillator Schmitt-trigger bank:** `[205.3, 304.4, 369.6, 522.7, 540.0, 800.0] Hz`.
- **Cowbell (`CB`):** `540.0 Hz` + `800.0 Hz` square pair through `2640 Hz` (`Q = 2.5`) BPF boosts the 3rd harmonic (`2400 Hz`, amp `0.05705`) above the fundamentals (`540 Hz`: `0.01591`, `800 Hz`: `0.02474`).
- **Hand Clap (`CP`):** `100 Hz` sawtooth (`10 ms` period) produces 4 envelope peaks at `[0.0, 10.0, 20.0, 30.0] ms` followed by a `95.0 ms` exponential reverb tail through the `1050 Hz` BPF and BA662 OTA VCA.

---

## 4. Open Items & Unresolved Assumptions

1. **Physical TR-808 captures (`unverified`):** Actual specimen op-amp slew rate, 1N4148 BD diode retriggering transient, 2SC828-R avalanche noise spectrum, and individual voice output impedances remain `unverified` pending bench recordings.
2. **Blood Cross-Check:** `instruments/tr808_circuit_tests.blood` cross-checks BD frequency/decay/accent, SD dual Bridged-T + snappy noise, 6-oscillator metallic bank + Cowbell + CH/OH/CY, 4-burst Hand Clap, Toms/Congas/RS/CL tuning, and finite peak bounds across all 16 voices.
