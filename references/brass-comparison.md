# Brass Exploration: Retake Physical Brass vs. `blood-sound` Studio Brass

Summary of the brass A/B evaluation and hybrid physical-modeling experiment comparing Retake's native CHIMERAX brass (`physical/brass.blood`, `physical/brass_bell.blood`) against `anomalyco/blood-sound`'s corpus-fitted studio brass (`pkg/sounds`, H+N+T v4/v5), conducted in session `911dcb6a-c84b-4722-9dcb-41186119157a`.

---

## 1. Test Setup

- **Piece:** One 20-second, 4-part Brass Quartet in B♭ major:
  1. Solo Trumpet (`0.2–5.3 s`)
  2. Solo French Horn (`5.6–10.2 s`)
  3. Trombone + Tuba (`10.4–14.6 s`)
  4. Full 4-Part Brass Quartet finale (`14.8–19.8 s`)
- **Render conditions:** Dry, 48 kHz / 24-bit, identical stage panning, loudness-matched to **−18.0 LUFS**, evaluated via a lockstep A/B/C comparison player and residual spectrogram diff sheets.

---

## 2. Baseline A/B: Retake vs. `blood-sound`

| Metric | Take A · Retake CHIMERAX Brass *(96 kHz lip-valve + bore impedance)* | Take B · `blood-sound` Studio Brass *(H+N+T v4/v5 fitted horns)* |
|---|---:|---:|
| **4-Part Render Time** | 1073 ms (**18.6× RT**) | 772 ms (**25.9× RT**) |
| **LUFS / True Peak** | −18.1 / −1.0 dBTP | −18.0 / −1.5 dBTP |
| **Dynamic Range (LRA)** | 8.6 LU | **11.4 LU** |
| **Crest Factor** | 20.0 dB | 20.3 dB |
| **Sub / Low / Mid / High (dB)** | −36.4 / −28.9 / −21.8 / **−60.1** | −40.0 / −29.5 / −22.7 / **−47.4** |
| **Clicks** | 0 | 0 |
| **Spectral distance (`erb_l1` / `oct_l1`)** | 6.84 / 6.26 dB vs. `blood-sound` | — |

### Per-Section Baseline Breakdown (`Retake` vs. `blood-sound`)

| Section | Spectral Centroid | Bright (`> 2 kHz`) | Warmth (`< 250 Hz`) | Crest |
|---|---:|---:|---:|---:|
| **Solo Trumpet** (`0.2–5.3 s`) | 1360 vs **2097 Hz** | −14.8 vs **−7.9 dB** | −66.1 vs −66.8 dB | 12.2 vs **15.6 dB** |
| **Solo French Horn** (`5.6–10.2 s`) | 609 vs **726 Hz** | −46.0 vs **−26.9 dB** | **−13.4** vs −16.7 dB | 11.2 vs **15.5 dB** |
| **Trombone + Tuba** (`10.4–14.6 s`) | 529 vs **707 Hz** | −38.6 vs **−31.1 dB** | −4.8 vs −3.8 dB | 13.4 vs 13.8 dB |
| **Full Brass Quartet** (`14.8–19.8 s`) | 788 vs **1191 Hz** | −20.4 vs **−13.6 dB** | −7.0 vs −7.5 dB | 16.2 vs 16.2 dB |

### Baseline Observations
- **Identical body (`60 Hz – 2 kHz`):** Both engines sat within `±0.9 dB` across five low/mid octaves.
- **Massive upper-register split (`> 2 kHz`):** `blood-sound` had `+6.5 dB` (`2–4 kHz`), `+13.5 dB` (`4–8 kHz`), `+17.3 dB` (`8–12 kHz`), and `+16.3 dB` (`12–18 kHz`) more energy, preserving brassy *cuivrage* and breath air up to 10–15 kHz.
- **Playing feel vs. recorded realism:** Retake's coupled lip-valve had better lip response and attack feel; `blood-sound` sounded more like real recorded brass musicians with wider `mp → ff` dynamic expression.

---

## 3. The Hybrid Experiment ("Take C")

The goal was to keep Retake's 96 kHz coupled lip-valve, 12–14-mode bore impedance, and valve/slide legato (`brass_connect`), while upgrading `brass_bell.blood` and dynamics to match `blood-sound`'s recorded timbre and brightness. All work was done in a scratch bench without modifying tracked `physical/` files.

### Iteration 1: Initial Hybrid (Cuivrage, Dynamic Curve, Breath Air, Vibrato)
- **Changes:** Scaled Burgers shock transit (`s.travel`), added mild asymmetric crest steepening (`cuivre`), dynamically opened `ceiling`/`skirt` bell low-passes, widened velocity scaling (`v^1.55`, `LRA 8.6 → 10.2 LU`), added bandpass embouchure breath air modulated by `flow.abs()`, damped valve clicks, and subtle delayed vibrato.
- **Metrics:** Cut spectral distance from `6.84 / 6.26 dB` down to `2.38 / 2.07 dB` (`erb_l1` / `oct_l1`) at `20.6× RT` with `0` clicks.
- **Listening result (mixed):**
  - Solo Trumpet staccato fanfare and `ff` climax opened up with real punch.
  - French Horn got **worse**—asymmetric waveshaping and presence lift made it sound nasal, buzzy, and synthy.
  - Trombone & Tuba still read as a physical-modeling synth with static/raspy sustain and slightly detached breath hiss.

