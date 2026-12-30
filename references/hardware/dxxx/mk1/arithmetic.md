# Yamaha DX7 Mk1 (YM21280 OPS / YM21290 EGS / BA9221) — Timing & Arithmetic Specification

Per `references/component-modelling.md` Section 5.1, every entry below is tagged strictly as:
- **`documented`** — explicitly confirmed by Yamaha DX7 Service Manual / Service Notes or Ken Shirriff's YM21280 die reverse-engineering (`righto.com`, Parts I–V).
- **`inferred`** — reconstructed from documented chip structure, mathematical formulas, or community/firmware analyses without direct bit-for-bit silicon dump verification in this repository.
- **`unknown`** — not yet established from available primary sources or physical hardware traces.

---

## 1. Master Clock, TDM Slot Order & Voice/Operator Scheduling

| Parameter | Specification | Status | Notes / Source |
|---|---|---|---|
| Master crystal oscillator (`X1`) | `9.4265 MHz` (`9,426,500 Hz`) | `documented` | DX7 DM board schematic & Shirriff Part V |
| YM21280 OPS clock (`φ_OPS`) | `9,426,500 / 2 = 4,713,250 Hz` | `documented` | Shirriff Part V |
| Polyphony / operators per voice | `16` voices × `6` operators = `96` operator slots/frame | `documented` | Shirriff Parts I & IV |
| Native audio sample rate (`f_s`) | `4,713,250 / 96 = 9,426,500 / 192 = 49,096.354166... Hz` (`~20.368 µs`/sample) | `documented` | Exact crystal division (Shirriff Part V) |
| Voice output latch rate to DAC | `4,713,250 / 6 = 785,541.67 Hz` (`16` voices TDM per audio sample) | `documented` | Shirriff Part V |
| Operator evaluation order per voice | Reverse numeric order: `OP6 → OP5 → OP4 → OP3 → OP2 → OP1` (indices `5 → 0`) | `documented` | Ensures modulators execute before downstream carriers within one sample frame (Shirriff Part IV) |
| Inter-voice TDM interleaving | 16 voices share 96-stage shift registers; each voice's 6 ops are spaced by 16 cycles | `documented` | Shift-register pipeline (Shirriff Part IV); mathematically equivalent to per-voice `OP6..OP1` slot order with zero cross-voice leakage |
| Pipeline latency in OPS clock cycles | Multi-stage internal pipeline (phase → log-sin → add → exp → route → accum) compensated by shift-register tap offsets | `documented` | Exact tap delays aligned so `OP(k)` output is ready when `OP(k-1)` needs it (Shirriff Part IV) |
| Exact startup/reset cycle phase of 96-stage shift registers on power-on | Zero-initialized on hardware reset | `inferred` | Assumed zero state at reset |

---

## 2. YM21280 OPS Operator Arithmetic, Widths, Tables & Rounding (Option A)

