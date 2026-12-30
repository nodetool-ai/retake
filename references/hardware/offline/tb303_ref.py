#!/usr/bin/env python3
"""Offline reference simulator for Roland TB-303 Bass Line (Rev 1 PCB).

Aligned with `references/hardware/tb303/rev1/`:
  - Regulated rails: +12.0 V, +5.333 V reference, AGND = 0.0 V
  - VCO & Waveform Shaper (Q24-Q28 sawtooth core + Q8 transistor square shaper):
      * Asymmetric sawtooth with finite reset/sag and JFET follower (Q28)
      * Transistor-clipped square shaper (Q8) with ~45% duty cycle & droop
  - RC-Network Pitch Slide (IC12 CMOS switch, R_slide = 272.7 kOhm, C35 = 0.22 uF):
      * Exact first-order RC glide on 1 V/oct CV with tau = 60.0 ms
  - Coupled 4-Pole Diode Ladder Filter (Q12-Q19, C18=18nF, C19=C24=C26=33nF):
      * Half-sized first stage capacitor C18 (18 nF vs 33 nF) yields 18 dB/oct
        transition character and shifted 180-deg phase frequency (omega_pi ~= 2.132 * omega_0)
      * Bidirectional diode-bridge KCL equations (Tim Stinchcombe / Antti Huovilainen)
      * High-pass coupled resonance feedback (C17/C20, f_hp = 150 Hz) preserving bass
      * Coupled 4x4 trapezoidal Newton-Raphson solver with instantaneous feedback
  - Coupled Accent / Decay / Env-Mod Circuit (C42=1 uF main EG, C13=1 uF wow cap):
      * Fixed-fast decay on accented notes (D27/Q23 shunting VR5)
      * C13 charge accumulation ("wow" stacking) across consecutive accented notes
      * Resonance-dependent accent sweep boost (ganged VR4B pot)
  - BA662 VCA (IC15B OTA differential pair soft clipping)
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 1.0 V at BA662 VCA output.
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
    VT_300K,
    damped_newton,
    db20,
    measure_harmonics_db,
    measure_tone_dft,
)

# Nominal TB-303 component values (SI units)
C18_NOM = 18.0e-9   # 0.018 uF (first rung - half-sized!)
C19_NOM = 33.0e-9   # 0.033 uF (second rung)
C24_NOM = 33.0e-9   # 0.033 uF (third rung)
C26_NOM = 33.0e-9   # 0.033 uF (fourth rung)
R_OUT_LOAD = 1.0e6  # 1 MOhm differential buffer load on C26
A_DIFF_OUT = 4.5    # Differential output amplifier gain restoring unity DC passband (9/2)
F_HP_FB = 150.0     # Feedback path AC-coupling HPF corner (Hz, C17/C20/VR4)

# Slide RC network (C35 = 0.22 uF, R_slide = 272.727 kOhm => tau = 60.0 ms)
C35_SLIDE = 0.22e-6
R_SLIDE = 272727.272727

# Accent & Main Envelope capacitors
C42_ENV = 1.0e-6    # Main filter envelope capacitor (1.0 uF)
C13_ACC = 1.0e-6    # Accent "wow" sweep capacitor (1.0 uF)


def safe_tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * ax)
        return t, s2
    t = math.tanh(x)
    return t, max(1.0e-12, 1.0 - t * t)


def diode_ladder_poles_analytic(
    c1: float = C18_NOM,
    c2: float = C19_NOM,
    c3: float = C24_NOM,
    c4: float = C26_NOM,
    i_ctrl: float = 100.0e-6,
    vt: float = VT_300K,
) -> Dict[str, float]:
    """Compute small-signal poles & frequency-response characteristics of the 4-stage diode ladder.

    Linearized system (k_fb = 0):
      C1 dv1/dt = g0*(vin - v1) - gd*(v1 - v2)
      C2 dv2/dt = gd*(v1 - v2) - gd*(v2 - v3)
      C3 dv3/dt = gd*(v2 - v3) - gd*(v3 - v4)
      C4 dv4/dt = gd*(v3 - v4) - gd*v4
    where g0 = I_ctrl / (4 * V_T) and gd = I_ctrl / (8 * V_T).
    """
    g0 = i_ctrl / (4.0 * vt)
    gd = i_ctrl / (8.0 * vt)
    # State matrix A = -C^{-1} G (4x4 real tridiagonal, strictly negative real eigenvalues)
    # Characteristic polynomial p(s) = det(s*I - A) = s^4 + c3*s^3 + c2*s^2 + c1*s + c0
    # Compute via Sturm / companion eigenvalues using QR or Durand-Kerner on p(s)
    a11 = -(g0 + gd) / c1
    a12 = gd / c1
    a21 = gd / c2
    a22 = -2.0 * gd / c2
    a23 = gd / c2
    a32 = gd / c3
    a33 = -2.0 * gd / c3
    a34 = gd / c3
    a43 = gd / c4
    a44 = -2.0 * gd / c4

    def det_sI_minus_A(s: complex) -> complex:
        # Tridiagonal determinant recurrence for (s*I - A)
        d1 = s - a11
        d2 = (s - a22) * d1 - (-a21) * (-a12)
        d3 = (s - a33) * d2 - (-a32) * (-a23) * d1
        d4 = (s - a44) * d3 - (-a43) * (-a34) * d2
        return d4

    # Find the 4 real negative roots by scanning and bisection (poles are strictly real & distinct)
    omega0 = gd / c2
    # Scan log-spaced negative real axis from -0.05*omega0 to -20*omega0
    roots: List[float] = []
    n_grid = 2000
    lo_exp = math.log(0.05 * omega0)
    hi_exp = math.log(20.0 * omega0)
    prev_s = -math.exp(lo_exp)
    prev_v = det_sI_minus_A(prev_s).real
    for k in range(1, n_grid + 1):
        cur_s = -math.exp(lo_exp + (hi_exp - lo_exp) * (k / n_grid))
        cur_v = det_sI_minus_A(cur_s).real
        if prev_v * cur_v <= 0.0:
            a, b = prev_s, cur_s
            va = prev_v
            for _ in range(60):
                m = 0.5 * (a + b)
                vm = det_sI_minus_A(m).real
                if va * vm <= 0.0:
                    b = m
                else:
                    a, va = m, vm
            roots.append(0.5 * (a + b))
        prev_s, prev_v = cur_s, cur_v
    roots.sort(reverse=True)  # least negative (lowest freq) to most negative (highest freq)

    # Also find 180-deg phase frequency omega_pi where Im(det(j*w - A)) = 0
    # and critical feedback gain k_crit at omega_pi
    num_dc = (g0 / c1) * (gd / c2) * (gd / c3) * (gd / c4)
    # Bisect Im(det(j*w - A)) = 0 in [0.5*omega0, 5.0*omega0]
    wa, wb = 0.5 * omega0, 5.0 * omega0
    ima = det_sI_minus_A(1j * wa).imag
    for _ in range(60):
        wm = 0.5 * (wa + wb)
        imm = det_sI_minus_A(1j * wm).imag
        if ima * imm <= 0.0:
            wb = wm
        else:
            wa, ima = wm, imm
    omega_pi = 0.5 * (wa + wb)
    re_pi = det_sI_minus_A(1j * omega_pi).real
    k_crit = abs(re_pi) / num_dc
    dc_gain = num_dc / det_sI_minus_A(0.0).real

    # Measure slope between 2*f_pi and 4*f_pi (dB/oct)
    def mag_db(f_hz: float) -> float:
        h = num_dc / det_sI_minus_A(1j * TAU * f_hz)
        return db20(abs(h) / dc_gain)

    f_pi = omega_pi / TAU
    slope_1_2 = mag_db(2.0 * f_pi) - mag_db(f_pi)
    slope_2_4 = mag_db(4.0 * f_pi) - mag_db(2.0 * f_pi)
    slope_4_8 = mag_db(8.0 * f_pi) - mag_db(4.0 * f_pi)

    return {
        "omega0_rad_s": omega0,
        "f_pi_hz": f_pi,
        "omega_pi_over_omega0": omega_pi / omega0,
        "dc_gain_unbuffered": dc_gain,
        "k_crit_self_osc": k_crit,
        "poles_hz": [abs(r) / TAU for r in roots],
        "slope_fpi_to_2fpi_db_per_oct": slope_1_2,
        "slope_2fpi_to_4fpi_db_per_oct": slope_2_4,
        "slope_4fpi_to_8fpi_db_per_oct": slope_4_8,
    }


class Tb303DiodeLadder:
    """Coupled 4-stage TB-303 diode ladder with C18=18nF, C19=C24=C26=33nF and HPF feedback."""

    def __init__(
        self,
        c1: float = C18_NOM,
        c2: float = C19_NOM,
        c3: float = C24_NOM,
        c4: float = C26_NOM,
        vt: float = VT_300K,
        r_out: float = R_OUT_LOAD,
        a_diff: float = A_DIFF_OUT,
        f_hp_fb: float = F_HP_FB,
    ) -> None:
        self.c = [c1, c2, c3, c4]
        self.vt = vt
        self.g_out = 1.0 / r_out
        self.a_diff = a_diff
        self.f_hp_fb = f_hp_fb
        # Normalized omega_pi / omega0 for C18=18nF, C2..4=33nF is ~2.1268
        self.omega_pi_ratio = diode_ladder_poles_analytic(c1, c2, c3, c4, 100.0e-6, vt)[
            "omega_pi_over_omega0"
        ]
        self.v = [0.0, 0.0, 0.0, 0.0]
        self.i_cap = [0.0, 0.0, 0.0, 0.0]
        # Feedback HPF trapezoidal capacitor state (s_hp = capacitor voltage across C_fb)
        self.v_hp_prev = 0.0
        self.i_hp_prev = 0.0
        self.c_hp = 1.0 / (TAU * f_hp_fb * 10000.0)
        self.r_hp = 10000.0
        self.stats = SolverStats()

    def i_ctrl_for_cutoff(self, fc_hz: float, h: float) -> float:
        fc = max(15.0, min(fc_hz, 0.44 / h))
        omega_pre = (2.0 / h) * math.tan(math.pi * fc * h)
        omega0 = omega_pre / self.omega_pi_ratio
        return max(1.0e-7, min(8.0 * self.vt * self.c[1] * omega0, 20.0e-3))

    def res_to_kfb(self, resonance: float) -> float:
        """Map panel resonance [0, 1] to feedback gain k_fb.

        With C18 = 18 nF and 150 Hz HPF feedback, the small-signal instability threshold
        at 1 kHz is k_crit ~= 43.2. Mapping [0, 1] -> [0, 41.8] produces a pronounced
        resonant peak (+10 dB to +16 dB) near maximum resonance while remaining stable
        like a stock TB-303 (no uncontrolled runaway).
        """
        r = max(0.0, min(1.0, resonance))
        return 41.8 * (r * (0.30 + 0.70 * r))

    def solve_dc_bias(self, v_in_dc: float, fc_hz: float, resonance: float) -> Dict[str, float]:
        """Solve exact DC operating point (all capacitors open, HPF feedback = 0 at DC)."""
        i_ctrl = 8.0 * self.vt * self.c[1] * (TAU * fc_hz / self.omega_pi_ratio)
        i_half = 0.5 * i_ctrl
        inv_2vt = 1.0 / (2.0 * self.vt)
        inv_4vt = 1.0 / (4.0 * self.vt)

        def eval_dc(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            t0, s0 = safe_tanh_sech2((v_in_dc - v[0]) * inv_2vt)
            t1, s1 = safe_tanh_sech2((v[0] - v[1]) * inv_4vt)
            t2, s2 = safe_tanh_sech2((v[1] - v[2]) * inv_4vt)
            t3, s3 = safe_tanh_sech2((v[2] - v[3]) * inv_4vt)
            t4, s4 = safe_tanh_sech2(v[3] * inv_4vt)

            i0, i1, i2, i3, i4 = i_half * t0, i_half * t1, i_half * t2, i_half * t3, i_half * t4
            g0 = i_half * inv_2vt * s0
            g1 = i_half * inv_4vt * s1
            g2 = i_half * inv_4vt * s2
            g3 = i_half * inv_4vt * s3
            g4 = i_half * inv_4vt * s4

            res = [
                -(i0 - i1),
                -(i1 - i2),
                -(i2 - i3),
                self.g_out * v[3] - (i3 - i4),
            ]
            jac = [
                [g0 + g1, -g1, 0.0, 0.0],
                [-g1, g1 + g2, -g2, 0.0],
                [0.0, -g2, g2 + g3, -g3],
                [0.0, 0.0, -g3, self.g_out + g3 + g4],
            ]
            return res, jac

        sol, ok, iters = damped_newton([0.0, 0.0, 0.0, 0.0], eval_dc, i_scale=1.0e-11, max_iters=32)
        assert ok, "TB-303 diode ladder DC solve failed"
        return {
            "converged": ok,
            "iters": iters,
            "i_ctrl_ua": i_ctrl * 1.0e6,
            "v_c18": sol[0],
            "v_c19": sol[1],
            "v_c24": sol[2],
            "v_c26": sol[3],
            "v_out": sol[3] * self.a_diff,
        }

    def _step_once(self, v_in: float, fc_hz: float, resonance: float, h: float) -> bool:
        i_ctrl = self.i_ctrl_for_cutoff(fc_hz, h)
        i_half = 0.5 * i_ctrl
        k_fb = self.res_to_kfb(resonance)
        inv_2vt = 1.0 / (2.0 * self.vt)
        inv_4vt = 1.0 / (4.0 * self.vt)

        gc = [2.0 * ck / h for ck in self.c]
        ieq = [-gc[k] * self.v[k] - self.i_cap[k] for k in range(4)]

        # Feedback HPF exact trapezoidal companion:
        # C_hp in series with R_hp to ground driven by v4:
        # v_hp = v4 - v_cap_hp; i_hp = v_hp / R_hp = gc_hp * (v_cap_hp - v_hp_prev) - i_hp_prev
        # => v_hp = alpha_hp * v4 + beta_hp
        gc_hp = 2.0 * self.c_hp / h
        g_rhp = 1.0 / self.r_hp
        denom_hp = gc_hp + g_rhp
        alpha_hp = gc_hp / denom_hp
        beta_hp = (-gc_hp * self.v_hp_prev - self.i_hp_prev) / denom_hp

        def eval_kcl(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            v_fb = alpha_hp * v[3] + beta_hp
            t0, s0 = safe_tanh_sech2((v_in - k_fb * v_fb - v[0]) * inv_2vt)
            t1, s1 = safe_tanh_sech2((v[0] - v[1]) * inv_4vt)
            t2, s2 = safe_tanh_sech2((v[1] - v[2]) * inv_4vt)
            t3, s3 = safe_tanh_sech2((v[2] - v[3]) * inv_4vt)
            t4, s4 = safe_tanh_sech2(v[3] * inv_4vt)

            i0, i1, i2, i3, i4 = i_half * t0, i_half * t1, i_half * t2, i_half * t3, i_half * t4
            g0 = i_half * inv_2vt * s0
            g1 = i_half * inv_4vt * s1
            g2 = i_half * inv_4vt * s2
            g3 = i_half * inv_4vt * s3
            g4 = i_half * inv_4vt * s4

            res = [
                gc[0] * v[0] + ieq[0] - (i0 - i1),
                gc[1] * v[1] + ieq[1] - (i1 - i2),
                gc[2] * v[2] + ieq[2] - (i2 - i3),
                (gc[3] + self.g_out) * v[3] + ieq[3] - (i3 - i4),
            ]
            jac = [
                [gc[0] + g0 + g1, -g1, 0.0, k_fb * alpha_hp * g0],
                [-g1, gc[1] + g1 + g2, -g2, 0.0],
                [0.0, -g2, gc[2] + g2 + g3, -g3],
                [0.0, 0.0, -g3, gc[3] + self.g_out + g3 + g4],
            ]
            return res, jac

        i_tol = max(i_ctrl, 1.0e-6) * 1.0e-9
        sol, ok, _ = damped_newton(self.v, eval_kcl, i_scale=i_tol, max_iters=8, stats=self.stats)
        if not ok:
            return False

        # Commit capacitor & HPF companion states only on convergence
        for k in range(4):
            self.i_cap[k] = gc[k] * (sol[k] - self.v[k]) - self.i_cap[k]
            self.v[k] = sol[k]
        v_fb_new = alpha_hp * sol[3] + beta_hp
        v_cap_hp_new = sol[3] - v_fb_new
        self.i_hp_prev = gc_hp * (v_cap_hp_new - self.v_hp_prev) - self.i_hp_prev
        self.v_hp_prev = v_cap_hp_new
        return True

    def step(self, v_in: float, fc_hz: float, resonance: float, h: float) -> float:
        saved = (self.v[:], self.i_cap[:], self.v_hp_prev, self.i_hp_prev)
        if self._step_once(v_in, fc_hz, resonance, h):
            return self.v[3] * self.a_diff
        self.stats.half_step_retries += 1
        self.v, self.i_cap, self.v_hp_prev, self.i_hp_prev = (
            saved[0][:],
            saved[1][:],
            saved[2],
            saved[3],
        )
        ok1 = self._step_once(v_in, fc_hz, resonance, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, resonance, 0.5 * h)
        if ok2:
            return self.v[3] * self.a_diff
        self.stats.failures += 1
        self.v, self.i_cap, self.v_hp_prev, self.i_hp_prev = (
            saved[0][:],
            saved[1][:],
            saved[2],
            saved[3],
        )
        return self.v[3] * self.a_diff


def simulate_accent_c13_stacking() -> Dict[str, object]:
    """Verify TB-303 coupled accent circuit: C13 wow capacitor stacking on consecutive accents."""
    sr = HOST_RATE
    dt = 1.0 / sr
    # 3 consecutive 16th-note accented triggers at 135 BPM (step = 111.11 ms, gate = 55 ms)
    step_sec = 60.0 / (135.0 * 4.0)
    gate_sec = 0.055
    n_steps = 3
    total_n = int(n_steps * step_sec * sr)

    v_c42 = 0.0  # Main EG cap (1 uF)
    v_c13 = 0.0  # Accent wow cap (1 uF)
    tau_att = 0.003
    tau_dec_acc = 0.180      # Fixed-fast decay on accented notes
    tau_c13_chg = 0.045      # C13 charging time constant through accent pot + VR4B
    tau_c13_dis = 0.160      # C13 discharge time constant between notes

    accent_amt = 0.85
    res_amt = 0.75
    # Ganged VR4B resonance-dependent accent boost
    vr4b_gain = 1.0 + 0.65 * res_amt

    peaks_c13 = [0.0] * n_steps
    starts_c13 = [0.0] * n_steps
    prev_step = -1
    for i in range(total_n):
        t = i * dt
        step_idx = min(n_steps - 1, int(t / step_sec))
        t_in_step = t - step_idx * step_sec
        gate = t_in_step < gate_sec
        if step_idx != prev_step:
            starts_c13[step_idx] = v_c13
            prev_step = step_idx
        # Main EG (C42): fast attack during gate pulse (first 4 ms), then fixed-fast decay
        if t_in_step < 0.004:
            v_c42 += (1.0 - math.exp(-dt / tau_att)) * (1.0 - v_c42)
        else:
            v_c42 *= math.exp(-dt / tau_dec_acc)

        # C13 wow cap charges from accented main EG * accent_amt * vr4b_gain, discharges slowly
        drive = v_c42 * accent_amt * vr4b_gain if gate else 0.0
        if drive > v_c13:
            v_c13 += (1.0 - math.exp(-dt / tau_c13_chg)) * (drive - v_c13)
        else:
            v_c13 *= math.exp(-dt / tau_c13_dis)
        if v_c13 > peaks_c13[step_idx]:
            peaks_c13[step_idx] = v_c13

    assert peaks_c13[1] > peaks_c13[0] * 1.05, "C13 failed to stack on 2nd consecutive accent"
    assert peaks_c13[2] > peaks_c13[1] * 1.01, "C13 failed to stack on 3rd consecutive accent"
    return {
        "bpm": 135.0,
        "step_ms": round(step_sec * 1000.0, 2),
        "accent_amount": accent_amt,
        "resonance_vr4b": res_amt,
        "c13_start_per_note_v": [round(v, 5) for v in starts_c13],
        "c13_peak_per_note_v": [round(v, 5) for v in peaks_c13],
        "stacking_ratio_note2_vs_note1": round(peaks_c13[1] / peaks_c13[0], 4),
        "stacking_ratio_note3_vs_note1": round(peaks_c13[2] / peaks_c13[0], 4),
    }


def simulate_rc_slide_curve() -> Dict[str, object]:
    """Verify TB-303 RC-network pitch slide (C35 = 0.22 uF, R_slide = 272.7 kOhm, tau = 60 ms)."""
    sr = HOST_RATE
    dt = 1.0 / sr
    tau_slide = R_SLIDE * C35_SLIDE  # 0.060 s
    # Slide 1 octave up: C2 (65.406 Hz, 2.0 V) -> C3 (130.813 Hz, 3.0 V)
    v_start = 2.0
    v_target = 3.0
    v_cv = v_start
    coeff = 1.0 - math.exp(-dt / tau_slide)
    checkpoints_ms = [0, 15, 30, 60, 120, 180, 240]
    samples_out = {}
    max_err = 0.0
    for ms in checkpoints_ms:
        n_target = int(round((ms / 1000.0) * sr))
        v_cv = v_start
        for _ in range(n_target):
            v_cv += coeff * (v_target - v_cv)
        exact = v_target + (v_start - v_target) * math.exp(-(ms / 1000.0) / tau_slide)
        max_err = max(max_err, abs(v_cv - exact))
        samples_out[f"{ms}ms"] = {
            "v_cv": round(v_cv, 5),
            "exact_v": round(exact, 5),
            "pct_complete": round(100.0 * (v_cv - v_start) / (v_target - v_start), 2),
        }
    assert max_err < 1.0e-4, f"RC slide mismatch: {max_err}"
    return {
        "c35_uf": C35_SLIDE * 1.0e6,
        "r_slide_kohm": round(R_SLIDE / 1000.0, 3),
        "tau_ms": round(tau_slide * 1000.0, 3),
        "max_error_v": round(max_err, 7),
        "trajectory_1oct_cv": samples_out,
    }


def main() -> int:
    # 1. Small-signal pole placement: mismatched C18=18nF vs equal 33nF ladder
    poles_303 = diode_ladder_poles_analytic(C18_NOM, C19_NOM, C24_NOM, C26_NOM, 150.0e-6)
    poles_equal = diode_ladder_poles_analytic(C19_NOM, C19_NOM, C24_NOM, C26_NOM, 150.0e-6)
    assert poles_303["poles_hz"][3] > poles_equal["poles_hz"][3] * 1.4, "C18 half-cap must push top pole up"

    # 2. DC bias operating point (zero input & small DC offset)
    lad_dc = Tb303DiodeLadder()
    dc_zero = lad_dc.solve_dc_bias(0.0, 1000.0, 0.5)
    dc_10mv = lad_dc.solve_dc_bias(0.010, 1000.0, 0.5)
    assert abs(dc_zero["v_out"]) < 1.0e-12
    assert abs(dc_10mv["v_out"] - 0.010) < 0.0005  # Unity passband gain (A_diff = 4.5 = 9/2)

    # 3. Step-size convergence (2x, 4x, 8x at fc=1000 Hz, res=0.65, 250 Hz @ 5 mV)
    conv = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        lad = Tb303DiodeLadder()
        n_warm = int(0.025 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.005 * math.sin(TAU * 250.0 * i * h)
            y = lad.step(x, 1000.0, 0.65, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 250.0)
        conv[f"{os_fac}x"] = round(db20(amp / 0.005), 5)
    delta_4x_8x = abs(conv["4x"] - conv["8x"])
    assert delta_4x_8x < 0.1, f"TB-303 diode ladder convergence failed: {delta_4x_8x} dB"

    # 4. Large-signal saturation & resonance sweep (fc = 1000 Hz, 4x OS)
    sr = HOST_RATE * 4
    h = 1.0 / sr
    res_sweep = []
    for res_knob in [0.0, 0.5, 0.85, 0.98]:
        # Measure passband bass at 80 Hz (HPF feedback should preserve bass!) & resonant peak at 1000 Hz
        lad_bass = Tb303DiodeLadder()
        n_w = int(0.040 * sr)
        n_m = int(0.025 * sr)
        buf_b = []
        for i in range(n_w + n_m):
            x = 0.004 * math.sin(TAU * 80.0 * i * h)
            y = lad_bass.step(x, 1000.0, res_knob, h)
            if i >= n_w:
                buf_b.append(y)
        amp_80, _ = measure_tone_dft(buf_b, sr, 80.0)

        lad_pk = Tb303DiodeLadder()
        buf_p = []
        for i in range(n_w + n_m):
            x = 0.004 * math.sin(TAU * 1000.0 * i * h)
            y = lad_pk.step(x, 1000.0, res_knob, h)
            if i >= n_w:
                buf_p.append(y)
        amp_1k, _ = measure_tone_dft(buf_p, sr, 1000.0)

        res_sweep.append(
            {
                "resonance": res_knob,
                "k_fb": round(lad_pk.res_to_kfb(res_knob), 3),
                "gain_80hz_db": round(db20(amp_80 / 0.004), 3),
                "gain_1000hz_db": round(db20(amp_1k / 0.004), 3),
                "max_newton_iters": lad_pk.stats.max_iters,
                "failures": lad_pk.stats.failures,
            }
        )

    # Large-signal drive harmonics at 200 Hz, fc = 1000 Hz, resonance = 0.65
    drive_sweep = []
    for v_drv in [0.015, 0.120, 0.450]:
        lad = Tb303DiodeLadder()
        n_w = int(0.030 * sr)
        n_m = int(0.040 * sr)
        buf = []
        for i in range(n_w + n_m):
            x = v_drv * math.sin(TAU * 200.0 * i * h)
            y = lad.step(x, 1000.0, 0.65, h)
            if i >= n_w:
                buf.append(y)
        hm = measure_harmonics_db(buf, sr, 200.0, 5)
        drive_sweep.append(
            {
                "v_in_peak": v_drv,
                "h1_dbv": round(hm["abs_dbv"][0], 2),
                "h2_dbc": round(hm["rel_dbc"][1], 2),
                "h3_dbc": round(hm["rel_dbc"][2], 2),
                "h5_dbc": round(hm["rel_dbc"][4], 2),
                "thd_pct": round(hm["thd_pct"], 3),
                "max_newton_iters": lad.stats.max_iters,
                "retries": lad.stats.half_step_retries,
                "failures": lad.stats.failures,
            }
        )

    # 5. Accent C13 charge accumulation & RC slide curve
    accent_stack = simulate_accent_c13_stacking()
    slide_curve = simulate_rc_slide_curve()

    results = {
        "instrument": "tb303",
        "revision": "rev1",
        "hardware_status": "unverified",
        "boundary_volts_per_retake_unit": 1.0,
        "board_params": {
            "rails_v": [12.0, 5.333, 0.0],
            "c18_nf": C18_NOM * 1.0e9,
            "c19_c24_c26_nf": C19_NOM * 1.0e9,
            "f_hp_fb_hz": F_HP_FB,
            "a_diff_v_v": A_DIFF_OUT,
            "vt_300k_mv": round(VT_300K * 1000.0, 4),
        },
        "dc_bias": {
            "zero_input": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in dc_zero.items()},
            "plus_10mv_input": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in dc_10mv.items()},
        },
        "small_signal_poles_tb303_c18_18nf": {
            k: ([round(p, 2) for p in v] if isinstance(v, list) else round(v, 4))
            for k, v in poles_303.items()
        },
        "small_signal_poles_equal_33nf": {
            k: ([round(p, 2) for p in v] if isinstance(v, list) else round(v, 4))
            for k, v in poles_equal.items()
        },
        "ladder_convergence_db": conv,
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "resonance_and_hpf_bass_sweep": res_sweep,
        "large_signal_saturation_sweep": drive_sweep,
        "accent_c13_stacking": accent_stack,
        "rc_slide_curve": slide_curve,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
