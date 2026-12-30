#!/usr/bin/env python3
"""Offline reference circuit simulator for the Simmons SDS-V (1981) analog drum synthesizer.

Independently solves coupled nodal equations (KCL + trapezoidal capacitor companion +
damped Newton-Raphson) in SI units (volts, amps, farads, ohms, seconds) for:
  1. Pitch-bend RC decay envelope (C_bend = 1.0 uF, R_bend = 47 kOhm) + exponential VCO sweep
     with BJT differential-pair triangle-to-sine shaper
  2. CEM3320 4-pole low-pass VCF (4x C_p = 300 pF, R_in = R_f = 100 kOhm, R_leak = 20 MOhm,
     Pin 8/9 resonance OTA) under static sweep and dynamic RC filter-envelope sweep
  3. Click transient CR differentiator (C_clk = 10 nF, R_clk = 22 kOhm, tau = 220 us)
  4. Dual OTA VCA (CA3080/CEM3330 class) tone/noise balance verification
  5. Step-size convergence check (2x / 4x / 8x, requiring < 0.1 dB change)

Aligned with `references/hardware/sdsv/rev1/`:
  - +/-15 V regulated analog rails
  - Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at module output / VCF input.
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


class RcDecayEnv:
    """Trapezoidal companion solver for a 1st-order RC decay envelope (C discharging through R)."""

    def __init__(self, c_farad: float, r_ohm: float, v_init: float = 0.0) -> None:
        self.c = TrapCap(c_farad, v_init)
        self.g_r = 1.0 / max(r_ohm, 1.0)
        self.v = v_init

    def trigger(self, v_peak: float) -> None:
        self.v = v_peak
        self.c = TrapCap(self.c.c, v_peak)
        # Initial discharge current at t = 0+ is i_c(0+) = -v_peak / R
        self.c.i_prev = -v_peak * self.g_r

    def step(self, h: float) -> float:
        g_c, i_hist = self.c.companion(h)
        # KCL: g_c * v - i_hist + g_r * v = 0 => v = i_hist / (g_c + g_r)
        v_now = i_hist / (g_c + self.g_r)
        self.c.commit(v_now, h)
        self.v = v_now
        return v_now


class ClickDifferentiator:
    """Passive CR high-pass differentiator (C_clk in series, R_clk to ground) + diode clamp."""

    def __init__(self, c_farad: float = 10.0e-9, r_ohm: float = 22.0e3) -> None:
        self.c = TrapCap(c_farad, 0.0)
        self.g_r = 1.0 / max(r_ohm, 1.0)
        self.v_out = 0.0

    def step(self, v_trig: float, h: float) -> float:
        # Series capacitor between v_trig and v_out: v_cap = v_trig - v_out
        # Current into node v_out from cap = i_cap = g_c * (v_trig - v_out) - i_hist
        # KCL at v_out: i_cap = g_r * v_out
        # => (g_c + g_r) * v_out = g_c * v_trig - i_hist
        g_c, i_hist = self.c.companion(h)
        v_out = (g_c * v_trig - i_hist) / (g_c + self.g_r)
        self.c.commit(v_trig - v_out, h)
        self.v_out = v_out
        return v_out


class SdsvCem3320Vcf:
    """Simmons SDS-V CEM3320 4-pole low-pass VCF nodal model (4x 300 pF, 100 kOhm, Pin 8/9 res)."""

    def __init__(
        self,
        c_pole: float = 300.0e-12,
        r_f: float = 100.0e3,
        r_leak: float = 20.0e6,
        v_lin: float = 0.28,
        asym_bias_v: float = 0.0012,
    ) -> None:
        self.c_pole = c_pole
        self.r_f = r_f
        self.g_leak = 1.0 / r_leak
        self.v_lin = v_lin
        self.asym_bias_v = asym_bias_v
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def gm_for_cutoff(self, fc_hz: float) -> float:
        return TAU * fc_hz * self.c_pole

    def _ota_i(self, v_diff: float, gm: float) -> Tuple[float, float]:
        u = (v_diff + self.asym_bias_v) / self.v_lin
        th = math.tanh(u)
        sech2 = max(1.0e-9, 1.0 - th * th)
        u0 = self.asym_bias_v / self.v_lin
        i_val = gm * self.v_lin * (th - math.tanh(u0))
        di_dv = gm * sech2
        return i_val, di_dv

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float) -> List[float]:
        gm = self.gm_for_cutoff(fc_hz)

        def eval_dc(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            inputs = [v_in - k_res * v[3], v[0], v[1], v[2]]
            for s in range(4):
                i_ota, di = self._ota_i(inputs[s] - v[s], gm)
                res[s] = self.g_leak * v[s] - i_ota
                jac[s][s] = self.g_leak + di
                if s == 0:
                    jac[0][3] += k_res * di
                else:
                    jac[s][s - 1] -= di
            return res, jac

        sol, ok, _ = damped_newton(
            self.v_nodes, eval_dc, i_scale=1.0e-12, max_iters=16
        )
        assert ok, "SDS-V CEM3320 DC operating point failed"
        self.v_nodes = sol
        for s in range(4):
            self.caps[s] = TrapCap(self.c_pole, sol[s])
        return sol[:]

    def _step_once(self, v_in: float, fc_hz: float, k_res: float, h: float) -> bool:
        gm = self.gm_for_cutoff(fc_hz)
        comps = [cap.companion(h) for cap in self.caps]
        v_fb_lim = 2.4

        def eval_4(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            th_fb = math.tanh(v[3] / v_fb_lim)
            v_fb = v_fb_lim * th_fb
            dv_fb = max(1.0e-9, 1.0 - th_fb * th_fb)

            inputs = [v_in - k_res * v_fb, v[0], v[1], v[2]]
            for s in range(4):
                g_c, i_hist = comps[s]
                i_ota, di = self._ota_i(inputs[s] - v[s], gm)
                i_cap = g_c * v[s] - i_hist
                res[s] = i_cap + self.g_leak * v[s] - i_ota
                jac[s][s] = g_c + self.g_leak + di
                if s == 0:
                    jac[0][3] += k_res * dv_fb * di
                else:
                    jac[s][s - 1] -= di
            return res, jac

        sol, ok, _ = damped_newton(
            self.v_nodes, eval_4, i_scale=1.0e-11, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v_nodes = sol
        for s in range(4):
            self.caps[s].commit(sol[s], h)
        return True

    def step(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, k_res, h):
            return self.v_nodes[3]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v_nodes[3]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[3]


def ota_vca(v_sig: float, i_ctrl_norm: float, v_lin: float = 0.85) -> float:
    """Soft-saturating CA3080/CEM3330 OTA VCA transfer function."""
    gain = max(0.0, i_ctrl_norm)
    return gain * v_lin * math.tanh(v_sig / v_lin)


def run_vco_pitch_bend_bench() -> Dict:
    """Verify RC pitch-bend envelope + exponential VCO sweep + BJT sine shaper."""
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    c_bend = 1.0e-6
    r_bend = 47.0e3  # tau = 47.0 ms
    tau = c_bend * r_bend
    env = RcDecayEnv(c_bend, r_bend)
    env.trigger(5.0)  # 5 V peak bend CV -> +2.5 octaves at 0.5 oct/V

    f_base = 80.0  # Classic SDS-V tom/bass base frequency (Hz)
    oct_per_v = 0.5

    probe_times_ms = [0.0, 10.0, 47.0, 94.0, 188.0]
    probe_idx = {int(round(t * 1.0e-3 * sr)): t for t in probe_times_ms}
    max_steps = int(round(0.200 * sr))

    phase = 0.0
    trajectory = []
    max_env_err = 0.0
    shaper_buf = []

    for i in range(max_steps + 1):
        t_s = i * h
        v_env = env.v if i == 0 else env.step(h)
        v_exact = 5.0 * math.exp(-t_s / tau)
        max_env_err = max(max_env_err, abs(v_env - v_exact))
        f_inst = f_base * (2.0 ** (v_env * oct_per_v))

        if i in probe_idx:
            trajectory.append(
                {
                    "t_ms": probe_idx[i],
                    "v_env_v": round(v_env, 5),
                    "v_exact_v": round(v_exact, 5),
                    "freq_hz": round(f_inst, 3),
                }
            )

        # Triangle-core integrator -> BJT differential-pair sine shaper (drive = 2.0 * V_T * 1.45)
        phase = (phase + f_inst * h) % 1.0
        tri = 1.0 - 4.0 * abs(phase - 0.5)  # [-1, +1]
        v_shaped = 2.0 * math.tanh(tri * 1.45) / math.tanh(1.45)
        if i >= int(0.150 * sr):
            shaper_buf.append(v_shaped)

    # Measure steady-state harmonic spectrum of BJT triangle-to-sine shaper at constant f_base
    steady_buf = []
    ph = 0.0
    n_steady = int(0.050 * sr)  # exact 4 cycles at 80 Hz
    for _ in range(n_steady):
        tri = 1.0 - 4.0 * abs(ph - 0.5)
        v_shaped = 2.0 * math.tanh(tri * 1.45) / math.tanh(1.45)
        steady_buf.append(v_shaped)
        ph = (ph + f_base * h) % 1.0
    hm = measure_harmonics_db(steady_buf, sr, f_base, 5)

    assert max_env_err < 1.0e-3, f"RC pitch bend error too large: {max_env_err}"
    assert trajectory[0]["freq_hz"] > trajectory[-1]["freq_hz"] * 4.0

    return {
        "c_bend_uf": 1.0,
        "r_bend_kohm": 47.0,
        "tau_ms": round(tau * 1.0e3, 3),
        "f_base_hz": f_base,
        "max_rc_env_error_v": round(max_env_err, 7),
        "sweep_trajectory": trajectory,
        "bjt_sine_shaper_harmonics_at_80hz": {
            "h1_dbv": round(hm["abs_dbv"][0], 2),
            "h2_dbc": round(hm["rel_dbc"][1], 2),
            "h3_dbc": round(hm["rel_dbc"][2], 2),
            "h5_dbc": round(hm["rel_dbc"][4], 2),
            "thd_pct": round(hm["thd_pct"], 3),
        },
    }


def run_cem3320_drum_vcf_bench() -> Dict:
    """Verify CEM3320 4-pole VCF step-size convergence, resonance sweep, and dynamic envelope sweep."""
    # 1. Step-size convergence (2x / 4x / 8x)
    conv_gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        flt = SdsvCem3320Vcf()
        flt.solve_dc(0.0, 1500.0, 2.2)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.02 * math.sin(TAU * 400.0 * i * h)
            y = flt.step(x, 1500.0, 2.2, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 400.0)
        conv_gains[f"{os_fac}x"] = round(db20(amp / 0.02), 5)

    delta_2x_4x = abs(conv_gains["2x"] - conv_gains["4x"])
    delta_4x_8x = abs(conv_gains["4x"] - conv_gains["8x"])
    assert delta_4x_8x < 0.1, f"SDS-V CEM3320 convergence failed: {delta_4x_8x} dB"

    # 2. Cutoff & resonance gain matrix (drum filter range 400 Hz .. 6000 Hz)
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    cutoffs = [400.0, 1200.0, 3000.0, 6000.0]
    resonances = [0.0, 1.5, 2.8, 3.6]
    matrix = []
    for fc in cutoffs:
        row = {"fc_hz": fc, "gain_at_fc_db": {}}
        for k_res in resonances:
            flt = SdsvCem3320Vcf()
            flt.solve_dc(0.0, fc, k_res)
            n_warm = int(0.015 * sr)
            n_meas = int(0.015 * sr)
            buf = []
            for i in range(n_warm + n_meas):
                x = 0.005 * math.sin(TAU * fc * i * h)
                y = flt.step(x, fc, k_res, h)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, sr, fc)
            row["gain_at_fc_db"][f"k={k_res:.1f}"] = round(db20(amp / 0.005), 3)
        matrix.append(row)

    # 3. Dynamic filter sweep envelope (5500 Hz -> 450 Hz, tau = 33 ms)
    f_env = RcDecayEnv(1.0e-6, 33.0e3)
    f_env.trigger(1.0)
    flt_dyn = SdsvCem3320Vcf()
    flt_dyn.solve_dc(0.0, 5500.0, 2.5)
    n_dyn = int(0.100 * sr)
    early_sq = 0.0
    late_sq = 0.0
    early_n = int(0.015 * sr)
    late_start = int(0.070 * sr)
    for i in range(n_dyn):
        ev = f_env.v if i == 0 else f_env.step(h)
        fc_t = 450.0 * (12.22 ** ev)  # 5500 Hz -> 450 Hz exponential sweep
        # Deterministic broadband-like multi-sine probe (1.2 kHz + 3.2 kHz)
        t_s = i * h
        x = 0.08 * math.sin(TAU * 1200.0 * t_s) + 0.08 * math.sin(TAU * 3200.0 * t_s)
        y = flt_dyn.step(x, fc_t, 2.5, h)
        if i < early_n:
            early_sq += y * y
        elif i >= late_start:
            late_sq += y * y
    early_rms = math.sqrt(early_sq / max(early_n, 1))
    late_rms = math.sqrt(late_sq / max(n_dyn - late_start, 1))
    assert early_rms > late_rms * 3.0, "Filter sweep did not close over time"

    return {
        "convergence_passband_db": conv_gains,
        "delta_2x_4x_db": round(delta_2x_4x, 5),
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "cutoff_resonance_matrix_db": matrix,
        "dynamic_sweep_5500hz_to_450hz": {
            "early_rms_v": round(early_rms, 5),
            "late_rms_v": round(late_rms, 5),
            "sweep_attenuation_db": round(db20(early_rms / max(late_rms, 1.0e-12)), 2),
            "max_newton_iters": flt_dyn.stats.max_iters,
            "retries": flt_dyn.stats.half_step_retries,
            "failures": flt_dyn.stats.failures,
        },
    }


def run_click_transient_bench() -> Dict:
    """Verify SDS-V CR differentiator click circuit (C = 10 nF, R = 22 kOhm, tau = 220 us)."""
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    c_clk = 10.0e-9
    r_clk = 22.0e3
    tau = c_clk * r_clk  # 220 us
    clk = ClickDifferentiator(c_clk, r_clk)

    # 2.5 ms +10 V trigger pulse with 40 us rise time
    n_tot = int(0.004 * sr)
    t_rise = 40.0e-6
    t_pulse = 2.5e-3
    peak_pos = 0.0
    peak_time_us = 0.0
    v_at_1ms = 0.0
    idx_1ms = int(round(1.0e-3 * sr))

    for i in range(n_tot):
        t_s = i * h
        if t_s < t_rise:
            v_trig = 10.0 * (t_s / t_rise)
        elif t_s < t_pulse:
            v_trig = 10.0
        else:
            v_trig = 0.0
        v_out = clk.step(v_trig, h)
        if v_out > peak_pos:
            peak_pos = v_out
            peak_time_us = t_s * 1.0e6
        if i == idx_1ms:
            v_at_1ms = v_out

    assert peak_pos > 7.0, f"Click peak too small: {peak_pos}"
    assert abs(v_at_1ms) < 0.25 * peak_pos, "Click did not decay within 1 ms"

    return {
        "c_clk_nf": 10.0,
        "r_clk_kohm": 22.0,
        "tau_us": round(tau * 1.0e6, 2),
        "trigger_v": 10.0,
        "peak_v": round(peak_pos, 4),
        "peak_time_us": round(peak_time_us, 2),
        "level_at_1ms_v": round(v_at_1ms, 5),
    }


def run_tone_noise_balance_bench() -> Dict:
    """Verify dual OTA VCA tone/noise balance linearity and monotonic spectral shift."""
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    n_samp = int(0.050 * sr)

    # Deterministic LCG noise source (reproducible across Python versions)
    state = 0x123456789ABCDEF1

    def next_noise() -> float:
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        u = ((state >> 33) / float((1 << 31) - 1)) * 2.0 - 1.0
        return u

    results = []
    for bal in [0.0, 0.25, 0.5, 0.75, 1.0]:
        tone_sq = 0.0
        noise_sq = 0.0
        mix_sq = 0.0
        state = 0x123456789ABCDEF1
        for i in range(n_samp):
            v_tone = 0.6 * math.sin(TAU * 140.0 * i * h)
            v_noise = 0.6 * next_noise()
            t_out = ota_vca(v_tone, 1.0 - bal)
            n_out = ota_vca(v_noise, bal)
            m_out = t_out + n_out
            tone_sq += t_out * t_out
            noise_sq += n_out * n_out
            mix_sq += m_out * m_out
        results.append(
            {
                "balance": bal,
                "tone_rms_v": round(math.sqrt(tone_sq / n_samp), 5),
                "noise_rms_v": round(math.sqrt(noise_sq / n_samp), 5),
                "mix_rms_v": round(math.sqrt(mix_sq / n_samp), 5),
            }
        )

    assert results[0]["noise_rms_v"] == 0.0 and results[0]["tone_rms_v"] > 0.3
    assert results[-1]["tone_rms_v"] == 0.0 and results[-1]["noise_rms_v"] > 0.25
    return {"balance_sweep": results}


def main() -> int:
    results = {
        "instrument": "Simmons SDS-V (1981)",
        "revision": "rev1",
        "boundary_volts_per_retake_unit": 2.0,
        "vco_pitch_bend": run_vco_pitch_bend_bench(),
        "cem3320_drum_vcf": run_cem3320_drum_vcf_bench(),
        "click_transient": run_click_transient_bench(),
        "tone_noise_balance": run_tone_noise_balance_bench(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
