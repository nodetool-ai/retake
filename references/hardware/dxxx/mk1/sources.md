# DXXX — Original Yamaha DX7 (Mk1) Source Ledger

**Target Hardware:** Yamaha DX7 (Original Mk1, 1983, DM Main Board: HD63B03 control CPU, **YM21290 EGS** Envelope Generator / Pitch chip, **YM21280 OPS** 6-Operator FM Sound chip, **BA9221** 12-bit two's-complement DAC + external 2-bit SF reference-scaling multiplexer, sample-and-hold, and analog output low-pass filter). *(A DX7 II / 16-bit DAC profile requires its own separate evidence package.)*

**Hardware Validation Status:** `unverified` (no physical DX7 Mk1 digital bus logic-analyzer captures or analog line-out recordings exist in this repository; integer operator arithmetic is a `Digital reconstruction` from Ken Shirriff's die reverse-engineering and DX7 service documentation).

---

## 1. Primary Technical Sources

| ID | Document / Reference | Edition / Section / Pages | What This Source Actually Supports |
|---|---|---|---|
| S1 | [Yamaha DX7 Service Manual & Service Notes](https://analogpolyphonic.com/yamaha-dx7/service-notes) | DM Main Board Schematic, Clock Tree, DAC & Analog Output Stage, Test Mode | Establishes `9.4265 MHz` master crystal oscillator, YM21290 (EGS) + YM21280 (OPS) chip pair, **BA9221** 12-bit DAC (not YM3012), external analog reference-scaling switching network (`SF` gain steps), sample-and-hold, analog reconstruction low-pass filter, and mono line-out stage. |
| S2 | [Ken Shirriff — Reverse-Engineering the Yamaha DX7 (Operator Arithmetic / Log-Sine & Exp ROMs)](https://www.righto.com/2021/11/reverse-engineering-yamaha-dx7_28.html) | Die decapsulation & ROM extraction of YM21280 OPS | Documents logarithmic multiplication via addition, 12-bit phase input (`2-bit quadrant + 10-bit quarter-wave = 1024 entries`), 14-bit log-sine ROM output (`Q4.10`), delta-encoded ROM compression, and exponential (`2^-x`) circuit reconstructing 14-bit signed operator outputs via LUT + barrel shifter. |
| S3 | [Ken Shirriff — Yamaha DX7 Chip Reverse-Engineering, Part 4: How Algorithms Are Implemented](https://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html) | YM21280 Algorithm ROM, 96-slot TDM pipeline, feedback shift registers | Documents 96-cycle multiplexing (`16 voices × 6 operators`, `OP6 → OP1`), shift-register pipeline (`R1`/`R2`/accumulator), algorithm ROM routing for all 32 DX7 algorithms including multi-operator feedback loops (Alg 4 & Alg 6), 2-sample averaged feedback shift register, and carrier-count output normalization (`COM`). |
| S4 | [Ken Shirriff — Yamaha DX7 Reverse-Engineering, Part V: The Output Circuitry](https://www.righto.com/2022/02/yamaha-dx7-chip-reverse-engineering.html) | YM21280 output latches, 786 kHz voice stream, BA9221 12-bit DAC & analog scaling | Documents `4.71325 MHz` OPS clock (`9.4265 MHz / 2`), `49,096.354 Hz` native sample rate (`9.4265 MHz / 192`), 12-bit two's-complement BA9221 DAC, and hardware gain-scaling multiplexer expanding dynamic range to 14-bit pseudo-floating-point. |

---

## 2. Per-Block Truthfulness Labels

| Block | Provenance Label | Rationale & Evidence Limit |
|---|---|---|
| YM21280 OPS clock (`4.71325 MHz`), 96-slot TDM (`49,096.354 Hz`), 12-bit phase, 1024-entry quarter-wave log-sine, 14-bit log sum, 1024-entry exp + shifter, 32-algorithm slot routing, 2-sample feedback average | `Digital reconstruction` | Clock, widths, slot order, and routing are documented in S2–S4; equation-generated ROM tables are bit-consistent with Option A specification (`dxxx/mk1/arithmetic.md`), with exact delta-ROM LSB edge cases marked `inferred` until checked against full microscopic ROM dump. |
| YM21290 EGS 4-rate/4-level envelope counters, key level/rate scaling (KLS/KRS), velocity mapping, pitch EG, LFO, & HD63B03 parameter translation | `Approximation` / `Digital reconstruction` (partial) | Panel-to-internal tables follow documented DX7 ROM/firmware conventions; cycle-exact EGS counter prescalers and jump-start attack thresholds remain partly `inferred` (detailed entry-by-entry in `arithmetic.md`). |
| BA9221 12-bit DAC word + 2-bit SF gain-scaling (`1×, 2×, 4×, 8×`) | `Digital reconstruction` | Bit widths and scaling thresholds from S1 & S4; exact resistor-network mismatch & glitch energy at SF transitions require physical bench capture. |
| Analog sample-and-hold, reconstruction LPF, mono line-out stage, & `49096.354 Hz -> 48000 Hz` stateful resampler | `Circuit-derived` (topology) / `Approximation` (component tolerances & DAC glitch) | Board topology from S1; analog noise floor and exact cutoff tolerance unverified on physical DX7 Mk1. |
| End-to-end DX7 Mk1 hardware accuracy | **Not `Hardware-validated` (`unverified`)** | No physical DX7 Mk1 digital bus traces or analog line-out recordings exist in this repository. |

---

## 3. Retake Blood Codebase Inventory (Frozen Legacy Baseline)

- **Source file:** `instruments/dxxx.blood` (namespace `retake.instruments.dxxx`)
- **Public Patch structs:** `retake.instruments.dxxx.Op`, `retake.instruments.dxxx.Patch`
- **Legacy entry points:**
  - `dxxx.play(t: retake.engine.Trigger, p: Patch) -> retake.engine.Sound`
  - `dxxx.play_tape(t: retake.engine.Trigger) -> retake.engine.Sound` (`tape_keys()` + 24 Hz `DcBlocker`)
- **Legacy `dac_mode` mapping (must remain preserved on legacy `play`):**
  - `0` = legacy `quantize_ym3012` + 13.5 kHz 1-pole LP + 14-bit sine rounding (note: `YM3012` is a legacy helper name, NOT original DX7 Mk1 hardware — the Mk1 uses **BA9221**)
  - `1` = legacy MkII 16-bit + 17 kHz 1-pole LP
  - `2` = Clean Hi-Fi
- **Factory preset constructors & built-in IDs (`instruments/builtins.blood`):**
  - `epiano1()` → built-in ID `rt_epiano`, `mono: false`
  - `tubular_bells()` → built-in ID `rt_fm_bell`, `mono: false`
  - `clav1()` → built-in ID `rt_clav`, `mono: false`
  - `tape_keys()` (`play_tape`) → built-in ID `rt_keys_tape`, `mono: false`
  - `brass1()`, `bass1()`, `solid_fm_bass()`, `marimba()` → library presets (no `rt_*` built-in ID)
- **Emitted Blood traces:**
  - `pitch` (`Hz`) — single voice `out.trace("pitch", "Hz", i, eff_hz)`; chord `out.trace_note(k, "pitch", "Hz", i, eff_hz)`
  - `level` (`""`) — clamped `carrier_env / num_carriers * t.gain` (voice 0)
  - `fm_index` (`""`) — `mod_index_trace` (voice 0)

---

## 4. Discrepancies & Open Questions

1. **Legacy `quantize_ym3012` vs real BA9221:** The original 1983 DX7 Mk1 does **not** contain a YM3012 DAC; it uses a **BA9221** 12-bit two's-complement DAC with external analog reference switching (2-bit SF exponent, factors `1, 2, 4, 8`). Legacy `dac_mode` is preserved untouched in `dxxx.play`, while `play_model` emits authentic BA9221 words and SF scaling controls.
2. **Sample clock mismatch (`49,096.354 Hz` vs `48,000 Hz`):** Legacy `dxxx.play` runs oscillators directly at Retake's 48 kHz host rate. The Mk1 component model clocks YM21280/YM21290 at the native `9,426,500 / 192 = 49,096.354167 Hz` rate and resamples cleanly to 48 kHz.
3. **Exact microscopic ROM LSBs & EGS counter prescalers:** See `references/hardware/dxxx/mk1/arithmetic.md` where every parameter is explicitly labeled `documented`, `inferred`, or `unknown`.
