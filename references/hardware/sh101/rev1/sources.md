# SH-101 — Roland SH-101 Source Ledger

**Target Hardware:** Roland SH-101 (monophonic analog synthesizer, Main Board `052-490`, Curtis CEM3340 VCO + CD4013BE sub-oscillator divider + M5218L source mixer + Roland IR3109 quad-OTA 24 dB/oct VCF + Roland BA662A VCA + discrete/CMOS RC ADSR + multi-wave Modulator/LFO).

**Hardware Validation Status:** `unverified` (no physical Roland SH-101 audio recordings or oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland *SH-101 Service Notes* (First Edition, 1982–1983) | Main Board (`052-490`) Schematic, Block Diagram, Parts List, Adjustment Procedure | Documents the complete monophonic voice signal path: `IC15` (**CEM3340**) VCO with `C44` (`1000 pF`) timing capacitor and `1 V/oct` CV summing; `IC16` (**CD4013BE**) dual D-flip-flop sub-oscillator divider (-1 oct square, -2 oct square, -2 oct 25% pulse via diode-AND gating); avalanche transistor white-noise generator; `IC17` (**M5218L** / **uPC4558**) source mixer; `IC18` (**IR3109**) quad-OTA 4-pole 24 dB/oct low-pass VCF with `C53`–`C56` (`220 pF`) polystyrene capacitors and `1 kOhm / 47 kOhm` OTA input dividers; `IC19` (**BA662A**) VCA with ENV/GATE switching; discrete/CMOS RC ADSR envelope generator; and `IC14` LFO/Modulator (Triangle, Square, Random S&H, Noise). |
| S2 | Curtis Electromusic Specialties *CEM3340 Voltage Controlled Oscillator* Datasheet | Functional Block Diagram, Equations, Pinout | Establishes exact triangle-core timing law $f_{osc} = \frac{3 I_{freq}}{2 V_{cc} C_t}$ ($= I_{freq} / (10 \text{ V} \cdot C_t)$ at $V_{cc} = +15\text{ V}$), internal sawtooth wavefolder, pulse-width comparator on Pin 5, and `1 V/oct` exponential current converter. |
| S3 | RCA / Texas Instruments *CD4013B CMOS Dual D-Type Flip-Flop* Datasheet | Logic Diagram & Timing | Establishes rising-edge divide-by-2 (`Q1`) and cascaded divide-by-4 (`Q2`) phase-locked operation and `Q1 AND Q2` 25% duty-cycle pulse derivation. |
| S4 | Roland *IR3109* & *BA662A* Application Notes (cross-referenced with Juno-60 / Jupiter-8 Service Notes) | Quad-OTA 4-pole LPF & OTA VCA Topology | Establishes `4 x 220 pF` OTA integrator cascade, `1 kOhm / 47 kOhm` differential input attenuation (`gamma = 1/48`), exponential control current $I_{abc}$, and self-oscillating resonance feedback loop behavior. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| CEM3340 VCO timing law ($I_{freq} = 10\text{ V} \cdot C_t \cdot f_{osc}$), range switch (`16'/8'/4'/2'`), sawtooth & PWM comparator | `Circuit-derived` | Directly derived from Curtis CEM3340 datasheet (S2) and SH-101 Main Board `052-490` schematic (S1). |
| CD4013BE sub-oscillator divider (`-1 oct` square, `-2 oct` square, `-2 oct` 25% pulse) | `Circuit-derived` | Exact edge-triggered flip-flop logic phase-locked to CEM3340 resets (S1, S3). |
| Avalanche white noise source (filtered `< 11 kHz`) | `Approximation` | Independent deterministic white-noise RNG with analog band-limiting; exact transistor noise spectrum varies by unit. |
| Source mixer (Pulse / Saw / Sub / Noise summing + op-amp/OTA drive saturation & optional vintage crosstalk bleed) | `Circuit-derived` (topology) / `Approximation` (saturation knee & bleed) | Virtual-ground inverting summer topology from S1; exact clipping asymmetry & crosstalk bleed require bench capture. |
| IR3109 quad-OTA 4-pole 24 dB/oct VCF (`4 x 220 pF`, `gamma = 1/48`, coupled 4×4 Newton solver, instantaneous resonance feedback) | `Circuit-derived` (external network & OTA diff-pair equations) / `Approximation` (internal IC saturation & feedback VCA compliance) | External capacitors, divider resistors, and BJT differential-pair physics are circuit-derived (S1, S4); internal Roland silicon saturation & exact resonance pot taper are macro-models. |
| BA662A VCA (ENV vs fast RC GATE path + OTA differential headroom) | `Circuit-derived` (topology & OTA headroom) / `Approximation` (exact control feedthrough) | Topology and dual ENV/GATE control switching from S1; exact DC thump/feedthrough unverified on hardware. |
| Discrete/CMOS RC ADSR envelope (`1.25x` attack rail, exponential decay/release, GATE vs LFO trigger) | `Approximation` | Authentic exponential RC capacitor charging/discharging law with overshoot attack rail; exact slider taper & resistor tolerances unverified on local specimen. |
| LFO / Modulator (Triangle, Square, Random S&H, Noise) & Portamento RC slew | `Approximation` | Functional reproduction of SH-101 modulator waveforms and RC pitch glide. |
| End-to-end SH-101 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland SH-101 recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/sh101.blood` (namespace `retake.instruments.sh101`)
- **Public Patch struct:** `retake.instruments.sh101.Sh101Patch`
- **Entry points:**
  - `sh101.play(t: retake.engine.Trigger, patch: Sh101Patch) -> retake.engine.Sound`
  - `sh101.play_model(t: retake.engine.Trigger, patch: Sh101Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `sh101.render_model(t: retake.engine.Trigger, patch: Sh101Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory preset constructors:**
  - `acid_bass()`, `sub_lead()`, `electro_pluck()`, `pwm_arp()`, `self_osc_perc()`, `retro_square()`, `lfo_sh_blip()`, `warm_mono_lead()`
- **Emitted Blood traces:**
  - `pitch` (`Hz`), `level` (`""`), `cutoff` (`Hz`), `pwm` (`""`, when pulse mix > 0.01)

---

## 4. Discrepancies & Open Questions

1. **Resonance feedback saturation mechanism:** On the SH-101, resonance feedback passes through a dedicated VCA/attenuator stage and diode/OTA soft limiter before summing into IR3109 stage 1. Bench captures of self-oscillation amplitude vs cutoff frequency (20 Hz–10 kHz) are needed to verify exact amplitude flatness across octaves.
2. **Source mixer overload threshold:** Driving all four source sliders (`pulse + saw + sub + noise`) to 100% pushes the M5218L mixer and IR3109 input stage into audible soft clipping. Exact THD vs slider level awaits physical unit measurement.
3. **Sub-oscillator DC offset on 25% pulse:** The -2 octave 25% pulse has a non-zero DC mean before the AC coupling capacitor into the source mixer; our model AC-couples the sub output via a physical RC high-pass stage.
