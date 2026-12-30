# SH-101 — Roland SH-101 Validation Report

**Offline Reference Script:** `references/hardware/offline/sh101_ref.py` (standalone SI-unit Python simulator)
**Blood Engine & Tests:** `instruments/sh101.blood`, `instruments/sh101_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Roland SH-101 recordings exist in this repository. Offline metrics below verify DC operating points, CEM3340 timing and CD4013 sub-divider ratios, IR3109 4-pole OTA small-signal/resonance/self-oscillation/THD behavior, and discrete RC ADSR timing.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| CEM3340 VCO timing (`C44 = 1000 pF`, `Vcc = +15 V`), saw & PWM comparator | `Circuit-derived` | `unverified` on physical unit |
| CD4013BE sub-oscillator divider (`-1 oct sq`, `-2 oct sq`, `-2 oct 25% pulse`) | `Circuit-derived` | `unverified` on physical unit |
| Source mixer (Pulse/Saw/Sub/Noise summing + soft saturation & bleed) | `Circuit-derived` (topology) / `Approximation` (saturation & bleed) | `unverified` |
| IR3109 4-pole OTA VCF (`4 x 220 pF`, `gamma = 1/48`, coupled 4×4 Newton solver, instant resonance feedback) | `Circuit-derived` (network & OTA physics) / `Approximation` (IC internals & feedback saturation) | `unverified` |
| BA662A VCA (ENV vs fast RC GATE path + OTA headroom) | `Circuit-derived` (topology) / `Approximation` (internals) | `unverified` |
| Discrete/CMOS RC ADSR & Multi-wave LFO/Modulator | `Approximation` | `unverified` |

---

## 2. Reproducible Verification Commands

```sh
python3 references/hardware/offline/sh101_ref.py
blood check instruments
blood test instruments --release -k sh101
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at source mixer / VCA line output.**

---

## 3. Offline Circuit Reference Measurements (`sh101_ref.py`)

### 3.1 IR3109 DC Operating Points (`fc = 1000 Hz`, `C_p = 220 pF`, `R_buf = 1 GOhm`)

| Condition | Pole 4 `v3` (V) | Expected / Notes |
|---|---|---|
| Nominal `v_in = 0 V`, `k_res = 2.0` | `0.000000` | Exact zero quiescent offset |
| Nominal `v_in = 0.5 V`, `k_res = 0.0` | `0.498556` | Exact 4-stage JFET buffer load droop `(1 / (1 + g_buf/gm))^4` |
| Nominal `v_in = 0.1 V`, `k_res = 2.0` | `0.033321` | Matches `0.1 / (1 + 2.0) = 0.033333 V` |
| 1 mV OTA input offsets (`v_in = 0 V`, `k_res = 0`) | `0.019120` | Finite bounded quiescent shift across poles `[0.0384, 0.0096, 0.0431, 0.0191] V` |

### 3.2 CEM3340 Timing Law & CD4013BE Sub-Oscillator Divider

| Note / Frequency | CEM3340 `I_freq` (`uA`, `C44 = 1000 pF`) | Sub-Divider Measurement at `440 Hz` |
|---|---|---|
| `A1` (`55 Hz`) | `0.5500 uA` | Saw `440 Hz` fundamental: `0.6366` (`2/pi`) |
| `A2` (`110 Hz`) | `1.1000 uA` | Sub `-1 oct` square (`220 Hz`): `1.2732` (`4/pi`) |
| `C4` (`261.63 Hz`) | `2.6163 uA` | Sub `-2 oct` square (`110 Hz`): `1.2732` (`4/pi`) |
| `A4` (`440 Hz`) | `4.4000 uA` | Sub `-2 oct` 25% pulse (`110 Hz`): `0.8998` (`H1`), `0.6366` (`H2`), duty `0.2500` |
| `A6` (`1760 Hz`) | `17.6000 uA` | Phase-locked rising-edge division |

### 3.3 IR3109 4-Pole OTA Filter (4× Oversampled, `192 kHz` Internal)

- **Small-signal 4-pole rolloff (`fc = 1000 Hz`, `k_res = 0`, `20 mV` input):**
  - `100 Hz`: `-0.198 dB`
  - `500 Hz`: `-3.897 dB`
  - `1000 Hz`: `-12.055 dB` (theoretical 4-pole: `-12.041 dB`)
  - `2000 Hz`: `-27.974 dB` (theoretical 4-pole: `-27.959 dB`)
  - `4000 Hz`: `-49.266 dB`
- **Resonance peak at `1000 Hz` (`10 mV` input):**
  - `k = 0.0`: `-12.055 dB`
  - `k = 2.0`: `-6.049 dB`
  - `k = 3.5`: `+5.886 dB`
- **Self-oscillation (`fc = 880.0 Hz`, `k_res = 4.35`, zero continuous input):**
  - Measured frequency: **`880.13 Hz`** (`0.015%` error)
  - Settled peak amplitude: **`0.3817 V`**
  - Solver max iterations: **`2`**, solver failures: **`0`**
- **Nonlinear THD (`200 Hz` sine, `fc = 1000 Hz`, `k_res = 1.5`):**
  - `0.05 V` drive: `THD = 0.0080%` (`H3 = -81.92 dBc`)
  - `0.50 V` drive: `THD = 0.7947%` (`H3 = -42.00 dBc`)
  - `2.00 V` drive: `THD = 8.1725%` (`H3 = -21.83 dBc`)
  - `4.00 V` drive: `THD = 6.4325%` (`H3 = -24.06 dBc`, deep OTA compression)
  - Zero solver failures across all drive levels.

### 3.4 Discrete/CMOS RC ADSR Timing (`48 kHz`)

- Attack target `20.00 ms` (charging toward `1.25 V` rail, tripping at `1.0 V`) -> measured **`20.021 ms`** (`+0.11%`)
- Sustain target `0.4000` -> measured at gate-off **`0.40006`**
- Release 90% target `25.00 ms` (`t_rel = 50 ms` to 99%) -> measured **`25.000 ms`** (`0.00%`)

---

## 4. Open Items & Unresolved Assumptions

1. **Physical SH-101 hardware captures (`unverified`):** Self-oscillation amplitude tracking vs frequency, source mixer saturation symmetry, and exact panel-slider-to-CV taper curves remain `unverified` until captured from a physical SH-101.
