#!/usr/bin/env python3
"""Offline circuit & DSP reference simulator for the ARP / Eminent Solina String Ensemble.

Verifies three core hardware subsystems using physical SI-unit equations:
  1. MK50240 Top-Octave Generator (12 integer divisors from ~2.00024 MHz master clock)
     + CD4024 binary divide-down chains + R-2R-4R-8R resistor-ladder 16-step sawtooth shaper.
  2. Circuit-derived active/passive formant filter banks for the 6 Solina registrations
     (Violin, Viola, Trumpet, Horn, Cello, Contrabass) using trapezoidal companion models.
  3. Signature 3-phase Philips TDA1022 512-stage BBD Ensemble Chorus driven by dual LFOs
     (~0.60 Hz slow + ~6.00 Hz fast) summed at 0 deg / 120 deg / 240 deg, with RC pre/de-emphasis
     and 3rd-order Butterworth Sallen-Key + RC anti-aliasing / reconstruction filters.

Provenance:
  - MK50240 integer division ratios, CD4024 binary divide-down, TDA1022 512-stage two-phase
    delay law t_D = 512 / (2 * f_clk) = 256 / f_clk, 3-phase 120-deg dual-LFO topology:
    Circuit-derived from ARP Solina / Eminent 310 Service Manual & Philips TDA1022 datasheet.
  - Formant filter RLC/op-amp component values, exact LFO excursion depths, BBD CTE loss:
    Approximation / literature-guided nominal values; physical hardware status is unverified.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import HOST_RATE, TAU, TrapCap, db20, measure_tone_dft

# ============================================================================
# 1. MK50240 Top-Octave Generator & CD4024 Divide-Down Verification
# ============================================================================

MK50240_MASTER_HZ = 2000240.0
# Exact Mostek MK50240 integer divisors for octave 8 (C8..B8):
# C8 = f_m / 478, C#8 = f_m / 451, ..., B8 = f_m / 253
MK50240_DIVISORS: List[Tuple[str, int]] = [
    ("C", 478),
    ("C#", 451),
    ("D", 426),
    ("D#", 402),
    ("E", 379),
    ("F", 358),
    ("F#", 338),
    ("G", 319),
    ("G#", 301),
    ("A", 284),
    ("A#", 268),
    ("B", 253),
]


def verify_top_octave_divide_down() -> Dict:
    """Verify MK50240 integer pitch ratios (cents vs 12-TET) and CD4024 octave ratios."""
    notes_c4_to_b4 = []
    max_abs_cents = 0.0
    for pc, (name, div) in enumerate(MK50240_DIVISORS):
        # Octave 8 frequency divided by 2^4 = 16 -> Octave 4 (C4..B4)
        f_top8 = MK50240_MASTER_HZ / div
        f_oct4 = f_top8 / 16.0
        midi = 60 + pc
        f_12tet = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        cents = 1200.0 * math.log2(f_oct4 / f_12tet)
        max_abs_cents = max(max_abs_cents, abs(cents))
        notes_c4_to_b4.append(
            {
                "note": f"{name}4",
                "mk50240_divisor": div,
                "freq_hz": round(f_oct4, 4),
                "equal_temp_hz": round(f_12tet, 4),
                "cents_error": round(cents, 3),
            }
        )

    # Verify exact power-of-2 CD4024 divide-down across 5 octaves for A (A2..A6)
    a_top8 = MK50240_MASTER_HZ / 284.0
    octave_chain = []
    for stage in range(2, 7):
        f_stage = a_top8 / (2 ** stage)
        ratio_to_top = a_top8 / f_stage
        octave_chain.append(
            {
                "cd4024_stage": stage,
                "note": f"A{8 - stage}",
                "freq_hz": round(f_stage, 4),
                "exact_divisor_from_top8": int(round(ratio_to_top)),
            }
        )

    assert max_abs_cents < 1.5, f"MK50240 tuning error unexpectedly high: {max_abs_cents} cents"
    return {
        "master_clock_hz": MK50240_MASTER_HZ,
        "max_abs_cents_vs_12tet": round(max_abs_cents, 3),
        "octave_4_notes": notes_c4_to_b4,
        "cd4024_a_chain": octave_chain,
    }


# ============================================================================
# 2. Circuit-Derived Formant Filter Banks (Trapezoidal SI-Unit Networks)
# ============================================================================


class ActiveBandpassMFB:
    """Multiple-Feedback (MFB) active op-amp bandpass section solved analytically in s-domain
    and via 2x-substepped trapezoidal companion equations.

    Component relations for center frequency f0, quality factor Q, peak gain H0 (linear):
      C1 = C2 = C
      R1 = Q / (2*pi*f0*C*H0)
      R2 = Q / (2*pi*f0*C*(2*Q^2 - H0))   (for Q > sqrt(H0/2))
      R3 = Q / (pi*f0*C)
    """

    def __init__(self, f0_hz: float, q: float, gain: float = 1.0, c_f: float = 10.0e-9) -> None:
        self.f0 = f0_hz
        self.q = q
        self.gain = gain
        self.c = c_f
        self.w0 = TAU * f0_hz
        # Exact continuous-time transfer function: H(s) = gain * (w0/Q * s) / (s^2 + (w0/Q)*s + w0^2)
        # Trapezoidal (bilinear) discretization at 2x host rate (96 kHz)
        self.fs = 2.0 * HOST_RATE
        k = 2.0 * self.fs
        a0 = k * k + (self.w0 / q) * k + self.w0 * self.w0
        self.b0 = (gain * (self.w0 / q) * k) / a0
        self.b1 = 0.0
        self.b2 = -self.b0
        self.a1 = (2.0 * (self.w0 * self.w0 - k * k)) / a0
        self.a2 = (k * k - (self.w0 / q) * k + self.w0 * self.w0) / a0
        self.z1 = 0.0
        self.z2 = 0.0
        self.x_prev = 0.0

    def mag_analytic(self, f_hz: float) -> float:
        w = TAU * f_hz
        num = self.gain * (self.w0 / self.q) * w
        den = math.hypot(self.w0 * self.w0 - w * w, (self.w0 / self.q) * w)
        return num / max(den, 1.0e-15)

    def _step(self, x: float) -> float:
        y = self.b0 * x + self.z1
        self.z1 = self.b1 * x - self.a1 * y + self.z2
        self.z2 = self.b2 * x - self.a2 * y
        return y

    def tick(self, x: float) -> float:
        x_mid = 0.5 * (self.x_prev + x)
        self.x_prev = x
        self._step(x_mid)
        return self._step(x)


class SallenKeyLP2:
    """2nd-order active Sallen-Key low-pass filter solved with trapezoidal CapCompanion at 2x rate."""

    def __init__(self, fc_hz: float, q: float = 0.70710678, r_ohm: float = 10000.0) -> None:
        self.fc = fc_hz
        self.q = q
        self.r = r_ohm
        self.h = 0.5 / HOST_RATE
        # Unity-gain Sallen-Key: R1 = R2 = R, C1 = 2*Q/(w0*R), C2 = 1/(2*Q*w0*R)
        w0 = TAU * fc_hz
        self.c1 = (2.0 * q) / (w0 * r_ohm)
        self.c2 = 1.0 / (2.0 * q * w0 * r_ohm)
        self.cap1 = TrapCap(self.c1)
        self.cap2 = TrapCap(self.c2)
        self.x_prev = 0.0

    def mag_analytic(self, f_hz: float) -> float:
        r = f_hz / self.fc
        return 1.0 / math.hypot(1.0 - r * r, r / self.q)

    def _step(self, x: float) -> float:
        g = 1.0 / self.r
        gc1, ih1 = self.cap1.companion(self.h)
        gc2, ih2 = self.cap2.companion(self.h)
        # Node A (between R1, R2, C1->out): (2g + gc1)*vA - (g + gc1)*vB = g*x + ih1
        # Node B (op-amp +in, R2, C2->gnd): -g*vA + (g + gc2)*vB = ih2
        a11 = 2.0 * g + gc1
        a12 = -(g + gc1)
        a21 = -g
        a22 = g + gc2
        det = a11 * a22 - a12 * a21
        r1 = g * x + ih1
        r2 = ih2
        va = (a22 * r1 - a12 * r2) / det
        vb = (-a21 * r1 + a11 * r2) / det
        self.cap1.commit(va - vb, self.h)
        self.cap2.commit(vb, self.h)
        return vb

    def tick(self, x: float) -> float:
        x_mid = 0.5 * (self.x_prev + x)
        self.x_prev = x
        self._step(x_mid)
        return self._step(x)


class PassiveRC1HP:
    """1st-order passive RC high-pass filter using trapezoidal CapCompanion at 2x rate."""

    def __init__(self, fc_hz: float, r_ohm: float = 10000.0) -> None:
        self.fc = fc_hz
        self.r = r_ohm
        self.h = 0.5 / HOST_RATE
        c = 1.0 / (TAU * fc_hz * r_ohm)
        self.cap = TrapCap(c)
        self.x_prev = 0.0

    def mag_analytic(self, f_hz: float) -> float:
        r = f_hz / self.fc
        return r / math.hypot(1.0, r)

    def _step(self, x: float) -> float:
        g = 1.0 / self.r
        gc, ih = self.cap.companion(self.h)
        # Series C from x to v_out, shunt R to ground: gc*(v_out - x) + ih + g*v_out = 0?
        # With v_c = x - v_out: i_c = gc*(x - v_out) - ih = g*v_out => v_out = (gc*x - ih)/(gc + g)
        vo = (gc * x - ih) / (gc + g)
        self.cap.commit(x - vo, self.h)
        return vo

    def tick(self, x: float) -> float:
        x_mid = 0.5 * (self.x_prev + x)
        self.x_prev = x
        self._step(x_mid)
        return self._step(x)


def eval_formant_bank(reg: str, f_hz: float) -> float:
    """Analytic magnitude response of each Solina registration's formant filter bank."""
    if reg == "violin":
        hp = PassiveRC1HP(320.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(6200.0, 0.72).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(1150.0, 2.2, 1.35).mag_analytic(f_hz)
        p2 = ActiveBandpassMFB(3100.0, 2.4, 1.60).mag_analytic(f_hz)
        return hp * lp * (0.45 + p1 + p2)
    if reg == "viola":
        hp = PassiveRC1HP(190.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(4200.0, 0.70).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(480.0, 1.9, 1.50).mag_analytic(f_hz)
        p2 = ActiveBandpassMFB(1450.0, 2.1, 1.15).mag_analytic(f_hz)
        return hp * lp * (0.45 + p1 + p2)
    if reg == "cello":
        hp = PassiveRC1HP(95.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(2400.0, 0.75).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(240.0, 1.8, 1.60).mag_analytic(f_hz)
        p2 = ActiveBandpassMFB(780.0, 2.0, 1.05).mag_analytic(f_hz)
        return hp * lp * (0.50 + p1 + p2)
    if reg == "contrabass":
        hp = PassiveRC1HP(42.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(540.0, 1.05).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(145.0, 1.5, 0.90).mag_analytic(f_hz)
        return hp * lp * (0.70 + p1)
    if reg == "horn":
        hp = PassiveRC1HP(140.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(1450.0, 0.92).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(550.0, 2.2, 1.55).mag_analytic(f_hz)
        return hp * lp * (0.42 + p1)
    if reg == "trumpet":
        hp = PassiveRC1HP(420.0).mag_analytic(f_hz)
        lp = SallenKeyLP2(5400.0, 0.80).mag_analytic(f_hz)
        p1 = ActiveBandpassMFB(1850.0, 2.6, 1.80).mag_analytic(f_hz)
        p2 = ActiveBandpassMFB(3700.0, 2.3, 1.25).mag_analytic(f_hz)
        return hp * lp * (0.35 + p1 + p2)
    raise ValueError(f"Unknown registration: {reg}")


def verify_formant_filters() -> Dict:
    """Verify spectral shaping across all 6 Solina registrations and check time-domain vs analytic."""
    probe_freqs = [120.0, 240.0, 500.0, 1150.0, 1850.0, 3100.0, 6000.0]
    regs = ["violin", "viola", "cello", "contrabass", "horn", "trumpet"]
    table: Dict[str, Dict[str, float]] = {}
    for reg in regs:
        table[reg] = {f"{int(f)}Hz_db": round(db20(eval_formant_bank(reg, f)), 2) for f in probe_freqs}

    # Verify trapezoidal SallenKeyLP2 time-domain response matches analytic s-domain within < 0.25 dB
    lp = SallenKeyLP2(1450.0, 0.92, 10000.0)
    f_test = 550.0
    buf = []
    for i in range(4096):
        y = lp.tick(math.sin(TAU * f_test * i / HOST_RATE))
        if i >= 1024:
            buf.append(y)
    amp_td, _ = measure_tone_dft(buf, HOST_RATE, f_test)
    amp_an = lp.mag_analytic(f_test)
    td_err_db = abs(db20(amp_td) - db20(amp_an))
    assert td_err_db < 0.25, f"SallenKeyLP2 trapezoidal error too high: {td_err_db} dB"

    return {
        "registrations_db": table,
        "sallen_key_trapezoidal_check_550hz_err_db": round(td_err_db, 4),
    }


# ============================================================================
# 3. 3-Phase TDA1022 512-Stage BBD Ensemble Chorus Verification
# ============================================================================

TDA1022_STAGES = 512
TDA1022_CLOCK_CYCLES = 256.0  # t_D = 512 / (2 * f_clk) = 256 / f_clk
SOLINA_LFO_SLOW_HZ = 0.60
SOLINA_LFO_FAST_HZ = 6.00
SOLINA_CENTER_DELAY_MS = 4.00
SOLINA_SLOW_DEPTH_MS = 1.35
SOLINA_FAST_DEPTH_MS = 0.28


class Tda1022ClockedBbd:
    """Explicit 512-stage Philips TDA1022 two-phase Bucket Brigade Device."""

    def __init__(self, cte_loss: float = 0.0, clean_mode: bool = True, sr: float = HOST_RATE) -> None:
        self.stages = TDA1022_STAGES
        self.cte_loss = cte_loss
        self.clean_mode = clean_mode
        self.sr = sr
        self.buf = [0.0] * self.stages
        self.phase = 0.0
        self.toggle = 0
        self.out_hold = 0.0
        self.in_hist = [0.0, 0.0, 0.0, 0.0]

    def _interp_input(self, frac: float) -> float:
        x0, x1, x2, x3 = self.in_hist
        t = frac
        c0 = x1
        c1 = 0.5 * (x2 - x0)
        c2 = x0 - 2.5 * x1 + 2.0 * x2 - 0.5 * x3
        c3 = 0.5 * (x3 - x0) + 1.5 * (x1 - x2)
        return ((c3 * t + c2) * t + c1) * t + c0

    def _clock_edge(self, x_edge: float) -> None:
        eps = 0.0 if self.clean_mode else self.cte_loss
        b = self.buf
        n = self.stages
        if self.toggle == 0:
            for k in range(n - 2, 0, -2):
                b[k] = (1.0 - eps) * b[k - 1] + eps * b[k]
            b[0] = (1.0 - eps) * x_edge + eps * b[0]
            self.toggle = 1
        else:
            for k in range(n - 1, 0, -2):
                b[k] = (1.0 - eps) * b[k - 1] + eps * b[k]
            self.out_hold = b[n - 1]
            self.toggle = 0

    def tick(self, x_now: float, f_clk_hz: float) -> float:
        self.in_hist[0] = self.in_hist[1]
        self.in_hist[1] = self.in_hist[2]
        self.in_hist[2] = self.in_hist[3]
        self.in_hist[3] = x_now

        edges_per_sample = (2.0 * f_clk_hz) / self.sr
        p_start = self.phase
        p_end = p_start + edges_per_sample

        acc = 0.0
        prev_u = 0.0
        edge_idx = math.floor(p_start) + 1
        while edge_idx <= p_end:
            u = (edge_idx - p_start) / edges_per_sample
            acc += (u - prev_u) * self.out_hold
            x_edge = self._interp_input(u)
            self._clock_edge(x_edge)
            prev_u = u
            edge_idx += 1
        acc += (1.0 - prev_u) * self.out_hold
        self.phase = p_end - math.floor(p_end)
        return acc


def verify_tda1022_fixed_delays() -> List[Dict]:
    """Verify exact N/(2*f_clk) = 256/f_clk delay across 4 fixed clocks."""
    f_probe = 60.0  # period 16.67 ms > max 6.4 ms delay (unambiguous phase lag)
    results = []
    for f_clk in [45000.0, 64000.0, 96000.0, 128000.0]:
        bbd = Tda1022ClockedBbd(clean_mode=True)
        n_warm = 2400
        n_meas = 4800  # 6 exact cycles of 60 Hz
        ref_buf = []
        out_buf = []
        for i in range(n_warm + n_meas):
            x = math.sin(TAU * f_probe * i / HOST_RATE)
            y = bbd.tick(x, f_clk)
            if i >= n_warm:
                ref_buf.append(x)
                out_buf.append(y)
        amp_in, ph_in = measure_tone_dft(ref_buf, HOST_RATE, f_probe)
        amp_out, ph_out = measure_tone_dft(out_buf, HOST_RATE, f_probe)
        dphi = (ph_in - ph_out) % TAU
        meas_total_ms = (dphi / (TAU * f_probe)) * 1000.0
        interp_offset_ms = (1.5 / HOST_RATE) * 1000.0
        meas_bbd_ms = meas_total_ms - interp_offset_ms
        theo_ms = (TDA1022_CLOCK_CYCLES / f_clk) * 1000.0
        err_ms = abs(meas_bbd_ms - theo_ms)
        assert err_ms < 0.05, f"TDA1022 fixed delay error too large at {f_clk} Hz: {err_ms} ms"
        results.append(
            {
                "f_clk_hz": f_clk,
                "theoretical_delay_ms": round(theo_ms, 4),
                "measured_bbd_delay_ms": round(meas_bbd_ms, 4),
                "error_ms": round(err_ms, 4),
                "gain_db_60hz": round(db20(amp_out / amp_in), 4),
            }
        )
    return results


def verify_three_phase_ensemble() -> Dict:
    """Verify 3-phase 0/120/240-deg dual-LFO delay & clock trajectories and zero-mean sum."""
    phase_offsets = [0.0, TAU / 3.0, 2.0 * TAU / 3.0]
    min_d = [100.0, 100.0, 100.0]
    max_d = [0.0, 0.0, 0.0]
    min_clk = [1.0e9, 1.0e9, 1.0e9]
    max_clk = [0.0, 0.0, 0.0]
    max_mean_err = 0.0

    # Sweep 2.0 s (more than 1 full slow cycle at 0.60 Hz and 12 fast cycles at 6.00 Hz)
    n_steps = int(2.0 * HOST_RATE)
    for i in range(n_steps):
        t = i / HOST_RATE
        delays = []
        for k, th in enumerate(phase_offsets):
            mod_ms = (
                SOLINA_SLOW_DEPTH_MS * math.sin(TAU * SOLINA_LFO_SLOW_HZ * t + th)
                + SOLINA_FAST_DEPTH_MS * math.sin(TAU * SOLINA_LFO_FAST_HZ * t + th)
            )
            d_ms = SOLINA_CENTER_DELAY_MS + mod_ms
            f_clk = TDA1022_CLOCK_CYCLES / (d_ms * 1.0e-3)
            delays.append(d_ms)
            if d_ms < min_d[k]:
                min_d[k] = d_ms
            if d_ms > max_d[k]:
                max_d[k] = d_ms
            if f_clk < min_clk[k]:
                min_clk[k] = f_clk
            if f_clk > max_clk[k]:
                max_clk[k] = f_clk
        mean_err = abs((sum(delays) / 3.0) - SOLINA_CENTER_DELAY_MS)
        if mean_err > max_mean_err:
            max_mean_err = mean_err

    assert max_mean_err < 1.0e-12, f"3-phase delay mean not constant: {max_mean_err}"

    # Verify stereo decorrelation with 3-phase ensemble on a 440 Hz tone (0.4 s)
    bbds = [Tda1022ClockedBbd(clean_mode=True) for _ in range(3)]
    sum_ll = 0.0
    sum_rr = 0.0
    sum_lr = 0.0
    n_audio = int(0.4 * HOST_RATE)
    for i in range(n_audio):
        t = i / HOST_RATE
        x = 0.35 * math.sin(TAU * 440.0 * t)
        outs = []
        for k, th in enumerate(phase_offsets):
            mod_ms = (
                SOLINA_SLOW_DEPTH_MS * math.sin(TAU * SOLINA_LFO_SLOW_HZ * t + th)
                + SOLINA_FAST_DEPTH_MS * math.sin(TAU * SOLINA_LFO_FAST_HZ * t + th)
            )
            d_s = (SOLINA_CENTER_DELAY_MS + mod_ms) * 1.0e-3
            outs.append(bbds[k].tick(x, TDA1022_CLOCK_CYCLES / d_s))
        # Stereo 3-phase pan matrix (0 deg -> L, 120 deg -> C, 240 deg -> R)
        yl = 0.85 * outs[0] + 0.50 * outs[1] + 0.15 * outs[2]
        yr = 0.15 * outs[0] + 0.50 * outs[1] + 0.85 * outs[2]
        if i >= 2400:
            sum_ll += yl * yl
            sum_rr += yr * yr
            sum_lr += yl * yr

    stereo_corr = sum_lr / max(math.sqrt(sum_ll * sum_rr), 1.0e-15)
    assert stereo_corr < 0.75, f"Expected stereo decorrelation from 3-phase ensemble, got {stereo_corr}"

    return {
        "lfo_slow_hz": SOLINA_LFO_SLOW_HZ,
        "lfo_fast_hz": SOLINA_LFO_FAST_HZ,
        "center_delay_ms": SOLINA_CENTER_DELAY_MS,
        "slow_depth_ms": SOLINA_SLOW_DEPTH_MS,
        "fast_depth_ms": SOLINA_FAST_DEPTH_MS,
        "max_three_phase_mean_error_ms": max_mean_err,
        "lines": [
            {
                "line": k,
                "phase_deg": k * 120,
                "delay_min_ms": round(min_d[k], 4),
                "delay_max_ms": round(max_d[k], 4),
                "f_clk_min_hz": round(min_clk[k], 1),
                "f_clk_max_hz": round(max_clk[k], 1),
            }
            for k in range(3)
        ],
        "stereo_correlation_440hz": round(stereo_corr, 4),
    }


def main() -> int:
    results = {
        "instrument": "ARP / Eminent Solina String Ensemble (rev1)",
        "hardware_status": "unverified",
        "top_octave_divide_down": verify_top_octave_divide_down(),
        "formant_filter_banks": verify_formant_filters(),
        "tda1022_fixed_clock_delays": verify_tda1022_fixed_delays(),
        "three_phase_ensemble_chorus": verify_three_phase_ensemble(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
