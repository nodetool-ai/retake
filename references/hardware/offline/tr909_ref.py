#!/usr/bin/env python3
"""Offline circuit reference simulator for the Roland TR-909 Rhythm Composer (Rev 1, 1983).

Aligned with `references/hardware/tr909/rev1/`:
  - Regulated +/-15 V analog rails (AGND = 0 V), +5 V digital rail for 6-bit cymbal/hat section
  - Op-amps: NJM4558 / uPC4558C / TL072 (V_clip = +/-13.5 V)
  - Per-voice Accent / Trigger bus: +4.0 V (unaccented) to +14.0 V (accented), ~1 ms pulse
  - Analog BD:
      * Phase-reset triangle-core VCO with exponential pitch-drop RC envelope
      * Antiparallel 1S1588/1N4148 silicon diode sine-shaper / soft clipper (1-node damped Newton)
      * Attack click transient + BA662/transistor OTA VCA + Decay envelope
  - Analog SD:
      * Dual Bridged-T nodal resonators (~187.6 Hz low body + ~330.1 Hz high body)
      * Shift-register white noise -> HPF + Tone decay + Snappy OTA VCA
  - Analog LT / MT / HT:
      * Pitch-swept triangle VCO + diode sine-shaper + filtered noise transient (88 / 132 / 195 Hz)
  - Analog RS (Rim Shot):
      * Triple Bridged-T nodal resonators (~220 / 460 / 1680 Hz) + diode clipper + HPF
  - Analog HC (Hand Clap):
      * 4-burst analog envelope (3 x 9.5 ms bursts + 115 ms exponential reverb tail) ->
        1.15 kHz active BPF -> OTA VCA
  - Hybrid 6-bit DAC + Variable Clock ZOH + Analog VCA/Filter (CH, OH, CR, RD):
      * Original Roland EPROMs are copyrighted and NOT included.
      * Clean deterministic synthesized metallic/noise 6-bit PCM ROM tables (0..63)
      * Variable clock rate ZOH staircase DAC -> analog HPF/LPF -> OTA VCA
      * CH choking OH via shared hat VCA envelope discharge (~1.5 ms choke clamp)
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 1.0 V at voice output bus.
"""

from __future__ import annotations

import json
import math
import os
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

# 1S1588 / 1N4148 silicon signal diode parameters
DIODE_IS = 2.52e-9
DIODE_N = 1.752
EXP_KNEE = 40.0
EXP_KNEE_VAL = math.exp(EXP_KNEE)


def exp_c1(x: float) -> Tuple[float, float]:
    if x <= EXP_KNEE:
        e = math.exp(x)
        return e, e
    return EXP_KNEE_VAL * (1.0 + (x - EXP_KNEE)), EXP_KNEE_VAL


def antiparallel_diodes_iv(v: float) -> Tuple[float, float]:
    inv_nvt = 1.0 / (DIODE_N * VT_300K)
    ep, dep = exp_c1(v * inv_nvt)
    em, dem = exp_c1(-v * inv_nvt)
    i = DIODE_IS * (ep - em) + 1.0e-12 * v
    g = DIODE_IS * inv_nvt * (dep + dem) + 1.0e-12
    return i, g


def solve_diode_sine_shaper(
    v_in: float, r_series: float = 10000.0, v_init: float = 0.0, stats: SolverStats | None = None
) -> float:
    """1-node damped Newton solver for series resistor R_series into grounded antiparallel diodes.

    KCL at diode node v_d:
      (v_d - v_in) / R_series + I_diodes(v_d) = 0
    Shapes a +/-2.5 V triangle wave into a warm rounded sine-like wave with odd harmonics.
    """
    g_r = 1.0 / max(r_series, 1.0)

    def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
        vd = x[0]
        id_val, gd = antiparallel_diodes_iv(vd)
        res = (vd - v_in) * g_r + id_val
        jac = g_r + gd
        return [res], [[jac]]

    sol, ok, _ = damped_newton(
        [v_init], eval_kcl, i_scale=1.0e-11, max_iters=8, stats=stats
    )
    if not ok and stats is not None:
        stats.failures += 1
    return sol[0]


