# TR-606 — Roland TR-606 Drumatix Source Ledger

**Target Hardware:** Roland TR-606 Drumatix (Rev 1, PCB 052H260 Voice Board; +15 V regulated analog rail with +7.5 V buffered virtual ground `V_REF`, +5 V digital logic rail for uPD650C CPU & HD14584B Schmitt-trigger metallic oscillator bank).

**Hardware Validation Status:** `unverified` (no physical Roland TR-606 audio recordings or internal PCB 052H260 oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland TR-606 Drumatix Service Notes | First Edition (Feb 1982), PCB 052H260 Schematic & Parts List | Establishes +15 V analog rail / +7.5 V `V_REF` / +5 V logic rail, common Accent trigger bus (`VR1`), AN6551 op-amp Bridged-T resonators for Bass Drum (`BD`), dual-resonator Snare Drum (`SD`), Low Tom (`LT`), High Tom (`HT`), reverse-biased NPN transistor (`2SC828` / `2SC945`) avalanche white noise source, `IC1` (`HD14584B` / `CD40106`) 6-oscillator hex Schmitt-trigger metallic source, Cymbal (`CY`) dual bandpass + dual-RC VCA, and shared Hi-Hat (`CH`/`OH`) filter/VCA with hardware CH-chokes-OH discharge switch. |
| S2 | Bridged-T Op-Amp Resonator Circuit Analysis | Standard nodal KCL analysis of inverting op-amp Bridged-T feedback networks | Exact resonant frequency $f_0 = 1 / (2\pi \sqrt{C_1 C_2 R_f R_g})$, decay time constant $\tau = R_f \cdot 2 C_1 C_2 / (C_1 + C_2)$, and quality factor $Q = \frac{1}{2}\sqrt{R_f / R_g}$ for equal capacitors $C_1 = C_2 = C$. |
| S3 | Hitachi HD14584B / CD40106 CMOS Hex Schmitt-Trigger Datasheet | Hysteresis thresholds ($V_{T+} \approx 0.62\,V_{DD}$, $V_{T-} \approx 0.38\,V_{DD}$) and RC relaxation period formula | Exact relaxation oscillator period $T = 2 R C \ln(0.62 / 0.38) \approx 0.97910\,RC$ for the 6 inharmonic metallic oscillators (`245, 306, 365, 415, 437, 619 Hz`). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Bridged-T op-amp resonators (`BD`, `SD T1/T2`, `LT`, `HT`) solved via 2-node trapezoidal `CapCompanion` KCL + damped Newton-Raphson with smooth rail saturation (`±6.8 V` around `V_REF`) | `Circuit-derived` | Exact nodal Bridged-T topology, nominal SI component values, and KCL equations derived directly from S1/S2. |
| 6-oscillator `HD14584B` CMOS Schmitt-trigger RC relaxation bank (`245, 306, 365, 415, 437, 619 Hz`) with sub-sample threshold-crossing anti-aliasing | `Circuit-derived` | Physical RC capacitor charge/discharge trajectories between hysteresis thresholds $V_{T+}$ and $V_{T-}$ derived from S1/S3. |
| Shared Hi-Hat (`CH`/`OH`) high-pass/bandpass filter bank and VCA capacitor with hardware `CH`-chokes-`OH` fast discharge switch | `Circuit-derived` | Models the documented shared discharge capacitor and fast-clamp transistor switch from S1. |
| Cymbal (`CY`) dual bandpass (`3.4 kHz` + `7.2 kHz`) + dual-RC splash/sizzle envelope | `Circuit-derived` / `Approximation` | Dual-band metallic filter topology and dual-time-constant decay from S1; exact Sallen-Key op-amp loading and diode knee approximated by TPT SVF + RC envelopes. |
| BD / LT / HT diode-gated attack pitch sweep, BD beater click transient, and reverse-biased BJT avalanche white noise (`2SC828`) | `Approximation` | Captures documented transient pitch-pull and noise-filter behavior; exact specimen BJT avalanche spectrum and diode switching capacitance unverified on physical hardware. |
| End-to-end TR-606 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland TR-606 recordings or internal probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/tr606.blood` (namespace `retake.instruments.tr606`)
- **Test file:** `instruments/tr606_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.tr606.Patch`
- **Public Voice enum:** `retake.instruments.tr606.Voice` (`Bd`, `Sd`, `Lt`, `Ht`, `Cy`, `Ch`, `Oh`)
- **Entry points:**
  - `play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `play_model(t: retake.engine.Trigger, p: Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice entry points: `bd`, `sd`, `lt`, `ht`, `cy`, `ch`, `oh` (each returning `retake.engine.Sound`)
  - Stateful hi-hat choke helper: `play_hihat_choke_sequence(...)` and `HiHatCircuit` struct
- **Factory preset constructors:**
  - `bd_classic()`, `bd_accented()`, `sd_classic()`, `sd_snappy()`, `lt_classic()`, `ht_classic()`, `cy_classic()`, `ch_classic()`, `oh_classic()`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — instantaneous resonator body frequency (for `BD`, `LT`, `HT`, `SD`)
  - `level` (`""`) — voice envelope / instantaneous amplitude proxy

---

## 4. Discrepancies & Open Questions

1. **Specimen-to-specimen Schmitt-trigger frequency spread:** CMOS `HD14584B` hysteresis thresholds ($V_{T+}, V_{T-}$) vary by ±10–15% across silicon lots and supply voltage, shifting the 6 metallic oscillator frequencies slightly between individual TR-606 units. Unit-seed tolerance (`ModelProfile.tolerance_scale`) captures this spread deterministically; exact specimen calibration awaits physical unit capture.
2. **Bridged-T component tolerances:** Vintage 5% carbon-film resistors and 10% polyester/ceramic capacitors shift nominal BD/SD/LT/HT pitches by up to ±8% across real machines.
3. **Output mixer summing & headphone amp loading:** Individual voice outputs sum into the master accent/level bus; mild master bus saturation is modeled via `host_stage` while keeping raw per-voice voltage outputs untouched in `CircuitOutput.raw`.