### Iteration 2: French Horn Bell Deconvolution & Re-Voicing
- **Root cause found:** Deconvolving Retake's bell filter (whose `Svf` runs at 96 kHz with 48 kHz coefficients, doubling nominal cutoffs) uncovered two structural issues in Retake's French horn:
  1. **Reedy `H3 ≥ H2` imbalance:** In the raw bore, `H2` sat ~`-11 dB` below `H1` while `H3` was `-10.5 dB`. Retake's fixed 572–714 Hz HPF + 900 Hz peak pushed `H3` `+9` to `+18 dB` hotter than a real orchestral French horn (`blood-sound` TinySOL fit), where `H1`/`H2` form the warm core and `H3` steps down cleanly.
  2. **No register tracking + 4-pole brickwall above 1.6 kHz:** Unlike trumpet, trombone, and tuba, Retake's French horn ignored note pitch `hz` in its bell filters, and cascaded `ceiling` + `skirt` low-passes dropped `2.5–8 kHz` to `-65 / -92 dB`.
- **Changes:** Removed synthetic waveshaping/buzz, added a register-coupled horn bell contour (`reg = (hz / 250)^0.70`, gentle `Q ≤ 1.65`) tracking the `H1+H2` core while damping nasal `H3`, added quadratic dynamic cutoff bloom + effort-squared lip-jet sheen, widened velocity curve (`vel^1.65`), and softened rotary-valve click (`0.18`).
- **Result:** `H1/H2/H3` matched `blood-sound` within `0.1–1.9 dB` (down from `+9` to `+16 dB` excess `H3`). The French horn sounded warm and genuinely orchestral while retaining Retake's lip-valve responsiveness.

### Iteration 3: Full-Quartet Brightness Match (Failed & Reverted)
- **Goal:** Match `blood-sound`'s overall brightness across all four instruments (`> 2 kHz`).
- **Changes:**
  1. Loosened the pre-Burgers incident-line low-pass (`line_alpha 0.3422 → 0.78`) and shock slew limit (`0.85 → 0.92`).
  2. Opened `ceiling` + `skirt` bell cutoffs to `13.5–17.5 kHz`.
  3. Lifted trumpet's `250–500 Hz` buildup and pushed the `s.presence` high-shelf (`+7` to `+15 dB` above `3–5 kHz`).
- **Metrics:** Looked great on paper (`erb_l1 = 2.18 dB`, `oct_l1 = 2.00 dB`, `lo/mid/hi` within `0.4–0.8 dB` of `blood-sound`, Trumpet centroid `2110` vs `2097 Hz`, Horn `731` vs `726 Hz`).
- **Listening result:** **Sounded horrible.** Immediately reverted, and the hybrid brass experiment was scrapped.

---

## 4. What Was Good

1. **Retake's coupled lip-valve physics:** The 96 kHz self-oscillating lip-valve + modal bore impedance + `brass_connect` valve/slide legato delivered noticeably better physical attack, lip settling, and playing response than `blood-sound`'s `WindMode.LipReed` (which is a phase-driven skewed sine + `tanh` shaper).
2. **Low-end body:** Retake's physical solver produced warmer French horn `< 250 Hz` body and `+5.8 dB` deeper tuba sub-bass (`20–60 Hz`).
3. **French horn bell diagnosis:** Identifying the `H3 ≥ H2` imbalance and missing pitch-register tracking in Retake's French horn bell was a genuine acoustic finding that dramatically improved the horn's orchestral realism when fixed with linear register-tracked filtering.
4. **Zero-click stability & speed:** Both engines ran cleanly (`0` clicks) at ~19–26× realtime.

---

## 5. Why It Failed

1. **Spectral matching ≠ perceptual realism:** Matching octave-band energy (`erb_l1 = 2.18 dB`, `oct_l1 = 2.00 dB`) fooled the metrics, but high-frequency energy from a physical lip-valve/Burgers solver is **not** acoustically equivalent to corpus-fitted recorded upper harmonics.
2. **Amplified solver grit & aliasing:** Loosening the pre-Burgers low-pass (`line_alpha 0.34 → 0.78`), raising the shock slew limit (`0.85 → 0.92`), and boosting `s.presence` by `+7` to `+15 dB` above `3–5 kHz` exposed and amplified high-frequency lip-valve chatter and Burgers shock-front grit/aliasing instead of producing clean, airy brass *cuivrage*.
3. **Synthetic waveshaping & noise read as "synthy":** Earlier attempts to bridge the `> 2 kHz` gap with asymmetric waveshaping (`cuivre`) and post-bell bandpass breath noise made the French horn nasal/buzzy and made the trombone/tuba sound like a raspy synth with detached hiss.
4. **Static sustains vs. organic formants:** Even when attacks felt great, sustained notes from the pure ODE solver sounded more static than `blood-sound`'s corpus-fitted H+N+T harmonic movement and real instrument body formants.

---

## 6. Final Outcome

- **Experiment scrapped:** All temporary brass comparison artifacts (`build/brass-comparison/`, scratch scripts, scores, stems) were removed, and `physical/` remained untouched.
- **Architectural decision:** Instead of trying to force Retake's physical brass solver to mimic `blood-sound`'s recorded timbre, `blood-sound` (`pkg/sounds`) was added directly to Retake as a default locked dependency, paired with instrument-selection guidance so each engine is used where it excels (Retake's physical models for responsive live-feel / warm low-end / expressive lip-valve; `blood-sound` for bright, studio-recorded orchestral and jazz brass).
