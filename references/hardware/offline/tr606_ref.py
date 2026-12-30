#!/usr/bin/env python3
"""Offline circuit reference simulator for the Roland TR-606 Drumatix (Rev 1, PCB 052H260).

Aligned with `references/hardware/tr606/rev1/`:
  - Supply rails: +15 V analog rail with V_REF = +7.5 V virtual ground (+-7.5 V AC swing)
    and +5 V digital rail for uPD650C CPU trigger matrix & HD14584B Schmitt triggers.
  - Bridged-T op-amp resonators solved via 2-node trapezoidal companion KCL + damped Newton:
      * BD: C40=C41=47 nF, Rf=1.2 MOhm, Rg=2.7 kOhm (f0 = 59.49 Hz, Q = 10.54, tau = 56.4 ms)
            + diode-gated pitch sweep (~135 -> 59.5 Hz) & click transient
      * SD: Dual Bridged-T T1 (15 nF, 1.0 MOhm, 3.3 kOhm -> 184.7 Hz) &
            T2 (10 nF, 680 kOhm, 3.3 kOhm -> 336.0 Hz) + 2-pole HPF white noise VCA
      * LT: C=33 nF, Rf=1.0 MOhm, Rg=2.2 kOhm (f0 = 102.8 Hz, Q = 10.66, tau = 33.0 ms)
      * HT: C=22 nF, Rf=820 kOhm, Rg=2.2 kOhm (f0 = 170.3 Hz, Q = 9.65, tau = 18.0 ms)
  - 6-oscillator HD14584B CMOS Schmitt-trigger metallic bank (VDD = 5.0 V, Vt+ = 3.10 V,
    Vt- = 1.90 V): 245.0, 306.0, 365.0, 415.0, 437.0, 619.0 Hz.
      * CY: Dual resonant bandpass (3.4 kHz + 7.2 kHz) + dual-RC splash/sizzle VCA
      * CH / OH: Shared 5.5 kHz HPF + 8.2 kHz resonant peak + shared VCA capacitor with
        hardware CH-chokes-OH fast discharge switch.
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 1.0 V at voice output bus.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import (
    HOST_RATE,
    SolverStats,
    TAU,
    TrapCap,
    damped_newton,
    db20,
    measure_tone_dft,
)


class DeterministicNoise:
    """SplitMix64-based deterministic white noise generator in [-1, 1)."""

    def __init__(self, seed: int = 0x5452363036) -> None:
        self.state = seed & 0xFFFFFFFFFFFFFFFF

    def next_white(self) -> float:
        self.state = (self.state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        z = z ^ (z >> 31)
        u = (z >> 11) * (1.0 / (1 << 53))
        return 2.0 * u - 1.0


class BridgedTResonator:
    """2-node trapezoidal KCL solver for an inverting op-amp Bridged-T resonator.

    Nodes:
      x[0] = v_m   (midpoint between C1, C2, and R_g)
      x[1] = v_out (op-amp output relative to V_REF = 0 V AC)
    KCL:
      Node v_m:  i_c1(v_m) + i_c2(v_m - v_out) + v_m / r_g_eff = 0
      Node v_-:  v_in / r_in - i_c1(v_m) - v_out / r_f - g_sat*(v_out - v_rail*tanh(v_out/v_rail)) = 0
    """

    def __init__(
        self,
        c1: float,
        c2: float,
        r_f: float,
        r_g: float,
        r_in: float = 10000.0,
        v_rail: float = 6.8,
    ) -> None:
        self.c1 = TrapCap(c1, 0.0)
        self.c2 = TrapCap(c2, 0.0)
        self.r_f = r_f
        self.r_g = r_g
        self.r_in = r_in
        self.v_rail = v_rail
        self.g_sat = 4.0 / max(r_f, 1000.0)  # Smooth op-amp rail saturation scaled to R_f
        self.x = [0.0, 0.0]
        self.stats = SolverStats()

    def resonant_hz(self) -> float:
        return 1.0 / (TAU * math.sqrt(self.c1.c * self.c2.c * self.r_f * self.r_g))

    def decay_tau_sec(self) -> float:
        return self.r_f * (2.0 * self.c1.c * self.c2.c) / (self.c1.c + self.c2.c)

    def quality_factor(self) -> float:
        w0 = TAU * self.resonant_hz()
        sigma = 1.0 / self.decay_tau_sec()
        return w0 / (2.0 * sigma)

    def _step_once(self, v_in: float, r_g_eff: float, h: float) -> bool:
        g1, ih1 = self.c1.companion(h)
        g2, ih2 = self.c2.companion(h)
        g_g = 1.0 / max(r_g_eff, 10.0)
        g_f = 1.0 / self.r_f
        i_in = v_in / self.r_in
        v_r = self.v_rail
        g_sat = self.g_sat

        def eval_kcl(xv: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vo = xv
            # Node 0: midpoint KCL
            ic1 = g1 * vm - ih1
            ic2 = g2 * (vm - vo) - ih2
            r0 = ic1 + ic2 + vm * g_g

            # Node 1: virtual-ground KCL with smooth rail clamp
            u = vo / v_r
            th = math.tanh(u)
            i_clamp = g_sat * (vo - v_r * th)
            di_clamp = g_sat * (th * th)
            r1 = i_in - ic1 - vo * g_f - i_clamp

            jac = [
                [g1 + g2 + g_g, -g2],
                [-g1, -g_f - di_clamp],
            ]
            return [r0, r1], jac

        sol, ok, _ = damped_newton(
            self.x, eval_kcl, i_scale=1.0e-10, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.x = sol
        self.c1.commit(sol[0], h)
        self.c2.commit(sol[0] - sol[1], h)
        return True

    def step(self, v_in: float, r_g_eff: float, h: float) -> float:
        saved_x = self.x[:]
        saved_c1 = self.c1.clone()
        saved_c2 = self.c2.clone()
        if self._step_once(v_in, r_g_eff, h):
            return self.x[1]
        self.stats.half_step_retries += 1
        self.x = saved_x[:]
        self.c1 = saved_c1.clone()
        self.c2 = saved_c2.clone()
        ok1 = self._step_once(v_in, r_g_eff, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, r_g_eff, 0.5 * h)
        if ok2:
            return self.x[1]
        self.stats.failures += 1
        self.x = saved_x[:]
        self.c1 = saved_c1
        self.c2 = saved_c2
        return self.x[1]


class SchmittOsc:
    """Physical CMOS HD14584B Schmitt-trigger RC relaxation oscillator.

    VDD = 5.0 V, Vt+ = 3.10 V (0.62*VDD), Vt- = 1.90 V (0.38*VDD).
    Period T = 2 * R * C * ln(0.62 / 0.38) = 0.979096387 * R * C.
    Uses exact analytical exponential step + sub-sample flip interpolation.
    """

    HYST_FACTOR = 2.0 * math.log(0.62 / 0.38)  # 0.979096387...

    def __init__(self, freq_hz: float, c_farads: float = 10.0e-9, init_high: bool = True) -> None:
        self.v_dd = 5.0
        self.v_tp = 0.62 * self.v_dd
        self.v_tm = 0.38 * self.v_dd
        self.c = c_farads
        self.r = 1.0 / (self.HYST_FACTOR * self.c * freq_hz)
        self.tau = self.r * self.c
        self.v_cap = self.v_tm if init_high else self.v_tp
        self.out_high = init_high

    def step(self, dt: float) -> float:
        """Advance RC capacitor by dt, returning band-averaged square output in [-1, +1]."""
        target = self.v_dd if self.out_high else 0.0
        alpha = math.exp(-dt / self.tau)
        v_next = target + (self.v_cap - target) * alpha

        if self.out_high and v_next >= self.v_tp:
            # Exact sub-sample flip time t_flip in [0, dt]
            t_flip = self.tau * math.log(max((target - self.v_cap) / (target - self.v_tp), 1.0e-12))
            t_flip = max(0.0, min(dt, t_flip))
            rem = dt - t_flip
            self.out_high = False
            self.v_cap = self.v_tp * math.exp(-rem / self.tau)
            # Fraction of step spent high vs low -> sub-sample anti-aliased transition
            frac_high = t_flip / dt
            return 2.0 * frac_high - 1.0
        if (not self.out_high) and v_next <= self.v_tm:
            t_flip = self.tau * math.log(max(self.v_cap / self.v_tm, 1.0e-12))
            t_flip = max(0.0, min(dt, t_flip))
            rem = dt - t_flip
            self.out_high = True
            self.v_cap = self.v_dd + (self.v_tm - self.v_dd) * math.exp(-rem / self.tau)
            frac_low = t_flip / dt
            return 1.0 - 2.0 * frac_low

        self.v_cap = v_next
        return 1.0 if self.out_high else -1.0


class OnePoleRC:
    """Trapezoidal (TPT) 1-pole RC filter."""

    def __init__(self, fc_hz: float, sr: float) -> None:
        self.g = math.tan(math.pi * min(fc_hz, 0.45 * sr) / sr)
        self.s = 0.0

    def lp(self, x: float) -> float:
        y = (self.g * x + self.s) / (1.0 + self.g)
        self.s = 2.0 * y - self.s
        return y

    def hp(self, x: float) -> float:
        return x - self.lp(x)


class SvfBandpass:
    """TPT state-variable resonant bandpass / highpass filter."""

    def __init__(self, fc_hz: float, q: float, sr: float) -> None:
        self.g = math.tan(math.pi * min(fc_hz, 0.45 * sr) / sr)
        self.k = 1.0 / max(q, 0.25)
        self.ic1 = 0.0
        self.ic2 = 0.0

    def process(self, x: float) -> Tuple[float, float, float]:
        g = self.g
        k = self.k
        a1 = 1.0 / (1.0 + g * (g + k))
        a2 = g * a1
        a3 = g * a2
        v3 = x - self.ic2
        v1 = a1 * self.ic1 + a2 * v3
        v2 = self.ic2 + a2 * self.ic1 + a3 * v3
        self.ic1 = 2.0 * v1 - self.ic1
        self.ic2 = 2.0 * v2 - self.ic2
        hp = x - k * v1 - v2
        return v2, v1, hp


def measure_zero_crossing_freq(samples: Sequence[float], sr: float, start_s: float, end_s: float) -> float:
    i0 = int(start_s * sr)
    i1 = min(len(samples), int(end_s * sr))
    first_t = -1.0
    last_t = -1.0
    count = 0
    prev = samples[max(0, i0 - 1)]
    for i in range(i0, i1):
        y = samples[i]
        if prev <= 0.0 < y:
            frac = -prev / (y - prev)
            t = (i - 1.0 + frac) / sr
            if first_t < 0.0:
                first_t = t
            else:
                last_t = t
                count += 1
        prev = y
    if count < 2 or last_t <= first_t:
        return 0.0
    return count / (last_t - first_t)


def measure_decay_ms(samples: Sequence[float], sr: float, db_drop: float = 20.0, win_ms: float = 10.0) -> float:
    """Measure time (ms) for sliding-window RMS envelope to fall `db_drop` dB below peak."""
    win = max(1, int(win_ms * 0.001 * sr))
    n = len(samples)
    sq_sum = 0.0
    envs: List[float] = []
    for i in range(n):
        sq_sum += samples[i] * samples[i]
        if i >= win:
            sq_sum -= samples[i - win] * samples[i - win]
        envs.append(math.sqrt(max(sq_sum, 0.0) / min(i + 1, win)))
    peak_idx = max(range(n), key=lambda idx: envs[idx])
    peak_val = envs[peak_idx]
    target = peak_val * (10.0 ** (-db_drop / 20.0))
    for i in range(peak_idx, n):
        if envs[i] <= target:
            return ((i - peak_idx) / sr) * 1000.0
    return ((n - peak_idx) / sr) * 1000.0


def sim_bass_drum(os_fac: int = 4, accent: float = 0.0, duration_s: float = 0.40) -> Tuple[List[float], BridgedTResonator]:
    """Simulate TR-606 Bridged-T Bass Drum."""
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    n = int(duration_s * sr)
    res = BridgedTResonator(c1=47.0e-9, c2=47.0e-9, r_f=1.2e6, r_g=2700.0, r_in=1.0e6)
    out_lp = OnePoleRC(3500.0, sr)
    click_hp = OnePoleRC(1400.0, sr)

    trig_amp = 4.5 * (1.0 + 1.05 * accent)  # 4.5 V unaccented -> ~9.2 V accented
    trig_len = int(0.0010 * sr)  # 1.0 ms CPU trigger pulse
    p_env = 1.0
    p_dec = math.exp(-h / 0.011)  # 11 ms pitch-drop RC time constant
    buf: List[float] = []
    for i in range(n):
        v_trig = trig_amp if i < trig_len else 0.0
        # Diode-gated pitch sweep lowers R_g momentarily (f0 sweeps ~128 Hz -> 59.5 Hz)
        r_g_eff = res.r_g / (1.0 + 3.6 * p_env * (1.0 + 0.25 * accent))
        p_env *= p_dec
        v_bt = res.step(v_trig, r_g_eff, h)
        v_click = click_hp.hp(v_trig) * 0.045
        y = out_lp.lp(v_bt + v_click)
        buf.append(y)
    return buf, res


def sim_snare_drum(os_fac: int = 4, accent: float = 0.0, duration_s: float = 0.30) -> Dict[str, object]:
    """Simulate TR-606 Snare Drum (Dual Bridged-T + 2-pole HPF white noise VCA)."""
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    n = int(duration_s * sr)
    t1 = BridgedTResonator(c1=15.0e-9, c2=15.0e-9, r_f=1.0e6, r_g=3300.0, r_in=1.2e6)
    t2 = BridgedTResonator(c1=10.0e-9, c2=10.0e-9, r_f=680.0e3, r_g=3300.0, r_in=1.2e6)
    rng = DeterministicNoise(0x6065D)
    hp1 = OnePoleRC(3380.0, sr)
    hp2 = OnePoleRC(1800.0, sr)
    lp_anti = OnePoleRC(11500.0, sr)

    trig_amp = 4.2 * (1.0 + 1.0 * accent)
    trig_len = int(0.0010 * sr)
    n_env = 1.0 + 0.9 * accent
    n_dec = math.exp(-h / 0.042)

    buf_t1: List[float] = []
    buf_t2: List[float] = []
    buf_mix: List[float] = []
    for i in range(n):
        v_trig = trig_amp if i < trig_len else 0.0
        y1 = t1.step(v_trig, t1.r_g, h)
        y2 = t2.step(v_trig, t2.r_g, h)
        w = lp_anti.lp(hp2.hp(hp1.hp(rng.next_white()))) * n_env * 2.2
        n_env *= n_dec
        buf_t1.append(y1)
        buf_t2.append(y2)
        buf_mix.append(0.55 * y1 + 0.40 * y2 + 0.65 * w)

    return {
        "t1_nominal_hz": round(t1.resonant_hz(), 3),
        "t1_measured_hz": round(measure_zero_crossing_freq(buf_t1, sr, 0.008, 0.080), 3),
        "t2_nominal_hz": round(t2.resonant_hz(), 3),
        "t2_measured_hz": round(measure_zero_crossing_freq(buf_t2, sr, 0.004, 0.040), 3),
        "peak_v": round(max(abs(x) for x in buf_mix), 4),
        "decay_20db_ms": round(measure_decay_ms(buf_mix, sr, 20.0), 2),
        "failures": t1.stats.failures + t2.stats.failures,
        "all_finite": all(math.isfinite(x) for x in buf_mix),
    }


def sim_tom(
    c_val: float, r_f: float, r_g: float, os_fac: int = 4, accent: float = 0.0, duration_s: float = 0.30
) -> Dict[str, object]:
    """Simulate TR-606 Low Tom or High Tom."""
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    n = int(duration_s * sr)
    res = BridgedTResonator(c1=c_val, c2=c_val, r_f=r_f, r_g=r_g, r_in=1.0e6)
    rng = DeterministicNoise(0x60670)
    bp_n = SvfBandpass(2100.0, 1.1, sr)

    trig_amp = 4.2 * (1.0 + 1.0 * accent)
    trig_len = int(0.0010 * sr)
    p_env = 1.0
    p_dec = math.exp(-h / 0.009)
    n_env = 0.35 * (1.0 + 0.8 * accent)
    n_dec = math.exp(-h / 0.014)

    buf_tone: List[float] = []
    buf_mix: List[float] = []
    for i in range(n):
        v_trig = trig_amp if i < trig_len else 0.0
        r_g_eff = res.r_g / (1.0 + 0.55 * p_env)
        p_env *= p_dec
        yt = res.step(v_trig, r_g_eff, h)
        _, n_bp, _ = bp_n.process(rng.next_white())
        yn = n_bp * n_env
        n_env *= n_dec
        buf_tone.append(yt)
        buf_mix.append(yt + yn)

    return {
        "nominal_hz": round(res.resonant_hz(), 3),
        "measured_body_hz": round(measure_zero_crossing_freq(buf_tone, sr, 0.035, 0.140), 3),
        "nominal_q": round(res.quality_factor(), 3),
        "peak_v": round(max(abs(x) for x in buf_mix), 4),
        "decay_20db_ms": round(measure_decay_ms(buf_mix, sr, 20.0), 2),
        "failures": res.stats.failures,
        "all_finite": all(math.isfinite(x) for x in buf_mix),
    }


def sim_metallic_voices(os_fac: int = 4) -> Dict[str, object]:
    """Simulate 6-oscillator HD14584B metallic bank, CY, CH, OH, and CH-chokes-OH."""
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    target_freqs = [245.0, 306.0, 365.0, 415.0, 437.0, 619.0]

    # 1. Verify each individual Schmitt-trigger oscillator frequency
    osc_measured = []
    for f_nom in target_freqs:
        osc = SchmittOsc(f_nom)
        n_m = int(0.060 * sr)
        seq = [osc.step(h) for _ in range(n_m)]
        f_meas = measure_zero_crossing_freq(seq, sr, 0.005, 0.055)
        osc_measured.append(
            {
                "nominal_hz": f_nom,
                "measured_hz": round(f_meas, 3),
                "r_ohm": round(osc.r, 1),
                "c_nf": round(osc.c * 1.0e9, 2),
            }
        )

    # 2. Cymbal (CY): dual bandpass (3.4 kHz + 7.2 kHz) + dual-RC decay envelope
    oscs_cy = [SchmittOsc(f, init_high=(k % 2 == 0)) for k, f in enumerate(target_freqs)]
    bp1 = SvfBandpass(3400.0, 2.4, sr)
    bp2 = SvfBandpass(7200.0, 1.8, sr)
    hp_cy = OnePoleRC(2600.0, sr)
    env_fast = 1.0
    env_slow = 0.55
    dec_fast = math.exp(-h / 0.055)
    dec_slow = math.exp(-h / 0.260)
    n_cy = int(0.75 * sr)
    buf_cy: List[float] = []
    for _ in range(n_cy):
        m_sum = sum(o.step(h) for o in oscs_cy) / 6.0
        _, b1, _ = bp1.process(m_sum)
        _, b2, _ = bp2.process(m_sum)
        v_cy = hp_cy.hp(0.65 * b1 + 0.85 * b2) * (0.65 * env_fast + 0.55 * env_slow) * 3.0
        env_fast *= dec_fast
        env_slow *= dec_slow
        buf_cy.append(v_cy)

    # 3. Closed Hi-Hat (CH), Open Hi-Hat (OH), and CH choking OH at t = 60 ms
    def run_hat(mode: str, dur_s: float = 0.45, choke_at_s: float = -1.0) -> List[float]:
        oscs = [SchmittOsc(f, init_high=(k % 2 == 0)) for k, f in enumerate(target_freqs)]
        hp_hh = OnePoleRC(5500.0, sr)
        bp_hh = SvfBandpass(8200.0, 1.6, sr)
        env = 1.0
        choked = False
        dec_ch = math.exp(-h / 0.018)
        dec_oh = math.exp(-h / 0.140)
        dec_choke = math.exp(-h / 0.0045)
        n_s = int(dur_s * sr)
        choke_idx = int(choke_at_s * sr) if choke_at_s >= 0.0 else -1
        out: List[float] = []
        for i in range(n_s):
            if i == choke_idx:
                choked = True
                # CH retrigger caps/clamps OH envelope to short CH burst & fast decay
                env = min(env, 0.75)
            m_sum = sum(o.step(h) for o in oscs) / 6.0
            _, b_hi, h_hi = bp_hh.process(hp_hh.hp(m_sum))
            sig = (0.75 * b_hi + 0.55 * h_hi) * env * 3.2
            if choked:
                env *= dec_choke
            elif mode == "ch":
                env *= dec_ch
            else:
                env *= dec_oh
            out.append(sig)
        return out

    buf_ch = run_hat("ch", dur_s=0.18)
    buf_oh = run_hat("oh", dur_s=0.45)
    buf_oh_choked = run_hat("oh", dur_s=0.45, choke_at_s=0.060)

    # Compare tail RMS in [100 ms, 200 ms] for OH free vs OH choked by CH at 60 ms
    i_a = int(0.100 * sr)
    i_b = int(0.200 * sr)
    rms_oh_free = math.sqrt(sum(x * x for x in buf_oh[i_a:i_b]) / (i_b - i_a))
    rms_oh_choked = math.sqrt(sum(x * x for x in buf_oh_choked[i_a:i_b]) / (i_b - i_a))
    choke_attenuation_db = db20(rms_oh_choked / max(rms_oh_free, 1.0e-15))

    return {
        "schmitt_oscillators": osc_measured,
        "cymbal": {
            "peak_v": round(max(abs(x) for x in buf_cy), 4),
            "decay_20db_ms": round(measure_decay_ms(buf_cy, sr, 20.0), 2),
            "all_finite": all(math.isfinite(x) for x in buf_cy),
        },
        "closed_hihat": {
            "peak_v": round(max(abs(x) for x in buf_ch), 4),
            "decay_20db_ms": round(measure_decay_ms(buf_ch, sr, 20.0), 2),
            "all_finite": all(math.isfinite(x) for x in buf_ch),
        },
        "open_hihat": {
            "peak_v": round(max(abs(x) for x in buf_oh), 4),
            "decay_20db_ms": round(measure_decay_ms(buf_oh, sr, 20.0), 2),
            "all_finite": all(math.isfinite(x) for x in buf_oh),
        },
        "ch_chokes_oh": {
            "choke_time_ms": 60.0,
            "tail_rms_free_v": round(rms_oh_free, 5),
            "tail_rms_choked_v": round(rms_oh_choked, 6),
            "attenuation_db": round(choke_attenuation_db, 2),
        },
    }


def main() -> int:
    # 1. Bass Drum step-size convergence (2x, 4x, 8x) & accent scaling
    bd_conv_hz = {}
    bd_4x_unacc: List[float] = []
    bd_res_4x: BridgedTResonator | None = None
    for os_fac in [2, 4, 8]:
        buf, res = sim_bass_drum(os_fac=os_fac, accent=0.0, duration_s=0.35)
        sr = HOST_RATE * os_fac
        f_body = measure_zero_crossing_freq(buf, sr, 0.060, 0.220)
        bd_conv_hz[f"{os_fac}x"] = round(f_body, 4)
        if os_fac == 4:
            bd_4x_unacc = buf
            bd_res_4x = res
    assert bd_res_4x is not None
    delta_4x_8x_hz = abs(bd_conv_hz["4x"] - bd_conv_hz["8x"])
    assert delta_4x_8x_hz < 0.2, f"BD Bridged-T convergence failed: {delta_4x_8x_hz} Hz"

    bd_4x_acc, bd_res_acc = sim_bass_drum(os_fac=4, accent=1.0, duration_s=0.35)
    sr4 = HOST_RATE * 4
    bd_unacc_pk = max(abs(x) for x in bd_4x_unacc)
    bd_acc_pk = max(abs(x) for x in bd_4x_acc)
    assert bd_acc_pk > bd_unacc_pk * 1.4, "BD accent must increase output amplitude"

    # 2. Snare Drum (unaccented vs accented)
    sd_unacc = sim_snare_drum(os_fac=4, accent=0.0)
    sd_acc = sim_snare_drum(os_fac=4, accent=1.0)
    assert sd_acc["peak_v"] > sd_unacc["peak_v"] * 1.4  # type: ignore[operator]

    # 3. Low Tom & High Tom
    lt = sim_tom(33.0e-9, 1.0e6, 2200.0, os_fac=4, accent=0.0)
    ht = sim_tom(22.0e-9, 820.0e3, 2200.0, os_fac=4, accent=0.0)
    assert ht["measured_body_hz"] > lt["measured_body_hz"] * 1.4  # type: ignore[operator]

    # 4. Metallic voices (6-osc Schmitt trigger, CY, CH, OH, CH choking OH)
    metallic = sim_metallic_voices(os_fac=4)
    assert metallic["ch_chokes_oh"]["attenuation_db"] < -20.0  # type: ignore[index,operator]

    results = {
        "boundary_volts_per_retake_unit": 1.0,
        "board_params": {
            "pcb": "Roland TR-606 Rev 1 (052H260)",
            "analog_rail_v": 15.0,
            "v_ref_v": 7.5,
            "digital_rail_v": 5.0,
        },
        "bass_drum": {
            "nominal_hz": round(bd_res_4x.resonant_hz(), 3),
            "nominal_q": round(bd_res_4x.quality_factor(), 3),
            "nominal_tau_ms": round(bd_res_4x.decay_tau_sec() * 1000.0, 2),
            "body_hz_convergence": bd_conv_hz,
            "delta_4x_8x_hz": round(delta_4x_8x_hz, 4),
            "unaccented_peak_v": round(bd_unacc_pk, 4),
            "accented_peak_v": round(bd_acc_pk, 4),
            "accent_ratio": round(bd_acc_pk / max(bd_unacc_pk, 1.0e-12), 4),
            "decay_20db_ms": round(measure_decay_ms(bd_4x_unacc, sr4, 20.0), 2),
            "failures": bd_res_4x.stats.failures + bd_res_acc.stats.failures,
        },
        "snare_drum": {
            "unaccented": sd_unacc,
            "accented": sd_acc,
        },
        "low_tom": lt,
        "high_tom": ht,
        "metallic_bank": metallic,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
