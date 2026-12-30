# Oberheim OB-Xa — Revision 1 Voice Card Source Ledger

**Target Hardware:** Oberheim OB-Xa Polyphonic Analog Synthesizer (4-, 6-, or 8-voice, 1980–1983), Voice Card Rev A/B (Curtis Electromusic Specialties chipset: 2× CEM3340 VCO, 1× CEM3320 Switchable 2-Pole/4-Pole VCF, 2× CEM3310 ADSR EG, 1× CEM3360/CA3280-class VCA, CD4053 CMOS 2/4-pole mode switch, Motherboard Per-Voice Pan Pots).

**Hardware Validation Status:** `unverified` (no physical Oberheim OB-Xa bench recordings or internal oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Oberheim Electronics *OB-Xa Technical Service Manual* (1981) | Voice Card Schematic (Rev A/B), Upper/Lower Motherboard Pan-Pot Bus, Power Supply (`±15 V` analog, `+5 V` digital), Calibration & Trim Procedure | Identifies `±15.0 V` analog rails, dual CEM3340 VCOs per voice card with VCO 1 -> VCO 2 hard sync and X-Mod routing, CEM3320 VCF with CD4053 CMOS switching between 2-pole (12 dB/oct) and 4-pole (24 dB/oct) taps and resonance return networks, dual CEM3310 ADSRs, and per-voice motherboard pan-pot stereo summing bus. |
| S2 | Curtis Electromusic Specialties *CEM3320 Voltage Controlled Four-Pole Filter* Datasheet (1979) | Pinout, Functional Block Diagram, Application Hints (4-Pole 24 dB/oct & 2-Pole 12 dB/oct Configurations) | Documents 4 current-controlled active integrator stages (`C_P = 300 pF` polystyrene, `R_in = R_f = 100 kOhm`), Pin 12 exponential cutoff CV (`1 V/oct`), Pin 8/9 internal resonance OTA, and multi-pole output tapping. Does **not** disclose full transistor-level internal linearization geometry. |
| S3 | Curtis Electromusic Specialties *CEM3340 VCO* & *CEM3310 EG* Datasheets | Hard-sync comparator reset timing, PWM comparator, exponential RC ADSR charge/discharge equations | Establishes fast core reset pulse (`~1.5 us`), hard-sync input behavior, and CEM3310 5 V RC envelope with ~1.33× attack charge target (`6.65 V` rail) and partial-charge retrigger. |
| S4 | Community / Circuit Analyses (Electric Druid CEM3320 2-Pole/4-Pole Switching Notes; Oberheim OB-Xa vs OB-8 Voice Card Comparisons) | Secondary cross-check | Cross-checks 2-pole bandpass-feedback resonance topology (SEM-inspired 12 dB/oct slope with unity DC passband retention) vs 4-pole negative-feedback ladder topology. Treated as secondary cross-check only. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every block is labeled strictly according to available evidence:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Dual CEM3340 VCO topology, hard sync (VCO 1 -> VCO 2), Filter EG -> VCO 2 pitch sweep, X-Mod CV routing | `Circuit-derived` (routing) / `Approximation` (PolyBLEP + flyback filter) | Routing and sync/modulation paths follow S1 & S3; band-limited waveform core uses PolyBLEP with finite reset droop and 22 kHz flyback LP rather than transistor-level comparator simulation. |
| Switchable CEM3320 2-pole (12 dB/oct) & 4-pole (24 dB/oct) external RC network (`4× 300 pF`, `100 kOhm`, `±15 V`, CD4053 mode switch) | `Circuit-derived` | Pole topology, component values, and switched feedback equations directly follow S1 & S2. |
| CEM3320 internal gain-cell compliance (`I_comp = 40 uA`, `cell_asym = 0.010`) & Pin 8 resonance OTA differential pair (`2*V_T`) | `Approximation` | S2 treats internal gain cells as macro-blocks; smooth `tanh` compliance + `diff_pair_iv` Pin 8 OTA model is disprovable by swept-drive harmonic bench measurements on a physical OB-Xa voice card. |
| Dual CEM3310 exponential ADSR envelopes (5.0 V peak, 6.65 V charge target, partial-charge retrigger) | `Circuit-derived` (RC charge law) / `Approximation` (panel pot taper) | RC charge/discharge law and overshoot knee follow S3; exact OB-Xa front-panel pot tapers require specimen calibration. |
| Voice VCA (CEM3360/CA3280-class) & Motherboard Per-Voice Pan-Pot Stereo Bus | `Circuit-derived` (stereo bus topology) / `Approximation` (VCA saturation knee) | Hardware OB-Xa features discrete per-voice pan pots feeding stereo L/R summing buses; exact VCA linearity headroom (`8.5 V`) is nominal pending bench capture. |
| End-to-end OB-Xa hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical OB-Xa recordings or internal probe captures exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/obxa.blood` (namespace `retake.instruments.obxa`)
- **Public Patch struct:** `retake.instruments.obxa.ObxaPatch`
- **Public entry points:**
  - `obxa.play(t: retake.engine.Trigger, patch: ObxaPatch) -> retake.engine.Sound`
  - `obxa.play_model(t: retake.engine.Trigger, patch: ObxaPatch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `obxa.play_model_output(t: retake.engine.Trigger, patch: ObxaPatch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory presets:** `jump_brass`, `wide_2pole_pad`, `sync_lead`, `funk_4pole_bass`, `poly_strings`, `punchy_stab`, `xmod_bell`
- **Emitted Blood traces:** `pitch` (`Hz`), `level` (`""`), `cutoff` (`Hz`), `xmod` (`""`, when `xmod != 0.0`)

---

## 4. Discrepancies & Open Questions

1. **2-Pole Resonance Feedback Scaling:** On physical OB-Xa voice cards, 2-pole resonance is slightly gentler below self-oscillation than 4-pole due to external resistor dividers around the CD4053 switch. Exact maximum 2-pole self-oscillation amplitude requires bench verification on a calibrated Rev A/B voice card.
2. **Voice Mixer Levels:** Original OB-Xa front panel provides 3-position VCO 1/2 mixer switches (Off / Half / Full) plus noise. `ObxaPatch` exposes continuous `0.0..1.0` mixer gains for Retake expressiveness while presets default to authentic full/half ratios.
3. **Motherboard Pan-Pot Trimmer Positions:** Factory OB-Xa units have user-adjustable trimmers behind the front panel for each of the 4/6/8 voices. The default alternating stereo spread `[-0.85, +0.85, -0.55, +0.55, -0.25, +0.25, -0.70, +0.70]` scaled by `voice_pan_spread` represents the classic wide factory-pan setup.