| Parameter | Specification | Status | Notes / Source |
|---|---|---|---|
| Phase accumulator width (EGS → OPS) | 12-bit phase index extracted from wider EGS phase accumulator (`~20–24` bits internal phase precision in EGS) | `documented` (12-bit OPS input) / `inferred` (exact EGS fractional width) | OPS receives 12-bit unsigned phase `[0..4095]` (Shirriff Part III) |
| Phase modulation addition & wrap | `(phase_12 + mod_delta) & 0xFFF` (12-bit unsigned modulo wrap; no saturation) | `documented` | Natural 2π wraparound on 12-bit adder |
| Quadrant extraction | Bits `11:10` = quadrant (`0..3`); bit `11` = output sign (`1 = negative`); bit `10` = reflection (`1 => idx = 1023 - (p & 0x3FF)`) | `documented` | Quarter-wave symmetry folding (Shirriff Part III) |
| Log-sine ROM size & addressing | `1024` entries (`10`-bit quarter-wave address `0..1023`) → `4096`-point full sine wave | `documented` | Shirriff Part III (contrast OPL3's 256-entry ROM) |
| Log-sine ROM output width & format | `14`-bit unsigned `Q4.10` representing `-log2(sin((i + 0.5) * pi / 2048)) * 1024` | `documented` (12-bit in / 14-bit out, Q4.10) / `inferred` (equation vs delta-ROM LSBs) | Offline table SHA-256 prefix: `9331d4d3d927e3ff` |
| Log-sine delta-encoding compression | Hardware ROM stores compressed base + delta values reconstructed via adders/shifters (~64% area savings) | `documented` (architecture) / `inferred` (±1 LSB edge differences vs ideal `round()`) | Ideal `round()` reconstruction used in `dxxx_mk1_ref.py`; exact silicon ROM bit-dump comparison remains `unknown` locally |
| Total attenuation input (from EGS) | `12`-bit unsigned `Q4.8` (`0` = `0 dB` full scale, `256` = `-6.0206 dB`, `4095` = `~-96.3 dB`); shifted left by 2 (`<< 2`) to align with `Q4.10` log-sine | `documented` (log-domain addition, ~0.0235 dB/step) / `inferred` (exact alignment bits) | `atten_q410 = (atten_12 & 0xFFF) << 2` |
| Log-domain sum saturation | `log_sum = min(0x3FFF, logsin_14 + atten_q410)` (14-bit unsigned saturating adder, never wraps) | `documented` | Overflow clamps to maximum attenuation (silence) rather than wrapping to full volume |
| Exponential (`2^-x`) ROM addressing | `int_part = log_sum >> 10` (`0..15` octaves), `frac_part = log_sum & 0x3FF` (`10`-bit fractional index) | `documented` | Shirriff Part II (*The DX7's clever exponential circuit*) |
| Exponential ROM formula & mantissa | `EXP_FRAC[f] = round((2^(1 - (f + 1)/1024) - 1) * 1024)` (`1024` entries, SHA-256 prefix: `f347fd3780087a70`); implicit leading `1024` yields 11-bit mantissa `[1024..2047]`, shifted `<< 2` to 13-bit `[4096..8188]` | `documented` (structure & leading-1 mantissa + barrel shift) / `inferred` (exact equation LSB rounding & `<< 2` scaling) | Yields peak magnitude `8188` at `log_sum = 0` (`phase = 1023, atten = 0`) |
| Barrel shifter & zero floor | `mag_13 = 0 if int_part >= 13 else (mant_13 >> int_part)` (truncation toward zero) | `documented` (barrel shift) / `inferred` (exact cutoff `int_part >= 13`) | At `atten = 256` (`-6.02 dB`), `int_part = 1` → `8188 >> 1 = 4094` |
| Sign restoration & operator output width | `out_14 = -mag_13 if sign_neg else mag_13` (`14`-bit signed, range `[-8188..+8188]` within `[-8191..+8191]`) | `documented` (14-bit signed output) / `inferred` (exact sign-magnitude vs 1's-comp negation `~mag` at zero) | Hardware uses XOR negation (1's complement) in some Yamaha FM chips; ±1 LSB zero-crossing detail noted as `inferred` |
| Modulator output → phase delta scaling | `mod_delta = op_out_14 >> 1` (max `±4094` ≈ `±1.0` cycle = `±2π rad` per full-scale modulator) | `inferred` | Exact hardware modulation-index bit shift (`>> 0` vs `>> 1` vs `×1.55`) varies across analyses; pinned to `>> 1` for deterministic Option A vectors and cross-checked against hardware when captured |

---

## 3. Algorithm Routing, Feedback Delay & Carrier Accumulation

| Parameter | Specification | Status | Notes / Source |
|---|---|---|---|
| Number of algorithms | `32` hardcoded topologies in YM21280 Algorithm ROM (`Alg 1..32`, 0-indexed `0..31` in Blood) | `documented` | DX7 Manual & Shirriff Part IV |
| Internal routing registers | Two temporary modulation bus registers (`R1`, `R2` / `prev_op` latch) plus carrier output accumulator | `documented` | Shirriff Part IV |
| Self-feedback & multi-op feedback loops | Single-op self-feedback on 30 algorithms; 3-op loop in **Alg 4** (`OP4 → OP6`); 2-op loop in **Alg 6** (`OP5 → OP6`) | `documented` | Verified in `dxxx_mk1_ref.py` and `instruments/dxxx.blood` |
| Feedback delay taps & averaging | Two-sample shift register (`fb1 = y[n-1]`, `fb2 = y[n-2]`) summed to prevent Nyquist oscillation: `avg2 = fb1 + fb2` | `documented` | Shirriff Part IV; 1-sample delay on Alg 4/6 feedback return (`fb_src` written after `fb_dest` in same frame, read next frame) |
| Feedback shift scaling (`fb = 0..7`) | `fb == 0` → `0`; `fb in 1..7` → `(fb1 + fb2) >> (9 - fb)` (`fb=1: >>8`, `fb=7: >>2`) | `documented` (right-shift scaling by `9 - fb`) / `inferred` (exact signed floor vs trunc-toward-zero shift on negative `fb1+fb2`) | Verified across `fb = 0..7` in `dxxx_mk1_vectors.json` |
| Carrier output accumulation & `COM` scaling | Carriers summed per voice; Algorithm ROM provides carrier-count attenuation/compensation (`COM`) to prevent clipping on 4–6 carrier algorithms | `documented` (COM bits exist in Alg ROM, Shirriff Part IV) / `inferred` (exact per-algorithm shift/attenuation values) | Raw unscaled `carrier_sum` emitted in offline vectors before DAC saturation so every routing edge is exposed cleanly |
| Multi-carrier accumulator overflow behavior | Saturating clamp at `[-16384..+16383]` prior to BA9221 14-bit pseudo-FP encoding | `inferred` | Exact hardware wrap vs saturation under simultaneous full-scale 6-carrier overload (Alg 32) is `unknown` without logic-analyzer capture |

---

## 4. Control Processor (HD63B03) & YM21290 EGS Timing / Mapping

| Parameter | Specification | Status | Notes / Source |
|---|---|---|---|
| Control-processor separation | HD63B03 CPU scans keyboard/MIDI, computes pitch + KLS + velocity + LFO + pitch EG, and writes parameter updates to YM21290 EGS over parallel bus | `documented` | DX7 Service Manual & Firmware disassembly |
| Envelope Generator (4 rates `R1..R4`, 4 levels `L1..L4`) | Exponential decay (linear in log-attenuation domain) with accelerated jump-start attack curve below ~`-40 dB` (`level < 1716/4096`) | `documented` (behavioral curve) / `inferred` (exact YM21290 clock-divider prescaler table & jump threshold) | Legacy `DxEnv` models this qualitatively; `dxxx_eg.blood` runs on native `49,096.354 Hz` chip clock |
| Level parameter (`0..99`) → internal log scale | Nonlinear bottom `0..19` lookup (`[0,5,9,13,17,20,23,25,27,29,31,33,35,37,39,41,42,43,45,46]`), linear `28 + lvl` for `20..99` | `documented` | Exact HD63B03 DX7 firmware table |
| Keyboard Level Scaling (KLS) & Keyboard Rate Scaling (KRS) | Breakpoint `BP` (`0..99`, `39 = C3 = MIDI 60`), left/right depth (`0..99`), 4 curves (`-LIN, -EXP, +EXP, +LIN`), KRS `0..7` | `documented` (firmware tables) / `inferred` (exact fixed-point rounding on edge notes) | Matches DX7 firmware scale-curve tables |
| Velocity sensitivity (`0..7`) | 64-entry nonlinear velocity lookup table scaled by `vel_sens / 7` | `documented` (firmware table) | Note: original DX7 keyboard transmits max velocity ~100 (`~118` on some units); MIDI input supports `1..127` |
| Pitch Envelope (4 rates / 4 levels) | Global per-voice 4-stage pitch EG (absent from legacy `dxxx.Patch` struct; defaults to flat `L=50` when omitted) | `documented` (hardware feature) / `inferred` (exact update rate ~`375 Hz` CPU tick) | Added with backwards-compatible defaults in component model |
| Fixed vs Ratio frequency mode & detune (`-7..+7`) | Ratio `0.5` (`coarse=0`) or `1..31` × `(1 + fine/100)`; Fixed `10^(coarse%4) * 10^(fine/100)` Hz; register-dependent detune | `documented` (panel law) / `inferred` (exact EGS log-frequency register bit representation) | Exact HD63B03 pitch-to-EGS register conversion table requires ROM cross-check |
| LFO (speed `0..99`, delay `0..99`, PMD, AMD, PMS `0..7`, AMS `0..3`, 6 waveforms) | Computed in HD63B03 firmware at control tick rate; legacy `dxxx.Patch` exposes sine LFO only | `documented` (hardware waveforms: Tri, SawDn, SawUp, Sq, Sine, S&H) / `unknown` (exact per-voice LFO phase jitter relative to OPS frame) | Missing legacy patch fields default cleanly without changing legacy constructors |

---

## 5. Output Board: BA9221 12-Bit DAC, SF Scaling, S&H & Reconstruction Filter

| Parameter | Specification | Status | Notes / Source |
|---|---|---|---|
| DAC IC | **ROHM BA9221** 12-bit two's-complement DAC (`-2048..+2047`) | `documented` | DX7 Service Manual & Shirriff Part V (replaces legacy `YM3012` label) |
| External gain-scaling (`SF` 2-bit exponent) | 2-bit shift control driving analog voltage-reference multiplexer for `4` gain factors: `1× (sf=0)`, `2× (sf=1)`, `4× (sf=2)`, `8× (sf=3)` → `14`-bit pseudo-floating-point dynamic range (`[-16384..+16376]`) | `documented` (4-step analog scaling / 14-bit effective range, Shirriff Part V) / `inferred` (exact switching hysteresis thresholds `±2047, ±4095, ±8191`) | Tested explicitly at boundary transitions in `dxxx_mk1_vectors.json` |
| Sample-and-hold & TDM demultiplexing | Voice outputs latched sequentially at `785.5 kHz`, summed/held across the `20.37 µs` frame before analog low-pass filtering | `documented` | Shirriff Part V |
| Analog reconstruction low-pass filter | Multi-pole active low-pass filter cutting off above ~`13.5–16 kHz` to remove `49.096 kHz` sampling images | `documented` (schematic presence) / `unknown` (exact measured corner & phase response on local specimen) | Resampled to Retake's `48,000 Hz` via stateful fractional resampler |
| Switching glitch & analog noise floor at SF transitions | Small step transient when analog reference switches between `1×/2×/4×/8×` ranges | `documented` (qualitative behavior) / `unknown` (measured amplitude on hardware) | Must be measured on quiet exponential decays & stepped tones on a physical DX7 Mk1 |
