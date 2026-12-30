# TB-303 — Roland TB-303 Bass Line Source Ledger (Rev 1)

**Target Hardware:** Roland Corporation TB-303 Bass Line (Rev 1 Main Voice PCB `052-279A` / `22915279`, +12.0 V and +5.333 V regulated analog supply rails).

**Hardware Validation Status:** `unverified` (no physical Roland TB-303 audio recordings or internal PCB oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland Corporation — *TB-303 Bass Line Service Notes* (First Edition, 1982) | Circuit Diagram (Voice PCB `052-279A`), Parts List, Adjustment Procedure | Establishes `+12.0 V` and `+5.333 V` (`IC11`) regulated rails; sawtooth VCO (`Q24–Q28`, `C33 = 0.0022 uF`); single-transistor square-wave shaper (`Q8` 2SC945, `SW1`); CMOS slide switch (`IC12`) + RC slide network (`C35 = 0.22 uF`, `R92`, `τ ≈ 60 ms`); 4-pole diode ladder (`Q12–Q19` diode-connected NPN pairs, half-sized first capacitor `C18 = 0.018 uF` vs `C19 = C24 = C26 = 0.033 uF`, AC-coupled feedback via `C17/C20` and dual resonance pot `VR4`); main EG (`C42 = 1.0 uF`, `VR5` Decay, `D27`/`Q23` fixed-fast decay bypass on accent); accent wow capacitor (`C13 = 1.0 uF`, `VR6` Accent, `VR4B` ganged resonance-accent coupling); and `BA662A` OTA VCA (`IC15B`). |
| S2 | Robin Whittle — *Real World Interfaces TB-303 / Devil Fish Technical Notes & Modifications Manual* | Filter, Accent, Slide, and VCO Waveform Analyses | Documents the coupled accent circuit behavior: `C13` (1.0 uF) "wow" capacitor charge stacking across consecutive accented notes, fixed-fast decay (~180–200 ms) during accented triggers via `D27`/`Q23`, resonance-dependent accent sweep via ganged `VR4B`, and stock TB-303 stability just below self-oscillation. |
| S3 | Tim Stinchcombe (2008) — *Analysis of the Diode Ladder Filter* | Sections 2–4 (Small-Signal Nodal KCL, Pole Placement, C18 Half-Cap Effect) | Derives the bidirectional diode-bridge ladder KCL equations, proves that `C18 = 0.018 uF` vs `C19/C24/C26 = 0.033 uF` shifts the top pole upward and produces the characteristic ~18 dB/oct transition rolloff and elevated 180-degree phase frequency (`ω_π / ω_0 ≈ 2.12`) and high critical feedback gain (`k_crit ≈ 40.4`). |
| S4 | Antti Huovilainen (2004 / 2006) — *Non-Linear Digital Implementation of the Moog Ladder Filter* (DAFx-04) & Diode Ladder Extensions | Nonlinear `tanh` differential junction currents | Establishes the `tanh(v / (2 V_T))` and `tanh((v_k - v_{k+1}) / (4 V_T))` large-signal junction current formulation solved via coupled trapezoidal Newton-Raphson. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| 4-pole diode ladder filter (`Q12–Q19`, `C18 = 18 nF`, `C19 = C24 = C26 = 33 nF`, `f_hp_fb = 150 Hz` feedback HPF, `R_out = 1 MΩ`, `A_diff = 4.5 V/V`) | `Circuit-derived` | Exact physical capacitor values, bidirectional diode-bridge KCL equations, and instantaneous trapezoidal HPF feedback solved via coupled 4×4 Newton-Raphson from S1/S3/S4. |
| RC-network pitch slide (`IC12`, `C35 = 0.22 uF`, `R_slide = 272.7 kΩ`, `τ = 60.0 ms` on 1 V/oct CV) | `Circuit-derived` | Exact first-order exponential RC trajectory in pitch CV (semitones/octaves) from S1/S2. |
| Coupled accent / decay / env-mod circuit (`C42 = 1.0 uF` main EG, `D27`/`Q23` fixed-fast decay on accent, `C13 = 1.0 uF` wow capacitor stacking, `VR4B` resonance-dependent accent boost) | `Circuit-derived` (topology & coupling) / `Approximation` (exact pot tapers & threshold trimmers) | Captures all three signature TB-303 accent mechanisms from S1/S2; exact specimen pot taper curves and transistor saturation thresholds remain unverified on hardware. |
| VCO sawtooth core (`Q24–Q28`) & transistor square-wave shaper (`Q8` 2SC945) | `Approximation` | Band-limited PolyBLEP sawtooth with physical exponential droop/asymmetry and asymmetric transistor-clipped ~45% pulse shaper; exact `Q8` thermal drift and `C33` reset pulse shape unverified on hardware. |
| `BA662A` OTA VCA (`IC15B`) | `Approximation` | Modeled via `circuit.diff_pair_iv` / `ota_iv` soft saturation and accent VCA current boost; internal monolithic `BA662A` transistor matching is opaque. |
| End-to-end TB-303 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland TB-303 recordings or internal scope traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/tb303.blood` (namespace `retake.instruments.tb303`)
- **Public Patch struct:** `retake.instruments.tb303.Tb303Patch`
- **Entry points:**
  - `tb303.play(t: retake.engine.Trigger, patch: Tb303Patch) -> retake.engine.Sound`
  - `tb303.play_model(t: retake.engine.Trigger, patch: Tb303Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `tb303.play_model_detailed(t: retake.engine.Trigger, patch: Tb303Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory preset constructors:** `acid_squelch`, `accent_scream`, `square_acid`, `deep_sub_303`, `rubber_slide`, `resonant_chirp`, `electro_pluck`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — instantaneous post-slide VCO frequency
  - `level` (`""`) — VCA envelope × gain
  - `cutoff` (`Hz`) — instantaneous modulated filter cutoff frequency
  - `accent_c13` (`V`) — accent wow capacitor `C13` voltage

---

## 4. Discrepancies & Open Questions

1. **Exact stock TB-303 self-oscillation ceiling:** Most stock TB-303 units stop just short of self-oscillation at max `VR4` (unlike modified Devil Fish units), though unit-to-unit `Q12–Q19` matching and `VR4` resistance tolerance can cause some units to softly oscillate at high cutoff. We calibrate `k_fb` max (`41.8`) just below small-signal runaway (`k_crit ≈ 43.2` with 150 Hz HPF).
2. **Feedback HPF corner frequency:** The effective feedback high-pass corner depends on `C17`/`C20` and `VR4` wiper position (`~70–180 Hz`). Fixed `150 Hz` is used as a nominal Rev 1 baseline and marked for specimen verification.
3. **Isolated-trigger vs continuous `C13` stacking:** Retake's isolated `Trigger` contract starts each note locally; `Tb303Patch.accent_stack` (and the direct `Tb303Envelope` API tested in `tb303_circuit_tests.blood`) models consecutive accented triggers so both isolated presets and multi-note bench tests exercise `C13` charge stacking accurately.
