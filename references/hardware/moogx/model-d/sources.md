# MOOGX D — Minimoog Model D Source Ledger

**Target Hardware:** Moog Music Minimoog Model D (Board 4 / 304C Filter & Audio Mixer PCB, Board 1 / 304B Oscillator PCB, Board 2 Contour/VCA PCB; ±10 V regulated analog supply rails).

**Hardware Validation Status:** `unverified` (no physical Minimoog Model D audio recordings or internal Board 4 oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | [Minimoog Model D Service Manual](https://www.synfo.nl/servicemanuals/Moog/MINIMOOG-D_SERVICE_MANUAL.pdf) | Board 4 (304C Filter/Mixer PCB), Board 1 (304B VCO PCB), Board 2 (Contour/VCA), Calibration & Factory Modification Bulletins | Establishes ±10 V regulated rails, discrete BJT audio summing mixer on Board 4 (NOT a Moog modular CP3 mixer), factory R2 summing resistor update (`47 kOhm -> 160 kOhm` for hotter signals; early/standard `33 kOhm` osc summing), matched NPN transistor ladder (`Q2/Q3, Q10/Q11, Q19/Q20, Q23/Q24` TIS97 / 2N3904 pairs), four `0.068 uF` polyester integrating capacitors (`C3, C7, C11, C16`), `REGEN. CAL.` and `FILTER SCALE` trimmers, and separate rear-panel External Input + overload lamp (`> 1.7 Vpk`). |
| S2 | Tim Stinchcombe — *Analysis of the Moog Transistor Ladder and Derivative Filters* & Minimoog Board 4 Schematic Notes | Circuit analyses of Board 4 bias voltages, emitter currents, and emphasis return | Derives small-signal pole frequency $\omega_c = I_{bias} / (4 C V_T)$, differential-pair loading, ladder input attenuator (`10 kOhm / 220 Ohm`), output differential amplifier gain (`A_diff ≈ 22 V/V`), and natural `1 / (1 + k)` passband bass attenuation under emphasis feedback. |
| S3 | Antti Huovilainen (2004), *Non-Linear Digital Implementation of the Moog Ladder Filter* (DAFx-04) | Coupled 4-stage differential-pair KCL equations | Standard mathematical derivation of the 4-stage $\tanh(v / (2 V_T))$ differential ladder ODEs from Ebers-Moll BJT physics. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Board 4 discrete BJT mixer frontend (Q1 common-emitter + Q2 emitter-follower on +10 V rail, 5× 25 kΩ linear pots, `C_in = C_out = 4.7 uF`, `R_c = 4.7 kΩ`, `R_e = 470 Ω`, `R_f = 82 kΩ`, `R_b2 = 33 kΩ`, `R_e2 = 4.7 kΩ`, Ebers-Moll 2N3904/2N3392) | `Circuit-derived` | Exact nodal topology, nominal resistors, and Ebers-Moll BJT equations solved from S1/S2. **Explicitly replaces the legacy `cp3` ADAA tanh approximation** (the Model D does not use a modular CP3 board). |
| Ladder input attenuator (`10 kΩ / 220 Ω` || ladder base $r_\pi$) & 4-stage NPN transistor ladder (`4 × 0.068 uF`, `I_bias = 4 V_T C 2π f_c`, `α_F = 200/201`, `R_out = 1 MΩ`, `A_diff = 22 V/V`, inverting emphasis with natural bass loss) | `Circuit-derived` | Physical capacitor voltages and BJT differential-pair equations derived directly from S1–S3. |
| External headphone/main-out → External Input feedback loop (`VCA V_clip = 2.2 V`, `C_hp = 47 uF`, `R_ext_in = 47 kΩ`, `C_ext = 1 uF`, overload lamp `> 1.7 Vpk`) | `Circuit-derived` (optional patched topology) / `Approximation` (exact VCA clip curve) | Explicitly separated from an unpatched Model D; legacy `cp3_overload_growl` remains preserved on the legacy path. |
| Board 1 (304B) VCO waveshaping/reset (incl. Osc 3 LO mode) & Board 2 dual ADS contours (capacitor trajectories, partial-charge retrigger, Decay switch) | `Approximation` | Captures documented RC/contour switching behavior; exact specimen waveshaper asymmetry and trimmer calibration unverified on hardware. |
| End-to-end Model D hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Minimoog Model D recordings or probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/moogx.blood` (namespace `retake.instruments.moogx`)
- **Public Patch struct:** `retake.instruments.moogx.Patch`
- **Legacy entry point:** `moogx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
- **Factory preset constructors & built-in IDs (`instruments/builtins.blood`):**
  - `funky_worm_bass()` → built-in ID `rt_moog_bass`, `mono: true`
  - `cp3_overload_growl()` → built-in ID `rt_moog_growl`, `mono: true`
  - `lucky_man_lead()` → built-in ID `rt_moog_lead`, `mono: true`
  - `sub_bass_1971()`, `berlin_sequence()`, `acid_ladder()`, `filter_fm_bell()` → library presets (no `rt_*` built-in ID)
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single voice `out.trace("pitch", "Hz", i, f1)`; chord `out.trace_note(k, "pitch", "Hz", i, f1)`
  - `level` (`""`) — `ae * t.gain` (voice 0)
  - `cutoff` (`Hz`) — `cutoff_hz` (voice 0)

---

## 4. Discrepancies & Open Questions

1. **`cp3` naming vs actual Model D hardware:** Legacy `moogx.blood` calls its mixer `cp3` (an ADAA tanh waveshaper). The Minimoog Model D uses the Board 4 discrete BJT summing/buffer mixer, not the Moog Modular CP3. The component model documents and models the real Board 4 mixer while keeping legacy `play` unchanged.
2. **Pre-10175 vs Post-10175 Board 4 revisions & R2 mod:** Early Model D units had `R2 = 47 kΩ` (later updated to `160 kΩ` in factory service bulletins) and discrete TIS97/2N3904 vs CA3046 array substitutions on the VCO board. Serial-range selection (`Post-10175` / `304C` nominal) must be pinned when physical captures are added.
3. **Legacy bass compensation flag (`filter_bass_comp`):** Legacy `MoogLadder` boosts input by `1 + bass_comp * k * 0.34`. A stock Minimoog Model D has **no** bass compensation; the circuit-derived ladder naturally drops low-frequency gain by `1 / (1 + k)` (`-6.0 dB` at `k = 1`, `-9.5 dB` at `k = 2`, `-12.0 dB` at `k = 3`).
4. **External feedback loop polarity:** Depending on whether headphone output or main high-level output is patched to External Input, the loop gain and inversion polarity can shift harmonic emphasis vs cancellation. Verify both jacks on a physical unit.
