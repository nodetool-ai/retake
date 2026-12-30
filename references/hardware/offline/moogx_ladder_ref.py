#!/usr/bin/env python3
"""Offline reference simulator for Minimoog Model D (Board 4 / 304C) mixer & 4-stage ladder.

Aligned with `references/hardware/moogx/model-d/`:
  - +/-10 V rails (Board 4 Filter/Mixer PCB)
  - Mixer summing & discrete Q1 (CE) + Q2 (EF) BJT stage:
      * 5x 25 kOhm linear pots (R_s: 1 kOhm osc, 2.2 kOhm noise, 1 kOhm ext; R_sum: 33 kOhm osc/ext, 12 kOhm noise)
      * C_in = 4.7 uF, Q1 CE + Q2 EF: R_c = 4.7 kOhm, R_e = 470 Ohm, R_f = 82 kOhm,
        R_b2 = 33 kOhm, R_e2 = 4.7 kOhm, 2N3904/2N3392 (I_s = 1e-14 A, beta_F = 200,
        beta_R = 4, V_T = 25.85 mV), C_out = 4.7 uF
      * Ladder input attenuator: R_att = 10 kOhm / R_shunt = 220 Ohm || ladder base r_pi
  - Coupled 4-stage NPN transistor ladder:
      * 4x C = 0.068 uF, I_bias = 4 * V_T * C * 2*pi*f_c, alpha_F = 200/201
      * Output buffer load R_out = 1 MOhm, diff amp gain A_diff = 22 V/V
      * Inverting emphasis k_emp in [0, 4.35] (natural bass loss 1/(1+k))
  - External feedback (explicitly separated from unpatched):
      * VCA V_clip = 2.2 V, C_hp = 47 uF, R_ext_in = 47 kOhm, C_ext = 1 uF, overload lamp > 1.7 Vpk
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 1.0 V at VCA output.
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


def bjt_ebers_moll(
    vbe: float, vbc: float, i_s: float = 1.0e-14, beta_f: float = 200.0, beta_r: float = 4.0, vt: float = VT_300K
) -> Tuple[float, float, float, float, float, float]:
    """Ebers-Moll NPN BJT currents (i_c, i_b) and partial derivatives w.r.t. (vbe, vbc)."""
    # Smoothly clamp exponential exponents to prevent overflow in Newton exploration
    def safe_exp(x: float) -> Tuple[float, float]:
        if x > 38.0:
            e = math.exp(38.0)
            return e * (1.0 + (x - 38.0)), e
        if x < -40.0:
            return math.exp(-40.0), math.exp(-40.0)
        e = math.exp(x)
        return e, e

    ef, def_dx = safe_exp(vbe / vt)
    er, der_dx = safe_exp(vbc / vt)
    def_dvbe = def_dx / vt
    der_dvbc = der_dx / vt

    alpha_f = beta_f / (beta_f + 1.0)
    alpha_r = beta_r / (beta_r + 1.0)

    # Transport formulation:
    # i_f = i_s * (exp(vbe/vt) - 1), i_r = i_s * (exp(vbc/vt) - 1)
    # i_c = i_f - i_r / alpha_r
    # i_b = i_f / beta_f + i_r / beta_r
    i_f = i_s * (ef - 1.0)
    i_r = i_s * (er - 1.0)
    di_f = i_s * def_dvbe
    di_r = i_s * der_dvbc

    i_c = i_f - i_r / alpha_r
    i_b = i_f / beta_f + i_r / beta_r

    dic_dvbe = di_f
    dic_dvbc = -di_r / alpha_r
    dib_dvbe = di_f / beta_f
    dib_dvbc = di_r / beta_r
    return i_c, i_b, dic_dvbe, dic_dvbc, dib_dvbe, dib_dvbc


class MinimoogDiscreteMixer:
    """Q1 (common-emitter) + Q2 (emitter-follower) BJT mixer on +10 V rail.

    Topology (DC feedback bias from Q1 collector via R_f = 82 kOhm + R_b2 = 33 kOhm divider
    to Q1 base, Q1 collector load R_c = 4.7 kOhm to +10 V, Q1 emitter R_e = 470 Ohm to GND;
    Q2 emitter follower base on Q1 collector, collector to +10 V, emitter R_e2 = 4.7 kOhm to GND).
    """

    def __init__(
        self,
        v_cc: float = 10.0,
        r_c: float = 4700.0,
        r_e: float = 470.0,
        r_f: float = 82000.0,
        r_b2: float = 33000.0,
        r_e2: float = 4700.0,
        r_sum: float = 33000.0,
        i_s: float = 1.0e-14,
        beta_f: float = 200.0,
        beta_r: float = 4.0,
    ) -> None:
        self.v_cc = v_cc
        self.r_c = r_c
        self.r_e = r_e
        self.r_f = r_f
        self.r_b2 = r_b2
        self.r_e2 = r_e2
        self.r_sum = r_sum
        self.i_s = i_s
        self.beta_f = beta_f
        self.beta_r = beta_r
        self.dc = self.solve_dc()
        self.dc_x1 = 0.0
        self.dc_y1 = 0.0

    def _solve_node_state(self, v_ac_in: float, x_init: List[float]) -> List[float]:
        """Solve 4-node KCL for [Vb1, Ve1, Vc1, Ve2] given AC voltage injected through r_sum."""
        g_c = 1.0 / self.r_c
        g_e = 1.0 / self.r_e
        g_f = 1.0 / self.r_f
        g_b2 = 1.0 / self.r_b2
        g_e2 = 1.0 / self.r_e2
        g_in = 0.0 if v_ac_in == 0.0 else (1.0 / self.r_sum)

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vb1, ve1, vc1, ve2 = x
            ic1, ib1, dic1_be, dic1_bc, dib1_be, dib1_bc = bjt_ebers_moll(
                vb1 - ve1, vb1 - vc1, self.i_s, self.beta_f, self.beta_r
            )
            ic2, ib2, dic2_be, dic2_bc, dib2_be, dib2_bc = bjt_ebers_moll(
                vc1 - ve2, vc1 - self.v_cc, self.i_s, self.beta_f, self.beta_r
            )

            # Node 0 (Vb1): ib1 + (vb1 - vc1)*g_f + vb1*g_b2 + (vb1 - v_ac_in - dc_vb1)*g_in = 0
            # Note: AC coupling cap C_in holds DC voltage Vb1_dc so AC source injects (vb1 - (v_dc + v_ac_in))*g_in
            vb1_dc = x_init[0]
            r0 = ib1 + (vb1 - vc1) * g_f + vb1 * g_b2 + (vb1 - (vb1_dc + v_ac_in)) * g_in
            # Node 1 (Ve1): ve1*g_e - (ic1 + ib1) = 0
            r1 = ve1 * g_e - (ic1 + ib1)
            # Node 2 (Vc1): (vc1 - v_cc)*g_c + (vc1 - vb1)*g_f + ic1 + ib2 = 0
            r2 = (vc1 - self.v_cc) * g_c + (vc1 - vb1) * g_f + ic1 + ib2
            # Node 3 (Ve2): ve2*g_e2 - (ic2 + ib2) = 0
            r3 = ve2 * g_e2 - (ic2 + ib2)

            j = [[0.0] * 4 for _ in range(4)]
            # d(r0)/d(vb1, ve1, vc1, ve2)
            j[0][0] = dib1_be + dib1_bc + g_f + g_b2 + g_in
            j[0][1] = -dib1_be
            j[0][2] = -dib1_bc - g_f

            # d(r1)/d(...)
            j[1][0] = -(dic1_be + dic1_bc + dib1_be + dib1_bc)
            j[1][1] = g_e + (dic1_be + dib1_be)
            j[1][2] = dic1_bc + dib1_bc

            # d(r2)/d(...)
            j[2][0] = -g_f + dic1_be + dic1_bc
            j[2][1] = -dic1_be
            j[2][2] = g_c + g_f - dic1_bc + dib2_be + dib2_bc
            j[2][3] = -dib2_be

            # d(r3)/d(...)
            j[3][2] = -(dic2_be + dic2_bc + dib2_be + dib2_bc)
            j[3][3] = g_e2 + (dic2_be + dib2_be)
            return [r0, r1, r2, r3], j

        sol, ok, _ = damped_newton(x_init, eval_kcl, i_scale=1.0e-10, max_iters=24)
        assert ok, f"Discrete mixer KCL failed to converge at v_ac_in={v_ac_in}"
        return sol

    def solve_dc(self) -> Dict[str, float]:
        sol = self._solve_node_state(0.0, [1.13, 0.48, 5.07, 4.39])
        vb1, ve1, vc1, ve2 = sol
        ic1, ib1, *_ = bjt_ebers_moll(vb1 - ve1, vb1 - vc1, self.i_s, self.beta_f, self.beta_r)
        return {
            "v_b1": vb1,
            "v_e1": ve1,
            "v_c1": vc1,
            "v_out_e2": ve2,
            "i_c1_ma": ic1 * 1000.0,
            "i_b1_ua": ib1 * 1.0e6,
            "z_in_est_ohm": self.r_sum,
        }

    def eval_transfer_v(self, v_in: float) -> float:
        """Evaluate AC output voltage at Q2 emitter (relative to DC) fed into ladder attenuator."""
        x0 = [self.dc["v_b1"], self.dc["v_e1"], self.dc["v_c1"], self.dc["v_out_e2"]]
        sol = self._solve_node_state(v_in, x0)
        return sol[3] - self.dc["v_out_e2"]

    def process_to_ladder_v(self, v_in: float, sr: float) -> float:
        """Run mixer stage + 10k/220 Ohm ladder input attenuator + AC coupling."""
        v_mix_ac = self.eval_transfer_v(v_in)
        # Attenuator R_att = 10 kOhm / R_shunt = 220 Ohm => factor 220 / 10220 = 0.0215264
        v_att = v_mix_ac * (220.0 / (10000.0 + 220.0))
        c = math.exp(-TAU * 10.0 / sr)
        y = v_att - self.dc_x1 + c * self.dc_y1
        self.dc_x1 = v_att
        self.dc_y1 = y
        return y


class MinimoogLadder:
    """Coupled 4-stage Minimoog Model D NPN transistor ladder filter."""

    def __init__(
        self,
        c_rung: float = 0.068e-6,
        vt: float = VT_300K,
        beta_f: float = 200.0,
        a_diff: float = 22.0,
        r_out: float = 1.0e6,
    ) -> None:
        self.c_rung = c_rung
        self.vt = vt
        self.two_vt = 2.0 * vt
        self.alpha_f = beta_f / (beta_f + 1.0)
        self.a_diff = a_diff
        self.g_out = 1.0 / r_out
        self.caps = [TrapCap(c_rung, 0.0) for _ in range(4)]
        self.v = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def i_bias_for_cutoff(self, fc_hz: float) -> float:
        return 4.0 * self.c_rung * self.vt * TAU * fc_hz

    def _step_once(self, v_in: float, fc_hz: float, k_emp: float, h: float) -> bool:
        i_half = 0.5 * self.i_bias_for_cutoff(fc_hz) * self.alpha_f
        inv_2vt = 1.0 / self.two_vt
        comps = [cap.companion(h) for cap in self.caps]

        def eval_ladder(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]

            u0 = (v_in - k_emp * v[3]) * inv_2vt
            th0 = math.tanh(u0)
            d0 = max(1.0e-9, 1.0 - th0 * th0) * inv_2vt

            th = [math.tanh(vk * inv_2vt) for vk in v]
            dt = [max(1.0e-9, 1.0 - t * t) * inv_2vt for t in th]

            g0, ih0 = comps[0]
            res[0] = (g0 * v[0] - ih0) - i_half * (th0 - th[0])
            jac[0][0] = g0 + i_half * dt[0]
            jac[0][3] = i_half * k_emp * d0

            for s in range(1, 4):
                gs, ihs = comps[s]
                g_extra = self.g_out if s == 3 else 0.0
                res[s] = (gs * v[s] - ihs) + g_extra * v[s] - i_half * (th[s - 1] - th[s])
                jac[s][s - 1] = -i_half * dt[s - 1]
                jac[s][s] = gs + g_extra + i_half * dt[s]
            return res, jac

        sol, ok, _ = damped_newton(
            self.v, eval_ladder, i_scale=1.0e-10, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v = sol
        for s in range(4):
            self.caps[s].commit(sol[s], h)
        return True

    def step(self, v_in: float, fc_hz: float, k_emp: float, h: float) -> float:
        saved_v = self.v[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, k_emp, h):
            return self.v[3] * self.a_diff
        self.stats.half_step_retries += 1
        self.v = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, k_emp, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, k_emp, 0.5 * h)
        if ok2:
            return self.v[3] * self.a_diff
        self.stats.failures += 1
        self.v = saved_v[:]
        self.caps = saved_c
        return self.v[3] * self.a_diff


def main() -> int:
    # 1. Exact Ebers-Moll DC bias & static asymmetric transfer curve of Q1 CE + Q2 EF mixer
    mix = MinimoogDiscreteMixer()
    transfer_pts = {}
    for vin in [-3.0, -2.0, -1.25, -0.5, 0.0, 0.5, 1.25, 2.0, 3.0]:
        transfer_pts[f"{vin:+.2f}V"] = round(mix.eval_transfer_v(vin), 5)

    # 2. Ladder step-size convergence (fc=1000 Hz, k_emp=2.0, 250 Hz sine, 0.005 V at ladder input)
    conv = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        lad = MinimoogLadder()
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.005 * math.sin(TAU * 250.0 * i * h)
            y = lad.step(x, 1000.0, 2.0, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 250.0)
        conv[f"{os_fac}x"] = round(db20(amp / (0.005 * lad.a_diff)), 5)
    delta_4x_8x = abs(conv["4x"] - conv["8x"])
    assert delta_4x_8x < 0.1, f"Moog ladder convergence failed: {delta_4x_8x} dB"

    # 3. Bass loss vs emphasis (uncompensated hardware ladder DC gain = 1/(1+k))
    sr = HOST_RATE * 4
    h = 1.0 / sr
    bass_loss = {}
    for k_emp in [0.0, 1.0, 2.0, 3.0, 3.8]:
        lad = MinimoogLadder()
        n_warm = int(0.025 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.004 * math.sin(TAU * 100.0 * i * h)
            y = lad.step(x, 1500.0, k_emp, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 100.0)
        bass_loss[f"k={k_emp:.1f}"] = {
            "measured_100hz_norm_db": round(db20(amp / (0.004 * lad.a_diff)), 3),
            "theoretical_dc_db": round(db20(1.0 / (1.0 + k_emp)), 3),
        }

    # 4. Mixer + Attenuator + Ladder overload: 1 osc (1.25 V), 2 coherent (2.5 V), 3 osc (3.75 V)
    overload = []
    for label, v_osc_peak in [
        ("1_osc_1.25V", 1.25),
        ("2_osc_2.50V", 2.50),
        ("3_osc_3.75V", 3.75),
    ]:
        mx = MinimoogDiscreteMixer()
        lad = MinimoogLadder()
        n_warm = int(0.032 * sr)
        n_meas = int(0.040 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x_osc = v_osc_peak * math.sin(TAU * 200.0 * i * h)
            x_lad = mx.process_to_ladder_v(x_osc, sr)
            y = lad.step(x_lad, 1000.0, 2.0, h)
            if i >= n_warm:
                buf.append(y)
        hm = measure_harmonics_db(buf, sr, 200.0, 5)
        overload.append(
            {
                "case": label,
                "v_osc_peak": v_osc_peak,
                "h1_dbv": round(hm["abs_dbv"][0], 2),
                "h2_dbc": round(hm["rel_dbc"][1], 2),
                "h3_dbc": round(hm["rel_dbc"][2], 2),
                "h4_dbc": round(hm["rel_dbc"][3], 2),
                "h5_dbc": round(hm["rel_dbc"][4], 2),
                "thd_pct": round(hm["thd_pct"], 3),
                "max_newton_iters": lad.stats.max_iters,
                "retries": lad.stats.half_step_retries,
                "failures": lad.stats.failures,
            }
        )

    # 5. External headphone-out -> ext-in feedback loop (VCA clip 2.2 V, R_ext_in = 47 kOhm)
    ext_loop = []
    for fb_pot in [0.0, 0.35, 0.70, 1.0]:
        mx = MinimoogDiscreteMixer()
        lad = MinimoogLadder()
        n_warm = int(0.032 * sr)
        n_meas = int(0.040 * sr)
        last_vca = 0.0
        buf = []
        for i in range(n_warm + n_meas):
            x_osc = 1.25 * math.sin(TAU * 200.0 * i * h)
            # Patched feedback: VCA soft clips at 2.2 V, attenuated by R_sum/R_ext_in = 33k/47k = 0.702
            v_ext = fb_pot * 2.2 * math.tanh(last_vca / 2.2) * (33.0 / 47.0)
            x_lad = mx.process_to_ladder_v(x_osc + v_ext, sr)
            y = lad.step(x_lad, 900.0, 1.5, h)
            last_vca = y
            if i >= n_warm:
                buf.append(y)
        hm = measure_harmonics_db(buf, sr, 200.0, 5)
        ext_loop.append(
            {
                "ext_fb_pot": fb_pot,
                "h1_dbv": round(hm["abs_dbv"][0], 2),
                "h2_dbc": round(hm["rel_dbc"][1], 2),
                "h3_dbc": round(hm["rel_dbc"][2], 2),
                "thd_pct": round(hm["thd_pct"], 3),
                "all_finite": all(math.isfinite(s) for s in buf),
            }
        )

    results = {
        "boundary_volts_per_retake_unit": 1.0,
        "board_params": {
            "rails_v": [10.0, -10.0],
            "c_rung_uf": 0.068,
            "vt_300k_mv": round(VT_300K * 1000.0, 4),
            "i_bias_at_1khz_ua": round(MinimoogLadder().i_bias_for_cutoff(1000.0) * 1.0e6, 3),
            "a_diff_v_v": 22.0,
        },
        "mixer_dc_operating_point": {k: round(v, 4) for k, v in mix.dc.items()},
        "mixer_q2_ac_transfer_v": transfer_pts,
        "ladder_convergence_db": conv,
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "bass_loss_vs_emphasis": bass_loss,
        "mixer_plus_ladder_overload": overload,
        "external_feedback_sweep": ext_loop,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