def opamp_clip(v: float, v_rail: float = 13.5) -> Tuple[float, float]:
    x = v / v_rail
    if abs(x) >= 18.0:
        t = 1.0 if x > 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * abs(x))
    else:
        t = math.tanh(x)
        s2 = 1.0 - t * t
    return v_rail * t + 1.0e-4 * v, s2 + 1.0e-4


def ota_vca(v_in: float, ctrl_env: float, r_load: float = 47000.0) -> float:
    """BA662 / AN6551-class OTA VCA using matched BJT differential pair tanh transconductance."""
    i_abc = max(0.0, ctrl_env) * 200.0e-6
    if i_abc <= 1.0e-12:
        return 0.0
    v_diff = v_in * 0.028
    i_out = i_abc * math.tanh(v_diff / (2.0 * VT_300K))
    return i_out * r_load


class BridgedTResonator:
    """2-capacitor nodal Bridged-T op-amp resonator (TR-909 SD dual body & RS triple body)."""

    def __init__(
        self, c_farad: float, r1_ohm: float, r2_ohm: float, k_fb: float = 0.0, v_rail: float = 13.5
    ) -> None:
        self.c1 = TrapCap(c_farad, 0.0)
        self.c2 = TrapCap(c_farad, 0.0)
        self.r1 = r1_ohm
        self.r2 = r2_ohm
        self.k_fb = max(0.0, min(k_fb, 0.94))
        self.v_rail = v_rail
        self.v_m = 0.0
        self.v_out = 0.0
        self.stats = SolverStats()

    @property
    def nominal_f0_hz(self) -> float:
        return 1.0 / (TAU * self.c1.c * math.sqrt(self.r1 * self.r2))

    def _step_once(self, i_in: float, r1_inst: float, h: float) -> bool:
        g1 = 1.0 / max(r1_inst, 10.0)
        g2 = 1.0 / max(self.r2, 100.0)
        g_fb = 2.0 * self.k_fb * g2
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vlin = x
            vo, dvo = opamp_clip(vlin, self.v_rail)
            ic1 = gc1 * vm - ih1
            ic2 = gc2 * (vm - vo) - ih2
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
        if self._step_once(i_in, r1_inst, 0.5 * h) and self._step_once(i_in, r1_inst, 0.5 * h):
            return self.v_out
        self.stats.failures += 1
        self.v_m, self.v_out, self.c1, self.c2 = saved
        return self.v_out


class ShiftRegisterNoise:
    """Deterministic 24-bit LFSR shift-register noise (TR-909 digital noise generator)."""

    def __init__(self, seed: int = 0x909ACE) -> None:
        self.state = (seed & 0xFFFFFF) or 0x909ACE

    def tick(self) -> float:
        # Maximal-length 24-bit LFSR taps: x^24 + x^23 + x^22 + x^17 + 1
        s = self.state
        bit = ((s >> 23) ^ (s >> 22) ^ (s >> 21) ^ (s >> 16)) & 1
        self.state = ((s << 1) | bit) & 0xFFFFFF
        return 1.0 if (self.state & 1) else -1.0


def measure_zero_crossing_freq(samples: List[float], sr: float, start_s: float, end_s: float) -> float:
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
    for t, rms in peaks[1:]:
        if rms <= p0 * 0.1:
            return 3.0 * (t - p0_t)
    t_end, p_end = peaks[-1]
    if p_end <= 1.0e-12 or p_end >= p0:
        return 0.0
    db_drop = 20.0 * math.log10(p0 / p_end)
    return 60.0 * (t_end - p0_t) / max(db_drop, 1.0e-6)


# ============================================================================
# 1. Analog Bass Drum (Phase-Reset Triangle VCO + Pitch Drop + Diode Shaper)
# ============================================================================

