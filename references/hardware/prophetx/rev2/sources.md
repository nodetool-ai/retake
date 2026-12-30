# Prophet-X 5 — Revision 2 (SSM2040) Source Ledger

**Target Hardware:** Sequential Circuits Prophet-5, Revision 2 (Model 1000, Manual TM1000C, PCB 4 Voice Board, Solid State Micro Technology chipset: SSM2030 VCO, SSM2040 4-Pole VCF, SSM2050 EG, SSM2020 VCA).

**Hardware Validation Status:** `unverified` (no physical Rev 2 bench recordings or complete scanned PCB 4 BOM cross-check exist in this repository; per `references/component-modelling.md` Section 1, do not copy Rev 3 oscillator/envelope assumptions into Rev 2).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | Sequential Circuits *Prophet-5 Synthesizer Technical Manual (Model 1000, Rev 2, TM1000C)* | Section 3 (PCB 4 Voice Board Schematics & Pictorials), Section 5 (Parts Cross-Reference) | Establishes 5-voice PCB 4 layout with SSM2040 filter ICs ($U_{478}, U_{484}, U_{487}$, etc.), ±15 V supply rails, TL082/TL072/LF353 support op-amps, external resonance VCA path, and SSM2030/SSM2050/SSM2020 voice-chip family. Full Rev 2 subrevision BOM cross-check remains an open item before hardware release. |
| S2 | Solid State Micro Technology *SSM2040 Voltage Controlled Filter* Datasheet (Dave Rossum, 1978) | Figure 9 (*Electronic Music Voltage Controlled Lowpass Filter*), Internal Equivalent Schematic | Establishes four cascaded inverting transconductance cells, unlinearized NPN differential input pairs ($2 V_T \approx 51.7\text{ mV}$ at 300 K), emitter-follower output buffers, external integrating capacitors $C_P = 1000\text{ pF}$ ($1\text{ nF}$ polystyrene), and control-current exponential converter. |
| S3 | Synth DIY / Community Analyses (Analogue Renaissance Rev 2 vs Rev 3; Electric Druid; Jürgen Haible & René Schmitz discrete SSM2040 clones) | Technical comparison & discrete clone schematics | Explains alternating-polarity asymmetric distortion across the four inverting stages, input attenuator divider ($\gamma \approx 0.022$) protecting the unlinearized diff pairs, and external resonance feedback saturation. Secondary reference only; not a substitute for bench captures. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| SSM2040 4-pole external capacitor network ($4\times C_P = 1000\text{ pF}$, ±15 V rails, inverting cascade) | `Circuit-derived` | Directly documented in S2 (Fig. 9) and S1. |
| SSM2040 unlinearized BJT differential pair ($2 V_T = 51.7\text{ mV}$), input divider ($\gamma \approx 0.022$), emitter-follower buffer load ($R_{buf} \approx 1.2\text{ M}\Omega$, $I_{sink} \approx 500\,\mu\text{A}$), alternating stage asymmetry | `Approximation` | Captures documented physical mechanisms (unlinearized diff pair + alternating inverting asymmetry), but exact BJT matching/Early effect & external Rev 2 PCB 4 component designators require TM1000C sheet verification and physical bench measurement. |
| External resonance feedback VCA (SSM2020-derived) | `Approximation` | Soft-limiting feedback saturation (`v_fb_lim = 1.4 V`) models earlier Rev 2 resonance compression; unverified on physical board. |
| SSM2030 VCOs, SSM2050 EGs, SSM2020 VCA | `Approximation` | Distinct from Rev 3 Curtis ICs (must not inherit CEM3340/CEM3310 timings blindly); exact Rev 2 timing/sync pulse widths remain unmeasured. |
| End-to-end Rev 2 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical Prophet-5 Rev 2 captures exist in this repository. Per Section 1 exit test, release Rev 2 profile only as experimental until Rev 2 board sheet + bench captures are archived. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/prophetx.blood` (namespace `retake.instruments.prophetx`)
- **Public Patch struct:** `retake.instruments.prophetx.Patch` (`filter_rev: i64 = 0` selects Rev 2 SSM2040)
- **Legacy entry point:** `prophetx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
- **Rev 2 factory preset constructors (`instruments/prophetx.blood`):**
  - `warm_rev2_strings()` (`filter_rev = 0`) → library preset
  - `poly_mod_bell()` (`filter_rev = 0`) → library preset
  - `blade_swell()` (`filter_rev = 0`) → library preset
  - *(Note: built-in `rt_prophet_brass` and `rt_prophet_sync` in `instruments/builtins.blood` both use `filter_rev = 1` Rev 3.)*
- **Emitted Blood traces:** `pitch` (`Hz`, or per-note `pitch`), `level` (`""`), `cutoff` (`Hz`), `poly_mod` (`""`, when active).

---

## 4. Discrepancies & Open Questions

1. **Exact Rev 2 PCB 4 subrevision BOM:** Unlike Rev 3 where the online service manual PDF is linked directly in `references/component-modelling.md`, the exact Rev 2 TM1000C voice-board drawing numbers and every discrete resistor/capacitor designator must be transcribed directly from a verified scan before upgrading Rev 2 blocks beyond provisional status.
2. **Buffer loading ($R_{buf} = 1.2\text{ M}\Omega$) & self-oscillation threshold:** With $C_P = 1.0\text{ nF}$, at $f_c = 1000\text{ Hz}$ $g_m = 6.283\,\mu\text{S}$ and $g_{buf} = 0.833\,\mu\text{S}$ ($13.3\%$ loading per stage), which shifts the loaded self-oscillation threshold upward at lower cutoffs unless offset by the Rev 2 external resonance feedback gain calibration trimmer. Bench measurement of resonance gain vs cutoff is required.
3. **Legacy bass compensation:** Legacy `ProphetFilter` injects a large synthetic `bass_c = 0.34 * res_curve` on Rev 2. The circuit-derived reference path sets `bass_c = 0` because the SSM2040 4-pole ladder has no hardware bass-compensation network.
