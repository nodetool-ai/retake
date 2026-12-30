# DXXX — Original Yamaha DX7 (Mk1) Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/dxxx.blood`, floating-point sine + `DxEnv.tick` + legacy `quantize_ym3012` at 48 kHz)
**Offline Reference Script:** `references/hardware/offline/dxxx_mk1_ref.py` (Option A integer YM21280 OPS & BA9221 vector generator)
**Vector Artifact:** `references/hardware/offline/dxxx_mk1_vectors.json`
**Hardware Validation Status:** **`unverified`** — no physical DX7 Mk1 logic-analyzer dumps or analog line-out recordings exist in this repository. All integer vectors below are an exact, deterministic `Digital reconstruction` against `references/hardware/dxxx/mk1/arithmetic.md`.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| YM21280 OPS integer arithmetic (12-bit phase, 1024-entry log-sin/exp, 14-bit signed out, 2-tap FB, 32 algorithms) | `Digital reconstruction` | `unverified` against physical logic-analyzer trace (Option A spec exact) |
| BA9221 12-bit two's-complement DAC + 2-bit SF (`1×/2×/4×/8×`) | `Digital reconstruction` | `unverified` against physical DAC analog switching glitches |
| YM21290 EGS rate/level counters, KLS/KRS, pitch EG, LFO | `Digital reconstruction` / `Approximation` | `unverified` |
| Analog S&H, reconstruction LPF, & `49096.354 Hz → 48000 Hz` resampler | `Circuit-derived` / `Approximation` | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/dxxx_mk1_ref.py
python3 references/hardware/offline/run_all.py
```

---

## 3. Exact Integer Reference Vectors (Option A — Zero-Mismatch Target for `dxxx_ops.blood`)

- **Clock & sample rate:** `9,426,500 Hz / 2 = 4,713,250 Hz` OPS clock; `96` slots/frame → **`49,096.354167 Hz`**.
- **Table SHA-256 prefixes:**
  - `LOGSIN_TABLE` (1024 entries, Q4.10): `9331d4d3d927e3ff`
  - `EXP_FRAC_TABLE` (1024 entries, 10-bit residual): `f347fd3780087a70`
- **Full 4096-point quarter-wave symmetry check:** PASS (`q0 == q1`, `q2 == -q0`, `q3 == -q0` for all `k in 0..1023`).

### 3.1 Single-Operator Boundary & Attenuation Vectors

| Test Case | `phase_12` | `atten_12` | `quadrant` | `logsin_14` | `exp_int` | `exp_frac` | `out_14` |
|---|---|---|---|---|---|---|---|
| Positive peak | `1023` | `0` | `0` | `0` | `0` | `0` | `+8188` |
| Negative peak | `3071` | `0` | `2` | `0` | `0` | `0` | `-8188` |
| `-6.021 dB` attenuation | `1023` | `256` | `0` | `0` | `1` | `0` | `+4094` |

*(All 12 phase-boundary vectors, 10 attenuation-step vectors, 15 BA9221 `SF` transition vectors, and `fb = 0..7` sweeps are stored in `references/hardware/offline/dxxx_mk1_vectors.json`.)*

### 3.2 Selected Multi-Operator Algorithm Routing Vectors (First Two Scheduling Cycles)

Synthetic inputs: `phase_incs = [97, 131, 173, 211, 257, 307]`, `attens = [0, 128, 64, 192, 96, 160]`, `fb_level = 5`. Slot execution order: `OP6 → OP1`.

| Algorithm | Sample | `op_outs[OP1..OP6]` | `carrier_sum` | `dac_word_12` | `sf_exp_2bit` | `fb1_next / fb2_next` |
|---|---|---|---|---|---|---|
| **Alg 1** (C: 1,3; FB: 6→6) | `0` | `[7060, 1160, -2284, -4002, 4932, 2412]` | `4776` | `1194` | `2` | `2412 / 0` |
| **Alg 1** | `1` | `[7312, 2268, -3296, 4054, -6224, 4896]` | `4016` | `2008` | `1` | `4896 / 2412` |
| **Alg 4** (C: 1,4; 3-op FB: 4→6) | `0` | `[-8124, 5788, 1811, -4002, 4932, 2412]` | `-12126` | `-1516` | `3` | `-4002 / 0` |
| **Alg 4** | `1` | `[4492, 368, 3488, 4868, 1236, 2810]` | `9360` | `1170` | `3` | `4868 / -4002` |
| **Alg 5** (E.PIANO 1; C: 1,3,5) | `0` | `[7060, 1160, 6836, 1552, 4932, 2412]` | `18828` | `2047` (clamped) | `3` | `2412 / 0` |
| **Alg 5** | `1` | `[7312, 2268, 2402, 2938, -6224, 4896]` | `3490` | `1745` | `1` | `4896 / 2412` |
| **Alg 6** (C: 1,3,5; 2-op FB: 5→6) | `0` | `[7060, 1160, 6836, 1552, 4932, 2412]` | `18828` | `2047` (clamped) | `3` | `4932 / 0` |
| **Alg 6** | `1` | `[7312, 2268, 2402, 2938, -6284, 5244]` | `3430` | `1715` | `1` | `-6284 / 4932` |
| **Alg 32** (6 carriers; FB: 6→6) | `0` | `[1220, 1160, 1811, 1552, 2428, 2412]` | `10583` | `1322` | `3` | `2412 / 0` |
| **Alg 32** | `1` | `[2406, 2268, 3488, 2938, 4480, 4896]` | `20476` | `2047` (clamped) | `3` | `4896 / 2412` |

*All 32 algorithms (samples 0..7) are recorded in `references/hardware/offline/dxxx_mk1_vectors.json`; notice Alg 4 vs Alg 3 and Alg 6 vs Alg 5 diverge cleanly on sample 1 due to their multi-operator feedback loops (`OP4→OP6` and `OP5→OP6`).*

---

## 4. Open Items & Unresolved Assumptions

1. **Physical DX7 Mk1 digital & analog captures (`unverified`):** Verify delta-encoded ROM LSB edge cases, `COM` carrier scaling, `mod_out_to_phase` bit shift (`>> 1` vs `>> 0`), BA9221 `SF` switching glitches, and analog reconstruction LPF corner on physical hardware.
2. **Blood Cross-Check:** `instruments/dxxx_ops.blood` and `instruments/dxxx_circuit_tests.blood` should verify zero integer mismatches against the Option A vectors above and bit-exact equivalence between slot-ordered reference and fast per-voice evaluation.