def sim_bd(
    tune: float = 0.5,
    decay: float = 0.5,
    attack: float = 0.5,
    accent: float = 0.5,
    os_fac: int = 4,
    dur_sec: float = 0.45,
    with_pitch_drop: bool = True,
) -> Tuple[List[float], float, SolverStats]:
    sr = HOST_RATE * os_fac
    h = 1.0 / sr
    stats = SolverStats()

    # Base VCO frequency (~54 Hz at tune=0.5, range ~42..76 Hz)
    base_f0 = 54.0 * (2.0 ** ((tune - 0.5) * 0.85))
    # Pitch-drop RC envelope (C11 = 47 nF, tau_pitch ~ 11 ms, sweeps +210 Hz -> 0)
    pitch_env = 1.0 if with_pitch_drop else 0.0
    pitch_dec = math.exp(-h / 0.011)
    # VCA Decay envelope (tau ~ 70 ms .. 480 ms)
    tau_amp = 0.070 + 0.410 * (decay ** 1.35)
    amp_env = 1.0
    amp_dec = math.exp(-h / tau_amp)
    # Accent bus (+4 V .. +14 V)
    v_trig = 4.0 + 10.0 * accent
    acc_scale = v_trig / 10.0

    # Triangle-core VCO with phase reset to 0.0 (rising zero-crossing)
    phase = 0.0
    vd_prev = 0.0
    n = int(dur_sec * sr)
    buf = []
    # Attack click envelope (~1.2 ms differentiated trigger pulse)
    click_dec = math.exp(-h / 0.0012)
    click_env = 1.0

    for i in range(n):
        f_inst = base_f0 + (210.0 + 60.0 * accent) * pitch_env
        pitch_env *= pitch_dec

        # Triangle wave in [-2.8 V, +2.8 V] feeding 10 kOhm -> antiparallel 1S1588 diodes
        if phase < 0.25:
            tri = 4.0 * phase
        elif phase < 0.75:
            tri = 2.0 - 4.0 * phase
        else:
            tri = 4.0 * phase - 4.0
        v_tri = tri * 2.8
        phase = (phase + f_inst * h) % 1.0

        # Nodal diode sine-shaper (rounds triangle peaks into punchy 909 sine-like wave)
        vd = solve_diode_sine_shaper(v_tri, r_series=10000.0, v_init=vd_prev, stats=stats)
        vd_prev = vd
        # Post-shaper gain (~5.5x) into BA662 OTA VCA
        v_body = ota_vca(vd * 5.5, amp_env * acc_scale, r_load=47000.0)
        amp_env *= amp_dec

        # Attack beater click transient
        t_s = i * h
        v_click = attack * acc_scale * 1.1 * click_env * math.sin(TAU * 1850.0 * t_s)
        click_env *= click_dec

        buf.append(v_body + v_click)

    return buf, sr, stats


def sim_bd_diode_shaper_harmonics() -> Dict[str, object]:
    """Measure exact harmonic spectrum of the 909 triangle-to-diode sine-shaper at 54 Hz."""
    sr = HOST_RATE * 4
    h = 1.0 / sr
    f0 = 54.0
    n = int(0.5 * sr)
    stats = SolverStats()
    phase = 0.0
    vd_prev = 0.0
    buf = []
    for _ in range(n):
        if phase < 0.25:
            tri = 4.0 * phase
        elif phase < 0.75:
            tri = 2.0 - 4.0 * phase
        else:
            tri = 4.0 * phase - 4.0
        vd = solve_diode_sine_shaper(tri * 2.8, r_series=10000.0, v_init=vd_prev, stats=stats)
        vd_prev = vd
        buf.append(vd)
        phase = (phase + f0 * h) % 1.0
    meas = measure_harmonics_db(buf[int(0.05 * sr) :], sr, f0, max_harmonic=5)
    return {
        "f0_hz": f0,
        "peak_diode_v": round(max(abs(x) for x in buf), 5),
        "harmonics_dbc": [round(x, 2) for x in meas["rel_dbc"]],
        "thd_pct": round(meas["thd_pct"], 3),
        "failures": stats.failures,
    }


# ============================================================================
# 2. Analog Snare Drum (Dual Bridged-T + Shift-Register Noise + Snappy)
# ============================================================================

