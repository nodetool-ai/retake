# ARP Odyssey (Models 2800 / 2810 / 2820) — Source Ledger (Rev 1)

**Target Hardware:** ARP Instruments Odyssey duophonic/monophonic analog synthesizer across its three production filter revisions:
- **Mk I (Model 2800, "Whiteface", 1972–1974):** Encapsulated **4023** 12 dB/oct 2-pole state-variable / dual-integrator VCF.
- **Mk II (Models 2810–2815, Black & Gold, 1975–1978):** Encapsulated **4035** 24 dB/oct 4-pole Moog-style transistor ladder VCF (early 2810 units carried 4023).
- **Mk III (Models 2820–2823, Black & Orange, 1978–1981):** Encapsulated **4075** 24 dB/oct 4-pole cascaded transistor / LM3900-style VCF with characteristic upper-cutoff rolloff (~11.5 kHz).

**Hardware Validation Status:** `unverified` (no physical ARP Odyssey audio recordings or internal oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section | What This Source Actually Supports |
|---|---|---|---|
| S1 | ARP Instruments *Odyssey Service Manual* (Models 2800, 2810, 2820 series) | Block Diagrams, Board A (VCO / Audio Mixer / VCF / HPF / VCA / Noise), Board B (LFO / S&H / AR & ADSR EGs / Keyboard Logic), Calibration Procedures | Establishes ±15 V regulated analog supply rails, duophonic low-note (VCO 1) / high-note (VCO 2) keyboard CV assignment, dual sawtooth/pulse VCOs with VCO 1 → VCO 2 hard sync, CMOS CD4001 XOR digital ring modulator, white/pink noise generator, 2-input Sample & Hold mixer + hold capacitor + lag circuit, dedicated series 1-pole HPF slider, dual AR + ADSR envelope generators, and CA3080-style OTA VCA. |
| S2 | ARP Submodule Schematics & Reverse-Engineered Potted Module Drawings (4023, 4035, 4075) | Submodule 4023 (2-pole SVF), Submodule 4035 (4-pole transistor ladder), Submodule 4075 (4-pole cascaded Norton/transistor) | Documents the three distinct encapsulated VCF topologies: 2-pole 12 dB/oct dual-integrator (4023), 4-pole 24 dB/oct matched NPN transistor ladder (4035), and 4-pole 24 dB/oct cascaded transistor/LM3900-style filter (4075) including the well-known 4075 resistor-value upper-cutoff limitation (~10–12 kHz). |
| S3 | Semiconductor Datasheets: LM301A, LM3900 (Quad Norton Amplifier), CA3080 (OTA), CD4001 (Quad NOR / XOR Ring Mod), 2N3904/2N3906 / Matched NPN pairs | Electrical characteristics & equivalent input/output circuits | Establishes thermal voltage $V_T = kT/q \approx 25.865\text{ mV}$ at $300.15\text{ K}$, differential-pair $\tanh(v / 2 V_T)$ transconductance, LM3900 single-ended current-mirror asymmetry, and CMOS logic rail switching for the digital XOR ring modulator. |

---

## 2. Per-Block Truthfulness Labels

Per `references/component-modelling.md`, every modelled block carries an honest provenance label:

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| **VCF 4023** (2-pole 12 dB/oct SVF, 2× $C_p = 1.0\text{ nF}$, coupled damped Newton solver, diode-clamped resonance feedback) | `Circuit-derived` (topology & 2-pole KCL) / `Approximation` (potted module saturation knee & asymmetry) | Exact 2-pole state-variable topology and 12 dB/oct slope follow S1/S2; exact internal component spread of potted 4023 modules is unverified on hardware. |
| **VCF 4035** (4-pole 24 dB/oct transistor ladder, 4× $C_p = 15\text{ nF}$, $2 V_T$ differential pairs, 4×4 coupled Newton solver) | `Circuit-derived` | Coupled 4-stage NPN ladder KCL equations, $2 V_T$ thermal nonlinearity, and natural $1/(1+k)$ bass drop follow S1/S2/S3; exact specimen trim & input divider tolerance unverified. |
| **VCF 4075** (4-pole 24 dB/oct cascaded transistor/LM3900-style, 4× $C_p = 1.0\text{ nF}$, ~11.5 kHz upper-cutoff ceiling, asymmetric Norton clipping) | `Circuit-derived` (4-pole cascade & cutoff ceiling) / `Approximation` (Norton mirror clipping polynomial) | 4-pole cascaded architecture and ~11.5 kHz cutoff ceiling follow S2; exact LM3900 current-mirror distortion curve requires physical 4075 bench sweep. |
| **Series HPF** (1-pole 6 dB/oct RC high-pass network, $C_{hp} = 10\text{ nF}$) | `Circuit-derived` | Directly solved via trapezoidal `CapCompanion` RC nodal balance; pot taper curve unverified on specimen. |
| **Dual VCOs (VCO 1 & VCO 2)** with fractional Hard Sync (VCO 1 → VCO 2) and Duophonic low/high note tracking | `Approximation` | PolyBLEP band-limited sawtooth/pulse cores with exact fractional hard-sync reset; exact analog comparator reset spike width not bench-measured. |
| **XOR / Digital Ring Modulator** (CD4001 CMOS XOR of VCO 1 & VCO 2 square waves) | `Circuit-derived` | Exact digital XOR logic of the two VCO square outputs evaluated inside the oversampled domain; CMOS slew-rate rise time approximated. |
| **White / Pink Noise & Sample & Hold (S&H) Mixer + Lag** | `Approximation` | Independent PRNG white noise + 3-pole pink filter; S&H clocks on LFO square rising edge with 2-channel input mixer and RC lag capacitor. |
| **Dual Envelopes (AR + ADSR)** | `Approximation` | Exponential RC charge/discharge curves matching ARP Odyssey dual EG architecture; exact slider tapers unverified. |
| **VCA** (CA3080-style OTA with VCA Gain bias) | `Approximation` | Differential-pair $\tanh$ soft saturation with initial VCA Gain + AR/ADSR CV sum; exact specimen trim unverified. |
| **End-to-end ARP Odyssey hardware accuracy** | **Not `Hardware-validated` (`unverified`)** | No physical Odyssey 2800/2810/2820 recordings exist in this repository. |

---

## 3. Discrepancies & Open Questions

1. **4075 upper-cutoff ceiling frequency:** Depending on potted module batch and resistor tolerances, documented stock 4075 units roll off maximum cutoff between ~10 kHz and ~12.5 kHz (often modified by technicians to reach >18 kHz). Nominal ceiling here is set to **11.5 kHz**.
2. **HPF placement & taper:** On the ARP Odyssey panel, the HPF sits in series between the VCF output and the VCA input; slider taper is approximately logarithmic from ~16 Hz (bypass) to ~8 kHz.
3. **Duophonic key priority:** Hardware uses low-note priority for VCO 1 and high-note priority for VCO 2 when two keys are held simultaneously. In isolated-trigger Retake playback, 2+ pitches in `Trigger.hz` assign `min(hz)` to VCO 1 and `max(hz)` to VCO 2.
4. **S&H Trigger Source:** Hardware allows clocking S&H from either the LFO or keyboard trigger; this model supports LFO-rate clocking with configurable S&H mixer balance (VCO 1 saw / Noise) and RC lag.
