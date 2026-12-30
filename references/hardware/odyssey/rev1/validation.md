# ARP Odyssey (Models 2800 / 2810 / 2820) — Validation Report (Rev 1)

**Offline Reference Script:** `references/hardware/offline/odyssey_ref.py` (Python stdlib, coupled KCL + trapezoidal capacitor companion + damped Newton-Raphson)
**Blood Engine & Tests:** `instruments/odyssey.blood`, `instruments/odyssey_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical ARP Odyssey recordings or internal oscilloscope captures exist in this repository. Offline simulation numbers below verify numerical convergence, small-signal slope physics (12 vs 24 dB/oct), 4075 upper-cutoff ceiling, self-oscillation stability, and relative harmonic signatures across all three filter submodules only; they do **not** constitute `Hardware-validated` proof.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| VCF 4023 (Mk I, 2-pole 12 dB/oct SVF, 2× 1 nF) | `Circuit-derived` (topology) / `Approximation` (knee) | `unverified` |
| VCF 4035 (Mk II, 4-pole 24 dB/oct transistor ladder, 4× 15 nF, 2·V_T) | `Circuit-derived` | `unverified` |
| VCF 4075 (Mk III, 4-pole 24 dB/oct cascaded, 4× 1 nF, 11.5 kHz ceiling) | `Circuit-derived` (cascade/ceiling) / `Approximation` (Norton mirror) | `unverified` |
| Series 1-pole HPF (10 nF RC nodal) | `Circuit-derived` | `unverified` |
| CMOS CD4001 XOR Ring Modulator | `Circuit-derived` | `unverified` |
| Dual VCOs (Hard Sync + Duophonic), White/Pink Noise, S&H + Lag, AR + ADSR EGs, VCA | `Approximation` | `unverified` |

---

## 2. Reproducible Commands

```sh
python3 references/hardware/offline/odyssey_ref.py
blood check instruments
blood test instruments --release -k odyssey
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at VCF input / VCA output.**

---

## 3. Offline Reference Comparison Across All Three Filter Submodules (4× OS = 192 kHz)

### 3.1 Step-Size Convergence (`fc = 1000 Hz`, `res = 0.50`, `250 Hz` @ `0.01 Vpk`)

| Submodule | 2× (96 kHz) | 4× (192 kHz) | 8× (384 kHz) | `|4× − 8×|` | Budget (`< 0.1 dB`) |
|---|---|---|---|---|---|
| **4023** (12 dB/oct SVF) | `+0.27770 dB` | `+0.27769 dB` | `+0.27768 dB` | `0.00000 dB` | PASS (offline) |
| **4035** (24 dB/oct Ladder) | `-9.13541 dB` | `-9.13544 dB` | `-9.13544 dB` | `0.00001 dB` | PASS (offline) |
| **4075** (24 dB/oct Cascaded) | `-9.18219 dB` | `-9.18221 dB` | `-9.18221 dB` | `0.00001 dB` | PASS (offline) |

### 3.2 Small-Signal Transfer Curves (`fc = 1000 Hz`, `res = 0.0`, `0.005 Vpk`) & Upper-Cutoff Ceiling

| Submodule | `250 Hz` | `1000 Hz` (`fc`) | `2000 Hz` | `4000 Hz` | Slope `2k→4k` | `12 kHz` @ `fc_req = 18 kHz` |
|---|---|---|---|---|---|---|
| **4023** (2-pole) | `-0.540 dB` | `-6.030 dB` | `-13.991 dB` | `-24.639 dB` | `10.65 dB/oct` (12 dB/oct asymp.) | `-3.265 dB` |
| **4035** (4-pole) | `-1.060 dB` | `-12.046 dB` | `-27.970 dB` | `-49.265 dB` | `21.30 dB/oct` (24 dB/oct asymp.) | `-6.528 dB` |
| **4075** (4-pole) | `-1.084 dB` | `-12.100 dB` | `-28.044 dB` | `-49.349 dB` | `21.31 dB/oct` (24 dB/oct asymp.) | **`-14.703 dB`** (11.5 kHz ceiling) |

### 3.3 Resonance Behavior (`f = fc = 1000 Hz`) & Self-Oscillation (`res = 0.99`)

| Submodule | `res = 0.00` | `res = 0.35` | `res = 0.65` | `res = 0.85` | Self-Osc Tail Peak (`res = 0.99`) | Failures |
|---|---|---|---|---|---|---|
| **4023** | `-6.030 dB` | `-2.103 dB` | `+3.745 dB` | `+12.627 dB` | `1.235 V` | `0` |
| **4035** | `-12.046 dB` | `-8.131 dB` | `-2.313 dB` | `+6.438 dB` | `0.087 V` (`1003.1 Hz`) | `0` |
| **4075** | `-12.100 dB` | `-8.180 dB` | `-2.348 dB` | `+6.466 dB` | `0.443 V` (`982.8 Hz`) | `0` |

### 3.4 Overdrive Harmonics (`f0 = 250 Hz`, `fc = 1200 Hz`, `res = 0.40`, `2.0 Vpk` Drive)

| Submodule | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `H4` (dBc) | `H5` (dBc) | THD (%) | Max Iters | Retries / Failures |
|---|---|---|---|---|---|---|---|---|
| **4023** (SVF) | `+6.116` | `-62.698` | `-47.890` | `-87.923` | `-79.108` | `0.410%` | 2 | `0 / 0` |
| **4035** (Ladder) | `-2.122` | `-297.878` | `-19.342` | `-297.878` | `-31.986` | `11.077%` | 2 | `0 / 0` |
| **4075** (Cascaded) | `-1.960` | `-48.143` | `-43.134` | `-66.392` | `-81.777` | `0.801%` | 2 | `0 / 0` |

Key physical distinctions verified:
- **4023** exhibits 12 dB/oct rolloff (half the stopband slope of 4035/4075), minimal passband loss under resonance, and bright high-frequency extension.
- **4035** exhibits 24 dB/oct rolloff, natural `1/(1+k)` passband drop, and strong **odd-harmonic** (`H3`, `H5`) transistor-ladder saturation.
- **4075** exhibits 24 dB/oct rolloff, **even + odd** (`H2` ≈ `-48 dBc`, `H3` ≈ `-43 dBc`) asymmetric Norton current-mirror saturation, and the characteristic **~11.5 kHz upper-cutoff rolloff** (`-14.7 dB` at 12 kHz when requested at 18 kHz, vs `-6.5 dB` on 4035 and `-3.3 dB` on 4023).

---

## 4. Open Items & Known Limitations

1. **Physical Odyssey bench captures (`unverified`):** All three submodules (2800 / 2810 / 2820) require direct audio-in swept sine and overdrive recordings on calibrated hardware to move from `unverified` to `Hardware-validated`.
2. **Continuous duophonic voice stealing:** Current release uses Retake's isolated-trigger contract (2+ pitches in `Trigger.hz` map lowest pitch to VCO 1 and highest pitch to VCO 2). Persistent inter-note duophonic stealing belongs in a future continuous-lane processor.