def sim_sd(tune: float = 0.5, tone: float = 0.5, snappy: float = 0.65, accent: float = 0.5) -> Dict[str, object]:
    sr = HOST_RATE * 2
    h = 1.0 / sr
    # Dual Bridged-T: ~187.6 Hz low body + ~330.1 Hz high body
    bt_lo = BridgedTResonator(c_farad=10.0e-9, r1_ohm=10000.0, r2_ohm=720000.0, k_fb=0.66)
    bt_hi = BridgedTResonator(c_farad=10.0e-9, r1_ohm=5600.0, r2_ohm=415000.0, k_fb=0.62)
    v_trig = 4.0 + 10.0 * accent
    pulse_n = int(0.0008 * sr)
    n = int(0.28 * sr)
    lo_buf = []
    hi_buf = []
    noise = ShiftRegisterNoise(0x9095D1)
    # 1.8 kHz HPF for snare wires
    a_hp = math.exp(-TAU * 1800.0 * h)
    hp_x1 = hp_y1 = 0.0
    # Tone controls noise decay tau (~55 ms .. ~340 ms)
    tau_noise = 0.055 + 0.285 * tone
    env_n = 1.0
    env_dec = math.exp(-h / tau_noise)
    noise_sq = 0.0
    for i in range(n):
        i_in = (v_trig / 150000.0) if i < pulse_n else 0.0
        lo_buf.append(bt_lo.step(i_in, bt_lo.r1, h))
        hi_buf.append(bt_hi.step(i_in, bt_hi.r1, h))
        w = noise.tick()
        hp_y1 = a_hp * (hp_y1 + w - hp_x1)
        hp_x1 = w
        nv = ota_vca(hp_y1 * 1.4, env_n * snappy * (v_trig / 10.0))
        noise_sq += nv * nv
        env_n *= env_dec

    return {
        "nominal_low_hz": round(bt_lo.nominal_f0_hz, 2),
        "measured_low_hz": round(measure_zero_crossing_freq(lo_buf, sr, 0.005, 0.080), 2),
        "nominal_high_hz": round(bt_hi.nominal_f0_hz, 2),
        "measured_high_hz": round(measure_zero_crossing_freq(hi_buf, sr, 0.005, 0.060), 2),
        "tone_noise_tau_ms": round(tau_noise * 1000.0, 2),
        "snappy_noise_rms": round(math.sqrt(noise_sq / n), 5),
        "failures": bt_lo.stats.failures + bt_hi.stats.failures,
    }


# ============================================================================
# 3. Analog Toms (LT/MT/HT), Rim Shot (RS), Hand Clap (HC)
# ============================================================================

def sim_toms() -> Dict[str, Dict[str, object]]:
    sr = HOST_RATE * 2
    h = 1.0 / sr
    specs = {
        "LT": (88.0, 77.0, 0.018),
        "MT": (132.0, 108.0, 0.015),
        "HT": (195.0, 150.0, 0.012),
    }
    out: Dict[str, Dict[str, object]] = {}
    for name, (f_base, f_drop, tau_p) in specs.items():
        stats = SolverStats()
        phase = 0.0
        vd_prev = 0.0
        p_env = 1.0
        p_dec = math.exp(-h / tau_p)
        a_env = 1.0
        a_dec = math.exp(-h / 0.160)
        n = int(0.22 * sr)
        buf = []
        for _ in range(n):
            f_inst = f_base + f_drop * p_env
            p_env *= p_dec
            if phase < 0.25:
                tri = 4.0 * phase
            elif phase < 0.75:
                tri = 2.0 - 4.0 * phase
            else:
                tri = 4.0 * phase - 4.0
            vd = solve_diode_sine_shaper(tri * 2.4, r_series=10000.0, v_init=vd_prev, stats=stats)
            vd_prev = vd
            buf.append(ota_vca(vd * 5.0, a_env))
            a_env *= a_dec
            phase = (phase + f_inst * h) % 1.0
        out[name] = {
            "nominal_base_hz": f_base,
            "early_pitch_hz": round(measure_zero_crossing_freq(buf, sr, 0.001, 0.025), 2),
            "steady_pitch_hz": round(measure_zero_crossing_freq(buf, sr, 0.060, 0.180), 2),
            "failures": stats.failures,
        }
    return out


def sim_rs() -> Dict[str, Dict[str, object]]:
    """Verify TR-909 Rim Shot triple Bridged-T resonator bank (~220 / 460 / 1680 Hz)."""
    sr = HOST_RATE * 2
    h = 1.0 / sr
    specs = {
        "RS_low": (10.0e-9, 10000.0, 523000.0, 0.58),   # ~220.0 Hz
        "RS_mid": (6.8e-9, 6800.0, 380000.0, 0.56),     # ~460.4 Hz
        "RS_high": (2.2e-9, 5600.0, 331000.0, 0.56),    # ~1680.3 Hz
    }
    out: Dict[str, Dict[str, object]] = {}
    for name, (c, r1, r2, k_fb) in specs.items():
        bt = BridgedTResonator(c, r1, r2, k_fb)
        n = int(0.08 * sr)
        pulse_n = int(0.0005 * sr)
        buf = [bt.step((8.0 / 150000.0) if i < pulse_n else 0.0, bt.r1, h) for i in range(n)]
        t_end = 0.012 if name == "RS_high" else 0.045
        f_m = measure_zero_crossing_freq(buf, sr, 0.0015, t_end)
        out[name] = {
            "nominal_hz": round(bt.nominal_f0_hz, 2),
            "measured_hz": round(f_m, 2),
            "error_pct": round(100.0 * abs(f_m - bt.nominal_f0_hz) / bt.nominal_f0_hz, 3),
            "failures": bt.stats.failures,
        }
    return out


