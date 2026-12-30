#!/usr/bin/env python3
"""Offline reference circuit simulator for the ARP Odyssey (Models 2800 / 2810 / 2820).

Independently solves coupled nodal equations (KCL + trapezoidal capacitor companion +
damped Newton-Raphson) in SI units (volts, amps, farads, ohms, seconds) for all three
ARP Odyssey filter submodules:
  1. 4023 (Mk I, Model 2800): 2-pole (12 dB/oct) state-variable / dual-integrator VCF
     - 2x C_p = 1.0 nF, differential-pair transconductance cells, diode-clamped resonance loop
     - -6 dB at f = fc (Q = 0.5 / k = 0), -12 dB/oct stopband slope
  2. 4035 (Mk II, Models 2810-2815): 4-pole (24 dB/oct) Moog-style transistor ladder VCF
     - 4x C_p = 15 nF, coupled BJT differential pairs (2*V_T = 51.7 mV), finite leakage R_leak
     - -12 dB at f = fc (k = 0), -24 dB/oct stopband slope, strong odd-harmonic saturation
  3. 4075 (Mk III, Models 2820-2823): 4-pole (24 dB/oct) cascaded transistor / LM3900-style VCF
     - 4x C_p = 1.0 nF, asymmetric current-mirror (Norton) clipping (even + odd harmonics),
       and characteristic ARP 4075 upper-cutoff ceiling (~11.5 kHz)

Also verifies:
  - Step-size convergence (2x / 4x / 8x oversampling, requiring < 0.1 dB passband delta)
  - 12 dB/oct vs 24 dB/oct stopband slopes across all 3 submodules
  - Resonance peak & self-oscillation onset on each submodule
  - Overdrive harmonic profiles (H1..H5, THD%) showing distinct saturation signatures
  - 4075 characteristic upper-cutoff rolloff vs 4023 and 4035 at 15 kHz

Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at VCF input.
Hardware validation status: unverified (no physical Odyssey recordings in repo).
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

NOMINAL_AUDIO_VOLTS = 2.0


def tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * ax)
        return t, max(s2, 1.0e-12)
    t = math.tanh(x)
    return t, max(1.0 - t * t, 1.0e-12)


class Filter4023:
    """ARP Odyssey Mk I (4023) 2-pole 12 dB/oct state-variable / dual-integrator VCF.

    Topology (2 integrating nodes: v_bp = node 0, v_lp = node 1):
      C1 * d(v_bp)/dt = g_m * V_lin * tanh((v_in - v_lp - d_eff(v_bp)) / V_lin) - v_bp / R_leak
      C2 * d(v_lp)/dt = g_m * V_lin * tanh((v_bp + v_asym) / V_lin) - v_lp / R_leak
    where d_eff(v_bp) = d * v_bp + k_clip * v_bp_clip(v_bp) provides damping (d = 2 - k_res)
    and soft diode-bridge amplitude stabilization near self-oscillation (k_res -> 2.0).
    """

    def __init__(
        self,
        c_pole: float = 1.0e-9,
        r_leak: float = 200.0e6,
        v_lin: float = 1.15,
        v_asym: float = 0.028,
        v_fb_clip: float = 1.8,
    ) -> None:
        self.c_pole = c_pole
        self.g_leak = 1.0 / r_leak
        self.v_lin = v_lin
        self.v_asym = v_asym
        self.v_fb_clip = v_fb_clip
        self.caps = [TrapCap(c_pole, 0.0), TrapCap(c_pole, 0.0)]
        self.v_nodes = [0.0, 0.0]
        self.stats = SolverStats()

    def gm_for_cutoff(self, fc_hz: float) -> float:
        fc = min(max(fc_hz, 16.0), 22000.0)
        return TAU * fc * self.c_pole

    def _cell_i(self, v_diff: float, gm: float, asym: float) -> Tuple[float, float]:
        u = (v_diff + asym) / self.v_lin
        u0 = asym / self.v_lin
        th, s2 = tanh_sech2(u)
        th0, _ = tanh_sech2(u0)
        return gm * self.v_lin * (th - th0), gm * s2

    def _step_once(self, v_in: float, fc_hz: float, res01: float, h: float) -> bool:
        gm = self.gm_for_cutoff(fc_hz)
        # Damping d: 2.0 (critically damped, -6 dB at fc) -> -0.08 (self-oscillation)
        r = min(max(res01, 0.0), 1.0)
        d = 2.0 * (1.0 - 1.04 * r)
        g0, ih0 = self.caps[0].companion(h)
        g1, ih1 = self.caps[1].companion(h)

        def eval_2(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            v_bp, v_lp = v[0], v[1]
            # Soft diode-pair amplitude limiter in damping/resonance path:
            # adds progressive damping above v_fb_clip so self-oscillation settles cleanly
            u_cl = v_bp / self.v_fb_clip
            th_cl, s2_cl = tanh_sech2(u_cl)
            v_excess = v_bp - self.v_fb_clip * th_cl
            dv_excess = 1.0 - s2_cl
            v_damp = d * v_bp + 0.55 * v_excess
            dv_damp = d + 0.55 * dv_excess

            i0, di0 = self._cell_i(v_in - v_lp - v_damp, gm, self.v_asym)
            i1, di1 = self._cell_i(v_bp, gm, -0.5 * self.v_asym)

            r0 = (g0 * v_bp - ih0) + self.g_leak * v_bp - i0
            r1 = (g1 * v_lp - ih1) + self.g_leak * v_lp - i1

            j00 = g0 + self.g_leak + di0 * dv_damp
            j01 = di0
            j10 = -di1
            j11 = g1 + self.g_leak
            return [r0, r1], [[j00, j01], [j10, j11]]

        i_scale = max(1.0e-10, 1.0e-6 * gm)
        sol, ok, _ = damped_newton(
            self.v_nodes, eval_2, i_scale=i_scale, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v_nodes = sol
        self.caps[0].commit(sol[0], h)
        self.caps[1].commit(sol[1], h)
        return True

    def step(self, v_in: float, fc_hz: float, res01: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, res01, h):
            return self.v_nodes[1]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, res01, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, res01, 0.5 * h)
        if ok2:
            return self.v_nodes[1]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[1]


class Filter4035:
    """ARP Odyssey Mk II (4035) 4-pole 24 dB/oct Moog-style transistor ladder VCF.

    Topology (4 ladder capacitor nodes v0..v3):
      C_p * dv0/dt = I_b * (tanh((gamma*v_in - k_fb*v3) / (2*V_T)) - tanh(v0 / (2*V_T))) - v0 / R_leak
      C_p * dv_s/dt = I_b * (tanh(v_{s-1} / (2*V_T)) - tanh(v_s / (2*V_T))) - v_s / R_leak   (s=1..3)
    Output is recovered via differential amplifier gain A_out = 1 / gamma so passband unity = 1.0
    at k_fb = 0 and natural 1/(1 + k_fb) bass drop occurs with resonance (no artificial bass comp).
    """

    def __init__(
        self,
        c_pole: float = 15.0e-9,
        r_leak: float = 50.0e6,
        gamma_in: float = 0.042,
        v_t: float = VT_300K,
        k_res_max: float = 4.15,
    ) -> None:
        self.c_pole = c_pole
        self.g_leak = 1.0 / r_leak
        self.gamma_in = gamma_in
        self.two_vt = 2.0 * v_t
        self.k_res_max = k_res_max
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def ibias_for_cutoff(self, fc_hz: float) -> float:
        fc = min(max(fc_hz, 16.0), 22000.0)
        return TAU * fc * self.c_pole * self.two_vt

    def _step_once(self, v_in: float, fc_hz: float, res01: float, h: float) -> bool:
        i_b = self.ibias_for_cutoff(fc_hz)
        k_fb = self.k_res_max * min(max(res01, 0.0), 1.0)
        inv_2vt = 1.0 / self.two_vt
        v_in_lad = self.gamma_in * v_in
        comps = [c.companion(h) for c in self.caps]

        def eval_4(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]

            t_in, s_in = tanh_sech2((v_in_lad - k_fb * v[3]) * inv_2vt)
            t_v = [0.0] * 4
            s_v = [0.0] * 4
            for s in range(4):
                t_v[s], s_v[s] = tanh_sech2(v[s] * inv_2vt)

            gm_base = i_b * inv_2vt
            for s in range(4):
                g_c, i_hist = comps[s]
                t_prev = t_in if s == 0 else t_v[s - 1]
                i_lad = i_b * (t_prev - t_v[s])
                res[s] = (g_c * v[s] - i_hist) + self.g_leak * v[s] - i_lad
                jac[s][s] = g_c + self.g_leak + gm_base * s_v[s]
                if s == 0:
                    jac[0][3] = gm_base * k_fb * s_in
                else:
                    jac[s][s - 1] = -gm_base * s_v[s - 1]
            return res, jac

        i_scale = max(1.0e-11, 1.0e-7 * i_b)
        sol, ok, _ = damped_newton(
            self.v_nodes, eval_4, i_scale=i_scale, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v_nodes = sol
        for s in range(4):
            self.caps[s].commit(sol[s], h)
        return True

    def step(self, v_in: float, fc_hz: float, res01: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, res01, h):
            return self.v_nodes[3] / self.gamma_in
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, res01, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, res01, 0.5 * h)
        if ok2:
            return self.v_nodes[3] / self.gamma_in
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[3] / self.gamma_in


class Filter4075:
    """ARP Odyssey Mk III (4075) 4-pole 24 dB/oct cascaded transistor / LM3900-style VCF.

    Key hardware-derived characteristics:
      1. Characteristic 4075 upper-cutoff ceiling (~11.5 kHz) due to ARP's resistor
         selection in the 4075 exponential current source / stage network:
           fc_eff = fc_max * tanh(fc_req / fc_max)
      2. Cascaded current-differencing (Norton / LM3900-style) single-ended current-mirror
         stages with asymmetric soft saturation (producing distinct even H2/H4 + odd H3/H5
         harmonics compared to the symmetric odd-dominant 4035 transistor ladder).
      3. Resonance feedback OTA/mirror with soft compliance limiting.
    """

    def __init__(
        self,
        c_pole: float = 1.0e-9,
        r_leak: float = 200.0e6,
        fc_ceiling_hz: float = 11500.0,
        v_lin: float = 1.45,
        asym_quad: float = 0.14,
        k_res_max: float = 4.18,
    ) -> None:
        self.c_pole = c_pole
        self.g_leak = 1.0 / r_leak
        self.fc_ceiling_hz = fc_ceiling_hz
        self.v_lin = v_lin
        self.asym_quad = asym_quad
        self.k_res_max = k_res_max
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def effective_cutoff_hz(self, fc_hz: float) -> float:
        fc = max(fc_hz, 16.0)
        return self.fc_ceiling_hz * math.tanh(fc / self.fc_ceiling_hz)

    def gm_for_cutoff(self, fc_hz: float) -> float:
        return TAU * self.effective_cutoff_hz(fc_hz) * self.c_pole

    def _norton_cell_i(self, v_diff: float, gm: float) -> Tuple[float, float]:
        # Asymmetric Norton / LM3900 current-mirror stage:
        # i = gm * V_lin * (tanh(u) + asym_quad * (tanh(u)^2) * 0.5)
        # Wait: ensure strictly monotonic positive slope for all u (asym_quad < 0.5)
        u = v_diff / self.v_lin
        th, s2 = tanh_sech2(u)
        i_val = gm * self.v_lin * (th + self.asym_quad * th * th)
        di_dv = gm * s2 * (1.0 + 2.0 * self.asym_quad * th)
        return i_val, max(di_dv, 1.0e-12 * gm)

    def _step_once(self, v_in: float, fc_hz: float, res01: float, h: float) -> bool:
        gm = self.gm_for_cutoff(fc_hz)
        k_fb = self.k_res_max * min(max(res01, 0.0), 1.0)
        v_fb_lim = 2.6
        comps = [c.companion(h) for c in self.caps]

        def eval_4(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]

            th_fb, s2_fb = tanh_sech2(v[3] / v_fb_lim)
            v_fb = v_fb_lim * th_fb
            dv_fb = s2_fb

            inputs = [v_in - k_fb * v_fb, v[0], v[1], v[2]]
            for s in range(4):
                g_c, i_hist = comps[s]
                i_cell, di = self._norton_cell_i(inputs[s] - v[s], gm)
                res[s] = (g_c * v[s] - i_hist) + self.g_leak * v[s] - i_cell
                jac[s][s] = g_c + self.g_leak + di
                if s == 0:
                    jac[0][3] = k_fb * dv_fb * di
                else:
                    jac[s][s - 1] = -di
            return res, jac

        i_scale = max(1.0e-10, 1.0e-6 * gm)
        sol, ok, _ = damped_newton(
            self.v_nodes, eval_4, i_scale=i_scale, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v_nodes = sol
        for s in range(4):
            self.caps[s].commit(sol[s], h)
        return True

    def step(self, v_in: float, fc_hz: float, res01: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, res01, h):
            return self.v_nodes[3]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, res01, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, res01, 0.5 * h)
        if ok2:
            return self.v_nodes[3]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[3]


def measure_ac_gain_db(
    make_flt,
    freq_hz: float,
    fc_hz: float,
    res01: float,
    amp_v: float = 0.01,
    os_factor: int = 4,
) -> float:
    sr = HOST_RATE * os_factor
    h = 1.0 / sr
    flt = make_flt()
    # Settle for at least 12 cycles or 40 ms
    n_settle = int(max(0.04, 12.0 / max(freq_hz, 40.0)) * sr)
    n_meas = int(max(0.04, 16.0 / max(freq_hz, 40.0)) * sr)
    omega = TAU * freq_hz / sr
    for i in range(n_settle):
        flt.step(amp_v * math.sin(omega * i), fc_hz, res01, h)
    buf = []
    for i in range(n_settle, n_settle + n_meas):
        buf.append(flt.step(amp_v * math.sin(omega * i), fc_hz, res01, h))
    out_amp, _ = measure_tone_dft(buf, sr, freq_hz)
    return db20(out_amp / amp_v)


def measure_overdrive(
    make_flt,
    f0_hz: float,
    fc_hz: float,
    res01: float,
    amp_v: float,
    os_factor: int = 4,
) -> dict:
    sr = HOST_RATE * os_factor
    h = 1.0 / sr
    flt = make_flt()
    n_settle = int(0.06 * sr)
    n_meas = int(0.08 * sr)
    omega = TAU * f0_hz / sr
    for i in range(n_settle):
        flt.step(amp_v * math.sin(omega * i), fc_hz, res01, h)
    buf = []
    for i in range(n_settle, n_settle + n_meas):
        buf.append(flt.step(amp_v * math.sin(omega * i), fc_hz, res01, h))
    harm = measure_harmonics_db(buf, sr, f0_hz, max_harmonic=5)
    return {
        "drive_vpk": amp_v,
        "h1_dbv": round(harm["abs_dbv"][0], 3),
        "h2_dbc": round(harm["rel_dbc"][1], 3),
        "h3_dbc": round(harm["rel_dbc"][2], 3),
        "h4_dbc": round(harm["rel_dbc"][3], 3),
        "h5_dbc": round(harm["rel_dbc"][4], 3),
        "thd_pct": round(harm["thd_pct"], 4),
        "max_iters": flt.stats.max_iters,
        "half_step_retries": flt.stats.half_step_retries,
        "failures": flt.stats.failures,
    }


def measure_self_osc(make_flt, fc_hz: float, res01: float, os_factor: int = 4) -> dict:
    sr = HOST_RATE * os_factor
    h = 1.0 / sr
    flt = make_flt()
    n_total = int(0.18 * sr)
    tail_start = int(0.12 * sr)
    tail = []
    for i in range(n_total):
        # Tiny 1 mV impulse to kick-start oscillation
        vin = 0.005 if i < 4 else 0.0
        y = flt.step(vin, fc_hz, res01, h)
        if i >= tail_start:
            tail.append(y)
    peak = max(abs(x) for x in tail)
    # Estimate frequency via positive zero crossings
    zcs = []
    for i in range(1, len(tail)):
        if tail[i - 1] <= 0.0 and tail[i] > 0.0:
            frac = -tail[i - 1] / (tail[i] - tail[i - 1])
            zcs.append((i - 1 + frac) / sr)
    est_hz = 0.0
    if len(zcs) >= 3:
        est_hz = (len(zcs) - 1) / (zcs[-1] - zcs[0])
    return {
        "res01": res01,
        "tail_peak_v": round(peak, 5),
        "est_osc_hz": round(est_hz, 2),
        "failures": flt.stats.failures,
    }


def run_filter_suite(name: str, make_flt) -> dict:
    # 1. Step-size convergence (2x vs 4x vs 8x at fc=1000 Hz, res=0.5, f=250 Hz)
    g2 = measure_ac_gain_db(make_flt, 250.0, 1000.0, 0.5, amp_v=0.01, os_factor=2)
    g4 = measure_ac_gain_db(make_flt, 250.0, 1000.0, 0.5, amp_v=0.01, os_factor=4)
    g8 = measure_ac_gain_db(make_flt, 250.0, 1000.0, 0.5, amp_v=0.01, os_factor=8)

    # 2. Transfer curve at fc=1000 Hz, res=0.0 (measure slope between 2 kHz and 4 kHz)
    transfer_freqs = [100.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0]
    transfer_db = {
        f"{int(f)}Hz": round(measure_ac_gain_db(make_flt, f, 1000.0, 0.0, 0.005, 4), 3)
        for f in transfer_freqs
    }
    slope_2k_to_4k = round(transfer_db["2000Hz"] - transfer_db["4000Hz"], 3)

    # 3. Upper-cutoff ceiling test: fc_req = 18000 Hz, probe at 12000 Hz, res = 0.0
    high_cut_12k_db = round(
        measure_ac_gain_db(make_flt, 12000.0, 18000.0, 0.0, 0.005, 4), 3
    )

    # 4. Resonance sweep at f = fc = 1000 Hz
    res_sweep = {}
    for r in [0.0, 0.35, 0.65, 0.85]:
        res_sweep[f"res_{r:.2f}"] = round(
            measure_ac_gain_db(make_flt, 1000.0, 1000.0, r, 0.005, 4), 3
        )

    # 5. Self-oscillation check at res = 0.99, fc = 1000 Hz
    self_osc = measure_self_osc(make_flt, 1000.0, 0.99, os_factor=4)

    # 6. Overdrive harmonics at f0 = 250 Hz, fc = 1200 Hz, res = 0.40 across 3 drives
    overdrive = [
        measure_overdrive(make_flt, 250.0, 1200.0, 0.40, drv, os_factor=4)
        for drv in [0.02, 0.60, 2.00]
    ]

    return {
        "submodule": name,
        "step_convergence": {
            "gain_2x_db": round(g2, 5),
            "gain_4x_db": round(g4, 5),
            "gain_8x_db": round(g8, 5),
            "delta_2x_4x_db": round(abs(g2 - g4), 5),
            "delta_4x_8x_db": round(abs(g4 - g8), 5),
            "pass_lt_0_1db": abs(g4 - g8) < 0.1,
        },
        "transfer_curve_fc1000_res0": transfer_db,
        "stopband_slope_2k_to_4k_db_per_oct": slope_2k_to_4k,
        "upper_cutoff_12k_at_18k_req_db": high_cut_12k_db,
        "resonance_gain_at_fc1000_db": res_sweep,
        "self_oscillation_fc1000": self_osc,
        "overdrive_harmonics_250hz": overdrive,
    }


def main() -> None:
    report = {
        "instrument": "ARP Odyssey (Models 2800 / 2810 / 2820)",
        "engine": "odyssey",
        "hardware_validation_status": "unverified",
        "volts_per_retake_sample": NOMINAL_AUDIO_VOLTS,
        "host_rate_hz": HOST_RATE,
        "submodules": {
            "4023": run_filter_suite("Mk I 4023 (12 dB/oct 2-pole SVF)", Filter4023),
            "4035": run_filter_suite("Mk II 4035 (24 dB/oct 4-pole ladder)", Filter4035),
            "4075": run_filter_suite("Mk III 4075 (24 dB/oct 4-pole cascaded)", Filter4075),
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
