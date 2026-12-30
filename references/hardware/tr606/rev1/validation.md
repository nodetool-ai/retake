# TR-606 — Roland TR-606 Drumatix Validation Report

**Offline Reference Script:** `references/hardware/offline/tr606_ref.py` (2-node trapezoidal `TrapCap` + damped Newton Bridged-T resonators, 6-oscillator `HD14584B` CMOS Schmitt-trigger metallic bank, and shared Hi-Hat CH-chokes-OH VCA).
**Hardware Validation Status:** **`unverified`** — no physical Roland TR-606 audio recordings or PCB 052H260 probe captures exist in this repository. Offline results verify exact Bridged-T resonant frequencies, step-size convergence (`2×`/`4×`/`8×`), accent amplitude scaling, all 6 Schmitt-trigger relaxation oscillator frequencies, decay times across all 7 voices, and hardware CH-chokes-OH attenuation.

---

## 1. Per-Block Provenance Summary

| Block | Provenance | Hardware Bench Status |
|---|---|---|
| Bridged-T op-amp resonators (`BD`, `SD T1/T2`, `LT`, `HT`) | `Circuit-derived` | `unverified` on physical PCB 052H260 |
| 6-oscillator `HD14584B` CMOS Schmitt-trigger metallic bank | `Circuit-derived` | `unverified` |
| Shared Hi-Hat (`CH`/`OH`) filter + VCA with `CH`-chokes-`OH` switch | `Circuit-derived` | `unverified` |
| Cymbal (`CY`) dual bandpass + dual-RC VCA | `Circuit-derived` / `Approximation` | `unverified` |
| Attack pitch sweep, click transient, and BJT avalanche noise (`2SC828`) | `Approximation` | `unverified` |

---

## 2. Reproducible Offline Commands

```sh
python3 references/hardware/offline/tr606_ref.py
blood test instruments --release -k tr606
```

Boundary scale: **`1.0` Retake sample (raw pre-host) = `1.0 V` at voice output bus.**

---

## 3. Offline Circuit Reference Measurements (TR-606 Rev 1, PCB 052H260)

### 3.1 Bass Drum (`BD`) Bridged-T Convergence & Accent Scaling

Nominal parts: `C40 = C41 = 47 nF`, `R_f = 1.2 MΩ`, `R_g = 2.7 kΩ`, `R_in = 1.0 MΩ` → theoretical $f_0 = 59.491\text{ Hz}$, $Q = 10.541$, $\tau = 56.40\text{ ms}$.

| Metric | Offline Reference Value |
|---|---|
| Body `f0` at `2×` (96 kHz) | `59.5156 Hz` |
| Body `f0` at `4×` (192 kHz) | `59.5157 Hz` |
| Body `f0` at `8×` (384 kHz) | `59.5157 Hz` |
| `delta(4× vs 8×)` | `0.0000 Hz` (budget `< 0.2 Hz`: PASS offline) |
| Unaccented peak (`accent = 0.0`) | `3.5593 V` |
| Accented peak (`accent = 1.0`) | `6.8797 V` (`1.9329×`, within `±7.5 V` rail) |
| `-20 dB` decay time | `111.83 ms` |
| Solver failures | `0` |

### 3.2 Snare Drum (`SD`), Low Tom (`LT`), and High Tom (`HT`)

| Voice | Nominal `f0` (Hz) | Measured `f0` (Hz) | Peak (V) | `-20 dB` Decay (ms) | Solver Failures |
|---|---|---|---|---|---|
| `SD` T1 (unaccented) | `184.702` | `185.040` | `3.4827` (mix) | `35.99` | `0` |
| `SD` T2 (unaccented) | `335.976` | `336.015` | `3.4827` (mix) | `35.99` | `0` |
| `SD` (accented) | `184.702 / 335.976` | `186.033 / 337.374` | `6.1703` (mix) | `35.45` | `0` |
| `LT` (Low Tom) | `102.824` | `102.914` | `2.9068` | `74.73` | `0` |
| `HT` (High Tom) | `170.325` | `170.184` | `3.6759` | `44.41` | `0` |

### 3.3 6-Oscillator `HD14584B` Schmitt-Trigger Bank & Metallic Voices (`CY`, `CH`, `OH`)

| Oscillator | Nominal `f` (Hz) | Measured `f` (Hz) | `R` (kΩ) for `C = 10 nF` |
|---|---|---|---|
| Osc 1 | `245.0` | `244.995` | `416.88` |
| Osc 2 | `306.0` | `306.004` | `333.77` |
| Osc 3 | `365.0` | `364.997` | `279.82` |
| Osc 4 | `415.0` | `415.005` | `246.11` |
| Osc 5 | `437.0` | `436.995` | `233.72` |
| Osc 6 | `619.0` | `619.007` | `165.00` |

- **Cymbal (`CY`):** Peak `1.5749 V`, `-20 dB` decay `293.47 ms`, all finite.
- **Closed Hi-Hat (`CH`):** Peak `0.8132 V`, `-20 dB` decay `49.53 ms`, all finite.
- **Open Hi-Hat (`OH`):** Peak `1.0182 V`, `-20 dB` decay `309.73 ms`, all finite.
- **Hardware `CH` Choking `OH` (CH triggered at `60 ms`):** Tail RMS (`100–200 ms`) drops from `0.07390 V` (free OH) to `0.000003 V` (choked) → **`-88.81 dB` attenuation**.

---

## 4. Open Items & Unresolved Assumptions

1. **Physical TR-606 captures (`unverified`):** Specimen recordings of all 7 voices (unaccented & accented) plus CH-chokes-OH timing remain `unverified` pending bench capture.
2. **Blood Cross-Check:** `instruments/tr606.blood` and `instruments/tr606_circuit_tests.blood` cross-check exact BD/SD/LT/HT Bridged-T frequencies, 6 Schmitt-trigger oscillator frequencies, decay times, accent response, and CH-chokes-OH attenuation against this offline reference.
