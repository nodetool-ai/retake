# TR-909 — Roland TR-909 Rhythm Composer Validation Report

**Offline Reference Script:** `references/hardware/offline/tr909_ref.py` (phase-reset triangle-core BD VCO + 1-node damped Newton antiparallel diode sine-shaper, dual Bridged-T SD, pitch-swept VCO Toms, triple Bridged-T RS, 4-burst HC, and hybrid 6-bit DAC + variable-clock ZOH + analog VCA/filter + CH-to-OH choke).
**Hardware Validation Status:** **`unverified`** — no physical Roland TR-909 recordings exist in this repository. Original Roland cymbal/hi-hat EPROMs are copyrighted and NOT included; clean synthesized 6-bit metallic/noise ROM tables (with optional user ROM loading) exercise the exact 6-bit DAC, variable clock ZOH, and analog filter/VCA chain.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| BD phase-reset triangle VCO + pitch-drop RC envelope + antiparallel 1S1588 diode sine-shaper + OTA VCA | `Circuit-derived` | `unverified` on physical TR-909 |
| BD Attack click transient & post-shaper tone roll-off | `Approximation` | `unverified` |
| SD dual Bridged-T nodal resonators (`187.6 / 330.1 Hz`) + shift-register noise HPF + Tone/Snappy OTA VCA | `Circuit-derived` / `Approximation` | `unverified` |
| LT / MT / HT pitch-swept triangle VCO (`88 / 132 / 195 Hz`) + diode sine-shaper + noise transient | `Circuit-derived` / `Approximation` | `unverified` |
| RS triple Bridged-T nodal resonators (`220 / 460 / 1680 Hz`) + diode clipper + `400 Hz` HPF | `Circuit-derived` | `unverified` |
| HC 4-burst analog envelope (`0, 9.5, 19.0, 28.5 ms` + `115 ms` tail) + `1.15 kHz` BPF + OTA VCA | `Circuit-derived` / `Approximation` | `unverified` |
| CH / OH / CR / RD 6-bit DAC (`0..63`), variable-clock ZOH (`14–42 kHz`), analog filters, OTA VCA, CH choke | `Circuit-derived` + `Digital reconstruction` / `Approximation` (synthesized ROMs) | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/tr909_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at individual voice output bus.**

---

## 3. Offline Circuit Reference Measurements (TR-909 Rev 1 Voice Board)

### 3.1 Bass Drum (`BD`) Step-Size Convergence & Diode Sine-Shaper Harmonics

- **Step-size convergence (`tune = 0.5`, `decay = 0.5`, `attack = 0.0`, `accent = 0.5`, pitch drop disabled):**
  - `2×` (96 kHz): peak `17.57387 dBV`, $f_0 = 54.00\text{ Hz}$
  - `4×` (192 kHz): peak `17.57390 dBV`, $f_0 = 54.00\text{ Hz}$
  - `8×` (384 kHz): peak `17.57392 dBV`, $f_0 = 54.00\text{ Hz}$
  - **`delta(4× vs 8×) = 0.00002 dB`** (budget `< 0.1 dB`: PASS offline; `0` solver failures).
- **Antiparallel 1S1588/1N4148 diode sine-shaper (`R = 10 kΩ`, `±2.8 V` triangle drive at `54 Hz`):**
  - Peak diode node voltage: `0.51698 V`
  - Harmonics (`H1..H5` dBc): `[0.00, -95.28, -12.61, -108.44, -19.01] dBc` (pure odd-harmonic symmetry from matched antiparallel diodes)
  - Total Harmonic Distortion (`THD`): `25.966%`, `0` solver failures.

### 3.2 Bass Drum (`BD`) Decay Sweep & Accent Response (`4×` OS)

| Decay Setting | Measured T60 (ms) | Steady $f_0$ (Hz) | Peak Output (V) | Solver Failures |
|---|---|---|---|---|
| `min_0.0` | `510.0 ms` | `54.06 Hz` | `7.8620 V` | `0` |
| `mid_0.5` | `1590.0 ms` | `54.06 Hz` | `7.9133 V` | `0` |
| `max_1.0` | `3277.83 ms` | `54.06 Hz` | `7.9249 V` | `0` |