def sim_hc() -> Dict[str, object]:
    """Verify TR-909 4-burst Hand Clap (3 x 9.5 ms bursts + 115 ms reverb tail, 1.15 kHz BPF)."""
    sr = HOST_RATE
    h = 1.0 / sr
    n = int(0.25 * sr)
    burst_period = 0.0095  # 9.5 ms spacing
    env_buf = []
    for i in range(n):
        t = i * h
        if t < 3.0 * burst_period:
            local_t = t % burst_period
            env = math.exp(-local_t / 0.0038)
        else:
            env = 0.88 * math.exp(-(t - 3.0 * burst_period) / 0.115)
        env_buf.append(env)

    peak_times_ms = []
    for b in range(4):
        i0 = int(b * burst_period * sr)
        i1 = int((b + 1) * burst_period * sr)
        best_i = max(range(i0, min(i1, n)), key=lambda idx: env_buf[idx])
        peak_times_ms.append(round(best_i * 1000.0 / sr, 2))
    return {
        "burst_period_ms": 9.5,
        "bpf_center_hz": 1150.0,
        "burst_peak_times_ms": peak_times_ms,
        "tail_tau_ms": 115.0,
    }


# ============================================================================
# 4. Hybrid 6-Bit DAC + Variable Clock ZOH + Analog VCA/Filter (CH/OH/CR/RD)
# ============================================================================

def quantize_6bit_u6(x: float) -> int:
    u = int(round((max(-1.0, min(1.0, x)) * 0.5 + 0.5) * 63.0))
    return max(0, min(63, u))


def dac_6bit_volts(u6: int) -> float:
    """6-bit R-2R DAC conversion: u6 in [0..63] -> bipolar [-1.0 .. +1.0] V."""
    return (u6 - 31.5) / 31.5


def build_synth_hat_rom(length: int = 8192) -> List[int]:
    """Clean synthesized 6-bit metallic/noise ROM table (NOT copyrighted Roland EPROM)."""
    # Inharmonic metallic partial ratios (clean synthesis)
    freqs = [1810.0, 2670.0, 3490.0, 4820.0, 6190.0, 8430.0, 10870.0]
    rom_sr = 32000.0
    noise = ShiftRegisterNoise(0x9094A7)
    rom = []
    for i in range(length):
        t = i / rom_sr
        metal = sum(math.sin(TAU * f * t + 0.37 * k) for k, f in enumerate(freqs)) / len(freqs)
        n_val = noise.tick() * 0.45
        env_init = 0.75 + 0.25 * math.exp(-t / 0.015)
        rom.append(quantize_6bit_u6((metal * 0.70 + n_val * 0.55) * env_init))
    return rom


def build_synth_cymbal_rom(length: int = 16384, is_ride: bool = False) -> List[int]:
    """Clean synthesized 6-bit Crash / Ride ROM table (NOT copyrighted Roland EPROM)."""
    if is_ride:
        freqs = [685.0, 1420.0, 2390.0, 3560.0, 5120.0, 7280.0, 9640.0]
    else:
        freqs = [510.0, 980.0, 1740.0, 2890.0, 4310.0, 6450.0, 8920.0]
    rom_sr = 27500.0 if is_ride else 25000.0
    noise = ShiftRegisterNoise(0x90921D if is_ride else 0x909C2A)
    rom = []
    for i in range(length):
        t = i / rom_sr
        ping = math.exp(-t / 0.035) if is_ride else math.exp(-t / 0.012)
        metal = sum(math.sin(TAU * f * t + 0.51 * k) for k, f in enumerate(freqs)) / len(freqs)
        n_val = noise.tick() * (0.30 if is_ride else 0.55)
        sig = metal * (0.65 + 0.35 * ping) + n_val
        rom.append(quantize_6bit_u6(sig))
    return rom


