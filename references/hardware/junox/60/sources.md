# JUNO-X 60 — Roland Juno-60 Source Ledger

**Target Hardware:** Roland Juno-60 (6-voice analog polysynth, DCO + HPF + IR3109 Quad-OTA 24 dB/oct VCF + BA662A VCA + IR3R01 Hardware ADSR + OPH189 Dual-MN3009/MN3101 Stereo BBD Chorus Board).

**Hardware Validation Status:** `unverified` (no physical Roland Juno-60 direct dry/wet recordings or BBD clock oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | [Roland Juno-60 Service Notes](https://notebook.zoeblade.com/Downloads/Documentation/Roland/Juno-60_service_notes.pdf) | Voice Board (DCO/VCF/VCA/EG), Chorus Board (**OPH189**), Adjustment Procedure | Documents 6-voice architecture using Roland **IR3109** quad-OTA VCF, **IR3R01** hardware ADSR EG, **BA662A** VCA, 4-position HPF switch, and OPH189 stereo chorus with **2× MN3009** (256-stage BBD) + **2× MN3101** CMOS clock drivers, TA75558S/M5218L op-amps, 2SK30A JFET routing switches, and Chorus I / II / I+II switching. |
| S2 | Panasonic *MN3009 256-Stage Low-Noise BBD* & *MN3101 Clock Generator/Driver* Datasheets | Functional Diagram, Delay Law, Clock Ratings | Establishes exact 256-stage two-phase ($\Phi_1, \Phi_2$) charge-transfer architecture, exact delay law $t_D = N / (2 f_{clk}) = 128 / f_{clk}$, rated clock range $10\text{--}200\text{ kHz}$ ($12.8\text{--}0.64\text{ ms}$), and finite charge-transfer efficiency / clock feedthrough behavior. |
| S3 | Published Juno-60 Chorus Reverse-Engineering Analyses (e.g., open-source Juno-60 chorus measurements & schematic studies) | LFO rate & delay excursion measurements | Reports measured Chorus I LFO rate `~0.513 Hz` (`1.66–5.35 ms`), Chorus II `~0.863 Hz` (`1.54–5.15 ms`), and simultaneous Chorus I+II `~9.75 Hz` (`2.75–3.65 ms`, rotary/vibrato feel) with ~10 kHz anti-aliasing and reconstruction LPFs. Secondary measurements; treated as `Measured equivalent` (unverified locally). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| MN3009 256-stage two-phase charge transfer & exact delay law $t_D = 128 / f_{clk}$ | `Circuit-derived` | Directly derived from Panasonic MN3009 datasheet (S2) and OPH189 board architecture (S1). |
| Chorus LFO rates (`0.513 / 0.863 / 9.75 Hz`), delay bounds (`1.66–5.35 ms`), anti-aliasing & reconstruction LPF corners (~10.2–10.5 kHz) | `Measured equivalent` | Derived from published third-party Juno-60 chorus measurements (S3); not yet independently measured on a local physical specimen. |
| Finite BBD transfer efficiency ($\varepsilon$), bias-dependent BBD clipping, clock feedthrough, noise floor | `Approximation` | Parameterized clean-vs-hardware mode; requires physical Juno-60 quiet-input and sine-sweep recordings to constrain exact values. |
| Voice DCO (ramp reset, comparator PWM, divide-by-2 sub), 4-position HPF (`+5 dB` bass boost / flat / `225 Hz` / `720 Hz`) | `Circuit-derived` (topology) / `Approximation` (exact RC tolerances) | Topology from S1; exact board HPF gain/corner tolerances unverified on specimen. |
| IR3109 quad-OTA 4-pole VCF control law, resonance clipping, & IR3R01 ADSR vs BA662A gate path | `Approximation` | IR3109 and IR3R01 internals are custom Roland silicon; external topology is `Circuit-derived`, internal saturation & exponential laws are macro-models. |
| End-to-end Juno-60 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Juno-60 recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/junox.blood` (namespace `retake.instruments.junox`)
- **Public Patch struct:** `retake.instruments.junox.Patch`
- **Legacy entry point:** `junox.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
- **Factory preset constructors & built-in IDs (`instruments/builtins.blood`):**
  - `sub_bass()` → built-in ID `rt_juno_sub`, `mono: true`
  - `warm_strings()` → built-in ID `rt_juno_strings`, `mono: false`
  - `dreamy_pad()` → built-in ID `rt_juno_pad`, `mono: false`
  - `synthwave_pluck()` → built-in ID `rt_juno_pluck`, `mono: false`
  - `poly_brass()`, `funky_clav()`, `rotary_organ()`, `acid_bass()` → library presets (no `rt_*` built-in ID)
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single voice `out.trace("pitch", "Hz", i, dco_hz)`; chord `out.trace_note(k, "pitch", "Hz", i, dco_hz)`
  - `level` (`""`) — `vca_env * t.gain` (voice 0)
  - `cutoff` (`Hz`) — `cutoff_hz` (voice 0)
  - `pwm` (`""`) — `pw` (voice 0, emitted when `dco_pulse && dco_pwm > 0.01`)

---

## 4. Discrepancies & Open Questions

1. **Pre-emphasis / de-emphasis vs pure anti-aliasing LPF:** Legacy `JunoChorus` applies a 3.2 kHz shelf pre-emphasis/de-emphasis pair, whereas OPH189 service notes show steep 2nd/3rd-order low-pass anti-aliasing and reconstruction filters around ~10 kHz without a separate compander IC. Bench measurements of wet-only frequency response at fixed BBD clock are required to confirm exact passband tilt.
2. **Wet polarity on Left vs Right channel:** Some Juno-60/Juno-106 analyses report inverted wet polarity on one output channel (enhancing stereo width while partially cancelling wet signal in mono fold-down). Verify directly on a real Juno-60 in bypass vs Chorus I/II/I+II.
3. **Chorus I+II simultaneous press:** On physical hardware, pressing both Chorus I and II buttons simultaneously activates a fast (~9.75 Hz), narrower-excursion (~2.75–3.65 ms) vibrato-like modulation due to the dual-LFO comparator/JFET switch interaction; verify exact waveform shape and clock extrema on a real OPH189 board.
4. **Isolated trigger vs shared continuous chorus:** Legacy `junox.play` instantiates `JunoChorus` fresh per trigger call (restarting LFO phase at `0.0`). In continuous mode, a single chorus instance must persist across staggered notes and mode changes.
