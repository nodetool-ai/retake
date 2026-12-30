# Prophet-X 5 — Revision 3 (CEM3320) Source Ledger

**Target Hardware:** Sequential Circuits Prophet-5, Revision 3 (Model 1000, Rev 3.0–3.3, PCB 4 Voice Board, Curtis Electromusic Specialties chipset: CEM3340 VCO, CEM3320 4-Pole VCF, CEM3310 EG, CEM3280/CA3280 VCA).

**Hardware Validation Status:** `unverified` (no physical Rev 3 bench recordings or internal probe captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | [Sequential Circuits Prophet-5 Rev 3 Technical / Service Manual](https://seriescircuits.com/wp-content/uploads/2023/12/Sequential-Circuits-Prophet-5-Rev-3-Service-Manual.pdf) | Model 1000 Rev 3.0–3.3, Section 3 (PCB 4 Voice Board Schematics & Pictorials), Section 5 (Parts Cross-Reference), Section 4 (Calibration / Trimming) | Identifies ±15 V analog supply rails, PCB 4 five-voice replication, CEM3340/CEM3320/CEM3310 chip assignments, 100 kΩ audio/CV summing topology, 1 V/octave CV scaling, resonance feedback loop routing, and Poly-Mod summing connections. |
| S2 | Curtis Electromusic Specialties *CEM3320 Voltage Controlled Four-Pole Filter* Datasheet (1979) | Pinout, Functional Block Diagram, Application Hints (24 dB/oct Low-Pass Configuration) | Establishes internal 4-stage OTA-C / buffer block structure, Pin 12 exponential frequency CV (`1 V/oct`), Pin 8/9 resonance VCA control (~75–100 µA full self-oscillation current), Pin 13 CV feedthrough trim, internal 1 MΩ input impedance ($R_{EQ} = R_F \parallel 1\text{ M}\Omega$), pole equation $f_p = A_{v0} / (2 \pi R_{EQ} C_P)$, and internal −2 V regulator. Does **not** disclose full transistor-level internal linearization geometry. |
| S3 | Curtis Electromusic Specialties *CEM3340 VCO* & *CEM3310 EG* Datasheets | Oscillator reset/sync timing & exponential RC ADSR charge/discharge equations | Establishes hard-sync comparator reset behavior and exponential RC envelope curves (`1.22` overshoot target during attack). |
| S4 | Community / Circuit Analyses (Electric Druid CEM3320 Filter Design; Tim Stinchcombe Filter Analyses; Analogue Renaissance Prophet-5 Rev 2 vs Rev 3 Notes) | Technical comparison notes | Cross-checks external capacitor choices (300 pF / 330 pF vs 150 pF on Pro-One), resonance pin impedance (~3.6 kΩ), and level-shifting differences between Rev 2 and Rev 3 voice boards. Treated as secondary cross-check only, not primary proof. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every block is labeled strictly according to available evidence:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| External filter topology (4× $C_P = 300\text{ pF}$, $R_{in} = R_F = 100\text{ k}\Omega$, ±15 V rails, Pin 8/9 feedback loop) | `Circuit-derived` | Directly documented in S1 & S2. |
| CEM3320 internal OTA linearization, input compliance, and soft saturation law | `Approximation` | S2 treats the four gain cells as opaque macro-blocks; transistor-level nonlinearity is modeled via a linearized $\tanh$ transconductance cell (`V_lin = 0.28 V`, tiny offset `1.5 mV`). Disprovable by swept-drive harmonic bench measurements. |
| CEM3320 resonance VCA clipping & Pin 8/9 loading ($R_{in} \approx 3.6\text{ k}\Omega$, $I_{comp} \approx 75\,\mu\text{A}$) | `Approximation` | Nominal datasheet current/impedance bounds; exact clipping knee requires bench capture. |
| CEM3340 VCO waveforms, reset pulse width, hard-sync recovery | `Approximation` | Legacy engine uses PolyBLEP/PolyBLAMP with fractional sync; hardware reset spike width and comparator hysteresis not yet bench-measured. |
| Poly-Mod summing nodes (Osc B + Filter EG → Osc A Freq, Osc A PW, Filter Cutoff) | `Circuit-derived` | Routing & bipolar modulation ranges follow S1; exact trim/feedthrough gains unverified on hardware. |
| CEM3310 exponential ADSR envelopes | `Approximation` | Exponential RC charge/discharge shape matches S3; exact panel-pot taper curve unverified on specimen. |
| Voice VCA & 5-voice summing load | `Approximation` | CA3280/SSM2020-family VCA distortion not yet captured from a physical PCB 4. |
| End-to-end Rev 3 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Prophet-5 Rev 3 audio or internal oscilloscope captures are present in this repository. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/prophetx.blood` (namespace `retake.instruments.prophetx`)
- **Public Patch struct:** `retake.instruments.prophetx.Patch` (`filter_rev: i64 = 1` selects Rev 3 CEM3320)
- **Legacy entry point:** `prophetx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
- **Rev 3 factory preset constructors & built-in IDs (`instruments/builtins.blood`):**
  - `prophet_brass_78()` (`filter_rev = 1`) → built-in ID `rt_prophet_brass`, `mono: false`
  - `sync_lead()` (`filter_rev = 1`) → built-in ID `rt_prophet_sync`, `mono: true`
  - `cem3320_pluck()` (`filter_rev = 1`) → library preset (no `rt_*` built-in ID)
  - `punchy_synth_bass()` (`filter_rev = 1`) → library preset (no `rt_*` built-in ID)
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single voice `out.trace("pitch", "Hz", i, freq_a)`; chord `out.trace_note(k, "pitch", "Hz", i, freq_a)`
  - `level` (`""`) — `ae * t.gain` (voice 0)
  - `cutoff` (`Hz`) — `cutoff_hz` (voice 0)
  - `poly_mod` (`""`) — `poly_sig` (voice 0, emitted when `poly_filt_env != 0.0 || poly_osc_b != 0.0`)

---

## 4. Discrepancies & Open Questions

1. **Integrating capacitor value (300 pF vs 330 pF vs 150 pF):** The CEM3320 datasheet shows 300–330 pF for standard audio-range 4-pole low-pass filters, whereas the Sequential Pro-One uses 150 pF. Prophet-5 Rev 3 PCB 4 nominal value is tracked here as **300 pF** (polystyrene); exact board subrevision (3.0 vs 3.2 vs 3.3) BOM cross-check is required before claiming board-level exactness for a specific serial number.
2. **Stage leakage / buffer loading ($R_{leak}$):** Offline simulation shows that at $f_c = 1000\text{ Hz}$ with $C_P = 300\text{ pF}$ ($g_m = 1.885\,\mu\text{S}$), a $20\text{ M}\Omega$ parallel leakage resistance shifts self-oscillation onset from the lossless $k = 4.0$ up to $k \approx 4.45$. Bench verification of $Q$-versus-cutoff tracking at low cutoff ($< 250\text{ Hz}$) is needed to pin the exact shunt loading.
3. **Panel pot tapers & DAC CV offsets:** Exact Prophet-5 Rev 3 12-bit DAC-to-CV scaling at minimum, quarter points, and maximum requires measurement on a calibrated unit.
4. **Legacy bass compensation:** Legacy `ProphetFilter` applies `bass_c = 0.02 * res_curve` on Rev 3. The circuit-derived reference path removes artificial bass compensation (`bass_c = 0`) because the CEM3320 4-pole loop naturally exhibits $1/(1+k)$ passband drop with resonance.
