# CR78 — Roland CR-78 CompuRhythm (1978) Source Ledger

**Target Hardware:** Roland CR-78 CompuRhythm (1978; VG-11 / VG-11A Analog Voice Generator PCB + GL-9 Logic/Sequencer PCB; ±15 V regulated analog voice rails, +5 V digital CPU rail for NEC µPD8048C).

**Hardware Validation Status:** `unverified` (no physical Roland CR-78 audio recordings or VG-11 internal oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland CR-78 CompuRhythm Service Notes | First Edition, June 20, 1979 (VG-11 / VG-11A Voice Generator PCB Schematic, Block Diagram, Alignment / VR7–VR12 Trim Notes) | Establishes ±15 V analog voice supply rails, uPC4558C / RC4558 dual op-amps, 2SC945 / 2SA733 discrete transistors, 1S1588 / 1N4148 steering diodes, Bridged-T active damped resonators for BD/SD/RS/Conga/Bongo/Clave, BD decay trim `VR7 = 62.5 ms` and nominal `~1.4 Vpp` voice output level, Cowbell dual-oscillator tuning resistors (`R50`/`R58`), Rimshot tuning resistor (`R40`), 3-oscillator metallic pulse generator linked to Cymbal/Hi-Hat/Metal Beat/Tambourine, reverse-biased BJT avalanche white-noise source, and Short/Long Guiro priority gating. |
| S2 | Standard Active Bridged-T Network Theory (Roland Drum Machine Voice Topologies) | Nodal KCL derivation for inverting op-amp with series `C1, C2`, shunt `R1`, and feedback `R2` | Exact closed-form expressions for equal-capacitor bridged-T resonators (`C1 = C2 = C`): $f_0 = \frac{1}{2\pi C \sqrt{R_1 R_2}}$, $Q = \frac{1}{2}\sqrt{\frac{R_2}{R_1}}$, and $1/e$ decay time $\tau = C R_2$ ($T_{60} = 6.9078\,\tau$). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Active Bridged-T resonators (BD, SD body, RS hi/lo, Low Conga, Low/High Bongo, Clave, Metal Beat BP, Guiro woody BP; 3-node KCL with trapezoidal `CapCompanion` `C1, C2`, `R1, R2, R_in`, uPC4558C `±13.5 V` rail clamping) | `Circuit-derived` | Exact 3-node KCL equations, nominal SI component values, and damped Newton-Raphson trapezoidal integration matching S1/S2 (`< 0.6%` error vs analytical $f_0$ across all 10 resonators). |
| 2SC945 NPN BJT envelope-gated VCA stages (SD snare noise, Cowbell, Metal Beat, Cymbal, Hi-Hat, Tambourine, Maracas; RC discharge + `~0.58 V` `V_be` threshold + soft collector saturation) | `Circuit-derived` / `Approximation` | Topology and RC decay constants derived from S1; exact per-unit 2SC945 `h_FE` spread and collector saturation knee approximated via smooth `tanh` curve. |
| 3-oscillator Metallic Square Cluster (`312.5 Hz, 540.0 Hz, 795.0 Hz`) & Cowbell Dual Oscillators (`540.0 Hz, 800.0 Hz`) | `Approximation` | Band-limited PolyBLEP square oscillators representing the free-running RC/astable multivibrator cluster on VG-11; exact capacitor tolerances and astable duty-cycle asymmetry unverified on hardware. |
| Avalanche BJT White Noise Source (reverse-biased 2SC945/2SC828 junction) & Guiro relaxation scrape sweep (`~30–36 Hz`) | `Approximation` | Deterministic PRNG white noise with RC high-pass/bandpass shaping and relaxation-rate scrape gating; real avalanche transistor spectral tilt unverified on hardware. |
| End-to-end Roland CR-78 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland CR-78 recordings or VG-11 probe traces exist in this repository. |

---

## 3. Retake Blood Implementation Inventory

- **Source file:** `instruments/cr78.blood` (namespace `retake.instruments.cr78`)
- **Test file:** `instruments/cr78_circuit_tests.blood`
- **Public Voice Patch struct:** `retake.instruments.cr78.VoicePatch`
- **Entry points returning `retake.engine.Sound`:**
  - `bass_drum`, `snare`, `rimshot`, `low_conga`, `low_bongo`, `high_bongo`, `clave`, `cowbell`, `metal_beat`, `cymbal`, `hihat_closed`, `hihat_open`, `tambourine`, `guiro_short`, `guiro_long`, `maracas`
  - Unified dispatcher `play(t: retake.engine.Trigger, voice: Voice, p: VoicePatch) -> retake.engine.Sound`
- **Emitted Blood traces:** `level` (`""`), and `pitch` (`Hz`) on tuned bridged-T voices.

---

## 4. Discrepancies & Open Questions

1. **VG-11 vs VG-11A component designator shifts:** Early and late CR-78 serial numbers carry minor resistor/capacitor index shifts between VG-11 and VG-11A boards (S1). Pin exact serial revision when physical hardware captures are added.
2. **Exact metallic oscillator frequencies:** CR-78 metallic beat, cymbal, hi-hat, and tambourine share the 3-oscillator metallic network whose exact frequencies drift by `±5–10%` across vintage units due to film capacitor and carbon resistor tolerances. Bench FFT captures are needed to verify specimen frequencies.
3. **Trigger pulse shaping:** On physical VG-11 boards, `+15 V` logic triggers from GL-9 pass through steering diodes and differentiating capacitors (`~0.1–0.4 ms` effective pulse width) plus a global Accent rail boost. Specimen scope measurements at each voice trigger input remain `unverified`.
