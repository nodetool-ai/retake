# HammondX B-3 — Hammond B-3 (AO-28) & Leslie 122 Source Ledger

**Target Hardware:** Hammond B-3 Console Tonewheel Organ (91-wheel 60 Hz synchronous generator, 9-drawbar manual busbar keying, 18-section coupled-coil / 25-section air-core LC Vibrato Line Box & mechanical rotary scanner, AO-28 Vacuum Tube Preamp) paired with a **Leslie 122** Dual-Rotor Speaker Cabinet (balanced 6-pin input, 12AU7 phase inverter, matched push-pull 6550 Class AB1 40 W power amp, 800 Hz 16 Ω passive LC crossover, Jensen V21 horn + 15" woofer bass rotor). *(Leslie 147 unbalanced input / different amplifier bias is tracked as a separate configuration, not mixed into this B-3/122 profile.)*

**Hardware Validation Status:** `unverified` (no physical Hammond B-3 dry line-out captures, AO-28 probe recordings, or stationary/rotating Leslie 122 microphone captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | [Hammond B-3 / C-3 Service Manual](https://www.hammondtoday.com/wp-content/uploads/2015/12/Hammond%20B3C3.pdf#page=71) | Tonewheel Generator Gear Ratios, Manual Busbar Wiring, Vibrato Line Box, **AO-28 Preamp Schematic** (p. 71+) | Establishes 91 tonewheel mechanical gear ratios driven by 60 Hz synchronous motor (1200 RPM), lower/upper foldback rules, 9 drawbar busbar resistive mixing & 1' drawbar percussion steal, AO-28 vacuum tube complement (`6BA6`, `12AX7`, `12AU7`, `6AU6`, `6C4`, `6X4` / B+ ~265 V), expression swell variable capacitor / RC contour, and passive LC vibrato delay line + 16-position rotary scanner. |
| S2 | [Captain Foldback Leslie Amplifier Drawing Index](https://www.captain-foldback.com/Leslie_sub/leslie_schematics.htm) & Theatre Organs `122mn-a.pdf` | **Leslie 122 Main Amplifier Schematic** & 800 Hz Crossover Network | Establishes balanced 6-pin input into 12AU7/12AX7 phase inverter, OC3 voltage regulator / fixed grid bias (`~-42 V`), push-pull **6550** output tubes on `B+ ≈ 430 V` (`5U4GB` rectifier) driving a `4.3 kΩ` plate-to-plate output transformer into a `16 Ω` 800 Hz 2nd-order passive LC dividing network (`~4.5 mH`, `~8.8–12 uF`). |
| S3 | Published Hammond Vibrato Line Box & Tube Modeling References (Jürgen Haible, Stefan Vorkoetter, Norman Koren Triode Model) | LC delay line impedance/delay analyses & Koren 12AX7/12AU7 parameters | Confirms ~0.9–1.0 ms total LC delay across 18/25 sections (~40–55 µs/section), ~3.5–5.9 kHz passband cutoff, 6.89 Hz scanner rotation rate, and standard Koren triode equations for load-line DC bias calculation. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| 91-tonewheel 60 Hz synchronous gear ratios, foldback, 9-drawbar wiring, 1' percussion steal | `Circuit-derived` | Exact mechanical ratios and busbar schematic from S1. |
| Per-key independent contact timing/bounce & key-click transient spectrum | `Approximation` | Mechanical contact bounce statistics require multi-repeat bench capture on a real B-3 keybed. |
| 18-section passive LC vibrato delay line (`L = 145 mH, C = 20 nF, Z0 ≈ 2.69 kΩ`, taps 0..18) & 6.89 Hz rotary scanner mixing (V1–V3 / C1–C3) | `Circuit-derived` (lumped LC network) / `Approximation` (coil mutual inductance & exact specimen cap ageing) | Exact ABCD transmission-matrix solution of passive LC ladder; coupled-coil mutual inductance and wax-cap drift require specimen line-box sweep. |
| AO-28 tube preamp DC operating points (`12AX7`, `12AU7` load lines on `B+ = 265 V`, coupling/bypass caps, expression swell) | `Circuit-derived` (load lines & topology) / `Approximation` (Koren large-signal grid conduction & transformer iron) | DC quiescent points solved from Koren curves & schematic resistors; transformer hysteresis and sag remain explicitly provisional until burst measurements constrain them. |
| Leslie 122 6550 push-pull amp (`B+ = 430 V`, `-42 V` fixed bias) & 800 Hz `16 Ω` passive LC crossover | `Circuit-derived` (operating point & passive crossover) / `Approximation` (core saturation & power-supply sag) | Passive crossover transfer is exact into `16 Ω` resistive load; real reactive driver impedance (Jensen V21 + 15" woofer) unverified. |
| Leslie 122 horn/drum directional radiation, Doppler propagation, motor acceleration, & cabinet/room acoustics | `Approximation` | Requires stationary multi-angle + rotating microphone captures to upgrade to `Measured equivalent`. |
| End-to-end B-3 / Leslie 122 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical B-3 or Leslie 122 recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/hammondx.blood` (namespace `retake.instruments.hammondx`)
- **Public Patch struct:** `retake.instruments.hammondx.Patch`
- **Legacy entry point:** `hammondx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
- **Factory preset constructors & built-in IDs (`instruments/builtins.blood`):**
  - `jimmy_jazz()` → built-in ID `rt_organ_jazz`, `mono: false`
  - `full_organ()` → built-in ID `rt_organ_full`, `mono: false`
  - `gospel_shout()`, `deep_purple_growl()`, `green_onions()`, `whiter_shade()`, `funky_click_stabs()` → library presets (no `rt_*` built-in ID)
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single note `out.trace("pitch", "Hz", i, pitches[0])`; chord `out.trace_note(k, "pitch", "Hz", i, pitches[k])`
  - `level` (`""`) — `env_peak * t.gain`
  - `leslie` (`""`) — `sin(TAU * leslie.horn_phase)` (emitted when `!p.leslie_bypass`)

---

## 4. Discrepancies & Open Questions

1. **Fixed 60 ms legacy release tail:** Legacy `hammondx.play` hardcodes `rel_sec = 0.06` (60 ms), which truncates natural Leslie horn/cabinet acoustic ring-out and tube/capacitor settling. The component model replaces this with a physically determined decay tail + bounded silence policy.
2. **Per-wheel vs per-key contact modeling:** Legacy `hammondx.play` aggregates `wheel_gain[91]` before key contact envelopes, so two keys sharing a folded wheel collapse into one contact delay. The component model separates physical wheel phase (91 wheels) from independent per-key contacts, enabling authentic bounce and retrigger when sharing wheels.
3. **Mono electrical signal path up to stereo microphone capture:** The B-3 generator, busbar, scanner, AO-28 line out, Leslie 122 6550 power amp, and 800 Hz crossover outputs are all strictly **mono** electrical nodes; stereo arises exclusively at the dual-microphone acoustic capture of the rotating Leslie 122 cabinet.
4. **Provisional supply sag & transformer hysteresis:** Any 5U4GB supply sag or output-transformer core saturation must remain explicitly labeled provisional and toggleable for clean electrical bench verification.
