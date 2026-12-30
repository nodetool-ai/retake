# Prophet-X 5 — Revision 2 (SSM2040) Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/prophetx.blood`, shared `ProphetFilter.tick` with synthetic `bass_c = 0.34 * res_curve`)
**Offline Reference Script:** `references/hardware/offline/prophetx_filters_ref.py` (independent SSM2040 nodal model: `C_P = 1.0 nF`, unlinearized diff pairs, `R_buf = 1.2 MOhm`, alternating inverting-stage asymmetry)
**Hardware Validation Status:** **`unverified`** — no physical Prophet-5 Rev 2 recordings or complete TM1000C board subrevision BOM verification exist in this repository. Per `references/component-modelling.md` Section 1, Rev 2 remains provisional/experimental until physical bench captures and TM1000C BOM confirmation are archived.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| SSM2040 4-pole external capacitor topology ($4 \times 1000\text{ pF}$, ±15 V, inverting cascade) | `Circuit-derived` | `unverified` on physical PCB 4 |
| SSM2040 unlinearized diff-pair nonlinearity, input divider ($\gamma \approx 0.022$), emitter-follower loading ($R_{buf} \approx 1.2\text{ M}\Omega$), alternating asymmetry | `Approximation` | `unverified` |
| External resonance feedback VCA (`v_fb_lim = 1.4 V`) | `Approximation` | `unverified` |
| SSM2030 VCOs, SSM2050 EGs, SSM2020 VCA | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/prophetx_filters_ref.py
python3 references/hardware/offline/run_all.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at VCF input (pre-divider).**

---

## 3. Offline Circuit Reference Measurements (Rev 2 SSM2040)

### 3.1 Single Loaded Pole (`C_P = 1000 pF`, `R_buf = 1.2 MOhm`, `fc = 1000 Hz`, 4× OS = 192 kHz)

| Metric | Offline Reference Value | Theoretical Unloaded / Note |
|---|---|---|
| DC bias at `v_in = 0.0 V` | `0.000000000 V` | Exact zero quiescent offset |
| DC bias at `v_in = +0.010 V` | `+0.0088200 V` | Loaded DC gain `-1.09 dB` from `R_buf = 1.2 MOhm` vs `g_m = 6.283 uS` |
| 10–90% step rise time | `312.50 us` | Faster than unloaded `349.70 us` because shunt `g_buf` increases effective pole rate |
| AC gain @ 200 Hz | `-1.2250 dB` (`-100.08 deg`) | Passband |
| AC gain @ 1000 Hz | `-3.6204 dB` (`-131.65 deg`) | `-3.01 dB` unloaded + loading shift |
| AC gain @ 4000 Hz | `-12.4545 dB` (`-164.32 deg`) | `-12.30 dB` unloaded |

### 3.2 4-Pole Step-Size Convergence (`fc = 1200 Hz`, `k_res = 2.0`, `300 Hz` @ `0.01 Vpk`)

| Internal Rate | Passband Gain (dB) | Delta vs Halved Step | Budget (`< 0.1 dB`) |
|---|---|---|---|
| 2× (96 kHz) | `-10.44448 dB` | `0.00003 dB` (2× vs 4×) | PASS (offline) |
| 4× (192 kHz) | `-10.44451 dB` | `0.00000 dB` (4× vs 8×) | PASS (offline) |
| 8× (384 kHz) | `-10.44451 dB` | reference | PASS (offline) |

### 3.3 Swept AC Gain at Cutoff `f = fc` (5 Cutoffs × 5 Resonances, `0.005 Vpk`, 4× OS)

| `fc` (Hz) | `k = 0.0` | `k = 1.0` | `k = 2.0` | `k = 3.0` | `k = 3.6` |
|---|---|---|---|---|---|
| 250 Hz | `-21.076 dB` | `-20.556 dB` | `-20.052 dB` | `-19.578 dB` | `-19.316 dB` |
| 600 Hz | `-15.956 dB` | `-14.592 dB` | `-13.046 dB` | `-11.318 dB` | `-10.225 dB` |
| 1200 Hz | `-14.059 dB` | `-12.194 dB` | `-9.860 dB` | `-6.807 dB` | `-4.501 dB` |
| 2500 Hz | `-13.071 dB` | `-10.904 dB` | `-8.028 dB` | `-3.780 dB` | `+0.125 dB` |
| 5000 Hz | `-12.639 dB` | `-10.334 dB` | `-7.195 dB` | `-2.272 dB` | `+2.819 dB` |

*(Stronger shunt damping at low `fc` than Rev 3 when `R_buf = 1.2 MOhm` is modeled as a passive resistance to ground; real active emitter-follower loading is nonlinear and requires bench verification.)*

### 3.4 Nonlinear Overdrive Harmonics (`f0 = 250 Hz`, `fc = 1000 Hz`, `k_res = 2.5`, 4× OS) & Rev 3 Comparison

| Input Drive | `H1` (dBV) | `H2` (dBc) | `H3` (dBc) | `H4` (dBc) | `H5` (dBc) | THD (%) | Rev 2 vs Rev 3 Delta (`H2` / THD) |
|---|---|---|---|---|---|---|---|
| Low (`0.01 Vpk`) | `-51.87` | `-87.70` | `-107.75` | `-171.61` | `-201.34` | `0.004%` | `+20.6 dB` H2 |
| Mid (`0.15 Vpk`) | `-28.35` | `-63.88` | `-60.51` | `-99.58` | `-107.27` | `0.114%` | `+20.8 dB` H2 / `8.8×` THD |
| High (`0.60 Vpk`) | `-16.35` | `-48.50` | `-34.46` | `-62.95` | `-57.59` | `1.936%` | `+23.6 dB` H2 / `9.8×` THD |

- **Max Newton iterations / retries / failures:** `2 / 0 / 0` across all overdrive levels.
- **Loaded self-oscillation onset at `fc = 1000 Hz` (`R_buf = 1.2 MOhm`):** `k_osc ≈ 6.80` (`4 * (1 + g_buf / g_m)^4 ≈ 6.59`, settled limit-cycle peak `~0.019 V` at `k = 6.80`), highlighting the sensitivity of self-oscillation threshold to buffer impedance at low `g_m`. With higher active Darlington/emitter-follower AC input impedance (`R_buf = 200 MOhm` as used in `prophetx_filters.blood`), `k_osc` tracks `≈ 4.0` down to `20 Hz` while preserving the `+20–24 dB` Rev 2 vs Rev 3 `H2` contrast.

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Rev 2 captures & TM1000C BOM (`unverified`):** Must transcribe exact Rev 2 voice-board component designators from TM1000C and record physical Rev 2 captures before promoting Rev 2 out of experimental status.
2. **Buffer loading impedance (`R_buf = 1.2 MOhm`):** If bench measurements show self-oscillation near `k ≈ 4.1` down to `250 Hz`, the effective AC input impedance of the SSM2040 emitter-follower buffer is significantly higher than `1.2 MOhm` (or resonance VCA gain is trimmed accordingly).
