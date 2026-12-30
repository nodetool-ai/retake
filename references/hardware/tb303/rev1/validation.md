# TB-303 — Roland TB-303 Bass Line Validation Report (Rev 1)

**Offline Reference Script:** `references/hardware/offline/tb303_ref.py` (coupled 4-stage diode ladder with `C18 = 18 nF` vs `C19/C24/C26 = 33 nF`, trapezoidal 150 Hz HPF feedback, accent `C13` stacking, and 60 ms RC slide)
**Blood Engine & Tests:** `instruments/tb303.blood`, `instruments/tb303_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Roland TB-303 recordings or PCB probe traces exist in this repository. All verification below is deterministic offline numerical and Blood-vs-Python cross-checking.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| 4-pole diode ladder (`Q12–Q19`, `C18 = 18 nF`, `C19/C24/C26 = 33 nF`, `150 Hz` HPF feedback) | `Circuit-derived` | `unverified` on physical TB-303 |
| RC-network pitch slide (`IC12`, `C35 = 0.22 uF`, `R_slide = 272.7 kΩ`, `τ = 60.0 ms`) | `Circuit-derived` | `unverified` |
| Coupled accent / decay / env-mod circuit (`C42`, `D27`/`Q23`, `C13` stacking, `VR4B`) | `Circuit-derived` / `Approximation` | `unverified` |
| Sawtooth VCO (`Q24–Q28`) & transistor square shaper (`Q8`) | `Approximation` | `unverified` |
| `BA662A` OTA VCA (`IC15B`) | `Approximation` | `unverified` |

---

## 2. Reproducible Offline & Blood Commands

```sh
python3 references/hardware/offline/tb303_ref.py
blood check instruments
blood test instruments --release -k tb303
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at BA662A VCA output.**

---

## 3. Offline Circuit Reference Measurements (`tb303_ref.py`)

### 3.1 Diode Ladder DC Operating Point (`fc = 1000 Hz`, `I_ctrl = 20.231 uA`, `T = 300 K`)

| Input `V_in_dc` | `V_C18` (V) | `V_C19` (V) | `V_C24` (V) | `V_C26` (V) | `V_out = 4.5 * V_C26` (V) | Newton Iters |
|---|---|---|---|---|---|---|
| `0.000 V` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | `0` |
| `+0.010 V` | `+0.008886` | `+0.006659` | `+0.004432` | `+0.002205` | `+0.009921` | `2` |

*Voltage ladder tapers linearly across the 4 rungs (`4:3:2:1` ratio) with unbuffered DC gain `2/9 = 0.2222`, restored to unity passband by `A_diff = 4.5 V/V`.*

### 3.2 Small-Signal Pole Placement (`I_ctrl = 150 uA`, `C18 = 18 nF` vs Equal `33 nF`)

| Configuration | Pole 1 (Hz) | Pole 2 (Hz) | Pole 3 (Hz) | Pole 4 (Hz) | `ω_π / ω_0` | `k_crit` | Slope `2f_π → 4f_π` |
|---|---|---|---|---|---|---|---|
| **TB-303 (`C18 = 18 nF`)** | `1672.99` | `6163.13` | `11429.95` | **`20960.34`** | `2.1196` | `40.4364` | `-19.10 dB/oct` |
| Equal `33 nF` ladder | `1636.73` | `5781.07` | `10493.85` | `13569.89` | `1.8257` | `34.9444` | `-19.67 dB/oct` |

*Half-sized `C18` pushes the 4th pole up by +54.5%, yielding the famous ~18 dB/oct transition rolloff and elevated `ω_π` / `k_crit`.*

### 3.3 Step-Size Convergence (`fc = 1000 Hz`, `res = 0.65`, `250 Hz` @ `5 mV`)

- `2×` (96 kHz): `-14.18124 dB`
- `4×` (192 kHz): `-14.18121 dB`
- `8×` (384 kHz): `-14.18120 dB` → **`delta(4× vs 8×) = 0.00001 dB`** (budget `< 0.1 dB`: PASS offline).

### 3.4 Resonance & High-Pass Feedback Sweep (`fc = 1000 Hz`, `4× OS`)

| Resonance | `k_fb` | `80 Hz` Gain (dB) | `1000 Hz` Gain (dB) | Max Newton Iters | Failures |
|---|---|---|---|---|---|
| `0.00` | `0.000` | `-0.634` | `-19.091` | `2` | `0` |
| `0.50` | `13.585` | `-7.601` | `-15.670` | `2` | `0` |
| `0.85` | `31.799` | `-12.618` | `-7.485` | `2` | `0` |
| `0.98` | `40.391` | `-14.269` | `-2.415` | `2` | `0` |

### 3.5 Large-Signal Diode Ladder Saturation (`200 Hz`, `fc = 1000 Hz`, `res = 0.65`)

| `V_in` Peak | `H1` (dBV) | `H3` (dBc) | `H5` (dBc) | THD (%) | Max Iters | Retries / Failures |
|---|---|---|---|---|---|---|
| `0.015 V` | `-50.30` | `-100.85` | `-150.79` | `0.001%` | `2` | `0 / 0` |
| `0.120 V` | `-32.25` | `-64.52` | `-110.56` | `0.059%` | `2` | `0 / 0` |
| `0.450 V` | `-20.85` | `-39.16` | `-62.86` | `1.103%` | `2` | `0 / 0` |

### 3.6 Accent `C13` Charge Accumulation (`135 BPM` 16th Notes, `accent = 0.85`, `res = 0.75`)

| Consecutive Accented Note | `C13` Start Voltage (V) | `C13` Peak Voltage (V) | Stacking Ratio vs Note 1 |
|---|---|---|---|
| Note 1 | `0.00000` | `0.55117` | `1.0000×` |
| Note 2 | `0.38810` | `0.75099` | `1.3625×` |
| Note 3 | `0.52887` | `0.80490` | `1.4604×` |

### 3.7 RC-Network Pitch Slide (`C35 = 0.22 uF`, `R_slide = 272.7 kΩ`, `τ = 60.0 ms`, 1-Octave Step)

| Time | `V_cv` (V) | Exact `2 + (1 - e^{-t/60ms})` (V) | % Complete |
|---|---|---|---|
| `0 ms` | `2.00000` | `2.00000` | `0.00%` |
| `30 ms` | `2.39347` | `2.39347` | `39.35%` |
| `60 ms` | `2.63212` | `2.63212` | `63.21%` |
| `120 ms` | `2.86466` | `2.86466` | `86.47%` |
| `180 ms` | `2.95021` | `2.95021` | `95.02%` |

---

## 4. Open Items & Unresolved Assumptions

1. **Physical TB-303 bench captures (`unverified`):** Specimen audio recordings for saw/square harmonic spectra, exact `VR4B` resonance-accent pot taper, and `BA662A` VCA clipping curves are required before any `Hardware-validated` claim can be made.
2. **Feedback HPF tracking with `VR4`:** In a physical TB-303, turning `VR4` slightly alters the parallel load on `C17/C20`; the current model uses a fixed `150 Hz` corner.
