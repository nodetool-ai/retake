#!/usr/bin/env python3
"""Offline reference circuit simulator for the Korg MS-20 dual Sallen-Key filters:
  - Rev 1 (1978-1981, KLM-126): Korg35 IC Sallen-Key 6 dB/oct HPF -> 12 dB/oct LPF
    with antiparallel silicon diodes (2x 1S1588 / 1N4148 class) in the resonance feedback loop.
  - Rev 2 (1981-1983, KLM-304): LM13600 OTA Sallen-Key 6 dB/oct HPF -> 12 dB/oct LPF
    with smooth bipolar differential-pair OTA saturation and soft resonance limiting.

Independently solves coupled nodal KCL equations in SI units (Volts, Amps, Farads,
Ohms, Seconds) with trapezoidal capacitor companion models and damped Newton-Raphson:
  1. LPF 12 dB/oct & HPF 6 dB/oct small-signal frequency responses (Rev 1 & Rev 2)
  2. Serial HPF -> LPF bandpass response
  3. Step-size convergence check (2x / 4x / 8x oversampling, < 0.1 dB passband delta)
  4. Nonlinear harmonic distortion under input drive & resonance (Rev 1 vs Rev 2)
  5. Self-oscillation onset threshold, settled frequency, amplitude, and THD (Rev 1 vs Rev 2)

Boundary conversion: 1.0 Retake raw sample == 2.0 V peak at VCF input.
Hardware validation status: unverified (offline circuit simulation reference only).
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

# Silicon signal diode (1S1588 / 1N4148 class) parameters
DIODE_IS = 2.52e-9
DIODE_N = 1.752
EXP_KNEE = 40.0
EXP_KNEE_VAL = math.exp(EXP_KNEE)


def exp_c1(x: float) -> Tuple[float, float]:
    if x <= EXP_KNEE:
        e = math.exp(x)
        return e, e
    e = EXP_KNEE_VAL * (1.0 + (x - EXP_KNEE))
    return e, EXP_KNEE_VAL


def antiparallel_diodes_iv(
    v: float,
    i_s: float = DIODE_IS,
    n: float = DIODE_N,
    v_t: float = VT_300K,
    g_min: float = 1.0e-12,
    v_asym: float = 0.012,
) -> Tuple[float, float]:
    """Antiparallel silicon diode pair with slight real-world mismatch `v_asym`."""
    inv_nvt = 1.0 / (n * v_t)
    ep, dep = exp_c1((v + v_asym) * inv_nvt)
    em, dem = exp_c1(-v * inv_nvt)
    i_d = i_s * (ep - em) + g_min * v
    g_d = i_s * inv_nvt * (dep + dem) + g_min
    return i_d, g_d


def tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * ax)
        return t, s2
    t = math.tanh(x)
    return t, max(1.0e-12, 1.0 - t * t)


class Korg35SallenKey:
    """Korg MS-20 Rev 1 (Korg35 IC) 2-pole Sallen-Key filter (LPF 12 dB/oct or HPF 6 dB/oct).

    3-node coupled KCL system x = [v1, v2, v_fb]:
      - LPF: C1 between v1 and v_fb, C2 between v2 and ground, tap = v2, out = v2
      - HPF: C1 between v1 and v_in, C2 between v2 and ground, tap = v1 - v2, out = v1
      - Resonance feedback: v_fb driven from k * v_tap through R_fb = 10 kOhm,
        clamped to ground by antiparallel silicon diodes (2x 1S1588) + R_shunt = 1 MOhm.
    """

    def __init__(
        self,
        is_hpf: bool = False,
        c_val: float = 3.3e-9,
        r_fb: float = 10.0e3,
        r_shunt: float = 1.0e6,
        r_leak: float = 100.0e6,
        v_lin_k35: float = 3.0,
        v_asym_k35: float = 0.04,
    ) -> None:
        self.is_hpf = is_hpf
        self.c_val = c_val
        self.r_fb = r_fb
        self.r_shunt = r_shunt
        self.g_leak = 1.0 / r_leak
        self.v_lin = v_lin_k35
        self.v_asym = v_asym_k35
        self.c1 = TrapCap(c_val, 0.0)
        self.c2 = TrapCap(c_val, 0.0)
        self.v = [0.0, 0.0, 0.0]  # [v1, v2, v_fb]
        self.stats = SolverStats()

    def _stage_iv(self, v_diff: float, g: float) -> Tuple[float, float]:
        """Korg35 JFET/BJT variable conductance stage with mild asymmetric saturation."""
        u = (v_diff + self.v_asym) / self.v_lin
        u0 = self.v_asym / self.v_lin
        t, s2 = tanh_sech2(u)
        t0, _ = tanh_sech2(u0)
        return g * self.v_lin * (t - t0), g * s2

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float) -> List[float]:
        g = TAU * fc_hz * self.c_val
        g_fb = 1.0 / self.r_fb
        g_sh = 1.0 / self.r_shunt

        def eval_dc(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            v1, v2, vfb = x[0], x[1], x[2]
            id_fb, gd_fb = antiparallel_diodes_iv(vfb)
            if not self.is_hpf:
                i1, g1 = self._stage_iv(v1 - v_in, g)
                i2, g2 = self._stage_iv(v2 - v1, g)
                f0 = i1 + self.g_leak * v1
                f1 = i2 + self.g_leak * v2
                f2 = g_fb * (vfb - k_res * v2) + id_fb + g_sh * vfb
                jac = [
                    [g1 + self.g_leak, 0.0, 0.0],
                    [-g2, g2 + self.g_leak, 0.0],
                    [0.0, -k_res * g_fb, g_fb + gd_fb + g_sh],
                ]
            else:
                i1, g1 = self._stage_iv(v1 - vfb, g)
                i2, g2 = self._stage_iv(v2 - v1, g)
                f0 = i1 + self.g_leak * v1
                f1 = i2 + self.g_leak * v2
                f2 = g_fb * (vfb - k_res * (v1 - v2)) + id_fb + g_sh * vfb
                jac = [
                    [g1 + self.g_leak, 0.0, -g1],
                    [-g2, g2 + self.g_leak, 0.0],
                    [-k_res * g_fb, k_res * g_fb, g_fb + gd_fb + g_sh],
                ]
            return [f0, f1, f2], jac

        sol, ok, _ = damped_newton(
            [0.0, 0.0, 0.0], eval_dc, i_scale=1.0e-10, max_iters=24
        )
        assert ok, "Korg35 DC operating point failed"
        self.v = sol
        if not self.is_hpf:
            self.c1 = TrapCap(self.c_val, sol[0] - sol[2])
        else:
            self.c1 = TrapCap(self.c_val, sol[0] - v_in)
        self.c2 = TrapCap(self.c_val, sol[1])
        return sol[:]

    def _step_once(self, v_in: float, fc_hz: float, k_res: float, h: float) -> bool:
        g = TAU * fc_hz * self.c_val
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)
        g_fb = 1.0 / self.r_fb
        g_sh = 1.0 / self.r_shunt
        i_scale = max(1.0e-9, gc1 * 1.0e-6)

        def eval_fn(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            v1, v2, vfb = x[0], x[1], x[2]
            id_fb, gd_fb = antiparallel_diodes_iv(vfb)
            if not self.is_hpf:
                ic1 = gc1 * (v1 - vfb) - ih1
                ic2 = gc2 * v2 - ih2
                i1, g1 = self._stage_iv(v1 - v_in, g)
                i2, g2 = self._stage_iv(v2 - v1, g)
                f0 = ic1 + i1 + self.g_leak * v1
                f1 = ic2 + i2 + self.g_leak * v2
                f2 = g_fb * (vfb - k_res * v2) + id_fb + g_sh * vfb
                jac = [
                    [gc1 + g1 + self.g_leak, 0.0, -gc1],
                    [-g2, gc2 + g2 + self.g_leak, 0.0],
                    [0.0, -k_res * g_fb, g_fb + gd_fb + g_sh],
                ]
            else:
                ic1 = gc1 * (v1 - v_in) - ih1
                ic2 = gc2 * v2 - ih2
                i1, g1 = self._stage_iv(v1 - vfb, g)
                i2, g2 = self._stage_iv(v2 - v1, g)
                f0 = ic1 + i1 + self.g_leak * v1
                f1 = ic2 + i2 + self.g_leak * v2
                f2 = g_fb * (vfb - k_res * (v1 - v2)) + id_fb + g_sh * vfb
                jac = [
                    [gc1 + g1 + self.g_leak, 0.0, -g1],
                    [-g2, gc2 + g2 + self.g_leak, 0.0],
                    [-k_res * g_fb, k_res * g_fb, g_fb + gd_fb + g_sh],
                ]
            return [f0, f1, f2], jac

        sol, ok, _ = damped_newton(
            self.v, eval_fn, i_scale=i_scale, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v = sol
        if not self.is_hpf:
            self.c1.commit(sol[0] - sol[2], h)
        else:
            self.c1.commit(sol[0] - v_in, h)
        self.c2.commit(sol[1], h)
        return True

    def step(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        sv = self.v[:]
        sc1 = self.c1.clone()
        sc2 = self.c2.clone()
        if self._step_once(v_in, fc_hz, k_res, h):
            return self.v[0] if self.is_hpf else self.v[1]
        self.stats.half_step_retries += 1
        self.v = sv[:]
        self.c1 = sc1.clone()
        self.c2 = sc2.clone()
        ok1 = self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v[0] if self.is_hpf else self.v[1]
        self.stats.failures += 1
        self.v = sv[:]
        self.c1 = sc1
        self.c2 = sc2
        return self.v[0] if self.is_hpf else self.v[1]


class Lm13600SallenKey:
    """Korg MS-20 Rev 2 (LM13600 OTA) 2-pole Sallen-Key filter (LPF 12 dB/oct or HPF 6 dB/oct).

    2-node coupled KCL system x = [v1, v2]:
      - Variable conductances realized by LM13600 diode-linearized OTA cells
        (effective linear knee v_ota = 2 * n * V_T / gamma ~= 1.65 V)
      - Smooth op-amp/OTA resonance feedback limiting (v_fb_lim = 3.2 V, no hard diode clipper)
    """

    def __init__(
        self,
        is_hpf: bool = False,
        c_val: float = 3.3e-9,
        gamma_in: float = 0.036,
        ota_n: float = 1.15,
        v_fb_lim: float = 3.2,
        r_leak: float = 100.0e6,
    ) -> None:
        self.is_hpf = is_hpf
        self.c_val = c_val
        self.v_ota = (2.0 * ota_n * VT_300K) / gamma_in  # ~1.65 V smooth OTA knee
        self.v_fb_lim = v_fb_lim
        self.g_leak = 1.0 / r_leak
        self.c1 = TrapCap(c_val, 0.0)
        self.c2 = TrapCap(c_val, 0.0)
        self.v = [0.0, 0.0]
        self.stats = SolverStats()

    def _ota_iv(self, v_diff: float, g: float) -> Tuple[float, float]:
        t, s2 = tanh_sech2(v_diff / self.v_ota)
        return g * self.v_ota * t, g * s2

    def _fb_val(self, v_tap: float, k_res: float) -> Tuple[float, float]:
        t, s2 = tanh_sech2((k_res * v_tap) / self.v_fb_lim)
        return self.v_fb_lim * t, k_res * s2

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float) -> List[float]:
        g = TAU * fc_hz * self.c_val

        def eval_dc(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            v1, v2 = x[0], x[1]
            if not self.is_hpf:
                i1, g1 = self._ota_iv(v1 - v_in, g)
                i2, g2 = self._ota_iv(v2 - v1, g)
                f0 = i1 + self.g_leak * v1
                f1 = i2 + self.g_leak * v2
                jac = [
                    [g1 + self.g_leak, 0.0],
                    [-g2, g2 + self.g_leak],
                ]
            else:
                vfb, dfb = self._fb_val(v1 - v2, k_res)
                i1, g1 = self._ota_iv(v1 - vfb, g)
                i2, g2 = self._ota_iv(v2 - v1, g)
                f0 = i1 + self.g_leak * v1
                f1 = i2 + self.g_leak * v2
                jac = [
                    [g1 * (1.0 - dfb) + self.g_leak, g1 * dfb],
                    [-g2, g2 + self.g_leak],
                ]
            return [f0, f1], jac

        sol, ok, _ = damped_newton(
            [0.0, 0.0], eval_dc, i_scale=1.0e-10, max_iters=24
        )
        assert ok, "LM13600 DC operating point failed"
        self.v = sol
        if not self.is_hpf:
            vfb, _ = self._fb_val(sol[1], k_res)
            self.c1 = TrapCap(self.c_val, sol[0] - vfb)
        else:
            self.c1 = TrapCap(self.c_val, sol[0] - v_in)
        self.c2 = TrapCap(self.c_val, sol[1])
        return sol[:]

    def _step_once(self, v_in: float, fc_hz: float, k_res: float, h: float) -> bool:
        g = TAU * fc_hz * self.c_val
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)
        i_scale = max(1.0e-9, gc1 * 1.0e-6)

        def eval_fn(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            v1, v2 = x[0], x[1]
            if not self.is_hpf:
                vfb, dfb = self._fb_val(v2, k_res)
                ic1 = gc1 * (v1 - vfb) - ih1
                ic2 = gc2 * v2 - ih2
                i1, g1 = self._ota_iv(v1 - v_in, g)
                i2, g2 = self._ota_iv(v2 - v1, g)
                f0 = ic1 + i1 + self.g_leak * v1
                f1 = ic2 + i2 + self.g_leak * v2
                jac = [
                    [gc1 + g1 + self.g_leak, -gc1 * dfb],
                    [-g2, gc2 + g2 + self.g_leak],
                ]
            else:
                vfb, dfb = self._fb_val(v1 - v2, k_res)
                ic1 = gc1 * (v1 - v_in) - ih1
                ic2 = gc2 * v2 - ih2
                i1, g1 = self._ota_iv(v1 - vfb, g)
                i2, g2 = self._ota_iv(v2 - v1, g)
                f0 = ic1 + i1 + self.g_leak * v1
                f1 = ic2 + i2 + self.g_leak * v2
                jac = [
                    [gc1 + g1 * (1.0 - dfb) + self.g_leak, g1 * dfb],
                    [-g2, gc2 + g2 + self.g_leak],
                ]
            return [f0, f1], jac

        sol, ok, _ = damped_newton(
            self.v, eval_fn, i_scale=i_scale, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v = sol
        if not self.is_hpf:
            vfb, _ = self._fb_val(sol[1], k_res)
            self.c1.commit(sol[0] - vfb, h)
        else:
            self.c1.commit(sol[0] - v_in, h)
        self.c2.commit(sol[1], h)
        return True

    def step(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        sv = self.v[:]
        sc1 = self.c1.clone()
        sc2 = self.c2.clone()
        if self._step_once(v_in, fc_hz, k_res, h):
            return self.v[0] if self.is_hpf else self.v[1]
        self.stats.half_step_retries += 1
        self.v = sv[:]
        self.c1 = sc1.clone()
        self.c2 = sc2.clone()
        ok1 = self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v[0] if self.is_hpf else self.v[1]
        self.stats.failures += 1
        self.v = sv[:]
        self.c1 = sc1
        self.c2 = sc2
        return self.v[0] if self.is_hpf else self.v[1]


def measure_ac_response(
    flt_factory, fc_hz: float, k_res: float, freqs_hz: List[float], os_factor: int = 4
) -> Dict[str, float]:
    fs = HOST_RATE * os_factor
    h = 1.0 / fs
    amp = 0.02  # small-signal 20 mVpk
    out: Dict[str, float] = {}
    for f_probe in freqs_hz:
        flt = flt_factory()
        flt.solve_dc(0.0, fc_hz, k_res)
        cycles_skip = max(8, int(0.020 * f_probe))
        cycles_win = max(6, int(0.020 * f_probe))
        n_skip = int(round(cycles_skip * fs / f_probe))
        n_win = int(round(cycles_win * fs / f_probe))
        buf: List[float] = []
        for n in range(n_skip + n_win):
            x = amp * math.sin(TAU * f_probe * n * h)
            y = flt.step(x, fc_hz, k_res, h)
            if n >= n_skip:
                buf.append(y)
        mag, _ = measure_tone_dft(buf, fs, f_probe)
        out[f"{int(f_probe)}Hz"] = round(db20(mag / amp), 3)
    return out


def measure_serial_hpf_lpf(rev: str, os_factor: int = 4) -> Dict[str, float]:
    fs = HOST_RATE * os_factor
    h = 1.0 / fs
    amp = 0.02
    f_hp = 200.0
    f_lp = 2000.0
    freqs = [50.0, 200.0, 630.0, 2000.0, 8000.0]
    out: Dict[str, float] = {}
    for f_probe in freqs:
        if rev == "rev1":
            hpf = Korg35SallenKey(is_hpf=True, c_val=10.0e-9)
            lpf = Korg35SallenKey(is_hpf=False, c_val=3.3e-9)
        else:
            hpf = Lm13600SallenKey(is_hpf=True, c_val=10.0e-9)
            lpf = Lm13600SallenKey(is_hpf=False, c_val=3.3e-9)
        hpf.solve_dc(0.0, f_hp, 0.0)
        lpf.solve_dc(0.0, f_lp, 0.0)
        cycles_skip = max(8, int(0.025 * f_probe))
        cycles_win = max(6, int(0.025 * f_probe))
        n_skip = int(round(cycles_skip * fs / f_probe))
        n_win = int(round(cycles_win * fs / f_probe))
        buf: List[float] = []
        for n in range(n_skip + n_win):
            x = amp * math.sin(TAU * f_probe * n * h)
            y_hp = hpf.step(x, f_hp, 0.0, h)
            y_lp = lpf.step(y_hp, f_lp, 0.0, h)
            if n >= n_skip:
                buf.append(y_lp)
        mag, _ = measure_tone_dft(buf, fs, f_probe)
        out[f"{int(f_probe)}Hz"] = round(db20(mag / amp), 3)
    return out


def measure_overdrive_harmonics(
    flt_factory, fc_hz: float, k_res: float, f0_hz: float, drives_vpk: List[float], os_factor: int = 4
) -> List[dict]:
    fs = HOST_RATE * os_factor
    h = 1.0 / fs
    n_skip = int(round(12 * fs / f0_hz))
    n_win = int(round(8 * fs / f0_hz))
    results: List[dict] = []
    for amp in drives_vpk:
        flt = flt_factory()
        flt.solve_dc(0.0, fc_hz, k_res)
        buf: List[float] = []
        for n in range(n_skip + n_win):
            x = amp * math.sin(TAU * f0_hz * n * h)
            y = flt.step(x, fc_hz, k_res, h)
            if n >= n_skip:
                buf.append(y)
        h_info = measure_harmonics_db(buf, fs, f0_hz, max_harmonic=5)
        results.append(
            {
                "drive_vpk": amp,
                "h1_dbv": round(h_info["abs_dbv"][0], 2),
                "h2_dbc": round(h_info["rel_dbc"][1], 2),
                "h3_dbc": round(h_info["rel_dbc"][2], 2),
                "h4_dbc": round(h_info["rel_dbc"][3], 2),
                "h5_dbc": round(h_info["rel_dbc"][4], 2),
                "thd_pct": round(h_info["thd_pct"], 3),
                "max_iters": flt.stats.max_iters,
                "retries": flt.stats.half_step_retries,
                "failures": flt.stats.failures,
            }
        )
    return results


def measure_self_oscillation(flt_factory, fc_hz: float, os_factor: int = 4) -> dict:
    fs = HOST_RATE * os_factor
    h = 1.0 / fs
    # Sweep k to find onset threshold (settled peak > 20 mV after initial 1 mV impulse)
    onset_k = None
    for k_step in range(190, 225, 2):
        k = k_step / 100.0
        flt = flt_factory()
        flt.solve_dc(0.0, fc_hz, k)
        n_total = int(0.080 * fs)
        tail_peak = 0.0
        for n in range(n_total):
            x = 0.005 if n < 4 else 0.0
            y = flt.step(x, fc_hz, k, h)
            if n >= n_total - int(0.015 * fs):
                tail_peak = max(tail_peak, abs(y))
        if tail_peak > 0.020:
            onset_k = k
            break

    # Characterize settled self-oscillation at k = 2.35
    k_osc = 2.35
    flt = flt_factory()
    flt.solve_dc(0.0, fc_hz, k_osc)
    n_settle = int(0.060 * fs)
    n_win = int(0.030 * fs)
    buf: List[float] = []
    for n in range(n_settle + n_win):
        x = 0.005 if n < 4 else 0.0
        y = flt.step(x, fc_hz, k_osc, h)
        if n >= n_settle:
            buf.append(y)

    # Estimate oscillation frequency via upward zero crossings
    crossings: List[float] = []
    for i in range(1, len(buf)):
        if buf[i - 1] <= 0.0 and buf[i] > 0.0:
            frac = -buf[i - 1] / max(buf[i] - buf[i - 1], 1.0e-15)
            crossings.append((i - 1) + frac)
    est_freq = 0.0
    if len(crossings) >= 2:
        avg_period = (crossings[-1] - crossings[0]) / (len(crossings) - 1)
        est_freq = fs / avg_period

    peak_v = max(abs(v) for v in buf) if buf else 0.0
    h_info = (
        measure_harmonics_db(buf, fs, est_freq, max_harmonic=5)
        if est_freq > 20.0
        else {"rel_dbc": [0.0] * 5, "thd_pct": 0.0}
    )
    return {
        "target_fc_hz": fc_hz,
        "onset_k": onset_k,
        "osc_k_tested": k_osc,
        "settled_freq_hz": round(est_freq, 2),
        "settled_peak_v": round(peak_v, 4),
        "h2_dbc": round(h_info["rel_dbc"][1], 2),
        "h3_dbc": round(h_info["rel_dbc"][2], 2),
        "thd_pct": round(h_info["thd_pct"], 3),
        "max_iters": flt.stats.max_iters,
        "failures": flt.stats.failures,
    }


def measure_step_convergence(flt_factory, fc_hz: float, k_res: float) -> dict:
    gains: Dict[str, float] = {}
    f_probe = 300.0
    amp = 0.02
    for os_fac in (2, 4, 8):
        fs = HOST_RATE * os_fac
        h = 1.0 / fs
        flt = flt_factory()
        flt.solve_dc(0.0, fc_hz, k_res)
        n_skip = int(round(10 * fs / f_probe))
        n_win = int(round(6 * fs / f_probe))
        buf: List[float] = []
        for n in range(n_skip + n_win):
            x = amp * math.sin(TAU * f_probe * n * h)
            y = flt.step(x, fc_hz, k_res, h)
            if n >= n_skip:
                buf.append(y)
        mag, _ = measure_tone_dft(buf, fs, f_probe)
        gains[f"{os_fac}x"] = round(db20(mag / amp), 5)
    delta_2_4 = round(abs(gains["2x"] - gains["4x"]), 5)
    delta_4_8 = round(abs(gains["4x"] - gains["8x"]), 5)
    return {
        "passband_db": gains,
        "delta_2x_4x_db": delta_2_4,
        "delta_4x_8x_db": delta_4_8,
        "budget_pass_lt_0_1db": delta_4_8 < 0.1,
    }


def main() -> None:
    lpf_freqs = [100.0, 500.0, 1000.0, 2000.0, 4000.0]
    hpf_freqs = [100.0, 200.0, 400.0, 1000.0, 4000.0]
    drives = [0.05, 0.50, 1.50]

    report = {
        "instrument": "ms20",
        "hardware_status": "unverified",
        "boundary_volts_per_sample": 2.0,
        "rev1_korg35": {
            "lpf_ac_db_fc1000_k0": measure_ac_response(
                lambda: Korg35SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 0.0, lpf_freqs
            ),
            "lpf_ac_db_fc1000_k1_5": measure_ac_response(
                lambda: Korg35SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 1.5, lpf_freqs
            ),
            "hpf_ac_db_fc400_k0": measure_ac_response(
                lambda: Korg35SallenKey(is_hpf=True, c_val=10.0e-9), 400.0, 0.0, hpf_freqs
            ),
            "hpf_ac_db_fc400_k1_5": measure_ac_response(
                lambda: Korg35SallenKey(is_hpf=True, c_val=10.0e-9), 400.0, 1.5, hpf_freqs
            ),
            "serial_hpf200_lpf2000_db": measure_serial_hpf_lpf("rev1"),
            "lpf_overdrive_f0_250_fc_1000_k1_6": measure_overdrive_harmonics(
                lambda: Korg35SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 1.6, 250.0, drives
            ),
            "lpf_self_osc_1000hz": measure_self_oscillation(
                lambda: Korg35SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0
            ),
            "step_convergence_lpf": measure_step_convergence(
                lambda: Korg35SallenKey(is_hpf=False, c_val=3.3e-9), 1200.0, 1.4
            ),
        },
        "rev2_lm13600": {
            "lpf_ac_db_fc1000_k0": measure_ac_response(
                lambda: Lm13600SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 0.0, lpf_freqs
            ),
            "lpf_ac_db_fc1000_k1_5": measure_ac_response(
                lambda: Lm13600SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 1.5, lpf_freqs
            ),
            "hpf_ac_db_fc400_k0": measure_ac_response(
                lambda: Lm13600SallenKey(is_hpf=True, c_val=10.0e-9), 400.0, 0.0, hpf_freqs
            ),
            "hpf_ac_db_fc400_k1_5": measure_ac_response(
                lambda: Lm13600SallenKey(is_hpf=True, c_val=10.0e-9), 400.0, 1.5, hpf_freqs
            ),
            "serial_hpf200_lpf2000_db": measure_serial_hpf_lpf("rev2"),
            "lpf_overdrive_f0_250_fc_1000_k1_6": measure_overdrive_harmonics(
                lambda: Lm13600SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0, 1.6, 250.0, drives
            ),
            "lpf_self_osc_1000hz": measure_self_oscillation(
                lambda: Lm13600SallenKey(is_hpf=False, c_val=3.3e-9), 1000.0
            ),
            "step_convergence_lpf": measure_step_convergence(
                lambda: Lm13600SallenKey(is_hpf=False, c_val=3.3e-9), 1200.0, 1.4
            ),
        },
    }

    # Explicit Rev 1 vs Rev 2 comparison summary
    r1_mid = report["rev1_korg35"]["lpf_overdrive_f0_250_fc_1000_k1_6"][1]
    r2_mid = report["rev2_lm13600"]["lpf_overdrive_f0_250_fc_1000_k1_6"][1]
    r1_hi = report["rev1_korg35"]["lpf_overdrive_f0_250_fc_1000_k1_6"][-1]
    r2_hi = report["rev2_lm13600"]["lpf_overdrive_f0_250_fc_1000_k1_6"][-1]
    r1_osc = report["rev1_korg35"]["lpf_self_osc_1000hz"]
    r2_osc = report["rev2_lm13600"]["lpf_self_osc_1000hz"]
    report["rev1_vs_rev2_summary"] = {
        "overdrive_mid_rev1_thd_pct": r1_mid["thd_pct"],
        "overdrive_mid_rev2_thd_pct": r2_mid["thd_pct"],
        "overdrive_mid_rev1_minus_rev2_h3_db": round(r1_mid["h3_dbc"] - r2_mid["h3_dbc"], 2),
        "overdrive_mid_rev1_minus_rev2_h5_db": round(r1_mid["h5_dbc"] - r2_mid["h5_dbc"], 2),
        "overdrive_high_rev1_thd_pct": r1_hi["thd_pct"],
        "overdrive_high_rev2_thd_pct": r2_hi["thd_pct"],
        "overdrive_high_rev1_minus_rev2_h3_db": round(r1_hi["h3_dbc"] - r2_hi["h3_dbc"], 2),
        "overdrive_high_rev1_minus_rev2_h5_db": round(r1_hi["h5_dbc"] - r2_hi["h5_dbc"], 2),
        "self_osc_rev1_thd_pct": r1_osc["thd_pct"],
        "self_osc_rev2_thd_pct": r2_osc["thd_pct"],
        "self_osc_rev1_peak_v": r1_osc["settled_peak_v"],
        "self_osc_rev2_peak_v": r2_osc["settled_peak_v"],
    }

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
