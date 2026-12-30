# Linn Electronics LinnDrum (LM-2, 1982) — Revision 1 Source Ledger

**Target Hardware:** Linn Electronics Inc. **LinnDrum (LM-2)** (1982) hybrid digital/analog programmable drum machine (Z80A CPU, 2732/2764 8-bit µ-law EPROM voice banks, CD4046/RC variable-rate sample clock oscillators & 74LS393/CD4040 binary address counters, AMD AM6070 8-bit µ-255 companding DACs with TL074/LF353 I-to-V stages, Curtis CEM3320 4-pole dynamic VCFs on Toms & Congas, 2-pole Sallen-Key analog reconstruction LPFs, discrete/OTA analog VCAs with RC decay & Hi-Hat hardware choke, +5 V digital & ±15 V regulated analog rails).

**Hardware Validation Status:** `unverified` (no physical LinnDrum LM-2 bench recordings or internal probe captures exist in this repository).

**EPROM / Sample Data Policy:** **Copyrighted Linn Electronics factory EPROM ROM dumps are NOT shipped in this repository.** Clean, original procedurally synthesized percussion wavetables (quantized through the exact AM6070 8-bit µ-law encoder at the nominal 28 kHz LM-2 clock rate) — plus an optional user-supplied `Vec<u8>` ROM table input (`play_with_rom`) — drive the exact hardware AM6070 DAC, variable-clock ZOH, CEM3320 dynamic VCF, Sallen-Key reconstruction LPF, and analog VCA signal chain.

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Linn Electronics Inc. *LinnDrum Service Manual & Schematics* (1982–1984) | Main Digital Board, Voice Cards / Analog Audio Board, PSU Schematics, Calibration Procedure | Identifies +5 V digital (LM323K/7805) and ±15 V analog (7815/7915) rails; per-voice 2732/2764 EPROMs addressed by 74LS393/CD4040 binary counters; variable-frequency RC/VCO sample clocks (~14–42 kHz tuning range, ~28 kHz nominal); AMD AM6070 8-bit µ-law companding DACs feeding TL074/LF353 I-to-V converters; Curtis CEM3320 4-pole dynamic low-pass VCFs with RC decay sweep on Tom and Conga voices; 2-pole Sallen-Key active reconstruction LPFs; analog VCA + RC decay envelope and Closed-over-Open Hi-Hat hardware choke discharge circuit. |
| S2 | Advanced Micro Devices *AM6070 / AM6071 8-Bit Companding D/A Converter* Datasheet (1978–1982) | Transfer Characteristic, Bell µ-255 Chord/Step Table, Current Output & Reference Circuit | Establishes exact 8-bit µ-255 piecewise-linear companding law: 1 sign bit, 3-bit chord `C ∈ [0..7]`, 4-bit step `M ∈ [0..15]`, magnitude `((2·M + 33) << C) - 33` (range `0..8031`, 13-bit linear equivalent, 72 dB dynamic range, chord step doubling `2, 4, 8, 16, 32, 64, 128, 256`). |
| S3 | Curtis Electromusic Specialties *CEM3320 Voltage Controlled Four-Pole Filter* Datasheet (1979) | Pinout, 24 dB/oct Low-Pass Application Circuit | Establishes 4-stage current-controlled OTA-C integrator topology (`4 × 300 pF`, `R_in = R_f = 100 kΩ`, exponential cutoff CV) used on the LinnDrum Tom and Conga dynamic filter channels. |
| S4 | Community / Restoration Documentation (Forat Electronics LinnDrum service notes; Electrongate / Vintage Synth Tech LM-2 voice card calibration guides) | Nominal clock frequencies, Hi-Hat decay/choke behavior, voice filter groupings | Cross-checks typical LM-2 nominal clock rates (~28 kHz), tuning pot ranges (~14–42 kHz), Tom/Conga CEM3320 sweep behavior, and Bass/Snare/Cymbal reconstruction LPF bandwidths. Secondary cross-check only. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every modelled block carries an honest provenance label:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Power rails & hybrid voice architecture (+5 V / ±15 V, EPROM → AM6070 → LPF/CEM3320 → VCA → pan/mix) | `Circuit-derived` | Directly documented in S1. |
| AM6070 8-bit µ-255 companding DAC transfer curve (256 codes, `±8031` linear equivalents) | `Digital reconstruction` / `Circuit-derived` | Exact chord/step transfer law from S2; I-to-V output scaled to `±2.0 V` boundary. DAC glitch energy & reference resistor thermal drift unverified on hardware. |
| Variable sample-rate clock VCO + binary address counter + Zero-Order Hold (ZOH) staircase | `Circuit-derived` | Exact phase-accumulated clock stepping at oversampled rate (`4× = 192 kHz`) reproduces physical ZOH sinc rolloff and clock-image aliasing across `14–42 kHz`. Exact VCO jitter & tuning pot taper unverified on hardware. |
| Tom / Conga CEM3320 4-pole dynamic VCF (`4 × 300 pF`, `100 kΩ`) + RC filter sweep envelope | `Circuit-derived` (external network & RC sweep) / `Approximation` (internal OTA cells) | Shares Retake's coupled 4-node CEM3320 solver (`retake.instruments.prophetx.Cem3320Filter`) driven by trapezoidal `CapCompanion` RC decay envelope. |
| 2-Pole Sallen-Key active reconstruction LPFs (Bass ~4 kHz, Snare/Clap/Cowbell ~9.5 kHz, Hat/Cymbal ~13 kHz) | `Circuit-derived` | Exact 2-node trapezoidal `CapCompanion` KCL nodal solve for unity-gain Sallen-Key Butterworth LPFs; exact per-voice capacitor/resistor trims vary slightly across LM-2 board revisions. |
| Analog VCA + RC decay envelope & Closed-over-Open Hi-Hat hardware choke (`C_hh = 2.2 µF`, `R_choke = 1 kΩ`) | `Circuit-derived` (RC decay/choke) / `Approximation` (OTA soft-sat knee) | Trapezoidal `CapCompanion` KCL models both normal RC decay and rapid transistor choke discharge; OTA VCA uses `diff_pair_iv` soft saturation. |
| Synthesized clean percussion source tables (16 voices) | `Approximation` | Original procedural percussion tables synthesized cleanly (no copyrighted Linn factory EPROM data) and quantized through the exact AM6070 encoder; optional user ROM table input (`play_with_rom`) bypasses procedural generation. |
| End-to-end LinnDrum LM-2 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical LinnDrum LM-2 recordings or oscilloscope captures exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/linndrum.blood` (namespace `retake.instruments.linndrum`)
- **Test suite:** `instruments/linndrum_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.linndrum.Patch` (`VoiceKind`: `Bass`, `Snare`, `Sidestick`, `HatClosed`, `HatOpen`, `TomLow`, `TomMid`, `TomHigh`, `CongaLow`, `CongaHigh`, `Clap`, `Cabasa`, `Tambourine`, `Cowbell`, `Crash`, `Ride`)
- **Public entry points:**
  - `linndrum.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `linndrum.play_model(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - `linndrum.play_with_rom(t: retake.engine.Trigger, p: Patch, rom: Vec<u8>, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice shorthands: `bass`, `snare`, `sidestick`, `hat_closed`, `hat_open`, `tom_low`, `tom_mid`, `tom_high`, `conga_low`, `conga_high`, `clap`, `cabasa`, `tambourine`, `cowbell`, `crash`, `ride`
- **Emitted Blood traces:**
  - `clock` (`Hz`) — instantaneous variable sample-rate clock frequency
  - `cutoff` (`Hz`) — instantaneous CEM3320 or reconstruction LPF cutoff frequency
  - `level` (`""`) — analog VCA decay envelope (reflecting Hi-Hat choke when active)

---

## 4. Discrepancies & Open Questions

1. **Exact EPROM clock rates per voice:** On physical LM-2 units, individual voice trim pots and factory-tuned RC clock circuits vary by ±5–10% around the ~28 kHz nominal rate (with Bass and Cymbals using longer/cascaded EPROMs). `ModelProfile.tolerance_scale` provides deterministic per-voice clock and component spread.
2. **Board revision filter differences:** Early vs late LM-2 voice boards exhibit minor differences in fixed reconstruction LPF capacitor values and CEM3320 initial cutoff trim; hardware bench measurements are needed before marking any voice `Hardware-validated`.
3. **Copyrighted ROMs:** Factory LinnDrum EPROM contents are proprietary and intentionally omitted; users with legally owned hardware dumps can pass raw 8-bit µ-law bytes via `play_with_rom`.
