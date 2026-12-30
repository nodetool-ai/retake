# Linn Electronics LinnDrum (LM-2, 1982) — Revision 1 Validation Report

**Offline Reference Script:** `references/hardware/offline/linndrum_ref.py` (Python 3 stdlib, exact AM6070 µ-255 DAC + ZOH clock + nodal trapezoidal Sallen-Key & CEM3320 damped Newton-Raphson)
**Blood Implementation:** `instruments/linndrum.blood` & `instruments/linndrum_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical LinnDrum LM-2 recordings or oscilloscope captures exist in this repository. Offline simulation and Blood circuit tests verify AM6070 companding mathematics, variable-clock ZOH aliasing, CEM3320 4-pole dynamic filtering & convergence, RC decay/choke physics, and Sallen-Key reconstruction LPF response only; they do **not** constitute `Hardware-validated` proof.

**EPROM Notice:** No copyrighted Linn Electronics factory EPROM data is shipped. All procedural voice tables are original clean percussion tables quantized through the exact AM6070 encoder; user-supplied 8-bit µ-law tables are supported via `play_with_rom`.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| +5 V / ±15 V rails & hybrid voice routing | `Circuit-derived` | `unverified` |
| AMD AM6070 8-bit µ-255 companding DAC (256 codes) | `Digital reconstruction` / `Circuit-derived` | `unverified` |
| Variable sample-rate clock VCO (`14–42 kHz`) + ZOH staircase | `Circuit-derived` | `unverified` |
| Tom/Conga CEM3320 4-pole dynamic VCF (`4 × 300 pF`, `100 kΩ`) | `Circuit-derived` (external) / `Approximation` (internal OTA) | `unverified` |
| 2-Pole Sallen-Key reconstruction LPFs (4 / 9.5 / 13 kHz groups) | `Circuit-derived` | `unverified` |
| Analog OTA VCA + RC decay & Hi-Hat hardware choke (`2.2 µF`) | `Circuit-derived` (RC) / `Approximation` (OTA knee) | `unverified` |
| Procedural clean percussion source tables (16 voices) | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/linndrum_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at voice output / DAC I-to-V full-scale.**

---

## 3. Offline Circuit Reference Measurements

### 3.1 AMD AM6070 8-Bit µ-255 Companding DAC Transfer Curve & Quantization SNR

- **256 codes (`0x00..0xFF`), strict monotonicity, exact odd symmetry**, max linear magnitude `8031` (`±2.000000 V`).
- **Exact chord step doubling (13-bit linear units):** `[2, 4, 8, 16, 32, 64, 128, 256]`.

| Code (Hex) | Linear Equivalent | DAC Output (V) |
|---|---|---|
| `0x80` | `0` | `0.000000 V` |
| `0x81` | `2` | `0.000498 V` |
| `0x90` | `33` | `0.008218 V` |
| `0xA0` | `99` | `0.024654 V` |
| `0xC0` | `495` | `0.123272 V` |
| `0xE0` | `2079` | `0.517744 V` |
| `0xFF` | `8031` | `2.000000 V` |

| Input Level (1 kHz @ 28 kHz) | AM6070 Quantization SNR |
|---|---|
| `0.0 dBFS` | `44.69 dB` |
| `-12.0 dBFS` | `37.50 dB` |
| `-24.0 dBFS` | `38.43 dB` |
| `-36.0 dBFS` | `35.95 dB` |

### 3.2 Variable Sample-Rate Clock ZOH Aliasing (`f_table_nom = 3500 Hz` @ `28 kHz`, 9.5 kHz Sallen-Key LPF)

| `f_clk` (Hz) | Pitch Ratio | `f_fund` (Hz) | Primary Image `|f_clk - f_fund|` | Raw ZOH Image (dBc) | Post-LPF Image (dBc) |
|---|---|---|---|---|---|
| `14000 Hz` | `0.50` | `1750.0 Hz` | `12250.0 Hz` | `-16.90 dBc` | `-22.83 dBc` |
| `21000 Hz` | `0.75` | `2625.0 Hz` | `18375.0 Hz` | `-16.90 dBc` | `-29.13 dBc` |
| `28000 Hz` | `1.00` | `3500.0 Hz` | `24500.0 Hz` | `-16.90 dBc` | `-34.32 dBc` |
| `42000 Hz` | `1.50` | `5250.0 Hz` | `36750.0 Hz` | `-16.89 dBc` | `-42.30 dBc` |

### 3.3 CEM3320 4-Pole Dynamic Tom/Conga VCF Step-Size Convergence (`fc = 1200 Hz`, `k_res = 0.35`, `300 Hz` @ `0.40 Vpk`)

| Internal Rate | Passband Gain (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-2.66027 dB` | `0.00001 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-2.66026 dB` | `0.00000 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-2.66026 dB` | reference | PASS (offline) |

- **Dynamic Tom/Conga sweep (`4800 Hz → 320 Hz`, `C = 1.0 µF`, `R = 68 kΩ`, `τ = 68 ms`):** early RMS `0.69115 V` vs late RMS `0.58029 V` (`1.52 dB` broadband drop as the 1800 Hz overtone rolls off while the 160 Hz body stays full), `max_newton_iters = 2`, `0` retries, `0` failures.

### 3.4 Analog VCA RC Decay, Hi-Hat Hardware Choke & Sallen-Key Reconstruction LPFs

- **Hi-Hat RC decay & hardware choke (`C_hh = 2.2 µF`):**
  - Open (`R = 220 kΩ`, `τ = 484 ms`) at `65 ms`: `0.87433`
  - Closed (`R = 22 kΩ`, `τ = 48.4 ms`) at `65 ms`: `0.26107`
  - Open choked at `50 ms` (`R_choke = 1.0 kΩ`, `τ = 2.2 ms`) measured at `65 ms`: `0.000985` (**`58.96 dB`** choke attenuation)
- **2-Pole Sallen-Key Butterworth reconstruction LPFs (4× OS):**

| Voice Filter Group | `fc` (Hz) | `500 Hz` Gain | Gain at `fc` | `28 kHz` Clock Attenuation |
|---|---|---|---|---|
| Bass LPF | `4000 Hz` | `-0.001 dB` | `-3.023 dB` | `-35.084 dB` |
| Snare / Clap / Cowbell LPF | `9500 Hz` | `-0.000 dB` | `-3.081 dB` | `-20.099 dB` |
| Hi-Hat / Cymbal LPF | `13000 Hz` | `-0.000 dB` | `-3.145 dB` | `-14.755 dB` |

---

## 4. Open Items

1. Physical LinnDrum LM-2 bench recordings (`unverified`) are required before upgrading any block to `Hardware-validated`.
2. Per-voice trim pot tolerances, DAC glitch transients, and exact Sallen-Key capacitor tolerances across LM-2 serial ranges remain nominal until measured on hardware.
