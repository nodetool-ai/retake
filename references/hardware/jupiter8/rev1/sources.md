# Roland Jupiter-8 (JP-8, Rev 1) — Source Ledger

**Target Hardware:** Roland Jupiter-8 (JP-8) 8-voice polyphonic analog synthesizer (2× 4-voice Module Boards, dual discrete triangle-core VCOs per voice with Hard Sync & audio-rate Cross-Modulation, per-voice discrete 1-pole non-resonant HPF, switchable 12 dB/oct & 24 dB/oct Roland IR3109 quad-OTA LPF, dual IR3R01 ADSR envelopes, BA662A OTA VCA).

**Hardware Validation Status:** `unverified` (no physical Roland Jupiter-8 bench recordings, oscilloscope traces, or direct voice-card captures exist in this repository).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Roland *Jupiter-8 (JP-8) Service Notes* | Module Board (Voice Cards 1–8), VCO-1/VCO-2, HPF, VCF, VCA, ENV-1/ENV-2, LFO | Documents 8-voice architecture on ±15 V analog rails: dual discrete triangle-core VCOs (2SC1583 matched NPN exponential converter, integrating capacitor, comparator turnaround, tri/saw/pulse/square on VCO-1; sine/saw/pulse/noise on VCO-2), VCO-1 → VCO-2 hard sync, VCO-2 → VCO-1 audio-rate Cross-Modulation into VCO-1 CV summing node, per-voice 1-pole non-resonant HPF before the VCF, Roland **IR3109** quad-OTA LPF with JFET 12 dB/24 dB output tap switch and **BA662A** resonance feedback from stage 4, dual **IR3R01** ADSR EGs (ENV-1 with polarity invert & VCO/PWM/VCF routing; ENV-2 for VCA/VCF), and **BA662A** OTA VCA. |
| S2 | Roland *IR3109* & *BA662A* Application Lineage (cross-referenced with Juno-60 / JP-8 schematics) | OTA-C 4-stage integrator network & feedback cell | Confirms 4× 220 pF polystyrene stage capacitors, 47 kΩ / 1 kΩ OTA input divider (`gamma = 1/48`), common exponential bias current `I_abc` controlling all 4 OTA stages, and BA662A differential-pair saturation in both the resonance return and VCA. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Per-voice discrete 1-pole RC HPF (`C_hpf = 47 nF`, pre-VCF placement) | `Circuit-derived` | Topology, placement between VCO mixer and IR3109 VCF, and exact trapezoidal capacitor companion derived from S1; exact pot taper unverified on physical specimen. |
| IR3109 quad-OTA LPF topology (4× 220 pF, `gamma = 1/48`, stage-4 BA662A feedback, 2-pole `v1` vs 4-pole `v3` output tap) | `Circuit-derived` (topology & OTA equations) / `Approximation` (custom IC internals) | Coupled 4×4 KCL network and 12 dB/oct vs 24 dB/oct tap physics derived from S1/S2; IR3109 & BA662A transistor-level internals are unverified custom Roland silicon. |
| Dual discrete triangle-core VCOs (waveforms, fractional Hard Sync, audio-rate exponential X-Mod) | `Circuit-derived` (routing & modulation architecture) / `Approximation` (PolyBLEP anti-aliased wave cores & sine shaper) | Routing and VCO-2 → VCO-1 X-Mod / VCO-1 → VCO-2 sync topology from S1; discrete waveshaper imperfections and reset pulse widths approximated via oversampled PolyBLEP cores. |
| Dual IR3R01 ADSR envelopes (ENV-1 polarity invert + VCO/PWM/VCF routing; ENV-2 VCA/VCF) | `Approximation` | Exponential RC charge/discharge toward 1.25 V overshoot rail models IR3R01 timing; exact custom IC comparator thresholds unverified on hardware. |
| BA662A OTA VCA & per-voice analog tolerance spread | `Approximation` | Differential `tanh` headroom saturation and deterministic ±2–5% component spreads; actual specimen calibration trims unverified. |
| End-to-end Jupiter-8 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Roland Jupiter-8 recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/jupiter8.blood` (namespace `retake.instruments.jupiter8`)
- **Public Patch struct:** `retake.instruments.jupiter8.Jupiter8Patch`
- **Entry points:**
  - `jupiter8.play(t: retake.engine.Trigger, patch: Jupiter8Patch) -> retake.engine.Sound`
  - `jupiter8.play_model(t: retake.engine.Trigger, patch: Jupiter8Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `jupiter8.render_model(t: retake.engine.Trigger, patch: Jupiter8Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory presets:** `lush_jp8_strings`, `bright_arp_pluck`, `xmod_bell_pad`, `classic_jp_brass`, `sync_poly_lead`, `warm_2pole_keys`, `deep_jp_bass`
- **Emitted Blood traces:** `pitch` (`Hz`), `level` (`""`), `cutoff` (`Hz`), `pwm` (`""`, when pulse active with PWM)

---

## 4. Discrepancies & Open Questions

1. **12 dB/oct resonance gain trim:** Tapping stage 2 (`v1`) with feedback from stage 4 (`v3`) yields exact -12 dB/oct stopband rolloff and identical self-oscillation frequency `fc`, with a +6 dB higher resonant peak magnitude at `fc` compared to stage 4 (`v3`). Physical JP-8 boards include a subtle resistor divider trim between the 12 dB and 24 dB JFET switch legs; exact resistor ratio should be confirmed on a bench unit.
2. **X-Mod frequency span & AC coupling:** On hardware, VCO-2's audio output is AC-coupled into VCO-1's exponential CV node. Exact maximum modulation index in octaves/volt at slider = 10 should be measured on a physical JP-8.
3. **IR3R01 time-constant range:** Slider-to-time mapping (1.2 ms to ~10 s) follows Roland IR3R01 service-note ranges; exact taper curves remain `unverified` against hardware.
