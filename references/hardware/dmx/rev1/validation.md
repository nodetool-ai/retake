# Oberheim DMX (1981) — Revision 1 Validation Report

**Offline Reference Script:** `references/hardware/offline/dmx_ref.py` (Python 3 stdlib, exact AM6070 µ-255 companding law + oversampled variable-clock ZOH + coupled 3-node KCL Sallen-Key LPF + trapezoidal RC decay/choke VCA)
**Blood Implementation:** `instruments/dmx.blood` & `instruments/dmx_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Oberheim DMX recordings or oscilloscope captures exist in this repository. Offline simulation and Blood circuit tests verify AM6070 companding mathematics, variable-clock ZOH imaging, 3-pole analog LPF step-size convergence, 3-level Soft/Med/Loud dynamics, and Hi-Hat RC decay/choke physics only; they do **not** constitute `Hardware-validated` proof.

**EPROM Notice:** Copyrighted Oberheim factory EPROMs are NOT shipped. Clean original synthesized percussion tables (and optional user-supplied ROM tables) drive the verified hardware DAC + voice-card analog signal chain.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| ±15 V / +5 V rails & voice-card signal chain | `Circuit-derived` | `unverified` |
| AMD AM6070 / PMI DAC-76 8-bit µ-255 companding DAC | `Digital reconstruction` / `Circuit-derived` | `unverified` |
| Variable-clock counter playback & ZOH staircase | `Circuit-derived` | `unverified` |
| 3-level velocity/accent scaling (Soft / Med / Loud) | `Circuit-derived` | `unverified` |
| 3-pole voice-card reconstruction LPF (RC + Sallen-Key + TL072) | `Circuit-derived` | `unverified` |
| Discrete BJT/OTA VCA & Hi-Hat RC decay / transistor choke | `Circuit-derived` (RC) / `Approximation` (OTA) | `unverified` |
| Built-in original percussion ROM tables | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/dmx_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at voice-card output.**

---

## 3. Offline Circuit Reference Measurements

### 3.1 AM6070 / DAC-76 8-Bit Companding DAC Transfer Law

- Normalized magnitude range: **`0 .. 8031`** (`min_nonzero = 2`, dynamic range = **`72.075 dB`**)
- Exact chord step sizes across chords `0..7`: **`[2, 4, 8, 16, 32, 64, 128, 256]`**
- Strict monotonicity across all 128 positive codes and exact odd symmetry across sign bit.

| Input Level (dBFS) | Companding SNR (dB) | Notes |
|---|---|---|
| `-3.0 dBFS` | `37.02 dB` | Upper chords (`c = 6, 7`) |
| `-20.0 dBFS` | `37.90 dB` | Mid chords (`c = 3, 4, 5`) |
| `-40.0 dBFS` | `33.71 dB` | Low chords (`c = 0, 1, 2`) — >23 dB better than linear 8-bit |

### 3.2 Variable-Clock Counter Playback & ZOH Staircase (`fc_lpf = 5.5 kHz`, 4× OS = 192 kHz)

| Sample Clock `f_clk` | Pitched `f_out` | First ZOH Image `f_clk - f_out` | Raw Image (V) | Post-LPF Image (V) | Image Suppression |
|---|---|---|---|---|---|
| `14.0 kHz` (tuned down) | `560.0 Hz` | `13440.0 Hz` | `0.0663 V` | `0.0052 V` | `22.04 dB` |
| `25.0 kHz` (nominal) | `1000.0 Hz` | `24000.0 Hz` | `0.0680 V` | `0.0010 V` | `36.88 dB` |
| `36.0 kHz` (tuned up) | `1440.0 Hz` | `34560.0 Hz` | `0.0667 V` | `0.0003 V` | `47.67 dB` |

### 3.3 Voice-Card 3-Pole Reconstruction LPF Convergence & Frequency Response

**Step-size convergence (`fc = 6.0 kHz`, `2.0 kHz` probe @ `1.0 Vpk`):**

| Internal Rate | Gain at 2 kHz (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-0.33655 dB` | `0.00082 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-0.33573 dB` | `0.00020 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-0.33553 dB` | reference | PASS (offline) |

**Per-card frequency response (4× OS, `max_newton_iters = 2`, `0` retries, `0` failures):**

| Voice Card | `fc` (Hz) | Passband (300 Hz) | At `fc` | At `25 kHz` Clock |
|---|---|---|---|---|
| Bass | `2200 Hz` | `-0.057 dB` | `-5.186 dB` | `-61.409 dB` |
| Tom | `3800 Hz` | `-0.026 dB` | `-5.196 dB` | `-47.336 dB` |
| Snare | `6000 Hz` | `-0.017 dB` | `-5.219 dB` | `-35.800 dB` |
| Hi-Hat | `9500 Hz` | `-0.013 dB` | `-5.277 dB` | `-24.672 dB` |

### 3.4 3-Level Velocity Scaling & Hi-Hat RC Decay / Choke

**3-Level VCA Output (`1.0 Vpk` input):**
- `Soft`: `0.31684 V` (**`-9.50 dB`** vs Loud)
- `Med`: `0.63218 V` (**`-3.50 dB`** vs Loud)
- `Loud`: `0.94588 V` (**`0.00 dB`**)

**Hi-Hat RC Decay (`C = 1.0 µF`) & Transistor Choke (`R_choke = 2.2 kΩ`, `τ_choke = 2.2 ms`):**
- `Closed` (`22 kΩ`, `τ = 22.0 ms`): `v(1τ) = 0.36788` (exact `1/e`, error `0.0`)
- `Accent` (`42 kΩ`, `τ = 42.0 ms`): `v(1τ) = 0.36788` (exact `1/e`, error `0.0`)
- `Open` (`390 kΩ`, `τ = 390.0 ms`): `v(1τ) = 0.36788` (exact `1/e`, error `0.0`)
- **Choke at `t = 50 ms`:** `v_before = 0.87968 V` → `v_10ms_after = 0.009091 V` (**`39.71 dB`** attenuation in 10 ms).

---

## 4. Open Items

1. Physical Oberheim DMX hardware captures (`unverified`) are required before upgrading any block to `Hardware-validated`.
2. Individual voice-card trimpot tolerances and mixer bus headroom remain nominal approximations until measured on a calibrated physical DMX unit.
