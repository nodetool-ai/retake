# DR-110 — Boss DR-110 Dr. Rhythm Graphic (1983) Validation Report

**Offline Reference Script:** `references/hardware/offline/dr110_ref.py` (SI-unit trapezoidal `TrapCap` + damped Newton Bridged-T nodal solver, 4-oscillator XOR metallic network, 18-bit `HD14006BP` LFSR white noise, and dual-trigger `CPI`/`CPII` Hand Clap envelope)
**Hardware Validation Status:** **`unverified`** — no physical Boss DR-110 recordings or PCB checkpoint scope traces exist in this repository. Offline results verify exact Bridged-T resonance frequencies, Q factors, initial BD pitch drop, accent scaling, Snare `C52` mod, Hand Clap `10 ms` multi-burst spacing and `C50` reverb mod, and Cymbal / Hi-Hat dual metal filters and decay separation.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Shared 4-oscillator metallic cluster (`IC2 TC4069UBP`, CP1–CP4) + XOR ring mod (`IC3 HD14070BP`) + 18-bit LFSR (`IC4 HD14006BP`) | `Circuit-derived` | `unverified` |
| Bass Drum (BD) & Snare Drum (SD) Bridged-T active resonators (`Q27`, `C1/C2/Rp/Rs/Rin`) | `Circuit-derived` (BD pitch-drop shunt: `Approximation`) | `unverified` |
| Hand Clap (CP) `CPI`/`CPII` multi-burst envelopes (`C48/C49/C50`, `D14/D15/C51`) + `Q24` resonant BPF | `Circuit-derived` (`Q24` single-BJT clip: `Approximation`) | `unverified` |
| Cymbal (CY), Closed Hi-Hat (CH), Open Hi-Hat (OH) dual bridged-T metal filters + RC VCA envelopes | `Circuit-derived` (VCA feedthrough: `Approximation`) | `unverified` |

---

## 2. Reproducible Offline Command

```sh
python3 references/hardware/offline/dr110_ref.py
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at voice mixer output (AC-coupled).**

---

## 3. Offline Circuit Reference Measurements (`4×` OS = `192 kHz`)

### 3.1 Bass Drum (BD) — Bridged-T (`C = 0.1 uF`, `R_p = 820 kΩ`, `R_s = 820 Ω`, `R_in = 47 kΩ`)

| Case | Theoretical `f0` | Measured Early Pitch | Measured Body Pitch | `-20 dB` Decay | Peak (V) | Max Newton Iters | Failures |
|---|---|---|---|---|---|---|---|
| Nominal (`V_trig = 3.2 V`) | `61.91 Hz` (`Q = 15.95`) | `90.10 Hz` | `61.53 Hz` | `45.0 ms` | `0.7114 V` | `2` | `0` |
| Accented (`V_trig = 5.0 V`) | `61.91 Hz` (`Q = 15.95`) | `90.06 Hz` | `61.53 Hz` | `45.0 ms` | `1.1040 V` | `2` | `0` |

### 3.2 Snare Drum (SD) — Bridged-T Body (`C = 33 nF`, `R_p = 560 kΩ`, `R_s = 1.0 kΩ`) + `C52` Noise VCA

| Case | Theoretical Body `f0` | Measured Body Pitch | `-20 dB` Decay | Peak (V) | Failures |
|---|---|---|---|---|---|
| Stock (`C52 = 1.0 uF`) | `205.96 Hz` (`Q = 11.96`) | `204.90 Hz` | `90.0 ms` | `1.8457 V` | `0` |
| DIY Mod (`C52 = 4.7 uF`) | `205.96 Hz` (`Q = 11.96`) | `204.90 Hz` | `325.0 ms` | `1.8619 V` | `0` |

### 3.3 Hand Clap (CP) — `CPI`/`CPII` Multi-Burst + `Q24` Resonant Bandpass (`f0 = 949.67 Hz`, `Q = 3.28`)

| Case | Burst Peak Times (ms) | Inter-Burst Spacings (ms) | `-20 dB` Decay | Peak (V) | Failures |
|---|---|---|---|---|---|
| Stock (`C50 = 2.2 uF`) | `[0.40, 10.22, 20.22, 30.80]` | `[9.82, 10.00, 10.58]` | `165.0 ms` | `0.3116 V` | `0` |
| DIY Mod (`C50 = 4.7 uF`) | `[0.40, 10.22, 20.22, 30.80]` | `[9.82, 10.00, 10.58]` | `290.0 ms` | `0.3116 V` | `0` |

### 3.4 Cymbal (CY), Closed Hi-Hat (CH), Open Hi-Hat (OH)

Metallic cluster: `1149.425, 819.672, 318.471, 465.116 Hz` (`IC2`/`IC3` XOR ring-mod) + 18-bit LFSR (`IC4`, taps 13 & 18 @ `80 kHz`).
Dual Bridged-T metal filters: **Low Metal `3496.0 Hz` (`Q = 4.35`)**, **High Metal `7175.9 Hz` (`Q = 6.09`)**.

| Voice | `-20 dB` Decay | Peak (V) | All Finite | Failures |
|---|---|---|---|---|
| Closed Hi-Hat (CH, `tau = 12 ms`) | `27.0 ms` | `0.2172 V` | `true` | `0` |
| Open Hi-Hat (OH, `tau = 120 ms`) | `241.0 ms` | `0.2398 V` | `true` | `0` |
| Cymbal (CY, `C24/R38 tau = 330 ms`) | `501.0 ms` | `0.2566 V` | `true` | `0` |

---

## 4. Open Items & Blood Cross-Check

1. **Physical Boss DR-110 captures (`unverified`):** All 6 voices (nominal & accented), CP1–CP4 oscillator periods, CP10–CP12 clap envelopes, and OH->CH choke transients remain `unverified` pending recordings from a physical Rev 1 (`2291084302-UP`) unit.
2. **Blood Cross-Check:** `instruments/dr110.blood` and `instruments/dr110_circuit_tests.blood` verify direct numerical agreement with every table above (frequencies, `10 ms` clap burst spacing, `C52`/`C50` mod decay scaling, CH < OH < CY decay ordering, accent gain, and zero NaN/Inf/solver failures).