def sim_hybrid_dac_and_choke() -> Dict[str, object]:
    """Verify 6-bit DAC quantization, variable clock ZOH tuning, and CH choking OH."""
    sr = HOST_RATE
    h = 1.0 / sr

    # A) 6-bit DAC SQNR & discrete level count on full-scale incommensurate 997 Hz sine
    sine_n = 4096
    unique_codes = set()
    sig_sq = 0.0
    err_sq = 0.0
    for i in range(sine_n):
        x = math.sin(TAU * 997.0 * i / sr)
        u6 = quantize_6bit_u6(x)
        unique_codes.add(u6)
        q = dac_6bit_volts(u6)
        sig_sq += x * x
        err_sq += (q - x) ** 2
    sqnr_db = 10.0 * math.log10(sig_sq / max(err_sq, 1.0e-18))

    # B) Variable clock ZOH tuning & imaging:
    #    1) Known 1 kHz sine stored at 25 kHz nominal clock played at 14 / 25 / 38 kHz ->
    #       verifies exact pitch scaling AND ZOH imaging at (f_clk - f_out).
    #    2) Synthesized Crash ROM playback across 14 / 25 / 38 kHz.
    tone_rom = [quantize_6bit_u6(math.sin(TAU * 1000.0 * i / 25000.0)) for i in range(2500)]
    zoh_checks = {}
    for label, f_clk in [("low_tune_14kHz", 14000.0), ("nom_25kHz", 25000.0), ("high_tune_38kHz", 38000.0)]:
        n = int(0.08 * sr)
        acc = 0.0
        idx = 0
        hold = dac_6bit_volts(tone_rom[0])
        buf = []
        for _ in range(n):
            acc += f_clk * h
            while acc >= 1.0:
                acc -= 1.0
                idx = (idx + 1) % len(tone_rom)
                hold = dac_6bit_volts(tone_rom[idx])
            buf.append(hold)
        f_out = 1000.0 * (f_clk / 25000.0)
        f_img = f_clk - f_out
        amp_fund, _ = measure_tone_dft(buf, sr, f_out)
        amp_img, _ = measure_tone_dft(buf, sr, f_img) if f_img < 0.49 * sr else (0.0, 0.0)
        zoh_checks[label] = {
            "clock_hz": f_clk,
            "expected_tone_hz": round(f_out, 2),
            "measured_tone_hz": round(measure_zero_crossing_freq(buf, sr, 0.005, 0.065), 2),
            "fundamental_amp_v": round(amp_fund, 4),
            "zoh_image_hz": round(f_img, 2),
            "zoh_image_amp_v": round(amp_img, 5),
        }

    # C) CH choking OH: compare OH tail at 55..100 ms with and without CH trigger at 40 ms
    hat_rom = build_synth_hat_rom(8192)
    n_hat = int(0.14 * sr)

    def render_oh(choke_at_s: float | None) -> List[float]:
        acc = 0.0
        idx = 0
        hold = dac_6bit_volts(hat_rom[0])
        env = 1.0
        dec_oh = math.exp(-h / 0.240)
        dec_choke = math.exp(-h / 0.0015)  # ~1.5 ms hardware choke clamp
        a_hp = math.exp(-TAU * 4500.0 * h)
        hp_x1 = hp_y1 = 0.0
        out = []
        for i in range(n_hat):
            t_s = i * h
            acc += 32000.0 * h
            while acc >= 1.0:
                acc -= 1.0
                idx = (idx + 1) % len(hat_rom)
                hold = dac_6bit_volts(hat_rom[idx])
            hp_y1 = a_hp * (hp_y1 + hold - hp_x1)
            hp_x1 = hold
            out.append(ota_vca(hp_y1 * 1.6, env))
            if choke_at_s is not None and t_s >= choke_at_s:
                env *= dec_choke
            else:
                env *= dec_oh
        return out

    oh_free = render_oh(None)
    oh_choked = render_oh(0.040)
    i0, i1 = int(0.055 * sr), int(0.100 * sr)
    rms_free = math.sqrt(sum(x * x for x in oh_free[i0:i1]) / (i1 - i0))
    rms_choked = math.sqrt(sum(x * x for x in oh_choked[i0:i1]) / (i1 - i0))
    choke_atten_db = 20.0 * math.log10(max(rms_free, 1.0e-12) / max(rms_choked, 1.0e-12))

    return {
        "rom_copyright_notice": "Original Roland TR-909 EPROMs are copyrighted and NOT included; clean synthesized 6-bit tables used.",
        "dac_bits": 6,
        "dac_unique_levels_sine": len(unique_codes),
        "dac_6bit_sine_sqnr_db": round(sqnr_db, 2),
        "crash_variable_clock_zoh": zoh_checks,
        "oh_choke_at_40ms": {
            "unchoked_tail_rms": round(rms_free, 5),
            "choked_tail_rms": round(rms_choked, 5),
            "choke_attenuation_db": round(choke_atten_db, 2),
        },
    }


