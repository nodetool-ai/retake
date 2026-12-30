# Simmons SDS-V (1981) — Revision 1 Source Ledger

**Target Hardware:** Musicaid / Simmons Electronics Ltd. **SDS-V** (1981) modular analog electronic drum synthesizer brain (7-slot motherboard: Bass, Snare, Tom 1/2/3, Cymbal, and Hi-Hat voice modules; Curtis Electromusic Specialties CEM3320 4-pole VCF, CEM3330/CA3080 dual VCA, TL072/TL074 op-amps, ±15 V regulated analog rails).

**Hardware Validation Status:** `unverified` (no physical Simmons SDS-V bench recordings or internal probe captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Simmons Electronics Ltd. *SDS-V Service Manual & Schematics* (1981–1982) | Bass / Snare / Tom Voice Module Schematics, Cymbal / Hi-Hat Module Schematics, PSU / Motherboard Wiring | Identifies ±15 V regulated rails (7815/7915), piezo pad trigger conditioner & peak detector, pitch-bend RC decay envelope driving exponential triangle-core VCO with soft sine shaper, reverse-biased NPN avalanche noise source with pinking RC network, CEM3320 4-pole resonant low-pass VCF with RC filter sweep envelope, CR-differentiated Click transient generator, and dual VCA decay stage (Tone + Noise). |
| S2 | Curtis Electromusic Specialties *CEM3320 Voltage Controlled Four-Pole Filter* Datasheet (1979) | Pinout, Functional Block Diagram, 24 dB/oct Low-Pass Application Circuit | Establishes 4-stage current-controlled OTA-C integrator structure (`4 × 300 pF`, `R_in = R_f = 100 kΩ`), Pin 12 exponential cutoff CV (`1 V/oct`), Pin 8/9 resonance VCA control (`R_in ≈ 3.6 kΩ`, `~75 µA` self-oscillation), and internal 1 MΩ stage input impedance. |
| S3 | Curtis Electromusic Specialties *CEM3330 Dual VCA* / RCA *CA3080 OTA* Datasheets | Linear & Exponential VCA Application Notes | Establishes bipolar differential-pair OTA transconductance saturation (`tanh(v_diff / V_lin)`) and control-current gain scaling for dual Tone/Noise decay VCAs. |
| S4 | Community / Restoration Documentation (Simmons Museum SDS-V Technical Archive; Wolfgang Stoelzle SDS-V Clone/Service Notes) | Module calibration notes & front-panel parameter ranges | Cross-checks typical panel pitch ranges (Bass 35–120 Hz, Snare 120–320 Hz, Toms 55–380 Hz), bend decay (~10–250 ms), filter sweep range (~180 Hz–12 kHz), and Cymbal/Hi-Hat 6-oscillator metallic cluster architecture. Secondary cross-check only. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every modelled block carries an honest provenance label:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Power rails & signal-chain topology (±15 V, VCO + Noise → CEM3320 VCF → Dual VCA + Click sum) | `Circuit-derived` | Directly documented in S1. |
| Pitch-bend RC decay envelope (`C_bend = 1.0 µF`, `R_bend` 10–220 kΩ) & Filter sweep RC envelope (`C_filt = 1.0 µF`, `R_filt` 8–330 kΩ) | `Circuit-derived` | First-order RC exponential discharge solved via trapezoidal `CapCompanion` KCL; exact panel pot taper curve unverified on a physical unit. |
| Triangle-core VCO & BJT differential-pair sine shaper | `Approximation` | Exponential 1 V/oct pitch tracking and BJT `tanh` triangle-to-sine rounding follow S1 topology; exact discrete transistor matching and comparator reset spike width are not bench-measured. |
| Reverse-biased BJT avalanche noise + 3-pole RC pinking filter | `Approximation` | Broadband white/pink spectral tilt models the S1 noise bus; true avalanche junction crest factor requires hardware measurement. |
| CEM3320 4-pole VCF external network (`4 × 300 pF`, `R_in = R_f = 100 kΩ`, Pin 8/9 feedback loop) | `Circuit-derived` | Directly documented in S1 & S2; shares Retake's coupled 4-node CEM3320 solver (`retake.instruments.prophetx.Cem3320Filter`). |
| CEM3320 internal OTA linearization & resonance VCA compliance | `Approximation` | S2 treats internal gain cells as macro-blocks; modeled via `tanh` current-mode cells and `diff_pair_iv` resonance OTA. |
| Click transient CR differentiator (`C_clk = 10 nF`, `R_clk = 22 kΩ`, `τ = 220 µs`) + resonant band-shaping | `Circuit-derived` (CR network) / `Approximation` (diode clip & shaping) | CR differentiator solved via exact `CapCompanion` KCL; exact piezo trigger pulse shape depends on pad type. |
| Dual VCA decay envelopes & OTA VCA soft saturation (CEM3330 / CA3080 class) | `Circuit-derived` (RC decay) / `Approximation` (OTA knee) | Trapezoidal RC discharge into differential-pair OTA VCA; exact CEM3330 thermal drift & CV bleed unverified on hardware. |
| Cymbal / Hi-Hat 6-oscillator metallic cluster | `Approximation` | 6 inharmonic square-wave oscillators (PolyBLEP band-limited) summed with noise into the CEM3320 VCF; exact CMOS trim frequencies vary per card. |
| End-to-end SDS-V hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Simmons SDS-V recordings or oscilloscope captures are present in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/sdsv.blood` (namespace `retake.instruments.sdsv`)
- **Test suite:** `instruments/sdsv_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.sdsv.Patch` (`ModuleKind`: `Bass`, `Snare`, `Tom`, `HatClosed`, `HatOpen`, `Cymbal`)
- **Public entry points:**
  - `sdsv.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `sdsv.play_model(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Module shorthands: `bass`, `snare`, `tom`, `hat_closed`, `hat_open`, `cymbal`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — instantaneous VCO pitch-bend trajectory
  - `cutoff` (`Hz`) — instantaneous CEM3320 cutoff sweep trajectory
  - `level` (`""`) — composite VCA decay envelope × velocity

---

## 4. Discrepancies & Open Questions

1. **CEM3320 routing across SDS-V modules:** On the Bass/Snare/Tom modules, the CEM3320 primarily filters the Noise branch (with a small optional tone bleed / post-mix coloration depending on board revision), while the Tone VCO passes through its own VCA. On the Cymbal/Hi-Hat card, both the 6-oscillator metallic cluster and white noise feed the VCF/HPF network.
2. **Board revisions & trim tolerances:** Early 1981 Musicaid SDS-V cards vs later 1982–1983 Simmons cards differ in exact trigger sensitivity resistors and CEM3320 feedback trim pots; `ModelProfile.tolerance_scale` provides deterministic per-voice component spread.
3. **Panel pot tapers:** Linear vs logarithmic tapers for `Bend`, `Filter`, `Sweep`, and `Decay` pots require measurement on a calibrated physical SDS-V brain.
