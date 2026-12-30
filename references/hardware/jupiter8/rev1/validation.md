# Roland Jupiter-8 (JP-8, Rev 1) — Validation Report

**Offline Reference Script:** `references/hardware/offline/jupiter8_ref.py`
**Blood Implementation:** `instruments/jupiter8.blood` & `instruments/jupiter8_circuit_tests.blood`
**Hardware Validation Status:** **`unverified`** — no physical Roland Jupiter-8 recordings exist in this repository. Offline metrics below verify exact 1-pole HPF attenuation, switchable 12 dB/oct vs 24 dB/oct IR3109 OTA LPF slopes, step-size convergence, resonance & overdrive harmonics, and audio-rate Cross-Modulation sidebands.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Per-voice discrete 1-pole RC HPF (`C_hpf = 47 nF`, trapezoidal) | `Circuit-derived` | `unverified` on physical JP-8 |
| IR3109 quad-OTA LPF (4× 220 pF, 12 dB/oct `v1` & 24 dB/oct `v3` taps, BA662A feedback) | `Circuit-derived` (topology) / `Approximation` (IC internals) | `unverified` |
| Dual discrete triangle-core VCOs (Hard Sync + VCO-2 → VCO-1 audio-rate X-Mod) | `Circuit-derived` (routing) / `Approximation` (PolyBLEP wave cores) | `unverified` |
| Dual IR3R01 ADSR envelopes (ENV-1 polarity invert + VCO/PWM/VCF; ENV-2 VCA/VCF) | `Approximation` | `unverified` |
| BA662A OTA VCA & 8-voice analog tolerance spread | `Approximation` | `unverified` |

---

## 2. Reproducible Verification Commands

```sh
python3 references/hardware/offline/jupiter8_ref.py
blood check instruments
blood test instruments --release -k jupiter8
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at stereo voice-sum bus.**

---

## 3. Offline Circuit Reference Measurements (`jupiter8_ref.py`)

### 3.1 Per-Voice Discrete 1-Pole RC HPF (`C_hpf = 47 nF`)

| HPF Cutoff `fc` | `60 Hz` (dB) | `250 Hz` (dB) | `1,000 Hz` (dB) | `4,000 Hz` (dB) |
|---|---|---|---|---|
| `15 Hz` (bypass) | `-0.263` | `-0.016` | `-0.001` | `0.000` |
| `250 Hz` | `-12.639` | `-3.010` | `-0.263` | `-0.017` |
| `1,000 Hz` | `-24.453` | `-12.304` | `-3.009` | `-0.260` |

### 3.2 IR3109 Switchable 12 dB/oct vs 24 dB/oct LPF (`fc = 1,000 Hz`, `res = 0.0`, 4× oversampled)

| Mode | `100 Hz` | `500 Hz` | `1,000 Hz` (`fc`) | `2,000 Hz` | `4,000 Hz` | `2k→4k` Slope (dB/oct) |
|---|---|---|---|---|---|---|
| **24 dB/oct (4-pole `v3`)** | `-0.198 dB` | `-3.900 dB` | `-12.067 dB` | `-28.021 dB` | `-49.453 dB` | `-21.432 dB/oct` |
| **12 dB/oct (2-pole `v1`)** | `-0.099 dB` | `-1.951 dB` | `-6.040 dB` | `-14.034 dB` | `-24.820 dB` | `-10.786 dB/oct` |

- **Step-size convergence (2× vs 4× at `200 Hz` passband):** `0.00008 dB` (well within `< 0.1 dB` budget).
- **Solver failures:** `0`.

### 3.3 Resonance Peaking, Overdrive Harmonics & Self-Oscillation

- **Resonance (`res = 0.72`, `fc = 1,000 Hz`):**
  - 24 dB/oct: passband `120 Hz` = `-12.466 dB`, peak `1 kHz` = `+2.393 dB` (`+14.859 dB` peak over passband).
  - 12 dB/oct: passband `120 Hz` = `-12.330 dB`, peak `1 kHz` = `+8.422 dB` (`+20.752 dB` peak over passband).
- **Overdrive (`300 Hz` sine, `fc = 2,500 Hz`, `res = 0.20`, 24 dB/oct):**
  - Low drive (`0.08 V`): `H3 = -74.677 dBc`, `H5 = -128.954 dBc`, `THD = 0.0185%`, failures = `0`.
  - High drive (`2.40 V`): `H3 = -23.180 dBc`, `H5 = -36.339 dBc`, `THD = 7.1001%`, failures = `0`.
- **Self-oscillation (`res = 0.98`, `fc = 880 Hz`):** measured `860.0 Hz` (`-2.27%`), bounded peak `0.3936 V`, failures = `0`.

### 3.4 Audio-Rate Cross-Modulation (`VCO-1 = 220 Hz` tri, `VCO-2 = 330 Hz` sine)

| Mode | `110 Hz` (`|f1-f2|`) | `220 Hz` (`f1`) | `550 Hz` (`f1+f2`) | `880 Hz` (`f1+2f2`) |
|---|---|---|---|---|
| `xmod = 0.00` | `-81.372 dB` | `-1.824 dB` | `-97.511 dB` | `-111.286 dB` |
| `xmod = 0.65` | `-39.563 dB` | `-29.341 dB` | `-27.656 dB` | `-41.358 dB` |

---

## 4. Open Items & Unresolved Assumptions

1. Physical JP-8 voice-card bench captures (`unverified`) are needed to calibrate exact 12 dB vs 24 dB tap resistor trim, X-Mod maximum octave span, and IR3R01 slider tapers.
2. Continuous lane-processor mode (voice stealing & persistent LFO/VCO free-running phase across notes) is deferred to the shared Retake continuous-instrument phase.