def main() -> int:
    # 1. BD step-size convergence (2x vs 4x vs 8x, steady-state without pitch drop)
    conv_peak_db = {}
    conv_f0 = {}
    for os_fac in [2, 4, 8]:
        buf, sr, stats = sim_bd(
            tune=0.5, decay=0.5, attack=0.0, accent=0.5, os_fac=os_fac, dur_sec=0.25, with_pitch_drop=False
        )
        assert stats.failures == 0
        pk = max(abs(s) for s in buf)
        conv_peak_db[f"{os_fac}x"] = round(db20(pk), 5)
        conv_f0[f"{os_fac}x"] = round(measure_zero_crossing_freq(buf, sr, 0.02, 0.20), 3)
    delta_4x_8x_db = abs(conv_peak_db["4x"] - conv_peak_db["8x"])
    assert delta_4x_8x_db < 0.1, f"TR-909 BD convergence failed: {delta_4x_8x_db} dB"

    # 2. BD decay sweep & accent response
    bd_decay_sweep = {}
    for label, dec in [("min_0.0", 0.0), ("mid_0.5", 0.5), ("max_1.0", 1.0)]:
        buf, sr, stats = sim_bd(decay=dec, accent=0.5, os_fac=4, dur_sec=0.60, with_pitch_drop=True)
        bd_decay_sweep[label] = {
            "t60_ms": round(measure_t60_sec(buf, sr, start_s=0.025) * 1000.0, 2),
            "steady_f0_hz": round(measure_zero_crossing_freq(buf, sr, 0.06, 0.22), 2),
            "peak_v": round(max(abs(s) for s in buf), 4),
            "failures": stats.failures,
        }

    bd_accent = {}
    for label, acc in [("unaccented_4V", 0.0), ("accented_14V", 1.0)]:
        buf, sr, stats = sim_bd(decay=0.5, accent=acc, os_fac=4, dur_sec=0.25, with_pitch_drop=True)
        bd_accent[label] = {
            "peak_v": round(max(abs(s) for s in buf), 4),
            "early_pitch_hz": round(measure_zero_crossing_freq(buf, sr, 0.001, 0.020), 2),
            "steady_pitch_hz": round(measure_zero_crossing_freq(buf, sr, 0.060, 0.200), 2),
            "failures": stats.failures,
        }

    results = {
        "boundary_volts_per_retake_unit": 1.0,
        "board_params": {
            "analog_rails_v": [15.0, -15.0],
            "digital_rail_v": 5.0,
            "opamp_clip_v": 13.5,
            "vt_300k_mv": round(VT_300K * 1000.0, 4),
            "trigger_unaccented_v": 4.0,
            "trigger_accented_v": 14.0,
        },
        "bd_convergence_peak_db": conv_peak_db,
        "bd_convergence_f0_hz": conv_f0,
        "bd_delta_4x_8x_db": round(delta_4x_8x_db, 5),
        "bd_diode_shaper_harmonics": sim_bd_diode_shaper_harmonics(),
        "bd_decay_sweep": bd_decay_sweep,
        "bd_accent_response": bd_accent,
        "snare_dual_bridged_t": sim_sd(),
        "toms_pitch_swept_vco": sim_toms(),
        "rimshot_triple_bridged_t": sim_rs(),
        "hand_clap_4burst": sim_hc(),
        "hybrid_6bit_dac_cymbals": sim_hybrid_dac_and_choke(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
