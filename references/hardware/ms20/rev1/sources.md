# Korg MS-20 — Rev 1 (Korg35) & Rev 2 (LM13600 OTA) Source Ledger

**Target Hardware:** Korg MS-20 Monophonic Semi-Modular Analog Synthesizer (1978–1983):
- **Rev 1 (early production, 1978–1981):** Main board `KLM-126` / `KLM-127`, dual **Korg35** hybrid filter ICs (IC1/IC2) in serial 6 dB/oct HPF -> 12 dB/oct LPF Sallen-Key topology with antiparallel silicon diodes (`2x 1S1588` / `1N4148` class) in the resonance feedback loop.
- **Rev 2 (late production, 1981–1983):** Daughterboard / revised filter board `KLM-304`, dual **LM13600** (or LM13700) operational transconductance amplifiers replacing the Korg35 ICs in the same serial 6 dB/oct HPF -> 12 dB/oct LPF Sallen-Key topology, with smooth differential-pair OTA saturation and soft resonance limiting.

**Hardware Validation Status:** `unverified` (no physical Korg MS-20 bench recordings exist in this repository; all quantitative comparisons are against the independent offline circuit simulator `references/hardware/offline/ms20_ref.py`).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Korg *MS-20 Service Manual* (Keio Electronic Laboratories, 1978) | `KLM-126` (Main Voice Board), `KLM-127` (Jack/Panel Board), `KLM-125` (Power Supply ±15 V) | Establishes dual VCO architecture (Hz/V exponential/linear core, VCO1 tri/saw/PWM/noise, VCO2 saw/square/narrow-pulse/ring-mod), VCO mixer, serial HPF (10 nF) -> LPF (3.3 nF) Korg35 Sallen-Key filters, antiparallel feedback diodes, EG1 (Delay/Attack/Release), EG2 (Hold/Attack/Decay/Sustain/Release), MG (LFO), and discrete/OTA VCA. |
| S2 | Korg *MS-20 Filter Board Revision Notes (`KLM-304` LM13600 Retrofit / Late Production)* | `KLM-304` Schematic & Parts List | Documents the transition from proprietary Korg35 hybrid ICs to dual LM13600 OTAs with diode-linearized input pairs, resistive input dividers, and smoother resonance limiting while retaining the 6 dB/oct HPF -> 12 dB/oct LPF serial Sallen-Key structure. |
| S3 | Tim Stinchcombe, *A Study of the Korg MS10 & MS20 Filters* (2006) & National Semiconductor *LM13600 Dual Operational Transconductance Amplifier* Datasheet | Sallen-Key transfer function derivation (`H_HP(s)`, `H_LP(s)`) & OTA `I_abc` transconductance equations | Establishes exact 6 dB/oct HPF + 12 dB/oct LPF Sallen-Key pole equations, theoretical `k = 2.0` self-oscillation threshold, zero passband bass loss with resonance, and LM13600 `g_m = I_abc / (2 n V_T)` physics. Secondary analytical reference; not a substitute for bench captures. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| Rev 1 Korg35 6 dB/oct HPF & 12 dB/oct LPF Sallen-Key topology (`C_HP = 10 nF`, `C_LP = 3.3 nF`, `R_fb = 10 kOhm`, antiparallel 1S1588/1N4148 feedback diodes) | `Circuit-derived` | Directly documented in S1 & S3; solved as coupled 3-node KCL with trapezoidal `CapCompanion` and Shockley `antiparallel_diodes_iv`. Internal Korg35 JFET/BJT saturation knee (`v_lin = 3.0 V`, `v_asym = 40 mV`) is a macromodel. |
| Rev 2 LM13600 6 dB/oct HPF & 12 dB/oct LPF Sallen-Key topology (`C_HP = 10 nF`, `C_LP = 3.3 nF`, bipolar diff-pair OTA `tanh` transconductance) | `Circuit-derived` | Directly documented in S2 & S3; solved as coupled 2-node KCL with trapezoidal `CapCompanion` and `ota_iv` / `tanh_sech2`. Exact input divider (`gamma = 0.036`) and feedback headroom (`v_fb_lim = 3.2 V`) require physical KLM-304 bench verification. |
| Dual VCOs (VCO1 tri/saw/PWM/noise, VCO2 saw/sq/narrow-pulse, CMOS/diode XOR ring modulator) | `Approximation` | PolyBLEP/PolyBLAMP band-limited oscillators and band-limited square-wave XOR ring modulator capture MS-20 waveform spectra and clangorous sidebands; exact Hz/V core flyback duration and analog waveshaper asymmetries are unmeasured. |
| Noise generator (white / pink) | `Approximation` | Deterministic PRNG + 3-pole Kellet pinking filter replacing reverse-biased BJT avalanche noise. |
| EG1 (DAR) & EG2 (HADSR) | `Approximation` | Exponential RC charge/discharge curves (1.22x target knee) with explicit Delay (EG1) and Hold (EG2) stages; exact transistor switching thresholds on KLM-126 are unmeasured. |
| VCA & Mixer Headroom | `Approximation` | Soft-saturating differential-pair VCA (`v_lin = 4.5 V`) and op-amp mixer headroom (`+-11 V`); exact KLM-126 VCA CV feedthrough and distortion floor are unmeasured. |
| Retake host stage (gain, pan, soft-knee safety limiter) | `Approximation` | Strictly separated from hardware raw output via `retake.instruments.circuit.host_stage`. |
| End-to-end hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical MS-20 Rev 1 or Rev 2 unit captures exist in this repository. |

