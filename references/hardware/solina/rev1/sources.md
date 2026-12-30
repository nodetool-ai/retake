# SOLINA — ARP / Eminent Solina String Ensemble (Rev 1) Source Ledger

**Target Hardware:** ARP / Eminent Solina String Ensemble (Series 22 / Mk I–II, derived from the Eminent 310 Unique string section): Mostek MK50240-style 12-note Top-Octave Generator + 12× CD4024 7-stage binary divide-down chains + R-2R-4R-8R resistor-ladder sawtooth shapers + per-key RC Crescendo/Sustain keying gates + 6-voice passive/active formant filter banks (Violin, Viola, Trumpet, Horn, Cello, Contrabass) + 3-phase Philips TDA1022 512-stage BBD Ensemble Chorus driven by dual 3-phase LFOs (~0.6 Hz slow + ~6.0 Hz fast, 0°/120°/240°).

**Hardware Validation Status:** `unverified` (no physical ARP Solina / Eminent 310 direct dry/wet audio recordings or BBD clock oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | *ARP / Eminent Solina String Ensemble Service Manual* (Eminent BV, Bodegraven, Netherlands / ARP Instruments) | Master Oscillator & Top-Octave Board, Divider & Keying Boards, Formant Filter Board, Ensemble Board | Documents the full divide-down string architecture: ~2.00024 MHz master oscillator driving the top-octave generator, 12 binary divide-down chains (CD4024 / SAJ110), resistor-ladder staircase sawtooth synthesis, per-key diode/transistor RC attack (Crescendo) and release (Sustain) gates, 6 parallel formant filter voices (Violin, Viola, Trumpet, Horn, Cello, Contrabass), and the 3-channel TDA1022 BBD ensemble board with two 3-phase phase-shift LFOs. |
| S2 | Mostek *MK50240 Top-Octave Frequency Synthesizer* Datasheet | Functional Block Diagram & Division Ratio Table | Establishes exact 12-note integer division ratios (`478, 451, 426, 402, 379, 358, 338, 319, 301, 284, 268, 253` for C..B) from a nominal `2.00024 MHz` clock (max tuning error `1.194 cents` vs 12-TET). |
| S3 | Philips *TDA1022 512-Stage Bucket Brigade Delay Line* Datasheet | Functional Diagram, Two-Phase Clock Timing, Delay Equation | Establishes exact 512-stage (256 $\Phi_1$ + 256 $\Phi_2$) two-phase charge-transfer architecture, exact delay law $t_D = N / (2 f_{\text{clk}}) = 256 / f_{\text{clk}}$, rated clock range `5–500 kHz`, and finite charge-transfer efficiency / clock feedthrough behavior. |
| S4 | Published Solina / Eminent 310 Ensemble Reverse-Engineering Studies (e.g., Jurgen Haible & open-source Solina chorus analyses) | Dual-LFO 3-phase phase-shift oscillator & TDA1022 clock modulation | Documents the ~0.6 Hz slow + ~6.0 Hz fast 3-phase ($0^\circ / 120^\circ / 240^\circ$) sine LFO topology, nominal delay center (~4.0 ms) and modulation excursions (~2.4–5.6 ms), and pre-/de-emphasis + anti-alias/reconstruction low-pass filtering around ~8.2–8.5 kHz. Treated as secondary reference (`Approximation` until bench-verified). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| MK50240 12-note Top-Octave Generator & CD4024 binary divide-down phase locking | `Circuit-derived` | Exact integer division ratios from S2 and binary counter phase-locking from S1. |
| R-2R-4R-8R resistor-ladder 16-step sawtooth wave shaper (band-limited with PolyBLEP) | `Circuit-derived` (topology) / `Approximation` (PolyBLEP anti-aliasing) | Weighted 4-stage binary ladder from S1; PolyBLEP edge band-limiting prevents 48 kHz aliasing without altering divider phase-locking. |
| Per-key RC Crescendo (attack) & Sustain (release) capacitor keying gates | `Circuit-derived` | Solved with trapezoidal `CapCompanion` in SI units ($C_{\text{env}} = 1.0\,\mu\text{F}$, variable $R_{\text{att}}, R_{\text{rel}}$) from S1; exact pot taper tolerances unverified on specimen. |
| 6-Voice Formant Filter Banks (Violin, Viola, Trumpet, Horn, Cello, Contrabass) | `Circuit-derived` (topology) / `Approximation` (exact RLC/op-amp component tolerances) | Active MFB bandpass + Sallen-Key LPF + passive RC HPF networks in SI units solved via 2× trapezoidal companion equations; exact vintage inductor/capacitor tolerances unverified on physical hardware. |
| 3-Phase TDA1022 512-Stage BBD Ensemble Chorus ($t_D = 256 / f_{\text{clk}}$, 0°/120°/240° dual LFOs) | `Circuit-derived` (BBD delay law & 3-phase topology) / `Approximation` (CTE loss, clock feedthrough, noise floor, stereo pan matrix) | Two-phase 512-stage charge transfer from S3; dual 0.6/6.0 Hz 3-phase LFO topology from S1/S4; finite CTE loss, bias clipping, noise floor, and stereo 3-phase matrix are parameterized approximations (clean mode available for bench verification). |
| Pre-emphasis, 3rd-order Anti-Aliasing LPF (~8.5 kHz), Reconstruction LPF (~8.2 kHz), De-emphasis | `Circuit-derived` | Solved directly from physical R, C, and load values using 2× sub-stepped trapezoidal `CapCompanion` networks. |
| End-to-end Solina hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical ARP Solina / Eminent 310 recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/solina.blood` (namespace `retake.instruments.solina`)
- **Public Patch struct:** `retake.instruments.solina.SolinaPatch`
- **Entry points:**
  - `solina.play(t: retake.engine.Trigger, patch: SolinaPatch) -> retake.engine.Sound`
  - `solina.play_model(t: retake.engine.Trigger, patch: SolinaPatch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `solina.render_model(t: retake.engine.Trigger, patch: SolinaPatch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory preset constructors:**
  - `classic_ensemble_strings()`
  - `violin_viola_swell()`
  - `cello_contrabass()`
  - `brass_ensemble()`
  - `dry_formant_strings()`
  - `deep_shimmer_pad()`
  - `chamber_quartet()`
  - `space_choir_ensemble()`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single voice `out.trace("pitch", "Hz", i, hz)`; chord `out.trace_note(k, "pitch", "Hz", i, hz)`
  - `level` (`""`) — peak RC keyer envelope × trigger gain
  - `ensemble_delay_a` (`ms`) — instantaneous delay of TDA1022 Line A ($0^\circ$), emitted when `ensemble_on == true`

---

## 4. Discrepancies & Open Questions

1. **MK50240 vs 12 discrete oscillators:** Early Eminent 310 units used 12 discrete LC/RC master oscillators (allowing slight natural pitch drift between pitch classes), whereas ARP Solina Series 22 / Mk1–Mk2 boards standardized on the single-master-clock MK50240 top-octave IC. Our `rev1` models the MK50240 integer-ratio divider with optional `tolerance_scale` detuning for vintage unit spread.
2. **Mono vs Stereo Ensemble output:** Original Mk1 Solina units sum all three TDA1022 outputs to a single mono jack, while later stereo-modded and Mk2 units distribute the 3 phases across Left/Center/Right. `SolinaPatch.stereo_width` smoothly spans `0.0` (authentic mono sum) to `1.0` (wide 3-phase stereo).
3. **Bass section split:** Hardware Solina restricts Contrabass and Cello to the lowest 20 keys (with a Bass Lower/Upper balance slider). To remain musically flexible across all MIDI ranges in Retake, `SolinaPatch` applies full-range registration levels by default while preserving authentic 16' (Contrabass), 8' (Cello/Viola/Horn), and 4' (Violin/Trumpet) octave footage.
4. **Physical hardware measurements:** Exact formant peak Q/gains, BBD quiet-input noise floor, and TDA1022 bias clipping headroom remain `unverified` until captured from a physical Solina String Ensemble.
