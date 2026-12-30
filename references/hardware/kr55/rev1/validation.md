# KR-55 — Korg KR-55 (KLM-198) / MiniPops 7 Validation Report

**Offline Reference Script:** `references/hardware/offline/kr55_ref.py` (exact 2-node Bridged-T & 3-node Twin-T trapezoidal damped Newton-Raphson solver + KLM-198 RC trigger & VCA envelopes)
**Hardware Validation Status:** **`unverified`** — no physical Korg KR-55 or MiniPops 7 recordings exist in this repository. Offline results verify exact Bridged-T and Twin-T resonant frequencies, exponential decay time constants, step-size convergence, and solver stability across all 11 voices.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Bridged-T Active Resonators (`BD, Tom, Conga, Bongo`) | `Circuit-derived` | `unverified` on physical KLM-198 |
| Twin-T Active Resonators (`Snare body, Rimshot, Clave, Cowbell`) | `Circuit-derived` | `unverified` on physical KLM-198 |
| RC Trigger Differentiator & RC Decay Envelopes | `Circuit-derived` | `unverified` |
| `2SC945` Avalanche White Noise, 6-Osc Metallic Cluster & Shaping Filters | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/kr55_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `5.0 V` at KLM-198 voice output bus.**

---

## 3. Offline Nodal Circuit Reference Measurements (`192 kHz` = 4× OS)

### 3.1 Bridged-T & Twin-T Resonator Voices (`±15 V` Rails, `uPC4558C` `V_sat = ±13.5 V`)

| Voice | Topology | Theoretical `f0` (Hz) | Measured `f0` (Hz) | Error (cents) | Theoretical `tau` (ms) | Measured `tau` (ms) | Peak (V) | Max Newton Iters | Retries / Failures |
|---|---|---|---|---|---|---|---|---|---|
| `bass_drum` | Bridged-T (2-node) | `58.49` | `58.40` | `-2.67` | `33.00` | `31.81` | `7.234` | 2 | `0 / 0` |
| `tom` | Bridged-T (2-node) | `115.84` | `115.65` | `-2.84` | `22.00` | `21.57` | `9.672` | 2 | `0 / 0` |
| `conga` | Bridged-T (2-node) | `204.20` | `203.93` | `-2.23` | `15.00` | `14.68` | `9.194` | 2 | `0 / 0` |
| `bongo` | Bridged-T (2-node) | `375.13` | `374.80` | `-1.51` | `10.00` | `9.86` | `11.420` | 3 | `0 / 0` |
| `snare_body` | Twin-T (3-node) | `231.72` | `231.64` | `-0.58` | `26.32` | `26.47` | `1.441` | 2 | `0 / 0` |
| `rimshot_low` | Twin-T (3-node) | `504.36` | `503.85` | `-1.75` | `7.05` | `6.99` | `5.857` | 2 | `0 / 0` |
| `rimshot_high` | Twin-T (3-node) | `1625.06` | `1624.34` | `-0.77` | `4.70` | `4.67` | `5.974` | 3 | `0 / 0` |
| `clave` | Twin-T (3-node) | `2356.38` | `2355.17` | `-0.89` | `10.00` | `9.81` | `4.951` | 3 | `0 / 0` |
| `cowbell_a` | Twin-T (3-node) | `596.65` | `596.60` | `-0.16` | `22.00` | `21.88` | `5.169` | 2 | `0 / 0` |
| `cowbell_b` | Twin-T (3-node) | `891.40` | `891.32` | `-0.16` | `22.00` | `21.75` | `4.742` | 2 | `0 / 0` |

- **Cowbell inharmonic ratio:** `891.32 / 596.60 = 1.4940` (metallic tritone/fifth clang).

### 3.2 High-Q Clave Twin-T Step-Size Convergence (`f0 = 2356.38 Hz`)

| Oversampling | Sample Rate | Measured `f0` (Hz) | Error (cents) | Measured `tau` (ms) |
|---|---|---|---|---|
| `2×` | `96 kHz` | `2351.68` | `-3.45` | `9.87` |
| `4×` | `192 kHz` | `2355.17` | `-0.89` | `9.81` |
| `8×` | `384 kHz` | `2356.05` | `-0.24` | `9.80` |

- **`delta(4× vs 8×) = 0.65 cents`** (confirms exact 2nd-order $O(h^2)$ trapezoidal convergence; budget `< 2.0 cents`: PASS offline).

### 3.3 Noise & Metallic VCA RC Decay Envelopes

| Voice | `C_env` (uF) | `R_env` (kΩ) | `tau` (ms) | `T60` (ms) | Shaping Network |
|---|---|---|---|---|---|
| `snare_snappy` | `0.10` | `330` | `33.00` | `228.0` | HP `1.4 kHz` + BP `3.2 kHz` (`Q = 1.5`) |
| `cymbal` | `1.00` | `220` | `220.00` | `1519.7` | 6-osc metallic + noise → HP `3.2 kHz` + BP `6.8 kHz` |
| `hihat_closed` | `0.047` | `220` | `10.34` | `71.4` | 6-osc metallic + noise → HP `5.8 kHz` + BP `8.4 kHz` |
| `hihat_open` | `0.47` | `220` | `103.40` | `714.3` | 6-osc metallic + noise → HP `5.8 kHz` + BP `8.4 kHz` |
| `cabasa` | `0.068` | `220` | `14.96` | `103.3` | Avalanche noise → RC att `2.2 ms` → HP `4.5 kHz` + BP `7.2 kHz` |

---

## 4. Open Items & Unresolved Assumptions

1. **Physical KR-55 / MiniPops 7 captures (`unverified`):** Specimen-specific Twin-T tuning offsets, `2SC945` avalanche noise spectrum, metallic multivibrator frequencies, and accent bus sag remain `unverified` pending bench recordings.
2. **Blood Cross-Check:** `instruments/kr55.blood` and `instruments/kr55_circuit_tests.blood` cross-check every Bridged-T and Twin-T resonator frequency, decay time constant, op-amp rail saturation behavior, and RC envelope against this offline reference.