---

## 3. Retake Blood Codebase Inventory

- **Source file:** `instruments/ms20.blood` (namespace `retake.instruments.ms20`)
- **Test suite:** `instruments/ms20_circuit_tests.blood`
- **Public Patch struct:** `retake.instruments.ms20.Ms20Patch` (`filter_rev: FilterRev` selects `.Rev1Korg35` or `.Rev2Ota`)
- **Entry points:**
  - `ms20.play(t: retake.engine.Trigger, patch: Ms20Patch) -> retake.engine.Sound`
  - `ms20.play_model(t: retake.engine.Trigger, patch: Ms20Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.engine.Sound`
  - `ms20.play_model_output(t: retake.engine.Trigger, patch: Ms20Patch, profile: retake.instruments.circuit.ModelProfile) -> retake.instruments.circuit.CircuitOutput`
- **Factory presets:** `korg35_scream_bass`, `korg35_industrial_lead`, `ota_rev2_warm_bass`, `ring_mod_clang`, `hpf_sub_kick`, `self_osc_siren`, `korg35_brass_stab`, `ota_rev2_acid_lead`.
- **Emitted Blood traces:** `pitch` (`Hz`), `hpf_cutoff` (`Hz`), `lpf_cutoff` (`Hz`), `level` (`""`).

---

## 4. Discrepancies & Open Questions

1. **Korg35 internal JFET/BJT saturation:** The Korg35 is an encapsulated hybrid IC containing matched transistors/JFETs. While its external Sallen-Key network and antiparallel feedback diodes are fully documented, the exact internal saturation asymmetry (`v_asym = 40 mV`) is a macromodel awaiting bench verification.
2. **Rev 2 KLM-304 self-oscillation pitch tracking:** At high resonance (`k > 2.2`), LM13600 OTA saturation compresses large-signal transconductance, pulling the self-oscillation frequency slightly below small-signal `fc` (~19% at `k = 2.35`). Bench measurement on a KLM-304 unit is needed to verify exact large-signal tracking.
3. **ESP / Patchbay feedback routing:** The MS-20 semi-modular patchbay allows routing headphone output back into the External Signal Processor (ESP) for extreme overdrive. In `Ms20Patch`, this is represented by the `drive` parameter feeding the VCO mixer into the HPF input.
