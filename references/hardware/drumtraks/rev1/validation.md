# Sequential Circuits Drumtraks (Model 400, 1984) — Revision 1 Validation Report

**Offline Reference Script:** `references/hardware/offline/drumtraks_ref.py` (Python 3 stdlib, KCL + trapezoidal capacitor companion + damped Newton-Raphson)
**Blood Implementation:** `instruments/drumtraks.blood` & `instruments/drumtraks_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Sequential Circuits Drumtraks recordings or oscilloscope captures exist in this repository. Offline simulation and Blood circuit tests verify numerical convergence, 8-bit DAC quantization, 15-step 8253 variable-clock ZOH playback, CEM3320 4-pole channel filter response, 15-level VCA scaling, TL082 saturation, and Hi-Hat choke physics only; they do **not** constitute `Hardware-validated` proof.

**EPROM Policy:** Copyrighted Sequential Circuits factory EPROMs are **NOT** shipped. Clean original 8-bit synthesized percussion tables (plus optional user ROM table input) drive the exact hardware signal chain.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| ±15 V / +5 V rails & 6-channel / 13-voice topology | `Circuit-derived` | `unverified` |
| 15-step 8253 programmable pitch clock divider + ZOH playback | `Circuit-derived` | `unverified` |
| 8-bit multiplying DAC quantization & 15-level VCA / accent scaling | `Circuit-derived` | `unverified` |
| CEM3320 4-pole channel filter (`4 × 300 pF`, `100 kΩ`) | `Circuit-derived` (external) / `Approximation` (internal OTA) | `unverified` |
| TL082 / MC1458 summing amplifier & output buffer saturation | `Approximation` | `unverified` |
| Built-in 13-voice 8-bit percussion tables & Ch 5 Hi-Hat choke RC gate | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/drumtraks_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at DAC / VCF / summing bus.**

---

## 3. Offline Circuit Reference Measurements

### 3.1 8-Bit DAC Quantization & 15-Step 8253 Variable-Clock ZOH Playback (`f_master = 2.0 MHz`)

- **8-bit offset-binary full-scale sine SQNR:** **`49.953 dB`** (theoretical 8-bit = `49.92 dB`).
- **15-step variable-clock divider ZOH sweep** (500 Hz nominal ROM tone at step 7, `N = 77`):

| Tune Step | 8253 Divider `N` | Sample Clock `f_clk` (Hz) | Tone Freq (Hz) | Fundamental (`Vpk`) | ZOH Image Freq (Hz) | ZOH Image (`dBc`) |
|---|---|---|---|---|---|---|
| `0` | `115` | `17391.30 Hz` | `334.78 Hz` | `2.0009 V` | `17056.52 Hz` | `-34.50 dBc` |
| `3` | `97` | `20618.56 Hz` | `396.91 Hz` | `1.9994 V` | `20221.65 Hz` | `-34.16 dBc` |
| `7` (nom) | `77` | `25974.03 Hz` | `500.00 Hz` | `1.9993 V` | `25474.03 Hz` | `-34.15 dBc` |
| `11` | `61` | `32786.89 Hz` | `631.15 Hz` | `1.9990 V` | `32155.74 Hz` | `-34.14 dBc` |
| `14` | `51` | `39215.69 Hz` | `754.90 Hz` | `1.9988 V` | `38460.78 Hz` | `-34.13 dBc` |

### 3.2 CEM3320 4-Pole Channel Filter Convergence & Frequency Response

- **Step-size convergence** (`fc = 2400 Hz`, `k_res = 0.8`, `500 Hz` @ `0.25 Vpk`):

| Internal Rate | Passband Gain (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-4.79405 dB` | `0.00004 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-4.79409 dB` | `0.00001 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-4.79410 dB` | reference | PASS (offline) |

- **4-pole low-pass response** (`fc = 1800 Hz`, `k_res = 0.0`, 4× OS):
  - `225 Hz`: `-0.289 dB`
  - `450 Hz`: `-1.072 dB`
  - `900 Hz`: `-3.893 dB`
  - `1800 Hz` (`fc`): `-12.057 dB` (exact 4-pole theoretical `-12.04 dB`)
  - `3600 Hz` (`2·fc`): `-27.996 dB`
  - `7200 Hz` (`4·fc`): `-49.372 dB` (`21.376 dB/oct` stopband slope between `2·fc` and `4·fc`)
- **ZOH clock-image suppression** (`fc = 3200 Hz`, `k_res = 0.4`, `f_clk = 25974 Hz`): **`74.16 dB`** attenuation of the `25.17 kHz` ZOH clock image, with `solver_max_iters = 2`, `0` retries, `0` failures.

### 3.3 15-Level VCA Scaling & TL082 / MC1458 Output Buffer Saturation

- **15-level multiplying DAC VCA scaling (`code = 255`):**

| Level Step | Accent | `V_peak` (V) | Relative to Step 15 (dB) |
|---|---|---|---|
| `0` (mute) | No | `0.00000 V` | `-120.000 dB` |
| `1` | No | `0.13333 V` | `-23.522 dB` |
| `4` | No | `0.53333 V` | `-11.481 dB` |
| `8` | No | `1.06667 V` | `-5.460 dB` |
| `12` | No | `1.60000 V` | `-1.938 dB` |
| `15` | No | `2.00000 V` | `0.000 dB` |
| `15` | Yes (`1.35×`) | `2.70000 V` | `+2.607 dB` |

- **TL082 / MC1458 output buffer saturation (`200 Hz` sine, `V_sat = 11.5 V`):**

| Drive (`Vpk`) | Output (`Vpk`) | `H1` (`dBV`) | `H2` (`dBc`) | `H3` (`dBc`) | `THD` (%) |
|---|---|---|---|---|---|
| `1.0 V` | `0.9988 V` | `-0.02 dBV` | `-63.74 dBc` | `-64.03 dBc` | `0.0905%` |
| `2.0 V` | `1.9852 V` | `+5.96 dBV` | `-57.80 dBc` | `-52.04 dBc` | `0.2814%` |
| `6.0 V` | `5.5486 V` | `+15.00 dBV` | `-49.09 dBc` | `-33.46 dBc` | `2.1541%` |
| `10.0 V` | `8.1481 V` | `+18.57 dBV` | `-46.12 dBc` | `-25.50 dBc` | `5.3425%` |
| `16.0 V` | `10.2944 V` | `+21.01 dBV` | `-44.88 dBc` | `-19.22 dBc` | `11.0607%` |

---

## 4. Open Items

1. Physical Sequential Circuits Drumtraks (Model 400) hardware captures (`unverified`) are required before upgrading any block to `Hardware-validated`.
2. Exact Z80 OS EPROM 15-step 8253 divider lookup table and per-channel CEM3320 factory trimmer frequencies remain nominal `Circuit-derived` / `Approximation` values until verified on a physical unit.
