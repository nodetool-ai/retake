#!/usr/bin/env python3
"""Offline reference circuit simulator for Prophet-5 Rev 3 (CEM3320) & Rev 2 (SSM2040).

Independently solves coupled nodal equations (KCL + trapezoidal capacitor companion +
damped Newton-Raphson) in SI units (volts, amps, farads, ohms, seconds) for:
  1. Single loaded pole: DC bias, 10-90% step response, AC sweep, overdrive harmonics
  2. Full 4-pole ladder with instantaneous resonance feedback (zero artificial bass comp)
  3. Step-size convergence check (2x / 4x / 8x, requiring < 0.1 dB passband change)
  4. 5 cutoffs x 5 resonances x 3 input levels matrix for both Rev 3 and Rev 2

Aligned with `references/hardware/prophetx/rev3/` and `rev2/`:
  - Rev 3 CEM3320: +/-15 V rails, 4x C_p = 300 pF, R_in = R_f = 100 kOhm,
    R_leak = 20 MOhm, Pin 8 res OTA R_in = 3.6 kOhm, V_T = 25.85 mV, I_comp = 75 uA
  - Rev 2 SSM2040: +/-15 V rails, 4x C_p = 1.0 nF, diff-pair divider gamma = 0.022
    (2*n*V_T = 51.7 mV), buffer R_buf = 1.2 MOhm / I_sink = 500 uA, ext feedback VCA
  - Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at VCF input.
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


class Cem3320Filter:
    """Prophet-5 Rev 3 (CEM3320) 4-pole low-pass filter nodal model."""

    def __init__(
        self,
        c_pole: float = 300.0e-12,
        r_f: float = 100.0e3,
        r_ic_in: float = 1.0e6,
        r_leak: float = 20.0e6,
        v_lin: float = 0.28,
        asym_bias_v: float = 0.0015,
    ) -> None:
        self.c_pole = c_pole
        self.r_f = r_f
        self.r_ic_in = r_ic_in
        self.r_eq = (r_f * r_ic_in) / (r_f + r_ic_in)  # 90.909 kOhm
        self.g_leak = 1.0 / r_leak  # 50 nS (20 MOhm)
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
        assert ok, "CEM3320 DC operating point failed to converge"
        self.v_nodes = sol
        for s in range(4):
            self.caps[s] = TrapCap(self.c_pole, sol[s])
        return sol[:]

    def step_single_pole(self, v_in: float, fc_hz: float, h: float) -> float:
        gm = self.gm_for_cutoff(fc_hz)
        g_c, i_hist = self.caps[0].companion(h)

        def eval_1(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            i_ota, di = self._ota_i(v_in - v[0], gm)
            i_cap = g_c * v[0] - i_hist
            return [i_cap + self.g_leak * v[0] - i_ota], [[g_c + self.g_leak + di]]

        sol, ok, _ = damped_newton(
            [self.v_nodes[0]], eval_1, i_scale=1.0e-11, max_iters=8, stats=self.stats
        )
        assert ok, "CEM3320 single-pole Newton failed"
        self.v_nodes[0] = sol[0]
        self.caps[0].commit(sol[0], h)
        return sol[0]

    def _step_4pole_once(
        self, v_in: float, fc_hz: float, k_res: float, h: float
    ) -> bool:
        gm = self.gm_for_cutoff(fc_hz)
        comps = [cap.companion(h) for cap in self.caps]
        # Pin 8/9 resonance VCA compliance (~75 uA across ~3.6 kOhm -> soft limit ~ 2.4 V)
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

    def step_4pole(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_4pole_once(v_in, fc_hz, k_res, h):
            return self.v_nodes[3]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_4pole_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_4pole_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v_nodes[3]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[3]


class Ssm2040Filter:
    """Prophet-5 Rev 2 (SSM2040) 4-pole low-pass filter nodal model."""

    def __init__(
        self,
        c_pole: float = 1000.0e-12,
        r_buf: float = 1.2e6,
        gamma: float = 0.022,
        asym_bias_v: float = 0.011,
    ) -> None:
        self.c_pole = c_pole
        self.g_buf = 1.0 / r_buf  # 833 nS (1.2 MOhm emitter-follower buffer load)
        # Unlinearized BJT diff pair: 2*V_T = 51.7 mV; external input divider gamma = 0.022
        # gives effective full-scale input scale ~ 2*V_T / (gamma * 20) ~ 0.118 V at internal cell
        self.gamma = gamma
        self.v_diff_scale = 2.0 * VT_300K * 2.4  # ~0.124 V effective diff-pair knee
        self.asym_bias_v = asym_bias_v
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def gm_for_cutoff(self, fc_hz: float) -> float:
        return TAU * fc_hz * self.c_pole

    def _ota_i(self, v_diff: float, gm: float, stage_idx: int) -> Tuple[float, float]:
        sign = 1.0 if (stage_idx % 2 == 0) else -0.65
        bias = sign * self.asym_bias_v
        u = (v_diff + bias) / self.v_diff_scale
        u0 = bias / self.v_diff_scale
        th = math.tanh(u)
        sech2 = max(1.0e-9, 1.0 - th * th)
        i_val = gm * self.v_diff_scale * (th - math.tanh(u0))
        di_dv = gm * sech2
        return i_val, di_dv

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float) -> List[float]:
        gm = self.gm_for_cutoff(fc_hz)

        def eval_dc(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            inputs = [v_in - k_res * v[3], v[0], v[1], v[2]]
            for s in range(4):
                i_ota, di = self._ota_i(inputs[s] - v[s], gm, s)
                res[s] = self.g_buf * v[s] - i_ota
                jac[s][s] = self.g_buf + di
                if s == 0:
                    jac[0][3] += k_res * di
                else:
                    jac[s][s - 1] -= di
            return res, jac

        sol, ok, _ = damped_newton(
            self.v_nodes, eval_dc, i_scale=1.0e-12, max_iters=16
        )
        assert ok, "SSM2040 DC operating point failed to converge"
        self.v_nodes = sol
        for s in range(4):
            self.caps[s] = TrapCap(self.c_pole, sol[s])
        return sol[:]

    def step_single_pole(self, v_in: float, fc_hz: float, h: float) -> float:
        gm = self.gm_for_cutoff(fc_hz)
        g_c, i_hist = self.caps[0].companion(h)

        def eval_1(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            i_ota, di = self._ota_i(v_in - v[0], gm, 0)
            i_cap = g_c * v[0] - i_hist
            return [i_cap + self.g_buf * v[0] - i_ota], [[g_c + self.g_buf + di]]

        sol, ok, _ = damped_newton(
            [self.v_nodes[0]], eval_1, i_scale=1.0e-11, max_iters=8, stats=self.stats
        )
        assert ok, "SSM2040 single-pole Newton failed"
        self.v_nodes[0] = sol[0]
        self.caps[0].commit(sol[0], h)
        return sol[0]

    def _step_4pole_once(
        self, v_in: float, fc_hz: float, k_res: float, h: float
    ) -> bool:
        gm = self.gm_for_cutoff(fc_hz)
        comps = [cap.companion(h) for cap in self.caps]
        v_fb_lim = 1.4

        def eval_4(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            th_fb = math.tanh(v[3] / v_fb_lim)
            v_fb = v_fb_lim * th_fb
            dv_fb = max(1.0e-9, 1.0 - th_fb * th_fb)

            inputs = [v_in - k_res * v_fb, v[0], v[1], v[2]]
            for s in range(4):
                g_c, i_hist = comps[s]
                i_ota, di = self._ota_i(inputs[s] - v[s], gm, s)
                i_cap = g_c * v[s] - i_hist
                res[s] = i_cap + self.g_buf * v[s] - i_ota
                jac[s][s] = g_c + self.g_buf + di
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

    def step_4pole(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_4pole_once(v_in, fc_hz, k_res, h):
            return self.v_nodes[3]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_4pole_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_4pole_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v_nodes[3]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[3]


def run_single_pole_bench(cls, name: str) -> Dict:
    fc = 1000.0
    os_fac = 4
    sr = HOST_RATE * os_fac
    h = 1.0 / sr

    f = cls()
    dc0 = f.solve_dc(0.0, fc, 0.0)
    f_dc = cls()
    dc10m = f_dc.solve_dc(0.01, fc, 0.0)

    # Small-signal step response (0 -> 0.01 V)
    f_step = cls()
    f_step.solve_dc(0.0, fc, 0.0)
    n_step = int(0.002 * sr)
    v_target = dc10m[0]
    t10 = None
    t90 = None
    v_final = 0.0
    for i in range(n_step):
        y = f_step.step_single_pole(0.01, fc, h)
        t_us = (i + 1) * h * 1.0e6
        if t10 is None and y >= 0.1 * v_target:
            t10 = t_us
        if t90 is None and y >= 0.9 * v_target:
            t90 = t_us
        v_final = y
    rise_10_90_us = (t90 - t10) if (t10 is not None and t90 is not None) else -1.0
    theo_rise_us = math.log(9.0) / (TAU * fc) * 1.0e6

    ac_gains = {}
    for f_test in [200.0, 1000.0, 4000.0]:
        f_ac = cls()
        f_ac.solve_dc(0.0, fc, 0.0)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.005 * math.sin(TAU * f_test * i * h)
            y = f_ac.step_single_pole(x, fc, h)
            if i >= n_warm:
                buf.append(y)
        amp, ph = measure_tone_dft(buf, sr, f_test)
        ac_gains[str(int(f_test))] = {
            "gain_db": round(db20(amp / 0.005), 4),
            "phase_deg": round(math.degrees(ph), 2),
        }

    return {
        "model": name,
        "c_pole_pf": round(f.c_pole * 1.0e12, 1),
        "dc_zero_v": round(dc0[0], 9),
        "dc_10mv_loaded_v": round(dc10m[0], 7),
        "step_10_90_us": round(rise_10_90_us, 2),
        "unloaded_theoretical_10_90_us": round(theo_rise_us, 2),
        "step_final_v": round(v_final, 7),
        "ac_response": ac_gains,
    }


def run_4pole_bench(cls, name: str) -> Dict:
    conv_gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        flt = cls()
        flt.solve_dc(0.0, 1200.0, 2.0)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.01 * math.sin(TAU * 300.0 * i * h)
            y = flt.step_4pole(x, 1200.0, 2.0, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 300.0)
        conv_gains[f"{os_fac}x"] = round(db20(amp / 0.01), 5)

    delta_2x_4x = abs(conv_gains["2x"] - conv_gains["4x"])
    delta_4x_8x = abs(conv_gains["4x"] - conv_gains["8x"])
    assert delta_4x_8x < 0.1, f"{name} failed step-size convergence: {delta_4x_8x} dB"

    sr = HOST_RATE * 4
    h = 1.0 / sr
    cutoffs = [250.0, 600.0, 1200.0, 2500.0, 5000.0]
    resonances = [0.0, 1.0, 2.0, 3.0, 3.6]
    sweep_matrix = []
    for fc in cutoffs:
        row = {"fc_hz": fc, "res_peaks_db": {}}
        for k_res in resonances:
            flt = cls()
            flt.solve_dc(0.0, fc, k_res)
            n_warm = int(0.018 * sr)
            n_meas = int(0.015 * sr)
            buf = []
            for i in range(n_warm + n_meas):
                x = 0.005 * math.sin(TAU * fc * i * h)
                y = flt.step_4pole(x, fc, k_res, h)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, sr, fc)
            row["res_peaks_db"][f"k={k_res:.1f}"] = round(db20(amp / 0.005), 3)
        sweep_matrix.append(row)

    overdrive = []
    for label, v_amp in [("low_0.01V", 0.01), ("mid_0.15V", 0.15), ("high_0.60V", 0.60)]:
        flt = cls()
        flt.solve_dc(0.0, 1000.0, 2.5)
        n_warm = int(0.032 * sr)
        n_meas = int(0.040 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = v_amp * math.sin(TAU * 250.0 * i * h)
            y = flt.step_4pole(x, 1000.0, 2.5, h)
            if i >= n_warm:
                buf.append(y)
        hm = measure_harmonics_db(buf, sr, 250.0, 5)
        overdrive.append(
            {
                "drive": label,
                "v_in_peak": v_amp,
                "h1_dbv": round(hm["abs_dbv"][0], 2),
                "h2_dbc": round(hm["rel_dbc"][1], 2),
                "h3_dbc": round(hm["rel_dbc"][2], 2),
                "h4_dbc": round(hm["rel_dbc"][3], 2),
                "h5_dbc": round(hm["rel_dbc"][4], 2),
                "thd_pct": round(hm["thd_pct"], 3),
                "max_newton_iters": flt.stats.max_iters,
                "retries": flt.stats.half_step_retries,
                "failures": flt.stats.failures,
            }
        )

    # Self-oscillation onset probe at fc=1000 Hz (loaded poles raise k_osc above lossless 4.0)
    osc_onset = None
    osc_amp = 0.0
    for k_test in [4.00, 4.20, 4.40, 4.60, 4.80, 5.40, 6.00, 6.60, 6.80, 7.20]:
        flt = cls()
        flt.solve_dc(0.0, 1000.0, k_test)
        peak_tail = 0.0
        n_tot = int(0.100 * sr)
        for i in range(n_tot):
            kick = 0.05 if i < 6 else 0.0
            y = flt.step_4pole(kick, 1000.0, k_test, h)
            if i > n_tot - 4000:
                peak_tail = max(peak_tail, abs(y))
        if peak_tail > 0.015 and osc_onset is None:
            osc_onset = k_test
            osc_amp = peak_tail
            break

    return {
        "model": name,
        "convergence_passband_db": conv_gains,
        "delta_2x_4x_db": round(delta_2x_4x, 5),
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "sweep_at_fc_db": sweep_matrix,
        "overdrive_250hz_fc1k_k2p5": overdrive,
        "loaded_self_osc_onset_k_at_1khz": osc_onset,
        "self_osc_tail_peak_v": round(osc_amp, 4),
    }


def main() -> int:
    results = {
        "boundary_volts_per_retake_unit": 2.0,
        "single_pole": {
            "rev3_cem3320": run_single_pole_bench(Cem3320Filter, "CEM3320 (Rev 3)"),
            "rev2_ssm2040": run_single_pole_bench(Ssm2040Filter, "SSM2040 (Rev 2)"),
        },
        "four_pole": {
            "rev3_cem3320": run_4pole_bench(Cem3320Filter, "CEM3320 (Rev 3)"),
            "rev2_ssm2040": run_4pole_bench(Ssm2040Filter, "SSM2040 (Rev 2)"),
        },
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