| Accent Case | Trigger Voltage | Peak Output (V) | Early Pitch (Hz) | Steady Pitch (Hz) | Solver Failures |
|---|---|---|---|---|---|
| `unaccented_4V` | `+4.0 V` | `3.5042 V` | `129.69 Hz` | `54.04 Hz` | `0` |
| `accented_14V` | `+14.0 V` | `12.3479 V` | `176.61 Hz` | `54.03 Hz` | `0` |

### 3.3 Snare Drum (`SD`), Toms (`LT`/`MT`/`HT`), Rim Shot (`RS`) & Hand Clap (`HC`)

- **Snare Drum (`SD`):**
  - Low Bridged-T: nominal `187.57 Hz`, measured `187.41 Hz` (`0` failures)
  - High Bridged-T: nominal `330.14 Hz`, measured `329.81 Hz` (`0` failures)
  - Tone `0.5` noise decay `tau = 197.5 ms`, Snappy `0.65` noise RMS `1.86316 V`
- **Toms (`LT`/`MT`/`HT` pitch-swept triangle VCO + diode shaper):**
  - `LT`: base `88.0 Hz`, early `123.26 Hz` -> steady `88.34 Hz` (`0` failures)
  - `MT`: base `132.0 Hz`, early `180.61 Hz` -> steady `132.20 Hz` (`0` failures)
  - `HT`: base `195.0 Hz`, early `251.89 Hz` -> steady `195.09 Hz` (`0` failures)
- **Rim Shot (`RS` triple Bridged-T):**
  - `RS_low`: nominal `220.07 Hz`, measured `219.70 Hz` (`0.171%` error, `0` failures)
  - `RS_mid`: nominal `460.43 Hz`, measured `459.60 Hz` (`0.181%` error, `0` failures)
  - `RS_high`: nominal `1680.31 Hz`, measured `1675.89 Hz` (`0.263%` error, `0` failures)
- **Hand Clap (`HC` 4-burst envelope):**
  - Burst spacing `9.5 ms`, peak timestamps `[0.0, 9.5, 19.0, 28.5] ms`, BPF center `1150 Hz`, tail `tau = 115.0 ms`.

### 3.4 Hybrid 6-Bit DAC, Variable Clock ZOH Aliasing & CH Choking OH

- **6-bit DAC quantization (incommensurate `997 Hz` full-scale sine):**
  - Unique discrete levels: `64` (`0..63`)
  - Measured SQNR: `37.93 dB` (theoretical 6-bit sine SQNR = `37.88 dB`)
- **Variable clock ZOH pitch scaling & aliasing (`1 kHz` reference stored at `25 kHz` nominal clock):**
  - `low_tune_14kHz` (`14.0 kHz` clock): expected `560.0 Hz`, measured `559.92 Hz`, ZOH image at `13440.0 Hz` (`0.04151 V`)
  - `nom_25kHz` (`25.0 kHz` clock): expected `1000.0 Hz`, measured `1000.00 Hz`
  - `high_tune_38kHz` (`38.0 kHz` clock): expected `1520.0 Hz`, measured `1519.52 Hz`
- **CH choking OH (`choke_at_sec = 0.040 s`, `1.5 ms` discharge clamp):**
  - Unchoked OH tail RMS (`55..100 ms`): `0.77331 V`
  - Choked OH tail RMS (`55..100 ms`): `0.00001 V`
  - **Choke attenuation: `102.92 dB`**.

---

## 4. Open Items & Unresolved Assumptions

1. **Physical TR-909 captures (`unverified`):** Specimen VCO integrator capacitor tolerances, 1S1588 diode saturation current spread, shift-register noise spectrum, and individual voice output impedances remain `unverified` pending bench recordings.
2. **Blood Cross-Check:** `instruments/tr909_circuit_tests.blood` cross-checks BD pitch-drop + diode shaper harmonics, SD dual-body + snappy/tone, LT/MT/HT pitch-swept VCOs, RS triple resonator, HC 4-burst spacing, 6-bit DAC quantization & clock-rate tuning, CH choking OH, accent response, zero NaN/Inf, determinism, and agreement with this offline reference.
