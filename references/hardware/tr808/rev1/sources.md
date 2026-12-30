# TR-808 — Roland TR-808 Rhythm Composer Source Ledger

**Target Hardware:** Roland TR-808 Rhythm Composer (Rev 1 Voice Board PCB, 1980 First Edition Service Notes; ±15 V regulated analog supply rails, uPC4558C op-amps, 2SC828-R avalanche noise source, HD14584B / 40106 hex Schmitt-trigger metallic oscillator bank, BA662 OTA / discrete swing VCAs).

**Hardware Validation Status:** `unverified` (no physical Roland TR-808 audio recordings or internal Voice Board oscilloscope captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland Corporation, *TR-808 Rhythm Composer Service Notes* (First Edition, 1980) | Voice Board Schematics (BD, SD, LT/LC, MT/MC, HT/HC, RS/CL, CP/MA, CB, CY, OH, CH), Common Trigger/Accent Bus, Noise Generator, Metallic Oscillator Bank | Establishes ±15 V analog rails, Common Accent trigger bus (~+4 V unaccented to ~+14 V accented, ~1 ms pulse), 2SC828-R reverse-biased emitter-base avalanche white noise generator, 6-oscillator Schmitt-trigger metallic bank (`205.3, 304.4, 369.6, 522.7, 540.0, 800.0 Hz`), Bridged-T op-amp resonators for BD/SD/Toms/Congas/RS/CL, 100 Hz sawtooth 4-burst Hand Clap with BA662 OTA VCA, Cowbell 540/800 Hz + 2.64 kHz BPF, and dual-band Cymbal / Hi-Hat filter stages. |
| S2 | Kurt James Werner, Jonathan S. Abel, & Julius O. Smith III (CCRMA, Stanford University), *A Physically-Informed, Circuit-Bendable, Digital Model of the Roland TR-808 Bass Drum Circuit* (DAFx-2014) | Bridged-T resonator nodal analysis, pulse shaper, diode pitch-sweep/retriggering, Tone LPF | Derives the exact 2-capacitor Bridged-T op-amp resonator transfer function ($f_0 = 1 / (2\pi C \sqrt{R_1 R_2})$, $\tau = R_2 C / (1 - k_{\mathrm{fb}})$), midpoint bandpass trigger injection, op-amp rail saturation (`±13.5 V` on `±15 V` rails), and accent-dependent pitch-sweep transient. |
| S3 | Kurt James Werner, Jonathan S. Abel, & Julius O. Smith III (CCRMA, Stanford University), *More on the Roland TR-808: Bridged-T Networks, Swing-Type VCAs, and Metallic Percussion* (AES / ICMC 2014) | Swing-type transistor VCA, dual-decay Cowbell envelope, 6-oscillator metallic bank, Hand Clap 4-burst envelope | Documents the asymmetric transistor swing VCA, BA662 OTA clap VCA, 100 Hz sawtooth 3-burst + reverb tail Hand Clap envelope, and nonlinear diode summing of the 6 metallic square oscillators. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Bridged-T nodal resonators (`BD`, `SD` dual body, `LT`/`MT`/`HT`, `LC`/`MC`/`HC`, `RS` dual body, `CL`) with 2× trapezoidal `CapCompanion`, positive-feedback decay control, and `±13.5 V` uPC4558C op-amp rail saturation | `Circuit-derived` | Exact 2-node KCL topology, nominal R/C values, and damped Newton solver derived directly from S1–S2. |
| Common Trigger / Accent bus (`+4.0 V` unaccented to `+14.0 V` accented, 1 ms shaped pulse) & BD onset pitch-sweep conductance modulation | `Circuit-derived` / `Approximation` | Voltage range and trigger-pulse timing follow S1/S2; exact specimen 1N4148 diode retriggering recovery curve is approximated by an exponential shunt conductance sweep. |
| 6-oscillator Schmitt-trigger metallic bank (`205.3, 304.4, 369.6, 522.7, 540.0, 800.0 Hz`) + diode mixing nonlinearity | `Circuit-derived` (frequencies & mixing topology) / `Approximation` (PolyBLEP anti-aliased edges) | Exact nominal frequencies and CB 540/800 Hz tap from S1/S3; band-limited PolyBLEP transitions replace raw discontinuous CMOS edges to prevent digital aliasing. |
| 2SC828-R reverse-biased avalanche white noise source | `Approximation` | Modeled via deterministic `noise_stream_seed` broadband white noise + gentle spectral shaping; exact transistor avalanche PDF/flicker spectrum is unverified on hardware. |
| Hand Clap 4-burst envelope (`100 Hz` sawtooth × 3 bursts + exponential reverb tail), `1.05 kHz` BPF, and BA662 OTA VCA (`ota_iv`) | `Circuit-derived` (envelope timing, BPF center, OTA diff-pair `ota_iv`) / `Approximation` (exact reverb tail capacitor droop) | Timing (`0, 10, 20, 30 ms`) and BA662 `tanh` transconductance follow S1/S3. |
| Swing-type transistor VCAs (`SD` snappy, `CB` dual-decay, `MA`, `CH`, `OH`, `CY`) and metallic HPF/BPF stages | `Approximation` | Captures documented RC decay constants, dual-decay Cowbell envelope, and active filter center frequencies; exact specimen transistor Vbe asymmetry is unverified. |
| End-to-end TR-808 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland TR-808 recordings or Voice Board probe traces exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/tr808.blood` (namespace `retake.instruments.tr808`)
- **Test file:** `instruments/tr808_circuit_tests.blood` (namespace `retake.instruments.tr808`)
- **Public Voice enum:** `retake.instruments.tr808.Voice` (`BD, SD, LT, MT, HT, LC, MC, HC, RS, CL, CP, MA, CB, CY, OH, CH`)
- **Public Patch struct:** `retake.instruments.tr808.VoicePatch`
- **Public Entry Points:**
  - `tr808.play(t: retake.engine.Trigger, voice: Voice, p: VoicePatch) -> retake.engine.Sound`
  - `tr808.play_detailed(t: retake.engine.Trigger, voice: Voice, p: VoicePatch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
  - Per-voice convenience functions: `bd`, `sd`, `lt`, `mt`, `ht`, `lc`, `mc`, `hc`, `rs`, `cl`, `cp`, `ma`, `cb`, `cy`, `oh`, `ch`
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — instantaneous resonator frequency on pitched voices (`BD`, `SD`, `LT..HC`, `RS`, `CL`)
  - `level` (`""`) — normalized voice envelope / output activity

---

## 4. Discrepancies & Open Questions

1. **Unit-to-unit metallic oscillator drift:** Vintage TR-808 Schmitt-trigger oscillators exhibit ±2–5% frequency spread across units due to CMOS threshold variation and 5–10% timing capacitors. Modeled deterministically via `circuit.component_spread` when `tolerance_scale > 0`.
2. **BD Decay pot self-oscillation ceiling:** On some heavily trimmed physical TR-808 units, setting Decay to 10 can approach marginal self-oscillation; our model caps positive feedback `k_fb <= 0.94` so `max_1.0` rings for ~3.8 s T60 while remaining strictly BIBO stable.
3. **Closed Hi-Hat choking Open Hi-Hat:** Polyphonic / voice-stealing choke between `CH` and `OH` occurs at the sequencer/voice-allocation layer rather than inside a single rendered `Sound` trigger.
