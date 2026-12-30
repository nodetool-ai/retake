# DR-110 — Boss DR-110 Dr. Rhythm Graphic (1983) Source Ledger

**Target Hardware:** Boss / Roland DR-110 Dr. Rhythm Graphic (1983), Rev 1 Audio / Voice PCB (`2291084302-UP`), single `+6.0 V` regulated supply (`4 × AA` or `9 V` DC adapter regulated via `Q34` / `RD6.8EB-2`), analog virtual ground `V_ref = +3.0 V`.

**Hardware Validation Status:** `unverified` (no physical Boss DR-110 audio recordings or internal PCB checkpoint oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Boss DR-110 Service Manual (Roland Corporation, 1983) | Page 4 (Circuit Diagram, PCB `2291084302-UP`), Parts List, Checkpoints CP1–CP12 | Establishes `+6.0 V` single-rail power supply, `IC2` (`TC4069UBP` hex inverter) 4-oscillator metallic cluster at Checkpoints CP1–CP4 (`0.87 ms` / `1149.4 Hz`, `1.22 ms` / `819.7 Hz`, `3.14 ms` / `318.5 Hz`, `2.15 ms` / `465.1 Hz`), `IC3` (`HD14070BP` quad XOR), `IC4` (`HD14006BP` 18-stage static shift register LFSR white noise, taps 13 & 18 clocked at `~80 kHz`), `IC5` (`NJM4558DD`), discrete `2SC2603-F` / `2SC945-K` / `2SA1115-F` transistors, `1SS133` diodes, dual CPU Hand Clap triggers (`CPI` 3× `10 ms` burst -> `Q16`/`Q15`/`C48`/`R108` CP10; `CPII` -> `C49`/`R112` CP11 + `C50` `2.2 uF` CP12, `D14`/`D15`/`C51`/`R114`/`R115`, `Q24` resonant bandpass), Snare noise decay `C52` (`1.0 uF`), and Cymbal dual metal filters + `C24`/`R38` wash envelope. |
| S2 | SDIY / Richard C64 DR-110 Voice Breakdowns & Electric Druid Analog Drum Circuit Analyses | DR-110 Hand Clap, Cymbal/Hi-Hat, Snare & Bass Drum schematic notes | Confirms bridged-T resonant oscillator/bandpass topology across BD, SD body, CP `Q24` (`~910–950 Hz`), Low Metal (`~3.45–3.50 kHz`), and High Metal (`~7.12–7.18 kHz`, `Q ~ 6.05`), plus verified DIY modification points (`C52` `1.0 uF -> 4.7 uF` snappy snare, `C50` `2.2 uF -> 4.7 uF` clap reverb). |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Shared metallic 4-oscillator cluster (`IC2 TC4069UBP`, CP1–CP4: `1149.4, 819.7, 318.5, 465.1 Hz`) + XOR ring-mod (`IC3 HD14070BP`) + 18-bit LFSR noise (`IC4 HD14006BP`, taps 13 & 18 @ `80 kHz`) | `Circuit-derived` | Exact Service Manual checkpoint periods and 18-stage shift-register polynomial (`x^18 + x^13 + 1`). Exact CMOS rise/fall slew and passive mixer resistor tolerances remain unverified on hardware. |
| Bass Drum (BD) & Snare Drum (SD) Bridged-T active resonators (`C1=C2`, `R_p`, `R_s`, `R_in`, trapezoidal `CapCompanion` + damped Newton nonlinear stage) | `Circuit-derived` | Exact 2-node Bridged-T KCL equations solved with SI-unit capacitors/resistors and rail-limited inverting stage; BD initial trigger pitch-drop transient (`R_s` dynamic shunting) is `Approximation` for exact discrete transistor trigger-shaping curve. |
| Hand Clap (CP) dual-trigger `CPI`/`CPII` multi-burst envelope (`3 × 10 ms` `C48/R108`, echo `C49/R112`, reverb `C50 = 2.2 uF`, `D14/D15/C51/R114/R115` diode VCA) + `Q24` resonant bandpass (`~950 Hz`) | `Circuit-derived` | Exact CPU burst timing, RC time constants, echo low-pass/scaling, and bridged-T `Q24` nodal filter from S1/S2. Exact `Q24` single-BJT bias saturation curve is `Approximation`. |
| Cymbal (CY), Closed Hi-Hat (CH), Open Hi-Hat (OH) dual bridged-T metal filters (`~3.50 kHz`, `~7.18 kHz Q~6.09`) + RC VCA decay envelopes (`C24/R38`, CH `12 ms`, OH `120 ms`) | `Circuit-derived` | Physical bridged-T bandpass nodal solvers and RC VCA envelopes; discrete BJT VCA control feedthrough is `Approximation`. |
| End-to-end DR-110 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Boss DR-110 recordings or probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/dr110.blood` (namespace `retake.instruments.dr110`)
- **Test file:** `instruments/dr110_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.dr110.VoicePatch`
- **Entry points returning `retake.engine.Sound`:**
  - `dr110.play(t: retake.engine.Trigger, p: VoicePatch)` (dispatches by `t.sound` or `p.voice`)
  - `dr110.bass_drum` / `dr110.bd`
  - `dr110.snare_drum` / `dr110.sd`
  - `dr110.hand_clap` / `dr110.cp`
  - `dr110.cymbal` / `dr110.cy`
  - `dr110.closed_hihat` / `dr110.ch`
  - `dr110.open_hihat` / `dr110.oh`
- **Detailed bench entry point:** `dr110.play_detailed(t, p) -> retake.instruments.circuit.CircuitOutput`
- **Factory presets:** `bd_classic()`, `bd_accent()`, `sd_classic()`, `sd_c52_mod()`, `cp_classic()`, `cp_c50_reverb_mod()`, `cy_classic()`, `ch_classic()`, `oh_classic()`.

---

## 4. Discrepancies & Open Questions

1. **Exact discrete transistor bridged-T biasing in BD (`Q27`) and CP (`Q24`):** The DR-110 uses single-transistor inverting stages biased around `V_ref = +3.0 V` for battery efficiency rather than dual-supply op-amps; finite open-loop gain (`A_ol ~ 120–200`) and asymmetric single-rail clipping should be verified against a physical `2291084302-UP` PCB.
2. **Accent bus coupling across voices:** On hardware, the shared Accent pulse modifies trigger amplitude into all simultaneously firing voices; exact unaccented vs accented peak dB ratio per voice remains `unverified` on hardware.
3. **Hi-hat choke transient:** Physical OH->CH choke discharges the shared hi-hat envelope capacitor through a switching transistor; choke click transient shape remains `unverified` on hardware.
