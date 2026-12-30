# Oberheim DMX (1981) — Revision 1 Source Ledger

**Target Hardware:** Oberheim Electronics **DMX** (1981) Programmable Digital Drum Machine (Z80A CPU, 8 plug-in voice cards supporting 24 drum sounds across 3-level Soft/Med/Loud velocity or 3-tuning slots, AMD AM6070 / PMI DAC-76 8-bit µ-255 companding DAC per voice card, per-voice variable RC/VCO sample clock & binary address counter, 3-pole analog voice-card reconstruction low-pass filter, discrete BJT / CEM3360 / CA3080 OTA VCA & Hi-Hat analog RC decay/choke, ±15 V analog and +5 V digital regulated rails).

**Hardware Validation Status:** `unverified` (no physical Oberheim DMX bench recordings or internal probe captures exist in this repository).

**EPROM Copyright & Data Notice:** Copyrighted Oberheim factory EPROM dumps (`2732` / `2764` percussion ROMs) are **NOT** shipped in this repository. Instead, `instruments/dmx.blood` generates clean, original, musically authentic percussion waveforms encoded into 8-bit AM6070 µ-255 companded byte tables — and also accepts optional user-supplied 8-bit ROM tables (`play_rom` / `play_model_with_rom`) — so every hit traverses the exact hardware AM6070 DAC, variable-clock ZOH staircase, 3-pole analog voice-card reconstruction LPF, and VCA signal chain.

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Oberheim Electronics *DMX Service Manual & Technical Schematics* (1981–1982) | Power Supply, CPU/Memory Board, Voice Card Schematics (Bass, Snare, Hi-Hat, Tom, Percussion, Cymbal cards), Mix/Output Board | Establishes ±15 V / +5 V rails (`LM7815`/`LM7915`/`LM7805`), Z80A voice-trigger bus, 3-level dynamic velocity/accent scaling (`Soft`/`Med`/`Loud` resistor-switched reference scaling), per-voice variable sample-clock oscillator driving binary address counters (`CD4040`/`74LS393`) into `2732`/`2764` EPROMs, AM6070 companding DAC + I-to-V op-amp, voice-card analog reconstruction LPF (`TL072`/`LF353`), and Hi-Hat card analog RC decay + transistor choke VCA. |
| S2 | Advanced Micro Devices *AM6070 / AM6071* & Precision Monolithics *DAC-76* Datasheets (1978–1981) | Transfer Characteristic Table, Companding Current-Output Architecture, Application Notes | Establishes exact 8-bit sign-magnitude µ-255 piecewise-linear companding law: 1 sign bit + 3 chord bits (`0..7`) + 4 step bits (`0..15`), normalized output levels `((2*s + 33) << c) - 33` spanning `0..8031` (`72.075 dB` dynamic range, exact `2^c` chord step doubling), current-to-voltage op-amp conversion, and reference current scaling. |
| S3 | Curtis Electromusic Specialties *CEM3360 Dual VCA* / RCA *CA3080 OTA* & discrete BJT VCA application notes | Gain Control & Differential Pair Saturation Characteristics | Establishes differential-pair `tanh` soft limiting and linear/exponential control-current VCA scaling used on DMX voice-card output and Hi-Hat decay/choke stages. |
| S4 | Community / Restoration Documentation (Electrongate DMX Archive, Paul Maddox / DMX Voice Card Technical Notes) | Voice-card clock ranges, LPF cutoff tuning per drum card, Hi-Hat decay/choke trim behavior | Cross-checks typical nominal voice-card clock rates (`~22–28 kHz`), trimpot tuning range (`~0.5×–1.6×`), per-card reconstruction filter cutoffs (Bass ~2.2 kHz, Toms ~3.8 kHz, Snare ~6 kHz, Hi-Hat/Cymbal ~9.5 kHz), and Hi-Hat Closed/Accent/Open decay times. Secondary cross-check only. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every modelled block carries an honest provenance label:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Power rails & voice-card topology (±15 V / +5 V, EPROM → AM6070 DAC → ZOH → 3-pole LPF → VCA) | `Circuit-derived` | Directly documented in S1. |
| AMD AM6070 / PMI DAC-76 8-bit µ-255 companding DAC transfer law | `Digital reconstruction` / `Circuit-derived` | Exact datasheet piecewise-linear chord-step law (`0..8031`, S2); analog DAC glitch energy and resistor-ladder mismatch are not bench-measured. |
| Per-voice variable-clock address counter & Zero-Order Hold (ZOH) staircase | `Circuit-derived` | Exact oversampled clock phase accumulator latching EPROM bytes on clock edges; exact RC clock jitter/drift unverified on hardware. |
| 3-level velocity / accent scaling (`Soft` -9.5 dB / `Med` -3.5 dB / `Loud` 0.0 dB) | `Circuit-derived` | Models the S1 3-step switched reference/attenuator ladder; exact per-card trim tolerances unverified on a physical unit. |
| Voice-card 3-pole analog reconstruction LPF (`R1, C1` + Sallen-Key `R2, R3, C2, C3` + TL072 rail clip) | `Circuit-derived` | Coupled 3-node KCL + trapezoidal `CapCompanion` + damped Newton solver with TL072 `±13.5 V` rail saturation; exact capacitor dielectric absorption and board-revision cutoff variants unverified on hardware. |
| Discrete BJT / OTA VCA & Hi-Hat RC decay / transistor choke (`C_env = 1.0 µF`, `R_choke = 2.2 kΩ`) | `Circuit-derived` (RC decay/choke) / `Approximation` (OTA knee) | Trapezoidal `CapCompanion` RC discharge and choke shunt into `diff_pair_iv` OTA VCA; exact CEM3360/discrete BJT CV feedthrough unverified on hardware. |
| Built-in original percussion ROM tables (Bass, Snare, Hi-Hat, Toms, Rimshot, Clap, Tambourine, Shaker, Crash, Ride) | `Approximation` | Clean original synthesized waveforms encoded into 8-bit AM6070 format so no copyrighted Oberheim EPROM data is shipped; users may supply custom 8-bit ROM tables via `play_rom` / `play_model_with_rom`. |
| End-to-end DMX hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Oberheim DMX recordings or oscilloscope captures are present in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/dmx.blood` (namespace `retake.instruments.dmx`)
- **Test suite:** `instruments/dmx_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.dmx.Patch` (`VoiceKind`: `Bass`, `Snare`, `HatClosed`, `HatOpen`, `HatAccent`, `TomSmall`, `TomMed`, `TomLarge`, `Rimshot`, `Clap`, `Tambourine`, `Shaker`, `Crash`, `Ride`; `Dynamics`: `Auto`, `Soft`, `Med`, `Loud`)
- **Public entry points:**
  - `dmx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `dmx.play_model(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - `dmx.play_rom(t: retake.engine.Trigger, p: Patch, rom: Vec<u8>) -> retake.engine.Sound`
  - `dmx.play_model_with_rom(t: retake.engine.Trigger, p: Patch, rom: Vec<u8>, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice shorthands: `bass`, `snare`, `hat_closed`, `hat_open`, `hat_accent`, `tom_small`, `tom_med`, `tom_large`, `rimshot`, `clap`, `tambourine`, `shaker`, `crash`, `ride`
- **Emitted Blood traces:**
  - `clock` (`Hz`) — voice-card sample clock frequency
  - `cutoff` (`Hz`) — voice-card reconstruction LPF cutoff
  - `level` (`""`) — VCA / RC envelope & dynamic level trajectory

---

## 4. Discrepancies & Open Questions

1. **Per-card filter order & revision variants:** Early 1981 DMX voice cards vs later DMX/DX revisions vary slightly in reconstruction LPF capacitor values (2-pole vs 3-pole active/passive combinations) and clock trim ranges; `Patch.lpf_cutoff_hz` and `ModelProfile.tolerance_scale` expose these cleanly.
2. **Exact factory EPROM clock rates:** Individual Oberheim factory EPROMs were sampled at slightly different nominal rates (typically 20–28 kHz) depending on sound length vs 4 KB/8 KB EPROM capacity.
3. **Output mixer bus saturation:** The DMX individual outputs bypass the main stereo mix bus; this model captures the voice-card output directly before Retake's host stage.
