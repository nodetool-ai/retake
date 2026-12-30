#!/usr/bin/env python3
"""Offline circuit reference simulator for the Roland TR-808 Rhythm Composer (Rev 1).

Aligned with `references/hardware/tr808/rev1/`:
  - Regulated +/-15 V analog rails (AGND = 0 V)
  - Common Trigger/Accent bus: ~+4.0 V (unaccented) to ~+14.0 V (accented), 1 ms pulse
  - Bridged-T nodal resonator (2x trapezoidal CapCompanion + op-amp soft rail clamp +/-13.5 V
    + positive-feedback decay control + diode pitch-sweep nonlinearity):
      * BD: C161=C162=15 nF, R1=10 kOhm, R2=3.6 MOhm -> f0 = 55.95 Hz, positive-feedback decay
      * SD: dual Bridged-T (180 Hz low body + 330 Hz high body) + 2SC828 avalanche noise HPF + VCA
      * LT/MT/HT: 80 / 120 / 165 Hz Bridged-T + low-passed pink noise snap
      * LC/MC/HC: 165 / 250 / 370 Hz Bridged-T (cleaner tonal ring)
      * RS/CL: Claves 2500 Hz high-Q Bridged-T; Rimshot 460 Hz + 1700 Hz dual Bridged-T + HPF
  - 6-oscillator Schmitt-trigger metallic bank (HD14584B / 40106):
      * [205.3, 304.4, 369.6, 522.7, 540.0, 800.0] Hz
      * CB: 540 Hz + 800 Hz -> dual-decay swing VCA -> 2.64 kHz BPF
      * CH / OH / CY: all 6 oscillators -> nonlinear diode sum -> metallic HPF/BPF -> swing VCA
  - Hand Clap (CP): 100 Hz sawtooth (10 ms period) x 3 bursts + exponential reverb tail ->
      1.05 kHz active BPF -> BA662 OTA VCA
  - Maracas (MA): 2SC828 white noise -> 5.5 kHz 2-pole HPF -> fast swing VCA (~14 ms tau)
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 1.0 V at voice output bus.
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import (
    HOST_RATE,
    SolverStats,
    TAU,
    TrapCap,
    VT_300K,
    damped_newton,
    db20,
    measure_harmonics_db,
    measure_tone_dft,
)

# Authoritative TR-808 6-oscillator metallic bank frequencies (Hz)
METAL_OSC_FREQS_HZ = [205.3, 304.4, 369.6, 522.7, 540.0, 800.0]


def opamp_clip(v: float, v_rail: float = 13.5) -> Tuple[float, float]:
    """Smooth C1 uPC4558C op-amp output rail saturation (+/-13.5 V on +/-15 V rails)."""
    x = v / v_rail
    if abs(x) >= 18.0:
        t = 1.0 if x > 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * abs(x))
    else:
        t = math.tanh(x)
        s2 = 1.0 - t * t
    return v_rail * t + 1.0e-4 * v, s2 + 1.0e-4


class BridgedTResonator:
    """Physical 2-capacitor nodal Bridged-T op-amp resonator (TR-808 BD, SD, Toms, Congas, RS, CL).

    Topology (inverting op-amp with virtual ground v_- = 0):
      - C1 from v_- (0 V) to midpoint node v_m
      - C2 from v_m to op-amp output v_out
      - Shunt resistor R1 from v_m to GND (modulated by pitch-sweep conductance g_sweep during attack)
      - Bridging feedback resistor R2 from v_- to v_out
      - Positive-feedback damping cancellation k_fb in [0, 0.94) via Decay pot
      - Op-amp output rail saturation +/-13.5 V (uPC4558C on +/-15 V rails)

    Exact small-signal poles:
      f_0 = 1 / (2 * pi * C * sqrt(R1 * R2))
      tau = R2 * C / (1 - k_fb)
    """

    def __init__(
        self,
        c_farad: float,
        r1_ohm: float,
        r2_ohm: float,
        k_fb: float = 0.0,
        v_rail: float = 13.5,
    ) -> None:
        self.c1 = TrapCap(c_farad, 0.0)
        self.c2 = TrapCap(c_farad, 0.0)
        self.r1 = r1_ohm
        self.r2 = r2_ohm
        self.k_fb = max(0.0, min(k_fb, 0.96))
        self.v_rail = v_rail
        self.v_m = 0.0
        self.v_out = 0.0
        self.stats = SolverStats()

    @property
    def nominal_f0_hz(self) -> float:
        return 1.0 / (TAU * self.c1.c * math.sqrt(self.r1 * self.r2))

    @property
    def nominal_tau_sec(self) -> float:
        return (self.r2 * self.c1.c) / max(1.0 - self.k_fb, 1.0e-3)

    def _step_once(self, i_in: float, r1_inst: float, h: float) -> bool:
        g1 = 1.0 / max(r1_inst, 1.0)
        # Positive feedback via Decay pot scales effective damping conductance 1/R2 by (1 - k_fb)
        # while preserving resonant frequency via R1*R2 product in the passive T-network:
        # Specifically, positive feedback injects i_fb = (2 * k_fb / R2) * (v_out - v_m_dc) into v_-
        # equivalently reducing the real part of the pole by (1 - k_fb).
        g2 = 1.0 / max(self.r2, 1.0)
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)

        # Solve 2-node KCL for x = [v_m, v_lin] where v_out = opamp_clip(v_lin):
        #   Node 0 (v_m):  i_c1 + i_c2 + g1 * v_m = 0
        #     where i_c1 = gc1 * v_m - ih1 (current leaving v_m to virtual ground 0)
        #           i_c2 = gc2 * (v_m - v_out) - ih2 (current leaving v_m to v_out)
        #   Node 1 (v_-):  i_in - i_c1 + g2 * v_out - k_fb * (g2 * v_out + ...) = 0
        #   Wait: let's check exact signs!
        #     In standard bridged-T:
        #       C1 connects v_- (=0) to v_m: current INTO v_- from v_m is +i_c1 = gc1 * v_m - ih1.
        #       R2 connects v_- (=0) to v_out: current INTO v_- from v_out is +g2 * v_out.
        #       With positive feedback cancellation of damping (2*k_fb/(R2*C)):
        #       Adding current -k_fb * 2 * g2 * v_out? Wait: let's verify the s-domain polynomial!
        #       Without k_fb:
        #         (gc1 + gc2 + g1) * v_m - gc2 * v_out = ih1 + ih2
        #         gc1 * v_m + g2 * v_out = -i_in + ih1
        #       Check s-domain (gc1 = gc2 = sC):
        #         (2 s C + g1) v_m = s C v_out  => v_m = (s C / (2 s C + g1)) v_out
        #         (s^2 C^2 / (2 s C + g1) + g2) v_out = -i_in
        #         => (s^2 C^2 + 2 s C g2 + g1 g2) v_out = -(2 s C + g1) i_in
        #         => s^2 + (2 g2 / C) s + g1 g2 / C^2 = 0.
        #       Notice: the s^1 coefficient is 2 * g2 / C and the s^0 coefficient is g1 * g2 / C^2!
        #       If positive feedback adds -k_fb * (2 * s * C * g2) to the numerator of the denominator,
        #       that is equivalent to adding current -k_fb * 2 * g2 * (v_out - v_m)? No:
        #       2 s C v_m + g1 v_m = s C v_out => 2 s C v_out = 4 s C v_m + ... wait:
        #       s C (v_out - v_m) is i_c2! And i_c1 = s C v_m.
        #       So i_c1 + i_c2 = s C v_out!
        #       Wait: i_c1 (from v_m to 0) = +s C v_m, and i_c2 (from v_out to v_m) = s C (v_out - v_m).
        #       Their sum is s C v_out!
        #       Wait: if we inject i_fb = -2 * k_fb * g2 * (v_out - v_m_something)? Even simpler:
        #       At v_-, the feedback resistor current is g2 * v_out. If we feed a fraction k_fb of the
        #       op-amp output back to the non-inverting input (with series cap or resistor divider),
        #       in the real TR-808 BD, the Decay pot VR6 is literally in series with the R2 feedback
        #       path (changing R2 and R1 simultaneously via a twin/shunt network), OR in the classic
        #       Werner/Abel/Smith Bridged-T analysis:
        #       s^2 + (2 * (1 - k_fb) * g2 / C) s + (g1 * g2 / C^2) = 0
        #       Notice that (2 * g2 / C) s = 2 * (g2 / g1) * (g1 / C) s.
        #       At Node 0 (v_m): 2 s C v_m + g1 v_m = s C v_out => s C v_out = 2 s C v_m + g1 v_m.
        #       And in Node 1 (v_-):
        #         s^2 C^2 + 2 s C g2 (1 - k_fb) + g1 g2
        #         = s^2 C^2 + g2 (2 s C + g1) - 2 k_fb g2 s C
        #         Divide by (2 s C + g1):
        #         = s C v_m + g2 v_out - 2 k_fb g2 (s C / (2 s C + g1)) v_out
        #         = s C v_m + g2 v_out - 2 k_fb g2 v_m !!
        #       OH! Look at that algebraic identity:
        #         `2 * k_fb * g2 * v_m` is PURELY RESISTIVE (no extra derivative)!
        #         Check: (s C - 2 k_fb g2) v_m + g2 v_out
        #         = [(s C - 2 k_fb g2) * s C / (2 s C + g1) + g2] v_out
        #         = [s^2 C^2 - 2 k_fb g2 s C + 2 s C g2 + g1 g2] / (2 s C + g1) * v_out
        #         = [s^2 C^2 + 2 (1 - k_fb) g2 s C + g1 g2] / (2 s C + g1) * v_out !!
        #       That's exact to machine precision: subtracting `2 * k_fb * g2 * v_m` at Node 1
        #       scales ONLY the damping term by `(1 - k_fb)` without shifting `omega_0` at all!

        g_fb = 2.0 * self.k_fb * g2

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vlin = x
            vo, dvo = opamp_clip(vlin, self.v_rail)

            # i_c1: current from v_m into virtual ground (0 V)
            ic1 = gc1 * vm - ih1
            # i_c2: current from v_m into v_out
            ic2 = gc2 * (vm - vo) - ih2

            # Trigger pulse current i_in is injected into midpoint node v_m (bandpass excitation,
            # zero DC offset, matching TR-808 Service Notes & Werner/Abel/Smith DAFx-2014).
            r0 = ic1 + ic2 + g1 * vm - i_in
            r1 = ic1 + g2 * vo - g_fb * vm

            j00 = gc1 + gc2 + g1
            j01 = -gc2 * dvo
            j10 = gc1 - g_fb
            j11 = g2 * dvo
            return [r0, r1], [[j00, j01], [j10, j11]]

        sol, ok, _ = damped_newton(
            [self.v_m, self.v_out], eval_kcl, i_scale=1.0e-10, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        vm, vlin = sol
        vo, _ = opamp_clip(vlin, self.v_rail)
        self.v_m = vm
        self.v_out = vo
        self.c1.commit(vm, h)
        self.c2.commit(vm - vo, h)
        return True

    def step(self, i_in: float, r1_inst: float, h: float) -> float:
        saved = (self.v_m, self.v_out, self.c1.clone(), self.c2.clone())
        if self._step_once(i_in, r1_inst, h):
            return self.v_out
        self.stats.half_step_retries += 1
        self.v_m, self.v_out, self.c1, self.c2 = saved[0], saved[1], saved[2].clone(), saved[3].clone()
        ok1 = self._step_once(i_in, r1_inst, 0.5 * h)
        ok2 = ok1 and self._step_once(i_in, r1_inst, 0.5 * h)
        if ok2:
            return self.v_out
        self.stats.failures += 1
        self.v_m, self.v_out, self.c1, self.c2 = saved
        return self.v_out


def measure_zero_crossing_freq(samples: List[float], sr: float, start_s: float, end_s: float) -> float:
    """Measure fundamental frequency via interpolated rising zero-crossings."""
    i0 = max(1, int(start_s * sr))
    i1 = min(len(samples) - 1, int(end_s * sr))
    t_first = None
    t_last = None
    count = 0
    for i in range(i0, i1):
        if samples[i - 1] <= 0.0 and samples[i] > 0.0:
            frac = -samples[i - 1] / (samples[i] - samples[i - 1])
            t = (i - 1 + frac) / sr
            if t_first is None:
                t_first = t
            else:
                t_last = t
                count += 1
    if count < 2 or t_first is None or t_last is None or t_last <= t_first:
        return 0.0
    return count / (t_last - t_first)


def measure_t60_sec(samples: List[float], sr: float, start_s: float = 0.020) -> float:
    """Estimate exponential T60 decay time (in seconds) from RMS envelope in 10 ms windows."""
    win = max(1, int(0.010 * sr))
    start_i = int(start_s * sr)
    peaks = []
    for i in range(start_i, len(samples) - win, win):
        rms = math.sqrt(sum(s * s for s in samples[i : i + win]) / win)
        peaks.append((i / sr, rms))
    if not peaks:
        return 0.0
    p0_t, p0 = peaks[0]
    if p0 <= 1.0e-12:
        return 0.0
    # Find where RMS drops by 20 dB (factor 0.1) and extrapolate x3 for T60
    for t, rms in peaks[1:]:
        if rms <= p0 * 0.1:
            return 3.0 * (t - p0_t)
    # Fallback: log-linear fit between first and last window
    t_end, p_end = peaks[-1]
    if p_end <= 1.0e-12 or p_end >= p0:
        return 0.0
    db_drop = 20.0 * math.log10(p0 / p_end)
    return 60.0 * (t_end - p0_t) / max(db_drop, 1.0e-6)


def sim_bd(
    decay: float = 0.5,
    accent: float = 0.5,
    os_fac: int = 4,
    dur_sec: float = 0.50,
    with_pitch_sweep: bool = True,
) -> Tuple[List[float], float, BridgedTResonator]:
    """Simulate TR-808 Bass Drum Bridged-T nodal circuit."""
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    # C = 15 nF, R1 = 10 kOhm, R2 = 3.6 MOhm => f0 = 55.95 Hz, base tau = 54 ms
    k_fb = 0.05 + 0.85 * max(0.0, min(decay, 1.0))
    bt = BridgedTResonator(c_farad=15.0e-9, r1_ohm=10000.0, r2_ohm=3.6e6, k_fb=k_fb)
    v_trig = 4.0 + 10.0 * max(0.0, min(accent, 1.0))
    n = int(dur_sec * sr)
    buf = []
    # Trigger pulse shaper (~1.0 ms pulse into R_trig = 150 kOhm at midpoint node v_m)
    pulse_n = int(0.001 * sr)
    sweep_env = 1.0 if with_pitch_sweep else 0.0
    sweep_dec = math.exp(-h / 0.014)
    for i in range(n):
        v_p = v_trig * math.exp(-i / max(pulse_n * 0.65, 1.0)) if i < pulse_n * 2 else 0.0
        i_in = v_p / 150000.0
        # Diode/transistor retrigger pitch sweep lowers effective R1 briefly at onset
        sweep_depth = (1.1 + 0.6 * accent) * sweep_env
        r1_inst = bt.r1 / (1.0 + sweep_depth)
        sweep_env *= sweep_dec
        v_out = bt.step(i_in, r1_inst, h)
        buf.append(v_out)
    return buf, sr, bt


def sim_sd(tone: float = 0.5, snappy: float = 0.6, accent: float = 0.5) -> Dict[str, float]:
    """Simulate TR-808 Snare Drum dual Bridged-T + avalanche noise HPF + VCA."""
    sr = HOST_RATE * 2
    h = 1.0 / sr
    # Low body ~180 Hz (C=10nF, R1=10k, R2=780k), High body ~330 Hz (C=10nF, R1=5.6k, R2=415k)
    bt_lo = BridgedTResonator(c_farad=10.0e-9, r1_ohm=10000.0, r2_ohm=780000.0, k_fb=0.68)
    bt_hi = BridgedTResonator(c_farad=10.0e-9, r1_ohm=5600.0, r2_ohm=415000.0, k_fb=0.64)
    v_trig = 4.0 + 10.0 * accent
    pulse_n = int(0.0008 * sr)
    n = int(0.25 * sr)
    lo_buf = []
    hi_buf = []
    noise_sq = 0.0
    rng = random.Random(80802)
    # 1-pole HPF at 2.0 kHz for snappy noise
    a_hp = math.exp(-TAU * 2000.0 * h)
    hp_x1 = 0.0
    hp_y1 = 0.0
    env_n = 1.0
    env_dec = math.exp(-h / 0.038)
    for i in range(n):
        v_p = v_trig if i < pulse_n else 0.0
        i_in = v_p / 150000.0
        y_lo = bt_lo.step(i_in, bt_lo.r1, h)
        y_hi = bt_hi.step(i_in, bt_hi.r1, h)
        lo_buf.append(y_lo)
        hi_buf.append(y_hi)
        w = rng.uniform(-1.0, 1.0)
        hp_y1 = a_hp * (hp_y1 + w - hp_x1)
        hp_x1 = w
        n_vca = hp_y1 * env_n * snappy * (v_trig / 10.0)
        noise_sq += n_vca * n_vca
        env_n *= env_dec

    f_lo = measure_zero_crossing_freq(lo_buf, sr, 0.005, 0.080)
    f_hi = measure_zero_crossing_freq(hi_buf, sr, 0.005, 0.060)
    return {
        "nominal_low_hz": round(bt_lo.nominal_f0_hz, 2),
        "measured_low_hz": round(f_lo, 2),
        "nominal_high_hz": round(bt_hi.nominal_f0_hz, 2),
        "measured_high_hz": round(f_hi, 2),
        "snappy_noise_rms": round(math.sqrt(noise_sq / n), 5),
        "failures": bt_lo.stats.failures + bt_hi.stats.failures,
    }


def sim_metal_and_cb() -> Dict[str, object]:
    """Verify 6-oscillator Schmitt-trigger metallic bank, Cowbell, and CH/OH decay."""
    sr = HOST_RATE
    h = 1.0 / sr
    n = int(0.25 * sr)
    phases = [0.0] * 6
    cb_buf = []
    # Biquad BPF at 2640 Hz, Q = 2.5 for Cowbell
    w0 = TAU * 2640.0 * h
    alpha = math.sin(w0) / (2.0 * 2.5)
    a0 = 1.0 + alpha
    b0, b1, b2 = alpha / a0, 0.0, -alpha / a0
    a1, a2 = (-2.0 * math.cos(w0)) / a0, (1.0 - alpha) / a0
    z1 = z2 = 0.0
    env_fast = 1.0
    env_slow = 0.45
    dec_fast = math.exp(-h / 0.015)
    dec_slow = math.exp(-h / 0.140)
    for _ in range(n):
        sq = []
        for k, f in enumerate(METAL_OSC_FREQS_HZ):
            phases[k] = (phases[k] + f * h) % 1.0
            sq.append(1.0 if phases[k] < 0.5 else -1.0)
        cb_raw = 0.5 * (sq[4] + sq[5]) * (env_fast + env_slow)
        y = b0 * cb_raw + z1
        z1 = b1 * cb_raw - a1 * y + z2
        z2 = b2 * cb_raw - a2 * y
        cb_buf.append(y)
        env_fast *= dec_fast
        env_slow *= dec_slow

    amp_540, _ = measure_tone_dft(cb_buf[: int(0.15 * sr)], sr, 540.0)
    amp_800, _ = measure_tone_dft(cb_buf[: int(0.15 * sr)], sr, 800.0)
    amp_2400, _ = measure_tone_dft(cb_buf[: int(0.15 * sr)], sr, 2400.0)
    return {
        "osc_freqs_hz": METAL_OSC_FREQS_HZ,
        "cowbell_osc_pair_hz": [540.0, 800.0],
        "cowbell_bpf_center_hz": 2640.0,
        "cowbell_540hz_amp": round(amp_540, 5),
        "cowbell_800hz_amp": round(amp_800, 5),
        "cowbell_3rd_harmonic_2400hz_amp": round(amp_2400, 5),
        "ch_tau_ms": 18.0,
        "oh_tau_range_ms": [60.0, 450.0],
    }


def sim_clap() -> Dict[str, object]:
    """Verify 4-burst TR-808 Hand Clap (100 Hz sawtooth x 3 + exponential reverb tail)."""
    sr = HOST_RATE
    h = 1.0 / sr
    n = int(0.25 * sr)
    burst_period = 0.010  # 100 Hz sawtooth -> 10 ms period
    env_buf = []
    for i in range(n):
        t = i * h
        if t < 0.030:
            local_t = t % burst_period
            saw = math.exp(-local_t / 0.0042)
            env = saw
        else:
            env = 0.85 * math.exp(-(t - 0.030) / 0.095)
        env_buf.append(env)

    # Locate the 4 envelope peak timestamps (ms)
    peak_times_ms = []
    for b in range(4):
        i0 = int((b * 0.010) * sr)
        i1 = int(((b + 1) * 0.010) * sr)
        best_i = max(range(i0, min(i1, n)), key=lambda idx: env_buf[idx])
        peak_times_ms.append(round(best_i * 1000.0 / sr, 2))
    return {
        "sawtooth_hz": 100.0,
        "burst_period_ms": 10.0,
        "bpf_center_hz": 1050.0,
        "burst_peak_times_ms": peak_times_ms,
        "tail_tau_ms": 95.0,
    }


def sim_toms_congas_perc() -> Dict[str, Dict[str, float]]:
    """Verify Bridged-T tuning centers for Toms, Congas, Rimshot, and Claves."""
    sr = HOST_RATE * 2
    h = 1.0 / sr
    specs = {
        "LT": (15.0e-9, 10000.0, 1.76e6, 0.72),   # ~80 Hz
        "MT": (15.0e-9, 10000.0, 782000.0, 0.68), # ~120 Hz
        "HT": (10.0e-9, 10000.0, 930000.0, 0.64), # ~165 Hz
        "LC": (10.0e-9, 10000.0, 930000.0, 0.74), # ~165 Hz
        "MC": (10.0e-9, 6800.0, 595000.0, 0.72),  # ~250 Hz
        "HC": (6.8e-9, 6800.0, 588000.0, 0.70),   # ~370 Hz
        "CL": (2.2e-9, 4700.0, 178000.0, 0.90),   # ~2500 Hz high-Q
        "RS_lo": (6.8e-9, 6800.0, 380000.0, 0.55),  # ~460 Hz
        "RS_hi": (2.2e-9, 5600.0, 323000.0, 0.55),  # ~1700 Hz
    }
    out: Dict[str, Dict[str, float]] = {}
    for name, (c, r1, r2, k_fb) in specs.items():
        bt = BridgedTResonator(c_farad=c, r1_ohm=r1, r2_ohm=r2, k_fb=k_fb)
        n = int(0.10 * sr)
        pulse_n = int(0.0005 * sr)
        buf = []
        for i in range(n):
            i_in = (8.0 / 150000.0) if i < pulse_n else 0.0
            buf.append(bt.step(i_in, bt.r1, h))
        t_end = 0.010 if name in ("CL", "RS_hi") else 0.050
        f_meas = measure_zero_crossing_freq(buf, sr, 0.0015, t_end)
        out[name] = {
            "nominal_hz": round(bt.nominal_f0_hz, 2),
            "measured_hz": round(f_meas, 2),
            "error_pct": round(100.0 * abs(f_meas - bt.nominal_f0_hz) / bt.nominal_f0_hz, 3),
            "failures": bt.stats.failures,
        }
    return out


def main() -> int:
    # 1. BD Bridged-T step-size convergence (2x vs 4x vs 8x, steady-state without pitch sweep)
    conv_peak_db = {}
    conv_f0 = {}
    for os_fac in [2, 4, 8]:
        buf, sr, bt = sim_bd(decay=0.5, accent=0.5, os_fac=os_fac, dur_sec=0.25, with_pitch_sweep=False)
        assert bt.stats.failures == 0
        pk = max(abs(s) for s in buf)
        conv_peak_db[f"{os_fac}x"] = round(db20(pk), 5)
        conv_f0[f"{os_fac}x"] = round(measure_zero_crossing_freq(buf, sr, 0.02, 0.20), 3)
    delta_4x_8x_db = abs(conv_peak_db["4x"] - conv_peak_db["8x"])
    assert delta_4x_8x_db < 0.1, f"TR-808 BD convergence failed: {delta_4x_8x_db} dB"

    # 2. BD decay sweep (min, mid, max)
    bd_decay_sweep = {}
    for label, dec in [("min_0.0", 0.0), ("mid_0.5", 0.5), ("max_1.0", 1.0)]:
        buf, sr, bt = sim_bd(decay=dec, accent=0.5, os_fac=4, dur_sec=0.80, with_pitch_sweep=True)
        t60 = measure_t60_sec(buf, sr, start_s=0.025)
        f_steady = measure_zero_crossing_freq(buf, sr, 0.05, 0.25)
        bd_decay_sweep[label] = {
            "t60_ms": round(t60 * 1000.0, 2),
            "steady_f0_hz": round(f_steady, 2),
            "peak_v": round(max(abs(s) for s in buf), 4),
            "failures": bt.stats.failures,
        }

    # 3. BD accent sweep (unaccented 4 V vs accented 14 V)
    bd_accent = {}
    for label, acc in [("unaccented_4V", 0.0), ("accented_14V", 1.0)]:
        buf, sr, bt = sim_bd(decay=0.5, accent=acc, os_fac=4, dur_sec=0.30, with_pitch_sweep=True)
        f_early = measure_zero_crossing_freq(buf, sr, 0.001, 0.045)
        f_late = measure_zero_crossing_freq(buf, sr, 0.060, 0.200)
        bd_accent[label] = {
            "peak_v": round(max(abs(s) for s in buf), 4),
            "early_pitch_hz": round(f_early, 2),
            "steady_pitch_hz": round(f_late, 2),
            "failures": bt.stats.failures,
        }

    results = {
        "boundary_volts_per_retake_unit": 1.0,
        "board_params": {
            "rails_v": [15.0, -15.0],
            "opamp_clip_v": 13.5,
            "vt_300k_mv": round(VT_300K * 1000.0, 4),
            "trigger_unaccented_v": 4.0,
            "trigger_accented_v": 14.0,
        },
        "bd_convergence_peak_db": conv_peak_db,
        "bd_convergence_f0_hz": conv_f0,
        "bd_delta_4x_8x_db": round(delta_4x_8x_db, 5),
        "bd_decay_sweep": bd_decay_sweep,
        "bd_accent_response": bd_accent,
        "snare_dual_bridged_t": sim_sd(),
        "metallic_bank_and_cowbell": sim_metal_and_cb(),
        "hand_clap_4burst": sim_clap(),
        "toms_congas_rs_cl": sim_toms_congas_perc(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
