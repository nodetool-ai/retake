# JUNO-X 60 — Roland Juno-60 Validation Report

**Baseline Commit:** `b92cade` (legacy `instruments/junox.blood`, Hermite-interpolated `JunoChorus` instantiated per trigger)
**Offline Reference Script:** `references/hardware/offline/junox_bbd_ref.py` (explicit 256-stage MN3009 two-phase clocked BBD simulator)
**Hardware Validation Status:** **`unverified`** — no physical Juno-60 recordings exist in this repository. Offline metrics below verify exact two-phase charge-transfer delay math, clock-extreme bandwidth rolloff, and stereo modulation trajectories.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| MN3009 256-stage two-phase charge transfer ($T_d = 128 / f_{clk}$) | `Circuit-derived` | `unverified` on physical OPH189 board |
| Chorus I / II / I+II LFO rates, delay bounds, anti-alias/recon LPFs | `Measured equivalent` (published literature) | `unverified` on local specimen |
| BBD finite CTE loss, bias saturation, clock feedthrough | `Approximation` | `unverified` |
| DCO / 4-pos HPF / IR3109 VCF / IR3R01 EG / BA662A VCA | `Circuit-derived` (topology) / `Approximation` (IC internals) | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/junox_bbd_ref.py
python3 references/hardware/offline/run_all.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `2.0 V` peak at chorus input / stereo out.**

---

## 3. Offline MN3009 Clocked BBD Reference Measurements

### 3.1 Fixed-Clock Delay Verification (Catches Factor-of-Two Errors; 100 Hz Probe, Clean Mode)

| Clock `f_clk` (Hz) | Theoretical `256 / (2 * f_clk)` (ms) | Measured BBD Delay (ms) | Error (ms) | 100 Hz Gain (dB) |
|---|---|---|---|---|
| `25,000.0` | `5.1200` | `5.1200` | `0.0000` | `-0.0003` |
| `50,000.0` | `2.5600` | `2.5600` | `0.0000` | `-0.0001` |
| `77,108.0` | `1.6600` | `1.6600` | `0.0000` | `-0.0001` |
| `100,000.0` | `1.2800` | `1.2800` | `0.0000` | `-0.0001` |

*Exact `0.0000 ms` error confirms continuous sub-sample clock phase integration and two-phase ($\Phi_1/\Phi_2$) stage transfer counts match `N / (2 * f_clk)` with zero factor-of-two discrepancy.*

### 3.2 Wet-Path Frequency Response at Clock Extremes (`pre_lpf = 10.5 kHz`, `CTE = 0.0004`, `post_lpf = 10.2 kHz` 3rd-order)

| Test Frequency | Max Clock `77.1 kHz` (`1.66 ms`) | Mid Clock `36.5 kHz` (`3.505 ms`) | Min Clock `23.9 kHz` (`5.35 ms`) |
|---|---|---|---|
| `200 Hz` | `-0.071 dB` | `-0.071 dB` | `-0.073 dB` |
| `1,000 Hz` | `-0.117 dB` | `-0.135 dB` | `-0.167 dB` |
| `3,000 Hz` | `-0.517 dB` | `-0.681 dB` | `-0.957 dB` |
| `6,000 Hz` | `-2.194 dB` | `-2.828 dB` | `-3.817 dB` |
| `10,000 Hz` | `-9.047 dB` | `-10.663 dB` | `-12.857 dB` |
| `14,000 Hz` | `-24.534 dB` | `-27.388 dB` | `-30.832 dB` |

*(Notice the authentic clock-dependent HF darkening at minimum clock `23.9 kHz` caused by the BBD sample-and-hold sinc rolloff + 256-stage CTE smearing: `-3.82 dB` vs `-2.19 dB` at 6 kHz!)*

### 3.3 Full Modulation Cycle Summary (Chorus I, II, I+II, 440 Hz Tone)

| Mode | LFO Rate (Hz) | Period (s) | Delay Range (ms) | Clock Range (Hz) | Stereo Corr (440 Hz) | Mono Fold-Down vs L (dB) |
|---|---|---|---|---|---|---|
| Chorus I | `0.513` | `1.9493` | `1.66 – 5.35` | `23,925.2 – 77,108.4` | `+0.7358` | `-0.294 dB` |
| Chorus II | `0.863` | `1.1587` | `1.54 – 5.15` | `24,854.4 – 83,116.9` | `+0.7196` | `-0.656 dB` |
| Chorus I+II | `9.750` | `0.1026` | `2.75 – 3.65` | `35,068.5 – 46,545.5` | `+0.1250` | `-2.369 dB` |

---

## 4. Open Items & Unresolved Assumptions

1. **Physical Juno-60 captures (`unverified`):** Bypass vs I / II / I+II gain matching, wet channel polarity (inverted vs non-inverted), quiet-input BBD noise floor, and IR3109 resonance clipping remain `unverified` until captured from hardware.
2. **Blood Cross-Check:** `instruments/junox_bbd.blood` and `instruments/junox_circuit_tests.blood` should match the fixed-clock `128 / f_clk` law to `< 0.05 ms`, verify clock-extreme bandwidth darkening, and confirm equivalence between explicit 256-stage transfer and any compact event-driven BBD mode.
