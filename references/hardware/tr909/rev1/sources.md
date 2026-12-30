# TR-909 — Roland TR-909 Rhythm Composer Source Ledger

**Target Hardware:** Roland TR-909 Rhythm Composer (Rev 1 Main / Voice PCB, 1983 First Edition Service Notes & Trevor Page 9090 BOM; ±15.0 V regulated analog supply rails, +5.0 V digital supply rail, NJM4558 / uPC4558C / TL072 op-amps, 1S1588 / 1N4148 silicon signal diodes, BA662 / AN6551-class OTAs, 24-bit/31-bit shift-register digital white noise generator, and 6-bit DAC + variable-clock cymbal/hi-hat hybrid engine).

**Hardware Validation Status:** `unverified` (no physical Roland TR-909 audio recordings or internal Voice Board oscilloscope captures exist in this repository).

**Copyright & EPROM Policy:** The original Roland TR-909 cymbal and hi-hat EPROMs (`HN613256P` / `27C256` masked/EPROM ROM images) are copyrighted Roland Corporation assets and are **NOT included** in this repository. Instead, this implementation models the exact 6-bit R-2R DAC quantization, variable-rate clock ZOH staircase aliasing, analog HPF/LPF reconstruction filters, and analog OTA VCA envelope / CH-to-OH choke path driven by clean, deterministic, synthesized 6-bit metallic/noise ROM tables — with optional user ROM slice loading (`play_with_rom` / `play_detailed_with_rom`) for users who own legal ROM dumps.

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland Corporation, *TR-909 Rhythm Composer Service Notes* (First Edition, 1983) | Main / Voice Board Schematics (BD, SD, LT, MT, HT, RS, HC, CH/OH, Crash, Ride), Power Supply (±15 V / +5 V), Noise Generator, DAC / Accent Mux | Establishes ±15 V analog and +5 V digital rails, NJM4558 / uPC4558C op-amps (`±13.5 V` output swing), phase-reset triangle-core BD VCO with pitch-drop RC envelope and 1S1588 antiparallel diode sine-shaper, dual Bridged-T SD resonators + shift-register noise with Tone decay & Snappy VCA, pitch-swept triangle-VCO Toms (LT/MT/HT) + noise transient, triple Bridged-T Rim Shot (RS), 4-burst Hand Clap (HC), and 6-bit DAC + variable-clock ZOH + analog VCA/filter path for CH/OH/CR/RD with CH choking OH. |
| S2 | Trevor Page, *9090 Analogue Drum Machine Project* (Schematics & BOM, Rev 1.x) | Full Voice Schematics & Component Bill of Materials (BD, SD, LT/MT/HT, RS, HC, Cymbal/Hi-Hat 6-bit DAC & analog VCA/filter boards) | Cross-checks component designators, resistor/capacitor nominal values (`C11 = 47 nF`, `10 kΩ` diode shaper drive, `1S1588`/`1N4148` diodes, Bridged-T `10 nF`/`6.8 nF`/`2.2 nF` film caps, `BA662` / `AN6551` VCA loads, hat/cymbal analog filter corner frequencies, and CH/OH shared VCA choke behavior). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| BD triangle-core VCO with phase reset + pitch-drop RC envelope (`tau = 11 ms`) + 1-node damped Newton antiparallel `1S1588`/`1N4148` diode sine-shaper (`R = 10 kΩ`, `circuit.antiparallel_diodes_iv`) + OTA VCA (`circuit.ota_iv`) | `Circuit-derived` | Exact waveshaper KCL equation, Shockley diode parameters, phase-reset triangle core, and OTA differential-pair transconductance follow S1–S2. |
| BD Attack click transient & post-shaper tone roll-off | `Approximation` | Captures documented Attack pot click burst and body roll-off; exact specimen pulse-shaper transistor saturation is unverified on hardware. |
| SD dual Bridged-T nodal resonators (`187.6 Hz` + `330.1 Hz`) with 2× trapezoidal `CapCompanion` + `±13.5 V` op-amp clip | `Circuit-derived` | Exact 2-node KCL Bridged-T topology and nominal R/C values from S1–S2. |
| SD shift-register noise HPF (`1.8 kHz`) + Tone decay envelope (`55–340 ms`) + Snappy OTA VCA | `Circuit-derived` (OTA VCA & Tone/Snappy routing) / `Approximation` (24-bit LFSR noise polynomial) | Matches TR-909 digital shift-register noise concept and panel control mapping; exact hardware clock/polynomial taps are approximated. |
| LT / MT / HT pitch-swept triangle VCO (`88 / 132 / 195 Hz`) + nodal diode sine-shaper + filtered noise transient | `Circuit-derived` (diode sine-shaper & OTA VCA) / `Approximation` (noise burst envelope) | Uses the same nodal antiparallel diode waveshaper as BD with per-tom pitch-drop constants from S1–S2. |
| RS triple Bridged-T nodal resonators (`220 / 460 / 1680 Hz`) + antiparallel diode clipper + `400 Hz` HPF | `Circuit-derived` | All three Bridged-T resonators solved via 2-node damped Newton `CapCompanion` + Shockley diode clipper from S1–S2. |
| HC 4-burst analog envelope (`0, 9.5, 19.0, 28.5 ms` + `115 ms` reverb tail) + `1.15 kHz` BPF + OTA VCA | `Circuit-derived` (burst timing & OTA VCA) / `Approximation` (reverb tail capacitor droop) | Follows S1–S2 4-burst clap envelope timing and BA662/AN6551 OTA VCA stage. |
| Hybrid CH / OH / CR / RD 6-bit DAC quantization (`0..63`), variable clock ZOH staircase (`14–42 kHz`), analog HPF/LPF, OTA VCA, and CH-to-OH `1.5 ms` choke clamp | `Circuit-derived` (analog filter/VCA/choke) + `Digital reconstruction` (6-bit ZOH DAC clock engine) / `Approximation` (synthesized metallic/noise ROM tables) | Original Roland EPROMs are copyrighted and omitted; synthesized 6-bit tables drive the exact 6-bit ZOH DAC + analog filter/VCA path, and optional user ROM slices are supported. |
| End-to-end TR-909 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland TR-909 recordings or Voice Board probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/tr909.blood` (namespace `retake.instruments.tr909`)
- **Test file:** `instruments/tr909_circuit_tests.blood` (namespace `retake.instruments.tr909`)
- **Public Voice enum:** `retake.instruments.tr909.Voice` (`BD, SD, LT, MT, HT, RS, HC, CH, OH, CR, RD` — all 11 TR-909 voices)
- **Public Patch struct:** `retake.instruments.tr909.VoicePatch`
- **Public Entry Points:**
  - `tr909.play(t: retake.engine.Trigger, voice: Voice, p: VoicePatch) -> retake.engine.Sound`
  - `tr909.play_detailed(t: retake.engine.Trigger, voice: Voice, p: VoicePatch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - `tr909.play_with_rom(t: retake.engine.Trigger, voice: Voice, p: VoicePatch, user_rom: Vec<u8>) -> retake.engine.Sound`
  - `tr909.play_detailed_with_rom(t: retake.engine.Trigger, voice: Voice, p: VoicePatch, profile: retake.instruments.circuit.ModelProfile, user_rom: Vec<u8>) -> retake.instruments.circuit.CircuitOutput`
  - `tr909.render_oh_choked_by_ch(t_oh: retake.engine.Trigger, p_oh: VoicePatch, choke_at_sec: f64, p_ch: VoicePatch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice convenience functions: `bd`, `sd`, `lt`, `mt`, `ht`, `rs`, `hc`, `ch`, `oh`, `cr`, `rd`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — instantaneous VCO / resonator frequency on pitched voices (`BD`, `SD`, `LT`, `MT`, `HT`, `RS`) and DAC clock frequency on hybrid voices (`CH`, `OH`, `CR`, `RD`)
  - `level` (`""`) — normalized voice envelope / output activity

---

## 4. Discrepancies & Open Questions

1. **Copyrighted EPROMs omitted:** Because Roland's original `HN613256P` / `27C256` cymbal and hi-hat ROM data is copyrighted, the built-in ROMs are clean synthesized 6-bit metallic/noise tables. Users who legally own hardware EPROM dumps may pass them at runtime via `play_with_rom` / `play_detailed_with_rom` to exercise the identical 6-bit DAC, variable clock ZOH, analog filter, and OTA VCA path.
2. **Digital noise LFSR clock:** The hardware shift-register noise source is clocked at a sub-audio-aliasing rate (~31 kHz); our model runs a 24-bit maximal-length LFSR with deterministic `noise_stream_seed` derivation.
3. **Specimen tuning tolerances:** Vintage TR-909 VCOs, Bridged-T film capacitors, and variable cymbal clocks exhibit ±2–5% spread across units; modeled deterministically via `circuit.component_spread` when `tolerance_scale > 0`.
