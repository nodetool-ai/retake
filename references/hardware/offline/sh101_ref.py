#!/usr/bin/env python3
"""Offline reference simulator for Roland SH-101 monophonic analog synthesizer.

Independently models and verifies the SH-101 analog signal path in SI units:
  1. CEM3340 VCO timing core (C_t = 1000 pF, V_cc = 15 V, I_freq = 10e-9 * f_osc)
     and triangle/sawtooth/variable-width-pulse waveshaping.
  2. CD4013BE dual D-flip-flop sub-oscillator divider (-1 oct square, -2 oct square,
     -2 oct 25% pulse) phase-locked to VCO resets.
  3. IR3109 quad-OTA 4-pole 24 dB/oct low-pass filter (4 x 220 pF polystyrene caps,
     gamma_ota = 1k / (1k + 47k) = 1/48, thermal voltage V_T = kT/q) with coupled
     4x4 damped Newton-Raphson solver, instantaneous BA662 resonance feedback loop,
     DC operating point verification, cutoff/resonance sweeps, self-oscillation onset
     & settled amplitude/frequency, and nonlinear THD across input drive levels.
  4. Discrete/CMOS RC ADSR timing verification (attack to 1.0 V with 1.25 V charge
     overshoot rail, exponential decay to sustain, release to 0 V).

Provenance:
  - CEM3340 timing law, CD4013 sub-divider topology, IR3109 4x220pF OTA ladder
    topology & resistor divider: Circuit-derived from Roland SH-101 Service Notes
    (Main Board 052-490), Curtis CEM3340 datasheet, and CD4013BE datasheet.
  - IR3109 internal OTA / BA662A saturation compliance and exact discrete ADSR
    potentiometer tapers: Approximation (unverified on local bench hardware).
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
    TAU,
    VT_300K,
    SolverStats,
    TrapCap,
    damped_newton,
    db20,
    measure_harmonics_db,
    measure_tone_dft,
)

# Physical SH-101 constants (SI units)
VCC_RAIL = 15.0
VEE_RAIL = -15.0
CEM3340_C_TIMING = 1000.0e-12  # C44 = 1000 pF polystyrene
IR3109_C_POLE = 220.0e-12  # C53..C56 = 220 pF polystyrene
IR3109_R_TOP = 47000.0  # 47 kOhm OTA input series resistor
IR3109_R_BOT = 1000.0  # 1 kOhm OTA differential shunt resistor
IR3109_GAMMA = IR3109_R_BOT / (IR3109_R_TOP + IR3109_R_BOT)  # 1/48 ~= 0.0208333
IR3109_G_BUF = 1.0e-9  # 1 GOhm internal JFET buffer leakage
BA662_FB_SAT_V = 0.65  # Smooth resonance feedback OTA saturation scale (V)
NOMINAL_AUDIO_VOLTS = 2.0  # 1.0 Retake sample = 2.0 V peak


def tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        return t, 4.0 * math.exp(-2.0 * ax)
    t = math.tanh(x)
    return t, 1.0 - t * t


def cem3340_freq_to_current(freq_hz: float, c_t: float = CEM3340_C_TIMING, v_cc: float = VCC_RAIL) -> float:
    """CEM3340 datasheet timing law: f_osc = (3 * I_freq) / (2 * V_cc * C_t)."""
    return (2.0 * v_cc * c_t * freq_hz) / 3.0


def cem3340_current_to_freq(i_freq: float, c_t: float = CEM3340_C_TIMING, v_cc: float = VCC_RAIL) -> float:
    return (3.0 * i_freq) / (2.0 * v_cc * c_t)


def ir3109_bias_current(fc_hz: float, c_p: float = IR3109_C_POLE, gamma: float = IR3109_GAMMA, v_t: float = VT_300K) -> float:
    """OTA tail current I_abc (A) for small-signal single-pole cutoff fc_hz."""
    return (4.0 * math.pi * v_t * c_p * fc_hz) / gamma


class Sh101Ir3109Vcf:
    """Coupled 4-pole IR3109 quad-OTA filter with instantaneous BA662 resonance feedback."""

    def __init__(
        self,
        c_pole: float = IR3109_C_POLE,
        gamma: float = IR3109_GAMMA,
        v_t: float = VT_300K,
        fb_sat_v: float = BA662_FB_SAT_V,
        v_os: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
    ) -> None:
        self.c_pole = c_pole
        self.gamma = gamma
        self.v_t = v_t
        self.fb_sat_v = fb_sat_v
        self.v_os = v_os
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.v_dc = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def _eval_kcl(
        self,
        xv: List[float],
        v_in: float,
        i_abc: float,
        k_res: float,
        dt: float,
        is_dc: bool,
    ) -> Tuple[List[float], List[List[float]]]:
        v0, v1, v2, v3 = xv
        inv_2vt = 1.0 / (2.0 * self.v_t)
        inv_fb = 1.0 / self.fb_sat_v

        fb_t, fb_s2 = tanh_sech2(v3 * inv_fb)
        u0 = v_in - k_res * self.fb_sat_v * fb_t
        du0_dv3 = -k_res * fb_s2

        diffs = [
            self.gamma * (u0 - v0) + self.v_os[0],
            self.gamma * (v0 - v1) + self.v_os[1],
            self.gamma * (v1 - v2) + self.v_os[2],
            self.gamma * (v2 - v3) + self.v_os[3],
        ]
        i_ota = [0.0] * 4
        gm = [0.0] * 4
        for idx in range(4):
            t, s2 = tanh_sech2(diffs[idx] * inv_2vt)
            i_ota[idx] = i_abc * t
            gm[idx] = i_abc * inv_2vt * s2 * self.gamma

        res = [0.0] * 4
        g_cap = [0.0] * 4
        for idx in range(4):
            if is_dc:
                i_c = 0.0
                g_c = 0.0
            else:
                g_c, i_hist = self.caps[idx].companion(dt)
                i_c = g_c * xv[idx] - i_hist
            g_cap[idx] = g_c
            res[idx] = i_c + IR3109_G_BUF * xv[idx] - i_ota[idx]

        jac = [[0.0] * 4 for _ in range(4)]
        jac[0][0] = g_cap[0] + IR3109_G_BUF + gm[0]
        jac[0][3] = -gm[0] * du0_dv3
        jac[1][0] = -gm[1]
        jac[1][1] = g_cap[1] + IR3109_G_BUF + gm[1]
        jac[2][1] = -gm[2]
        jac[2][2] = g_cap[2] + IR3109_G_BUF + gm[2]
        jac[3][2] = -gm[3]
        jac[3][3] = g_cap[3] + IR3109_G_BUF + gm[3]
        return res, jac

    def solve_dc(self, v_in_dc: float, fc_hz: float, k_res: float) -> Tuple[List[float], bool]:
        i_abc = ir3109_bias_current(fc_hz, self.c_pole, self.gamma, self.v_t)
        x_dc, ok, _ = damped_newton(
            [v_in_dc] * 4,
            lambda xv: self._eval_kcl(xv, v_in_dc, i_abc, k_res, 1.0, True),
            i_scale=max(i_abc * 1.0e-9, 1.0e-12),
            max_iters=32,
        )
        self.v_dc = x_dc
        self.v_nodes = list(x_dc)
        self.caps = [TrapCap(self.c_pole, x_dc[i]) for i in range(4)]
        return x_dc, ok

    def step_dt(self, v_in: float, fc_hz: float, k_res: float, dt: float) -> float:
        i_abc = ir3109_bias_current(fc_hz, self.c_pole, self.gamma, self.v_t)
        scale_i = max(i_abc * 1.0e-7, 1.0e-11)
        x_sol, ok, _ = damped_newton(
            self.v_nodes,
            lambda xv: self._eval_kcl(xv, v_in, i_abc, k_res, dt, False),
            i_scale=scale_i,
            max_iters=8,
            stats=self.stats,
        )
        if not ok:
            self.stats.half_step_retries += 1
            saved_caps = [c.clone() for c in self.caps]
            saved_x = list(self.v_nodes)
            half_dt = 0.5 * dt
            x1, ok1, _ = damped_newton(
                saved_x,
                lambda xv: self._eval_kcl(xv, v_in, i_abc, k_res, half_dt, False),
                i_scale=scale_i,
                max_iters=8,
                stats=self.stats,
            )
            if ok1:
                for i in range(4):
                    self.caps[i].commit(x1[i], half_dt)
                x2, ok2, _ = damped_newton(
                    x1,
                    lambda xv: self._eval_kcl(xv, v_in, i_abc, k_res, half_dt, False),
                    i_scale=scale_i,
                    max_iters=8,
                    stats=self.stats,
                )
                if ok2:
                    for i in range(4):
                        self.caps[i].commit(x2[i], half_dt)
                    self.v_nodes = x2
                    return x2[3] - self.v_dc[3]
            self.caps = saved_caps
            self.v_nodes = saved_x
            self.stats.failures += 1
            return saved_x[3] - self.v_dc[3]

        for i in range(4):
            self.caps[i].commit(x_sol[i], dt)
        self.v_nodes = x_sol
        return x_sol[3] - self.v_dc[3]


def verify_dc_operating_points() -> Dict:
    """Verify quiescent DC operating points across nominal and offset-perturbed IR3109."""
    # Nominal zero-offset DC op at v_in = 0 V
    vcf_nom = Sh101Ir3109Vcf()
    dc_nom, ok_nom = vcf_nom.solve_dc(0.0, 1000.0, 2.0)
    assert ok_nom and max(abs(v) for v in dc_nom) < 1.0e-12

    # Non-zero DC input (0.5 V) at k_res = 0: matches exact JFET-buffer loaded gain (1 / (1 + g_buf/gm))^4
    dc_step, ok_step = vcf_nom.solve_dc(0.5, 1000.0, 0.0)
    gm_1k = TAU * 1000.0 * IR3109_C_POLE
    expected_step = 0.5 * ((1.0 / (1.0 + IR3109_G_BUF / gm_1k)) ** 4)
    assert ok_step and abs(dc_step[3] - expected_step) < 1.0e-5

    # Non-zero DC input (0.1 V) with k_res = 2.0: DC gain ~= 1 / (1 + k_res) = 1/3
    dc_res, ok_res = vcf_nom.solve_dc(0.1, 1000.0, 2.0)
    assert ok_res and abs(dc_res[3] - (0.1 / 3.0)) < 2.0e-3

    # Realistic 1 mV OTA input offsets
    vcf_off = Sh101Ir3109Vcf(v_os=(0.0008, -0.0006, 0.0007, -0.0005))
    dc_off, ok_off = vcf_off.solve_dc(0.0, 1000.0, 0.0)
    assert ok_off and all(abs(v) < 0.15 for v in dc_off)

    return {
        "nominal_zero_in_v": [round(v, 9) for v in dc_nom],
        "dc_0p5v_k0_v3": round(dc_step[3], 6),
        "dc_0p1v_k2_v3": round(dc_res[3], 6),
        "expected_dc_0p1v_k2": round(0.1 / 3.0, 6),
        "offset_1mv_quiescent_v": [round(v, 6) for v in dc_off],
    }


def verify_cem3340_and_sub_divider() -> Dict:
    """Verify CEM3340 timing current law, waveshaping, and CD4013 sub-oscillator ratios."""
    notes = [
        ("A1_55Hz", 55.0),
        ("A2_110Hz", 110.0),
        ("C4_261.63Hz", 261.625565),
        ("A4_440Hz", 440.0),
        ("A6_1760Hz", 1760.0),
    ]
    timing_table = []
    for label, hz in notes:
        i_ua = cem3340_freq_to_current(hz) * 1.0e6
        hz_back = cem3340_current_to_freq(i_ua * 1.0e-6)
        assert abs(hz_back - hz) < 1.0e-9
        timing_table.append({"note": label, "freq_hz": hz, "i_freq_ua": round(i_ua, 4)})

    # Simulate phase-locked CEM3340 + CD4013 divider at 440 Hz for 0.1 s
    sr = HOST_RATE
    f0 = 440.0
    n = int(0.1 * sr)
    phase = 0.0
    ff1 = 0  # divide by 2 (-1 oct square, 220 Hz)
    ff2 = 0  # divide by 4 (-2 oct square, 110 Hz)
    saw_buf = []
    sub1_buf = []
    sub2_sq_buf = []
    sub2_p25_buf = []
    for _ in range(n):
        phase += f0 / sr
        if phase >= 1.0:
            phase -= 1.0
            ff1 ^= 1
            if ff1 == 0:
                ff2 ^= 1
        saw_buf.append(2.0 * phase - 1.0)
        sub1_buf.append(1.0 if ff1 else -1.0)
        sub2_sq_buf.append(1.0 if ff2 else -1.0)
        # 25% pulse: high only when ff1 == 1 and ff2 == 1 (1 of 4 states)
        sub2_p25_buf.append(1.0 if (ff1 and ff2) else -1.0)

    a_saw, _ = measure_tone_dft(saw_buf, sr, 440.0)
    a_sub1, _ = measure_tone_dft(sub1_buf, sr, 220.0)
    a_sub2_sq, _ = measure_tone_dft(sub2_sq_buf, sr, 110.0)
    a_sub2_p25_f1, _ = measure_tone_dft(sub2_p25_buf, sr, 110.0)
    a_sub2_p25_f2, _ = measure_tone_dft(sub2_p25_buf, sr, 220.0)
    duty_p25 = sum(1 for x in sub2_p25_buf if x > 0.0) / float(len(sub2_p25_buf))

    assert a_saw > 0.60
    assert a_sub1 > 1.20  # 4/pi ~= 1.273
    assert a_sub2_sq > 1.20
    assert abs(duty_p25 - 0.25) < 0.02
    assert a_sub2_p25_f2 > 0.50  # 25% pulse has strong even 2nd harmonic

    return {
        "c_timing_pf": round(CEM3340_C_TIMING * 1.0e12, 1),
        "v_cc_v": VCC_RAIL,
        "timing_currents": timing_table,
        "sub_divider_440hz": {
            "saw_440hz_amp": round(a_saw, 4),
            "sub_1oct_220hz_amp": round(a_sub1, 4),
            "sub_2oct_sq_110hz_amp": round(a_sub2_sq, 4),
            "sub_2oct_p25_110hz_amp": round(a_sub2_p25_f1, 4),
            "sub_2oct_p25_220hz_amp": round(a_sub2_p25_f2, 4),
            "sub_2oct_p25_duty": round(duty_p25, 4),
        },
    }


def verify_ir3109_filter() -> Dict:
    """Verify IR3109 cutoff sweep, resonance peak, self-oscillation, and nonlinear THD."""
    os_factor = 4
    sr_int = HOST_RATE * os_factor
    dt = 1.0 / sr_int

    # 1. Small-signal 4-pole rolloff at fc = 1000 Hz, k_res = 0
    # Theoretical 4-pole magnitude at f = fc is -12.04 dB; at 2*fc is -27.96 dB.
    fc_test = 1000.0
    sweep_freqs = [100.0, 500.0, 1000.0, 2000.0, 4000.0]
    small_sig_db = {}
    for f_hz in sweep_freqs:
        vcf = Sh101Ir3109Vcf()
        vcf.solve_dc(0.0, fc_test, 0.0)
        n_warm = int(0.02 * sr_int)
        n_meas = int(0.04 * sr_int)
        buf = []
        v_amp = 0.02  # 20 mV linear small-signal
        for i in range(n_warm + n_meas):
            x = v_amp * math.sin(TAU * f_hz * i * dt)
            y = vcf.step_dt(x, fc_test, 0.0, dt)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr_int, f_hz)
        small_sig_db[f"{int(f_hz)}Hz_db"] = round(db20(amp / v_amp), 3)
        assert vcf.stats.failures == 0

    assert abs(small_sig_db["100Hz_db"] - 0.0) < 0.25
    assert abs(small_sig_db["1000Hz_db"] - (-12.04)) < 0.35
    assert small_sig_db["2000Hz_db"] < -26.0

    # 2. Resonance sweep at fc = 1000 Hz (measure gain at 1000 Hz for k = 0, 2.0, 3.5)
    res_gains = {}
    for k_res in [0.0, 2.0, 3.5]:
        vcf = Sh101Ir3109Vcf()
        vcf.solve_dc(0.0, fc_test, k_res)
        n_warm = int(0.03 * sr_int)
        n_meas = int(0.03 * sr_int)
        buf = []
        v_amp = 0.01
        for i in range(n_warm + n_meas):
            x = v_amp * math.sin(TAU * fc_test * i * dt)
            y = vcf.step_dt(x, fc_test, k_res, dt)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr_int, fc_test)
        res_gains[f"k_{k_res}"] = round(db20(amp / v_amp), 3)
    assert res_gains["k_3.5"] > res_gains["k_2.0"] > res_gains["k_0.0"]

    # 3. Self-oscillation onset & settled frequency/amplitude (k_res = 4.35, fc = 880 Hz)
    vcf_osc = Sh101Ir3109Vcf()
    fc_osc = 880.0
    k_osc = 4.35
    vcf_osc.solve_dc(0.0, fc_osc, k_osc)
    n_tot = int(0.12 * sr_int)
    osc_tail = []
    for i in range(n_tot):
        # Tiny 1 mV kick on sample 0 to seed oscillation deterministically
        kick = 0.001 if i == 0 else 0.0
        y = vcf_osc.step_dt(kick, fc_osc, k_osc, dt)
        if i >= int(0.08 * sr_int):
            osc_tail.append(y)
    # Measure oscillation frequency via positive zero-crossings
    zc = []
    for i in range(1, len(osc_tail)):
        if osc_tail[i - 1] <= 0.0 and osc_tail[i] > 0.0:
            frac = -osc_tail[i - 1] / (osc_tail[i] - osc_tail[i - 1])
            zc.append(i - 1 + frac)
    assert len(zc) >= 10
    avg_period_samples = (zc[-1] - zc[0]) / float(len(zc) - 1)
    osc_freq_hz = sr_int / avg_period_samples
    osc_peak_v = max(abs(v) for v in osc_tail)
    assert abs(osc_freq_hz - fc_osc) / fc_osc < 0.025
    assert 0.15 < osc_peak_v < 2.5
    assert vcf_osc.stats.failures == 0

    # 4. Nonlinear THD sweep across input drive levels (200 Hz tone, fc = 1000 Hz, k_res = 1.5)
    thd_results = {}
    for v_drv in [0.05, 0.5, 2.0, 4.0]:
        vcf_nl = Sh101Ir3109Vcf()
        vcf_nl.solve_dc(0.0, 1000.0, 1.5)
        n_warm = int(0.02 * sr_int)
        n_meas = int(0.04 * sr_int)
        buf = []
        for i in range(n_warm + n_meas):
            x = v_drv * math.sin(TAU * 200.0 * i * dt)
            y = vcf_nl.step_dt(x, 1000.0, 1.5, dt)
            if i >= n_warm:
                buf.append(y)
        h = measure_harmonics_db(buf, sr_int, 200.0, max_harmonic=5)
        thd_results[f"drive_{v_drv}V"] = {
            "h1_dbv": round(h["abs_dbv"][0], 3),
            "h3_dbc": round(h["rel_dbc"][2], 3),
            "thd_pct": round(h["thd_pct"], 4),
            "solver_failures": vcf_nl.stats.failures,
        }
        assert vcf_nl.stats.failures == 0
    assert thd_results["drive_4.0V"]["thd_pct"] > thd_results["drive_0.5V"]["thd_pct"]

    return {
        "os_factor": os_factor,
        "small_signal_1khz_k0": small_sig_db,
        "resonance_sweep_1khz_db": res_gains,
        "self_oscillation_880hz_k4p35": {
            "target_hz": fc_osc,
            "measured_hz": round(osc_freq_hz, 2),
            "error_pct": round(100.0 * abs(osc_freq_hz - fc_osc) / fc_osc, 3),
            "settled_peak_v": round(osc_peak_v, 4),
            "solver_max_iters": vcf_osc.stats.max_iters,
            "solver_failures": vcf_osc.stats.failures,
        },
        "nonlinear_thd_200hz_fc1k_k1p5": thd_results,
    }


def verify_adsr_timing() -> Dict:
    """Verify SH-101 discrete/CMOS RC ADSR timing accuracy (10-90% & full stage)."""
    sr = HOST_RATE
    dt = 1.0 / sr
    # Attack charges toward 1.25 V overshoot rail and trips at 1.0 V:
    #   tau_a = t_att / ln(1.25 / 0.25) = t_att / ln(5)
    t_att_target = 0.020  # 20 ms
    t_dec_target = 0.080  # 80 ms (99% decay => 4.60517 * tau)
    t_rel_target = 0.050  # 50 ms
    sustain = 0.40

    att_coeff = 1.0 - math.exp(-math.log(5.0) / (t_att_target * sr))
    dec_coeff = 1.0 - math.exp(-4.605170186 / (t_dec_target * sr))
    rel_coeff = 1.0 - math.exp(-4.605170186 / (t_rel_target * sr))

    gate_samples = int(0.18 * sr)
    total_samples = int(0.30 * sr)
    stage = 0
    v = 0.0
    t_peak_s = 0.0
    v_at_gate_off = 0.0
    t_rel_90_s = 0.0

    for i in range(total_samples):
        gate = i < gate_samples
        if not gate and stage < 3:
            stage = 3
            v_at_gate_off = v
        if stage == 0:
            v += att_coeff * (1.25 - v)
            if v >= 1.0:
                v = 1.0
                stage = 1
                t_peak_s = (i + 1) * dt
        elif stage == 1:
            v += dec_coeff * (sustain - v)
            if abs(v - sustain) < 1.0e-5:
                v = sustain
                stage = 2
        elif stage == 2:
            v = sustain
        elif stage == 3:
            v += rel_coeff * (0.0 - v)
            if t_rel_90_s == 0.0 and v <= 0.1 * v_at_gate_off:
                t_rel_90_s = (i - gate_samples + 1) * dt
            if v <= 1.0e-5:
                v = 0.0
                stage = 4

    assert abs(t_peak_s - t_att_target) / t_att_target < 0.03
    assert abs(v_at_gate_off - sustain) < 0.01
    # 90% release = 2.302585 / 4.60517 = 0.50 * t_rel_target
    expected_rel_90 = 0.5 * t_rel_target
    assert abs(t_rel_90_s - expected_rel_90) / expected_rel_90 < 0.03

    return {
        "attack_target_ms": round(t_att_target * 1000.0, 2),
        "attack_measured_ms": round(t_peak_s * 1000.0, 3),
        "sustain_target": sustain,
        "sustain_at_gate_off": round(v_at_gate_off, 5),
        "release_90pct_target_ms": round(expected_rel_90 * 1000.0, 2),
        "release_90pct_measured_ms": round(t_rel_90_s * 1000.0, 3),
    }


def main() -> int:
    results = {
        "engine": "sh101",
        "revision": "rev1",
        "hardware_status": "unverified",
        "dc_operating_points": verify_dc_operating_points(),
        "cem3340_vco_and_sub_divider": verify_cem3340_and_sub_divider(),
        "ir3109_4pole_ota_vcf": verify_ir3109_filter(),
        "adsr_rc_timing": verify_adsr_timing(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
