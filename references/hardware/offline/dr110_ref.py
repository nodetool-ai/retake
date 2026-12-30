#!/usr/bin/env python3
"""Offline nodal circuit reference simulator for the Boss DR-110 Dr. Rhythm Graphic (1983).

Aligned with `references/hardware/dr110/rev1/`:
  - Supply: +6.0 V single rail (4x AA / regulated DC), analog virtual ground V_ref = +3.0 V
  - Shared Metallic & Noise Network:
      * IC2 TC4069UBP: 4 inharmonic CMOS square-wave oscillators (Service Manual CP1..CP4):
          f1 = 1149.4 Hz (T = 0.87 ms), f2 = 819.7 Hz (T = 1.22 ms),
          f3 = 318.5 Hz (T = 3.14 ms), f4 = 465.1 Hz (T = 2.15 ms)
      * IC3 HD14070BP: Quad XOR digital ring-modulation network
      * IC4 HD14006BP: 18-bit static shift register LFSR white noise (taps 13 & 18, ~80 kHz clock)
  - 6 Analog Voices solved with trapezoidal CapCompanion + damped Newton-Raphson:
      1. Bass Drum (BD): Bridged-T resonator (C1=C2=0.1 uF, Rp=470 kOhm, Rs=1.5 kOhm, f0~59.9 Hz)
         with initial trigger pitch-drop transient (~115 Hz -> ~60 Hz) & BJT saturation
      2. Snare Drum (SD): Bridged-T shell resonator (C1=C2=33 nF, Rp=330 kOhm, Rs=1.8 kOhm, f0~197.9 Hz)
         + LFSR white noise gated by Q12 VCA with C52 = 1.0 uF decay envelope
      3. Hand Clap (CP): Dual-trigger CPU sequence (CPI: 3 pulses @ 0, 10, 20 ms -> C48=0.22 uF / R108=47 kOhm;
         CPII @ 30 ms -> C49=0.47 uF / R112=68 kOhm + C50=2.2 uF / R_rev=68 kOhm),
         D14/D15 diode VCA with C51 echo low-pass & R114/R115 scaling, into Q24 ~910 Hz resonant BPF
      4. Cymbal (CY): 4-osc XOR metallic + LFSR noise into dual Bridged-T metal filters
         (Low Metal ~3.45 kHz, High Metal ~7.12 kHz Q~6.05) + dual RC VCA envelopes (ping + C24/R38 wash)
      5. Closed Hi-Hat (CH): Metallic + noise -> High Metal (~7.12 kHz) + HPF -> fast BJT VCA (tau ~ 12 ms)
      6. Open Hi-Hat (OH): Same metallic + High Metal filter -> long BJT VCA (tau ~ 120 ms)
  - Accent bus: modulates trigger pulse voltage (3.2 V nominal -> 5.0 V accented)
  - Boundary conversion: 1.0 Retake raw sample = 1.0 V at voice mixer output (AC-coupled).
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
    damped_newton,
    db20,
    measure_tone_dft,
)

# ============================================================================
# Nominal DR-110 Component Constants (SI Units)
# ============================================================================

VCC_RAIL = 6.0
V_REF = 3.0
V_SAT_AC = 2.4  # Headroom around V_ref = 3.0 V before BJT/op-amp rail clipping

# Service Manual Checkpoints CP1..CP4 metallic oscillator frequencies (Hz)
METAL_OSC_FREQS = (1149.425, 819.672, 318.471, 465.116)
LFSR_CLOCK_HZ = 80000.0

# Bass Drum Bridged-T (C1=C2=0.1 uF, Rp=820 kOhm, Rs=820 Ohm -> f0=61.38 Hz, Q=15.81, tau=82.0 ms)
BD_C = 0.1e-6
BD_RP = 820.0e3
BD_RS = 820.0
BD_RIN = 47.0e3

# Snare Drum Bridged-T (C1=C2=33 nF, Rp=560 kOhm, Rs=1.0 kOhm -> f0=203.8 Hz, Q=11.83, tau=18.5 ms)
SD_C = 33.0e-9
SD_RP = 560.0e3
SD_RS = 1.0e3
SD_RIN = 47.0e3
SD_C52 = 1.0e-6
SD_R_DEC = 47.0e3

# Hand Clap Envelope & Q24 Resonant Bandpass (~910 Hz)
CP_BURST_SPACING_S = 0.010  # 10.0 ms between CPI pulses (0, 10, 20 ms)
CP_ECHO_TIME_S = 0.030      # CPII trigger at 30.0 ms
CP_C48 = 0.22e-6
CP_R108 = 47.0e3            # tau = 10.34 ms (CP10)
CP_C49 = 0.47e-6
CP_R112 = 68.0e3            # tau = 31.96 ms (CP11)
CP_C50 = 2.2e-6
CP_R_REV = 68.0e3           # tau = 149.6 ms (CP12)
CP_C_FILT = 10.0e-9         # Q24 bridged-T BPF: C=10 nF, Rp=110 kOhm, Rs=2.7 kOhm -> f0 = 923.4 Hz, Q = 3.19
CP_RP_FILT = 110.0e3
CP_RS_FILT = 2.7e3
CP_RIN_FILT = 47.0e3

# Cymbal / Hi-Hat Dual Metal Bridged-T Bandpass Filters
# Low Metal: C=2.2 nF, Rp=180 kOhm, Rs=2.45 kOhm -> f0 = 3447 Hz, Q = 4.29
CY_LO_C = 2.2e-9
CY_LO_RP = 180.0e3
CY_LO_RS = 2.45e3
CY_LO_RIN = 82.0e3

# High Metal: C=1.0 nF, Rp=270 kOhm, Rs=1.85 kOhm -> f0 = 7122 Hz, Q = 6.04
CY_HI_C = 1.0e-9
CY_HI_RP = 270.0e3
CY_HI_RS = 1.85e3
CY_HI_RIN = 120.0e3

# Cymbal & Hi-Hat Decay RC Values
CY_PING_TAU = 0.47e-6 * 100.0e3  # 47 ms
CY_WASH_TAU = 2.2e-6 * 150.0e3   # C24 * R38 = 330 ms
CH_DEC_TAU = 0.1e-6 * 120.0e3    # 12 ms
OH_DEC_TAU = 1.0e-6 * 120.0e3    # 120 ms


class BridgedTResonator:
    """Component-level 2-node Bridged-T active resonator using TrapCap + damped Newton.

    Nodes:
      x[0] = v_m   (T-junction between C1, C2, and R_s)
      x[1] = v_neg (inverting input of active transistor/op-amp stage)
    Active stage output:
      v_out = V_sat * tanh(-A_ol * v_neg / V_sat)
    """

    def __init__(
        self,
        c1: float,
        c2: float,
        r_p: float,
        r_s: float,
        r_in: float,
        a_ol: float = 120.0,
        v_sat: float = V_SAT_AC,
        regen: float = 0.0,
    ) -> None:
        self.c1 = TrapCap(c1, 0.0)
        self.c2 = TrapCap(c2, 0.0)
        self.r_p = r_p
        self.r_s = r_s
        self.r_in = r_in
        self.a_ol = a_ol
        self.v_sat = v_sat
        self.regen = regen
        self.v = [0.0, 0.0]  # [v_m, v_neg]
        self.v_out = 0.0
        self.stats = SolverStats()

    def theoretical_f0_q(self) -> Tuple[float, float, float]:
        r_s_eff = (self.r_s * self.r_in) / (self.r_s + self.r_in)
        f0 = 1.0 / (TAU * math.sqrt(self.c1.c * self.c2.c * self.r_p * r_s_eff))
        q = 0.5 * math.sqrt(self.r_p / r_s_eff)
        tau = self.r_p * math.sqrt(self.c1.c * self.c2.c)
        return f0, q, tau

    def _stage_out(self, v_neg: float) -> Tuple[float, float]:
        u = -self.a_ol * v_neg / self.v_sat
        th = math.tanh(max(-18.0, min(18.0, u)))
        v_out = self.v_sat * th
        dv_out_dvneg = -self.a_ol * max(1.0e-9, 1.0 - th * th)
        return v_out, dv_out_dvneg

    def step(
        self,
        v_in: float,
        h: float,
        r_s_override: float | None = None,
        i_trig_m: float = 0.0,
    ) -> float:
        g_s = 1.0 / (self.r_s if r_s_override is None else r_s_override)
        g_p = 1.0 / self.r_p
        g_in = 1.0 / self.r_in
        g_c1, ih1 = self.c1.companion(h)
        g_c2, ih2 = self.c2.companion(h)

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vn = x
            vo, dvo = self._stage_out(vn)
            ic1 = g_c1 * (vm - vn) - ih1
            ic2 = g_c2 * (vm - vo) - ih2
            # Input injected into T-junction node v_m via R_in (pure 2nd-order bandpass / trigger)
            f0 = ic1 + ic2 + vm * g_s + (vm - v_in) * g_in - i_trig_m
            f1 = -ic1 + (vn - vo) * g_p
            j00 = g_c1 + g_c2 + g_s + g_in
            j01 = -g_c1 - g_c2 * dvo
            j10 = -g_c1
            j11 = g_c1 + (1.0 - dvo) * g_p
            return [f0, f1], [[j00, j01], [j10, j11]]

        sol, ok, _ = damped_newton(
            self.v, eval_kcl, i_scale=1.0e-10, max_iters=8, stats=self.stats
        )
        if not ok:
            self.stats.failures += 1
            return self.v_out
        vm, vn = sol
        vo, _ = self._stage_out(vn)
        self.v = sol
        self.v_out = vo
        self.c1.commit(vm - vn, h)
        self.c2.commit(vm - vo, h)
        return vo


class MetallicNoiseSource:
    """DR-110 shared TC4069UBP 4-oscillator XOR ring-mod network + HD14006BP 18-bit LFSR."""

    def __init__(self, seed: int = 0x1A2B3) -> None:
        self.phases = [0.11, 0.37, 0.63, 0.89]
        self.lfsr = (seed & 0x3FFFF) or 0x15555
        self.lfsr_acc = 0.0
        self.noise_bit = 1.0

    def _clock_lfsr(self) -> float:
        # HD14006BP 18-stage shift register with taps at stages 13 and 18 (1-indexed)
        b18 = (self.lfsr >> 17) & 1
        b13 = (self.lfsr >> 12) & 1
        fb = b18 ^ b13
        self.lfsr = ((self.lfsr << 1) | fb) & 0x3FFFF
        if self.lfsr == 0:
            self.lfsr = 1
        self.noise_bit = 1.0 if (self.lfsr & 1) else -1.0
        return self.noise_bit

    def tick(self, dt: float) -> Tuple[float, float]:
        """Returns (metal_ring_v, white_noise_v) normalized to +-1.0 V."""
        bits = [0, 0, 0, 0]
        for k, f in enumerate(METAL_OSC_FREQS):
            self.phases[k] += f * dt
            if self.phases[k] >= 1.0:
                self.phases[k] -= math.floor(self.phases[k])
            bits[k] = 1 if self.phases[k] < 0.5 else 0

        # HD14070BP Quad XOR digital ring modulation + direct square sum
        ring_a = bits[0] ^ bits[1]
        ring_b = bits[2] ^ bits[3]
        ring_all = ring_a ^ ring_b
        metal = 0.55 * (2.0 * ring_all - 1.0) + 0.25 * (2.0 * ring_a - 1.0) + 0.20 * (2.0 * ring_b - 1.0)

        # Clock 18-bit LFSR at ~80 kHz
        self.lfsr_acc += LFSR_CLOCK_HZ * dt
        while self.lfsr_acc >= 1.0:
            self.lfsr_acc -= 1.0
            self._clock_lfsr()
        return metal, self.noise_bit


def measure_zero_crossing_freq(buf: List[float], sr: float, start_s: float, end_s: float) -> float:
    i0 = max(1, int(start_s * sr))
    i1 = min(len(buf), int(end_s * sr))
    first_t = -1.0
    last_t = -1.0
    count = 0
    for i in range(i0, i1):
        if buf[i - 1] <= 0.0 < buf[i]:
            frac = -buf[i - 1] / (buf[i] - buf[i - 1])
            t = (i - 1 + frac) / sr
            if first_t < 0.0:
                first_t = t
            else:
                last_t = t
                count += 1
    if count < 1 or last_t <= first_t:
        return 0.0
    return count / (last_t - first_t)


def measure_decay_time_db(
    buf: List[float], sr: float, drop_db: float = 20.0, win_s: float = 0.020
) -> float:
    """Time (ms) from peak envelope until local RMS envelope drops by `drop_db`."""
    win = max(1, int(win_s * sr))
    hop = max(1, win // 4)
    rms_vals = []
    for i in range(0, len(buf) - win, hop):
        sq = sum(x * x for x in buf[i : i + win])
        rms_vals.append((i / sr, math.sqrt(sq / win)))
    if not rms_vals:
        return 0.0
    pk_idx = max(range(len(rms_vals)), key=lambda k: rms_vals[k][1])
    pk_t, pk_v = rms_vals[pk_idx]
    thresh = pk_v * (10.0 ** (-drop_db / 20.0))
    for t, v in rms_vals[pk_idx + 1 :]:
        if v <= thresh:
            return (t - pk_t) * 1000.0
    return (rms_vals[-1][0] - pk_t) * 1000.0


def sim_bass_drum(sr: float, accented: bool = False) -> Dict[str, object]:
    h = 1.0 / sr
    n = int(0.42 * sr)
    bd = BridgedTResonator(BD_C, BD_C, BD_RP, BD_RS, BD_RIN, a_ol=200.0)
    v_trig = 5.0 if accented else 3.2
    buf = []
    for i in range(n):
        t = i * h
        # Trigger pulse (~1.8 ms) + pitch-drop transient shunting Rs for ~10 ms
        v_in = v_trig if t < 0.0018 else 0.0
        sweep = math.exp(-t / 0.008)
        rs_now = BD_RS / (1.0 + 3.2 * sweep)
        y = bd.step(v_in, h, r_s_override=rs_now)
        buf.append(y)
    f_early = measure_zero_crossing_freq(buf, sr, 0.001, 0.028)
    f_body = measure_zero_crossing_freq(buf, sr, 0.050, 0.250)
    dec20 = measure_decay_time_db(buf, sr, 20.0, win_s=0.020)
    f0_th, q_th, tau_th = bd.theoretical_f0_q()
    return {
        "accented": accented,
        "theoretical_f0_hz": round(f0_th, 2),
        "theoretical_q": round(q_th, 2),
        "theoretical_tau_ms": round(tau_th * 1000.0, 2),
        "measured_early_pitch_hz": round(f_early, 2),
        "measured_body_pitch_hz": round(f_body, 2),
        "decay_20db_ms": round(dec20, 2),
        "peak_v": round(max(abs(x) for x in buf), 4),
        "all_finite": all(math.isfinite(x) for x in buf),
        "max_newton_iters": bd.stats.max_iters,
        "failures": bd.stats.failures,
    }


def sim_snare_drum(sr: float, c52_farads: float = SD_C52) -> Dict[str, object]:
    h = 1.0 / sr
    n = int(0.35 * sr)
    sd = BridgedTResonator(SD_C, SD_C, SD_RP, SD_RS, SD_RIN, a_ol=200.0)
    src = MetallicNoiseSource(0x23456)
    tau_n = c52_farads * SD_R_DEC
    env_n = 0.0
    hp_s = 0.0
    hp_a = math.exp(-TAU * 1540.0 * h)
    buf_body = []
    buf_mix = []
    for i in range(n):
        t = i * h
        v_in = 3.2 if t < 0.0018 else 0.0
        y_body = sd.step(v_in, h)
        if t < 0.0015:
            env_n = min(1.0, env_n + h / 0.0005)
        else:
            env_n *= math.exp(-h / tau_n)
        _, wn = src.tick(h)
        hp_s = hp_a * hp_s + (1.0 - hp_a) * wn
        snappy = (wn - hp_s) * env_n * 0.85
        buf_body.append(y_body)
        buf_mix.append(0.60 * y_body + 0.55 * snappy)
    f_body = measure_zero_crossing_freq(buf_body, sr, 0.008, 0.080)
    dec20 = measure_decay_time_db(buf_mix, sr, 20.0)
    f0_th, q_th, _ = sd.theoretical_f0_q()
    return {
        "c52_uf": round(c52_farads * 1.0e6, 2),
        "theoretical_body_f0_hz": round(f0_th, 2),
        "theoretical_body_q": round(q_th, 2),
        "measured_body_hz": round(f_body, 2),
        "decay_20db_ms": round(dec20, 2),
        "peak_v": round(max(abs(x) for x in buf_mix), 4),
        "all_finite": all(math.isfinite(x) for x in buf_mix),
        "failures": sd.stats.failures,
    }


def sim_hand_clap(sr: float, c50_farads: float = CP_C50) -> Dict[str, object]:
    h = 1.0 / sr
    n = int(0.50 * sr)
    q24 = BridgedTResonator(CP_C_FILT, CP_C_FILT, CP_RP_FILT, CP_RS_FILT, CP_RIN_FILT, a_ol=120.0)
    src = MetallicNoiseSource(0x34567)
    tau_burst = CP_C48 * CP_R108
    tau_echo = CP_C49 * CP_R112
    tau_rev = c50_farads * CP_R_REV
    env_b = 0.0
    env_e = 0.0
    env_r = 0.0
    c51_lp = 0.0
    c51_a = 1.0 - math.exp(-TAU * 2800.0 * h)
    env_trace = []
    buf = []
    for i in range(n):
        t = i * h
        # CPI: 3 pulses at 0, 10, 20 ms (1.5 ms pulse width)
        cpi = (
            (0.0 <= t < 0.0015)
            or (0.010 <= t < 0.0115)
            or (0.020 <= t < 0.0215)
        )
        # CPII: main echo/reverb pulse at 30 ms
        cpii = 0.030 <= t < 0.0320

        if cpi:
            env_b = min(1.0, env_b + h / 0.0004)
        else:
            env_b *= math.exp(-h / tau_burst)

        if cpii:
            env_e = min(1.0, env_e + h / 0.0005)
            env_r = min(1.0, env_r + h / 0.0008)
        else:
            env_e *= math.exp(-h / tau_echo)
            env_r *= math.exp(-h / tau_rev)

        _, wn = src.tick(h)
        c51_lp += c51_a * (wn - c51_lp)
        # D14 -> R115 (burst path) + D15 -> C51 -> R114 (echo/reverb path at ~0.48x amplitude)
        v_vca = wn * env_b * 1.15 + c51_lp * (0.55 * env_e + 0.45 * env_r) * 0.52
        y = q24.step(v_vca, h)
        buf.append(y)
        env_trace.append(env_b + 0.5 * env_e + 0.4 * env_r)

    # Detect the 4 burst peaks (3 CPI + 1 CPII) in envelope trace
    peak_times_ms = []
    for win_start_ms in [0.0, 9.0, 19.0, 29.0]:
        i0 = int(win_start_ms * 0.001 * sr)
        i1 = int((win_start_ms + 6.0) * 0.001 * sr)
        best_i = max(range(i0, min(i1, len(env_trace))), key=lambda k: env_trace[k])
        peak_times_ms.append(round(best_i * 1000.0 / sr, 2))
    spacings_ms = [round(peak_times_ms[k + 1] - peak_times_ms[k], 2) for k in range(3)]
    f0_th, q_th, _ = q24.theoretical_f0_q()
    dec20 = measure_decay_time_db(buf, sr, 20.0)
    return {
        "c50_uf": round(c50_farads * 1.0e6, 2),
        "q24_filter_f0_hz": round(f0_th, 2),
        "q24_filter_q": round(q_th, 2),
        "burst_peak_times_ms": peak_times_ms,
        "burst_spacings_ms": spacings_ms,
        "decay_20db_ms": round(dec20, 2),
        "peak_v": round(max(abs(x) for x in buf), 4),
        "all_finite": all(math.isfinite(x) for x in buf),
        "failures": q24.stats.failures,
    }


def sim_cymbal_and_hats(sr: float) -> Dict[str, object]:
    h = 1.0 / sr
    out = {}
    for voice, dur_s, is_cy, tau_main in [
        ("cymbal", 0.90, True, CY_WASH_TAU),
        ("closed_hihat", 0.14, False, CH_DEC_TAU),
        ("open_hihat", 0.55, False, OH_DEC_TAU),
    ]:
        n = int(dur_s * sr)
        flt_lo = BridgedTResonator(CY_LO_C, CY_LO_C, CY_LO_RP, CY_LO_RS, CY_LO_RIN, a_ol=120.0)
        flt_hi = BridgedTResonator(CY_HI_C, CY_HI_C, CY_HI_RP, CY_HI_RS, CY_HI_RIN, a_ol=120.0)
        src = MetallicNoiseSource(0x45678)
        env_ping = 1.0
        env_wash = 1.0
        buf = []
        for i in range(n):
            metal, wn = src.tick(h)
            mix_in = 0.68 * metal + 0.32 * wn
            y_hi = flt_hi.step(mix_in, h)
            if is_cy:
                y_lo = flt_lo.step(mix_in, h)
                y = 0.55 * y_hi * env_ping + 0.50 * (0.65 * y_lo + 0.35 * y_hi) * env_wash
            else:
                y = 0.75 * y_hi * env_wash
            env_ping *= math.exp(-h / CY_PING_TAU)
            env_wash *= math.exp(-h / tau_main)
            buf.append(y)
        dec20 = measure_decay_time_db(buf, sr, 20.0, win_s=0.004)
        lo_f0, lo_q, _ = flt_lo.theoretical_f0_q()
        hi_f0, hi_q, _ = flt_hi.theoretical_f0_q()
        out[voice] = {
            "low_metal_f0_hz": round(lo_f0, 1),
            "low_metal_q": round(lo_q, 2),
            "high_metal_f0_hz": round(hi_f0, 1),
            "high_metal_q": round(hi_q, 2),
            "decay_20db_ms": round(dec20, 2),
            "peak_v": round(max(abs(x) for x in buf), 4),
            "all_finite": all(math.isfinite(x) for x in buf),
            "failures": flt_lo.stats.failures + flt_hi.stats.failures,
        }
    return out


def main() -> int:
    sr = HOST_RATE * 4  # 192 kHz (4x oversampling) for accurate 7.12 kHz trapezoidal filters

    bd_nom = sim_bass_drum(sr, accented=False)
    bd_acc = sim_bass_drum(sr, accented=True)
    sd_nom = sim_snare_drum(sr, c52_farads=SD_C52)
    sd_mod = sim_snare_drum(sr, c52_farads=4.7e-6)
    cp_nom = sim_hand_clap(sr, c50_farads=CP_C50)
    cp_mod = sim_hand_clap(sr, c50_farads=4.7e-6)
    metal_voices = sim_cymbal_and_hats(sr)

    # Sanity assertions
    assert bd_nom["all_finite"] and bd_nom["failures"] == 0
    assert bd_acc["peak_v"] > bd_nom["peak_v"] * 1.15
    assert 50.0 <= bd_nom["measured_body_pitch_hz"] <= 72.0
    assert bd_nom["measured_early_pitch_hz"] > bd_nom["measured_body_pitch_hz"] * 1.25
    assert sd_nom["all_finite"] and sd_nom["failures"] == 0
    assert 170.0 <= sd_nom["measured_body_hz"] <= 225.0
    assert sd_mod["decay_20db_ms"] > sd_nom["decay_20db_ms"] * 1.5
    assert cp_nom["all_finite"] and cp_nom["failures"] == 0
    for sp in cp_nom["burst_spacings_ms"]:
        assert 8.5 <= sp <= 11.5, f"Clap burst spacing out of range: {sp} ms"
    assert cp_mod["decay_20db_ms"] > cp_nom["decay_20db_ms"] * 1.25
    assert metal_voices["open_hihat"]["decay_20db_ms"] > metal_voices["closed_hihat"]["decay_20db_ms"] * 4.0
    assert metal_voices["cymbal"]["decay_20db_ms"] > metal_voices["open_hihat"]["decay_20db_ms"] * 1.5

    results = {
        "instrument": "Boss DR-110 Dr. Rhythm Graphic (1983)",
        "revision": "rev1",
        "hardware_status": "unverified",
        "boundary_volts_per_retake_unit": 1.0,
        "sample_rate_hz": sr,
        "board_params": {
            "vcc_rail_v": VCC_RAIL,
            "v_ref_v": V_REF,
            "metal_osc_freqs_hz": list(METAL_OSC_FREQS),
            "lfsr_stages": 18,
            "lfsr_taps": [13, 18],
            "lfsr_clock_hz": LFSR_CLOCK_HZ,
        },
        "bass_drum": {"nominal": bd_nom, "accented": bd_acc},
        "snare_drum": {"nominal_c52_1uf": sd_nom, "mod_c52_4p7uf": sd_mod},
        "hand_clap": {"nominal_c50_2p2uf": cp_nom, "mod_c50_4p7uf": cp_mod},
        "cymbal_and_hihats": metal_voices,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
