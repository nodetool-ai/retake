# Sequential Circuits Drumtraks (Model 400, 1984) — Revision 1 Source Ledger

**Target Hardware:** Sequential Circuits Inc. **Drumtraks (Model 400, 1984)** hybrid digital/analog programmable drum machine (Z80A CPU, 2× Intel 8253 Programmable Interval Timers driving 6 voice channels, 13 percussion sounds in 8-bit EPROMs, 8-bit multiplying DACs AM6080/DAC0808 class with 15-level reference current scaling, Curtis Electromusic Specialties CEM3320 4-pole analog low-pass voice channel filters, TL082/MC1458 summing & output buffers, ±15 V analog / +5 V digital regulated power supply).

**Hardware Validation Status:** `unverified` (no physical Sequential Circuits Drumtraks bench recordings or internal probe captures exist in this repository).

**EPROM Copyright Policy:** Copyrighted Sequential Circuits factory EPROMs (2764 / 27128 ROM dumps) are **NOT** shipped in this repository. Clean, original synthesized 8-bit percussion tables (plus optional user-supplied ROM table input via `play_with_rom` / `play_model_with_rom`) drive the exact hardware 8-bit DAC + 15-step programmable clock divider + CEM3320 / op-amp analog signal chain.

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Sequential Circuits Inc. *Model 400 Drumtraks Technical / Service Manual & Schematics* (1984) | CPU/Timer Board, 6-Channel Voice / DAC / Filter Board, PSU Schematics, Parts List (BOM) | Identifies Z80A @ 4 MHz, 2× 8253 PIT chips generating 6 independent variable sample clocks (15 programmable tuning steps per voice), 6-channel voice allocation across 13 sounds (Ch 1 Bass; Ch 2 Snare/Rimshot; Ch 3 Tom 1/Tom 2; Ch 4 Crash/Ride; Ch 5 Closed/Open Hi-Hat with exclusive choke; Ch 6 Clap/Tambourine/Cowbell/Cabasa), 8-bit multiplying DACs (AM6080 / DAC0808 / MC1408 class), 15-level digital-to-analog VCA scaling + Accent, CEM3320 4-pole analog low-pass channel filters, TL082/MC1458 summing & output buffers, and LM7805/LM7815/LM7915 power rails. |
| S2 | Curtis Electromusic Specialties *CEM3320 Voltage Controlled Four-Pole Filter* Datasheet (1979) | Pinout, Functional Block Diagram, 24 dB/oct Low-Pass Application Circuit | Establishes 4-stage current-controlled OTA-C integrator structure (`4 × 300 pF`, `R_in = R_f = 100 kΩ`), Pin 12 cutoff current control, Pin 8/9 resonance OTA feedback, and output buffer compliance. |
| S3 | Intel *8253 / 8253-5 Programmable Interval Timer* & AMD *AM6080* / National *DAC0808* Datasheets | Counter Mode 2/3 Rate Generator & 8-Bit Multiplying DAC Reference Current Transfer | Establishes integer divide-by-N sample clock generation (`f_clk = f_master / N`), Zero-Order Hold (ZOH) staircase output spectrum, 8-bit offset-binary quantization (256 levels), and multiplying DAC current-output VCA scaling (`I_out ∝ I_ref × code`). |
| S4 | Texas Instruments *TL082* / Motorola *MC1458* Dual Op-Amp Datasheets | ±15 V Output Voltage Swing & Slew/Saturation Characteristics | Establishes inverting summing amplifier topology, ±11.5 V typical output swing compliance on ±15 V rails, and AC-coupled line output stage (`10 µF` into `10 kΩ`). |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every modelled block carries an honest provenance label:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Power rails & 6-channel / 13-voice architecture (±15 V, +5 V, Ch 5 exclusive Hi-Hat choke) | `Circuit-derived` | Directly documented in S1. |
| 15-step 8253 programmable pitch clock divider (`f_master = 2.0 MHz`, integer dividers `N ∈ [51..115]`) + ZOH playback | `Circuit-derived` | Exact integer divider rate generation and Zero-Order Hold staircasing follow S1 & S3; exact factory ROM firmware lookup table for the 15 divider counts is unverified against a live Z80 ROM dump. |
| 8-bit multiplying DAC quantization (`256` offset-binary levels) & 15-level VCA / accent scaling | `Circuit-derived` | 8-bit quantization and 4-bit (15-step) DAC reference current scaling follow S1 & S3; exact resistor ladder tolerances and DAC glitch energy are not bench-measured. |
| CEM3320 4-pole low-pass channel filter external network (`4 × 300 pF`, `R_in = R_f = 100 kΩ`) | `Circuit-derived` | Directly documented in S1 & S2; shares Retake's coupled 4-node CEM3320 solver (`retake.instruments.prophetx.Cem3320Filter`). |
| CEM3320 internal OTA linearization & resonance VCA compliance | `Approximation` | S2 treats internal gain cells as macro-blocks; modeled via `tanh` current-mode cells and `diff_pair_iv` resonance OTA. |
| TL082 / MC1458 summing amplifier & output buffer saturation (±11.5 V compliance) | `Approximation` | Smooth rail saturation (`tanh` + subtle positive/negative rail asymmetry) models S4 swing limits; exact crossover/slew distortion requires hardware capture. |
| Built-in 13-voice 8-bit percussion tables (substitute for copyrighted SCI EPROMs) | `Approximation` | Clean original synthesized 8-bit percussion tables crafted to match Drumtraks voice roles without shipping copyrighted SCI EPROM data; users can supply custom ROM tables via `play_with_rom`. |
| Hi-Hat Channel 5 choke RC gate (`C_choke = 100 nF`, `R_choke = 22 kΩ`, `τ = 2.2 ms`) | `Approximation` | Models fast de-clicked channel mute when Closed Hi-Hat interrupts Open Hi-Hat on shared Channel 5. |
| End-to-end Drumtraks hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Sequential Circuits Drumtraks recordings or oscilloscope captures are present in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/drumtraks.blood` (namespace `retake.instruments.drumtraks`)
- **Test suite:** `instruments/drumtraks_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.drumtraks.Patch` (`VoiceKind`: `Bass`, `Snare`, `Rimshot`, `Tom1`, `Tom2`, `Crash`, `Ride`, `HatClosed`, `HatOpen`, `Clap`, `Tambourine`, `Cowbell`, `Cabasa`)
- **Public entry points:**
  - `drumtraks.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `drumtraks.play_model(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - `drumtraks.play_with_rom(t: retake.engine.Trigger, p: Patch, user_rom: Vec<f64>) -> retake.engine.Sound`
  - `drumtraks.play_model_with_rom(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile, user_rom: Vec<f64>) -> retake.instruments.circuit.CircuitOutput`
  - `drumtraks.play_hat_choke(...) -> retake.instruments.circuit.CircuitOutput` & `drumtraks.hat_choke(...) -> retake.engine.Sound`
  - 13 voice shorthands: `bass`, `snare`, `rimshot`, `tom1`, `tom2`, `crash`, `ride`, `hat_closed`, `hat_open`, `clap`, `tambourine`, `cowbell`, `cabasa`
- **Emitted Blood traces:**
  - `clock` (`Hz`) — 8253 PIT sample clock frequency
  - `cutoff` (`Hz`) — CEM3320 channel filter cutoff frequency
  - `level` (`""`) — 15-level VCA × choke gate envelope

---

## 4. Discrepancies & Open Questions

1. **Per-channel CEM3320 presence & trim:** On the Model 400 voice board, CEM3320 filters are calibrated with distinct nominal cutoffs per voice channel (lower cutoff for Bass/Toms, mid-high for Snare/Rimshot/Clap/Percussion, wide-open for Crash/Ride/Hi-Hat cymbals to preserve metallic air). Exact factory trimmer settings vary per unit.
2. **Companded vs linear 8-bit EPROMs:** Some Model 400 sounds use linear 8-bit PCM while others on SCI/Linn-era machines use µ-law companding or custom amplitude scaling; our built-in tables use linear 8-bit offset binary `[0..255]` through an 8-bit multiplying DAC, and `user_rom` accepts arbitrary normalized waveforms.
3. **Exact 8253 divider firmware table:** Our 15-step table (`N ∈ [51..115]` at `2.0 MHz`) spans ~1.17 octaves cleanly in discrete integer steps; verifying exact Z80 firmware divider bytes requires disassembling an original Model 400 OS EPROM.
