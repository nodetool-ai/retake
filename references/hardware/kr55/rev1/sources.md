# KR-55 — Korg KR-55 (KLM-198) / MiniPops 7 Source Ledger

**Target Hardware:** Korg KR-55 Rhythm Machine (KLM-198 Tone Generator PCB, 1979; ±15 V regulated analog supply rails) & Keio / Korg MiniPops 7 (MP-7, 1966) discrete Twin-T / Bridged-T analog percussion lineage.

**Hardware Validation Status:** `unverified` (no physical Korg KR-55 or MiniPops 7 audio recordings or KLM-198 oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Korg KR-55 Service Manual & Schematics | KLM-198 Tone Generator PCB, KLM-197 Power Supply / Rhythm Logic | Establishes ±15 V regulated analog rails, `uPC4558C` / `NJM4558D` dual op-amp active resonators and filters, `2SC945` small-signal NPN BJTs, `1S1555` silicon steering diodes, RC-differentiated positive trigger pulse networks, bridged-T and twin-T damped percussion oscillators (BD, SD, RS, Tom, Conga, Bongo, Clave, Cowbell), reverse-biased BJT avalanche white noise generator, and metallic oscillator bank + RC-gated VCAs for Cymbal, Hi-Hat, and Cabasa/Maracas. |
| S2 | Keio / Korg MiniPops 7 (MP-7) Schematic Notes | Discrete Twin-T Damped Oscillator & Noise VCA Sections | Documents the classic Korg Twin-T (`R, R, R/2`, `C, C, 2C`) damped sine resonator topology, parallel feedback Q-damping resistor (`tau = R_fb * C`), and dual-resonator metallic percussion voicing carried forward into the KR-55. |
| S3 | Classic Active RC Network Theory (Bridged-T & Twin-T) | Standard nodal KCL derivations for active inverting bridged-T & twin-T networks | Exact closed-form resonant frequency and envelope decay time constants: Bridged-T $f_0 = 1/(2\pi C \sqrt{R_1 R_2})$, $\tau = C R_2$; Twin-T with parallel $R_{fb}$: $f_0 = \sqrt{1 + 2R/R_{fb}} / (2\pi R C)$, $\tau = R_{fb} C$. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Active Bridged-T Resonators (`BD, Tom, Conga, Bongo`: 2-node trapezoidal `CapCompanion` + damped Newton `uPC4558C` op-amp rail saturation + RC pitch-drop shunt on BD/Tom) | `Circuit-derived` | Exact 2-node KCL equations, E12/E24 SI-unit R/C values, and analytic Jacobian solved directly from S1/S3; verified against `kr55_ref.py` to < 3 cents and < 4% decay tau. |
| Active Twin-T Resonators (`Snare body, Rimshot dual-mode, Clave, Cowbell dual-resonator`: 3-node trapezoidal `CapCompanion` + damped Newton `uPC4558C` op-amp) | `Circuit-derived` | Exact 3-node KCL equations (`R, R, R/2`, `C, C, 2C`, parallel `R_fb`) solved directly from S1–S3; verified against `kr55_ref.py` with $O(h^2)$ step-size convergence (`4x vs 8x` delta = `0.65 cents`). |
| RC Trigger Differentiator & `1S1555` Steering Diode (`RcTriggerPulse`) | `Circuit-derived` | Exact 1st-order RC high-pass differentiation of the KLM-198 trigger step with silicon diode forward drop (`~0.55 V`). |
| RC Envelope Generators (`Snare snappy, Cymbal, Closed/Open Hi-Hat, Cabasa`) | `Circuit-derived` | Exact RC capacitor charge/discharge trajectories ($\tau = R C$) matching KLM-198 decay capacitors (`47 nF` to `1.0 uF`). |
| Reverse-Biased `2SC945` Avalanche White Noise & 6-Oscillator KLM-198 Metallic Cluster + Shaping Filters | `Approximation` | Captures documented KLM-198 metallic inharmonic oscillator bank (`263..1690 Hz` PolyBLEP squares + `1S1555` diode soft clamp), white noise bus, and HP/BP voice filter bands; exact specimen transistor avalanche noise spectrum and multivibrator frequency tolerances are unverified on physical hardware. |
| End-to-end KR-55 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Korg KR-55 or MiniPops 7 audio recordings or KLM-198 probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/kr55.blood` (namespace `retake.instruments.kr55`)
- **Test file:** `instruments/kr55_circuit_tests.blood`
- **Public types:** `Kr55Voice`, `Patch`, `BridgedTResonator`, `TwinTResonator`, `RcTriggerPulse`, `RcDecayEnvelope`, `MetallicCluster`
- **Entry points:**
  - `kr55.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `kr55.play_model(t: retake.engine.Trigger, p: Patch, oversample: u64 = 2) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice helpers: `play_bd`, `play_sd`, `play_rs`, `play_tom`, `play_conga`, `play_bongo`, `play_clave`, `play_cowbell`, `play_cymbal`, `play_hihat_closed`, `play_hihat_open`, `play_cabasa`
- **Factory preset constructors:** `bass_drum()`, `snare()`, `rimshot()`, `tom()`, `tom_low()`, `tom_high()`, `conga()`, `bongo()`, `clave()`, `cowbell()`, `cymbal()`, `hihat_closed()`, `hihat_open()`, `cabasa()`
- **Emitted Blood traces:**
  - `level` (`""`) — voice envelope / instantaneous output level
  - `pitch` (`Hz`) — fundamental / resonator frequency on pitched/percussive resonator voices

---

## 4. Discrepancies & Open Questions

1. **KR-55 vs MiniPops 7 semiconductor stages:** Early MiniPops 7 units used single-transistor (`2SC372`/`2SC945`) common-emitter Twin-T amplifiers with finite input impedance and asymmetric clipping, whereas the 1979 KR-55 (KLM-198) modernized most resonators and filters around `uPC4558C` dual op-amps on `±15 V` rails. This `rev1` model targets the KR-55 KLM-198 `±15 V` op-amp architecture while preserving the MiniPops Twin-T lineage.
2. **Exact KLM-198 metallic oscillator tuning:** Vintage resistor/capacitor tolerances (`±10%` carbon film / ceramic) cause specimen-to-specimen drift in the metallic oscillator cluster and Twin-T pitches. Nominal E12/E24 values are pinned here until physical unit captures are added.
3. **Snare / Hi-Hat choke & accent bus interaction:** On physical KR-55 hardware, the shared `+15 V` accent rail and open/closed hi-hat choke capacitor interact across simultaneous hits. Per-trigger Retake rendering models single hits cleanly; choke behavior is exposed via `hihat_closed()` vs `hihat_open()` decay capacitors (`47 nF` vs `470 nF`).
