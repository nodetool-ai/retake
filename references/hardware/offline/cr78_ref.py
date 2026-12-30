#!/usr/bin/env python3
"""Offline nodal circuit reference simulator for Roland CR-78 CompuRhythm (1978, VG-11 Voice Board).

Aligned with `references/hardware/cr78/rev1/`:
  - +/-15 V regulated analog voice rails (uPC4558C dual op-amps, V_sat ~= +/-13.5 V, A_ol = 20000)
  - 3-node nonlinear active Bridged-T resonator (nodes: v_m, v_t, v_o) with trapezoidal
    CapCompanion capacitors C1, C2, shunt tuning R1, feedback decay R2, trigger injection R_in,
    and uPC4558C rail-limited op-amp stage.
  - Analytical design equations for C1 = C2 = C:
      f0  = 1 / (2 * pi * C * sqrt(R1 * R2))
      Q   = 0.5 * sqrt(R2 / R1)
      tau = C * R2   (1/e envelope decay time; T60 = 6.9078 * tau)
  - Covers the full CR-78 voice bank:
      BD (Bass Drum), SD (Snare Drum), RS (Rimshot),
      LC/LB/HB (Low Conga, Low Bongo, High Bongo),
      CL/CB (Clave, Cowbell), MB (Metal Beat),
      CY/HH (Cymbal, Hi-Hat), TB (Tambourine),
      GU (Guiro Short/Long), MA (Maracas).
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 10.0 V at VG-11 voice summing bus.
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
)


def tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * ax)
        return t, s2
    t = math.tanh(x)
    return t, max(1.0e-12, 1.0 - t * t)


class ActiveBridgedT:
    """3-node active Bridged-T resonator on +/-15 V rails (uPC4558C op-amp).

    Nodes:
      x[0] = v_m  (op-amp inverting input)
      x[1] = v_t  (bridged-T center node between C1, C2, R1)
      x[2] = v_o  (op-amp output)
    """

    def __init__(
        self,
        c1: float,
        c2: float,
        r1: float,
        r2: float,
        r_in: float = 100000.0,
        v_sat: float = 13.5,
        a_ol: float = 2000.0,
    ) -> None:
        self.c1 = TrapCap(c1, 0.0)
        self.c2 = TrapCap(c2, 0.0)
        self.r1 = r1
        self.r2 = r2
        self.r_in = r_in
        self.v_sat = v_sat
        self.a_ol = a_ol
        self.x = [0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def theoretical_f0_hz(self) -> float:
        return 1.0 / (TAU * math.sqrt(self.c1.c * self.c2.c * self.r1 * self.r2))

    def theoretical_q(self) -> float:
        return math.sqrt(self.c1.c * self.c2.c * self.r1 * self.r2) / (
            (self.c1.c + self.c2.c) * self.r1
        )

    def theoretical_tau_sec(self) -> float:
        return (2.0 * self.c1.c * self.c2.c * self.r2) / (self.c1.c + self.c2.c)

    def _step_once(self, v_trig: float, h: float) -> bool:
        g_in = 1.0 / self.r_in
        g1 = 1.0 / self.r1
        g2 = 1.0 / self.r2
        g_c1, ih_c1 = self.c1.companion(h)
        g_c2, ih_c2 = self.c2.companion(h)
        v_sat = self.v_sat
        a_ol = self.a_ol
        inv_vsat = 1.0 / v_sat

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vt, vo = x
            i_c1 = g_c1 * (vm - vt) - ih_c1
            i_c2 = g_c2 * (vt - vo) - ih_c2

            f0 = (vm - v_trig) * g_in + (vm - vo) * g2 + i_c1
            f1 = vt * g1 - i_c1 + i_c2

            u = (a_ol * inv_vsat) * vm
            th, s2 = tanh_sech2(u)
            # Small physical rail-saturation slope (1e-4 * A_ol) keeps Jacobian well-conditioned
            # even under extreme accent overdrive while matching +/-13.5 V rail clamping.
            f2 = vo + v_sat * th + 1.0e-4 * a_ol * vm

            jac = [
                [g_in + g2 + g_c1, -g_c1, -g2],
                [-g_c1, g1 + g_c1 + g_c2, -g_c2],
                [a_ol * (s2 + 1.0e-4), 0.0, 1.0],
            ]
            return [f0, f1, f2], jac

        sol, ok, _ = damped_newton(
            self.x,
            eval_kcl,
            v_scale=1.0e-5,
            i_scale=1.0e-8,
            is_current_eq=[True, True, False],
            max_iters=12,
            stats=self.stats,
        )
        if not ok:
            return False
        self.x = sol
        self.c1.commit(sol[0] - sol[1], h)
        self.c2.commit(sol[1] - sol[2], h)
        return True

    def step(self, v_trig: float, h: float) -> float:
        saved_x = self.x[:]
        saved_c1 = self.c1.clone()
        saved_c2 = self.c2.clone()
        if self._step_once(v_trig, h):
            return self.x[2]
        self.stats.half_step_retries += 1
        self.x = saved_x[:]
        self.c1 = saved_c1.clone()
        self.c2 = saved_c2.clone()
        ok1 = self._step_once(v_trig, 0.5 * h)
        ok2 = ok1 and self._step_once(v_trig, 0.5 * h)
        if ok2:
            return self.x[2]
        self.stats.failures += 1
        self.x = saved_x[:]
        self.c1 = saved_c1
        self.c2 = saved_c2
        return self.x[2]


class BjtEnvVca:
    """2SC945 NPN transistor envelope-gated VCA (VG-11 noise/metallic voices).

    Models the RC discharge envelope `v_env` charging through a steering diode and
    opening the NPN BJT base-emitter junction above ~0.58 V with soft collector saturation.
    """

    def __init__(self, r_dec: float, c_env: float, v_peak: float = 12.0) -> None:
        self.r_dec = r_dec
        self.c_env = c_env
        self.tau = r_dec * c_env
        self.v_peak = v_peak
        self.v_env = 0.0

    def trigger(self, accent: float = 1.0) -> None:
        self.v_env = self.v_peak * max(0.2, min(1.25, accent))

    def step(self, v_sig: float, h: float) -> float:
        # RC discharge of timing cap
        self.v_env *= math.exp(-h / self.tau)
        # Smooth BJT base-emitter turn-on curve above V_be_on ~= 0.58 V
        v_eff = max(0.0, self.v_env - 0.58)
        g_norm = v_eff / max(self.v_peak - 0.58, 1.0)
        # Soft transistor saturation at +/-8.0 V swing
        return 8.0 * math.tanh((v_sig * g_norm) / 8.0)


def measure_ringdown(
    res: ActiveBridgedT,
    sr: float,
    dur_sec: float = 0.25,
    trig_tau_ms: float = 0.12,
    v_trig_pk: float = 12.0,
) -> Dict[str, float]:
    """Excite an ActiveBridgedT with a CR-78 AC-coupled trigger pulse and measure f0, tau, peak, and solver stats."""
    h = 1.0 / sr
    n_total = int(dur_sec * sr)
    tau_trig = trig_tau_ms * 1.0e-3

    buf: List[float] = []
    for i in range(n_total):
        t = i * h
        vt = v_trig_pk * math.exp(-t / tau_trig) if t < 6.0 * tau_trig else 0.0
        buf.append(res.step(vt, h))

    # Measure frequency from positive-going zero crossings after trigger decays
    zc_times: List[float] = []
    start_idx = max(8, int((5.0 * tau_trig + 0.002) * sr))
    peak_v = max(abs(x) for x in buf)
    for i in range(start_idx + 1, n_total):
        if buf[i - 1] <= 0.0 < buf[i]:
            frac = -buf[i - 1] / (buf[i] - buf[i - 1])
            zc_times.append((i - 1 + frac) * h)
            if len(zc_times) >= 12:
                break
    f_meas = 0.0
    if len(zc_times) >= 2:
        f_meas = (len(zc_times) - 1) / (zc_times[-1] - zc_times[0])

    # Measure 1/e decay tau from peak envelope across early vs mid window
    win1_start = start_idx
    win_len = max(16, int(0.012 * sr))
    p1 = max(abs(x) for x in buf[win1_start : min(n_total, win1_start + win_len)])
    tau_th = res.theoretical_tau_sec()
    dt_win = min(max(tau_th, 0.006), dur_sec * 0.45)
    win2_start = min(n_total - win_len - 1, win1_start + int(dt_win * sr))
    p2 = max(abs(x) for x in buf[win2_start : min(n_total, win2_start + win_len)])
    tau_meas = dt_win / math.log(max(p1, 1.0e-12) / max(p2, 1.0e-12)) if p1 > p2 > 1.0e-9 else 0.0

    return {
        "f0_theory_hz": round(res.theoretical_f0_hz(), 3),
        "f0_measured_hz": round(f_meas, 3),
        "f0_error_pct": round(100.0 * abs(f_meas - res.theoretical_f0_hz()) / max(res.theoretical_f0_hz(), 1.0), 3),
        "q_theory": round(res.theoretical_q(), 3),
        "tau_theory_ms": round(tau_th * 1000.0, 3),
        "tau_measured_ms": round(tau_meas * 1000.0, 3),
        "peak_v": round(peak_v, 4),
        "max_newton_iters": res.stats.max_iters,
        "retries": res.stats.half_step_retries,
        "failures": res.stats.failures,
        "all_finite": all(math.isfinite(x) for x in buf),
    }


def main() -> int:
    sr_2x = HOST_RATE * 2  # 96 kHz (matches Blood CR-78 2x oversampling)

    # 1. Bridged-T resonator voice bank (nominal VG-11 component values)
    voices_spec = {
        "bass_drum": {"c1": 47.0e-9, "c2": 47.0e-9, "r1": 2200.0, "r2": 1.33e6, "r_in": 100.0e3, "dur": 0.35},
        "snare_body": {"c1": 22.0e-9, "c2": 22.0e-9, "r1": 1100.0, "r2": 1.20e6, "r_in": 150.0e3, "dur": 0.22},
        "rimshot_hi": {"c1": 4.7e-9, "c2": 4.7e-9, "r1": 390.0, "r2": 1.00e6, "r_in": 470.0e3, "dur": 0.08},
        "rimshot_lo": {"c1": 15.0e-9, "c2": 15.0e-9, "r1": 1500.0, "r2": 330.0e3, "r_in": 180.0e3, "dur": 0.08},
        "low_conga": {"c1": 22.0e-9, "c2": 22.0e-9, "r1": 680.0, "r2": 2.20e6, "r_in": 220.0e3, "dur": 0.30},
        "low_bongo": {"c1": 15.0e-9, "c2": 15.0e-9, "r1": 470.0, "r2": 2.20e6, "r_in": 270.0e3, "dur": 0.25},
        "high_bongo": {"c1": 10.0e-9, "c2": 10.0e-9, "r1": 470.0, "r2": 1.80e6, "r_in": 330.0e3, "dur": 0.18},
        "clave": {"c1": 2.2e-9, "c2": 2.2e-9, "r1": 390.0, "r2": 2.20e6, "r_in": 680.0e3, "dur": 0.08},
        "metal_beat_bp": {"c1": 2.2e-9, "c2": 2.2e-9, "r1": 680.0, "r2": 560.0e3, "r_in": 470.0e3, "dur": 0.08},
        "guiro_wood_bp": {"c1": 4.7e-9, "c2": 4.7e-9, "r1": 1000.0, "r2": 560.0e3, "r_in": 330.0e3, "dur": 0.08},
    }

    resonator_results = {}
    for name, sp in voices_spec.items():
        res = ActiveBridgedT(sp["c1"], sp["c2"], sp["r1"], sp["r2"], sp["r_in"])
        m = measure_ringdown(res, sr_2x, dur_sec=sp["dur"])
        assert m["all_finite"] and m["failures"] == 0, f"{name} solver failure"
        assert m["f0_error_pct"] < 1.5, f"{name} frequency error too large: {m['f0_error_pct']}%"
        resonator_results[name] = m

    # 2. Step-size convergence on Bass Drum (1x, 2x, 4x)
    bd_conv = {}
    for os_fac in [1, 2, 4]:
        res = ActiveBridgedT(47.0e-9, 47.0e-9, 2200.0, 1.33e6, 100.0e3)
        m = measure_ringdown(res, HOST_RATE * os_fac, dur_sec=0.25)
        bd_conv[f"{os_fac}x"] = {
            "f0_measured_hz": m["f0_measured_hz"],
            "peak_v": m["peak_v"],
            "tau_measured_ms": m["tau_measured_ms"],
        }
    bd_freq_diff_2x_4x_pct = (
        100.0
        * abs(bd_conv["2x"]["f0_measured_hz"] - bd_conv["4x"]["f0_measured_hz"])
        / max(bd_conv["4x"]["f0_measured_hz"], 1.0)
    )
    assert bd_freq_diff_2x_4x_pct < 0.25

    # 3. Op-amp rail soft-saturation under high accent trigger (BD R_in = 10 kOhm, V_trig = 15 V)
    res_acc = ActiveBridgedT(47.0e-9, 47.0e-9, 2200.0, 1.33e6, 10.0e3)
    m_acc = measure_ringdown(res_acc, sr_2x, dur_sec=0.15, trig_tau_ms=0.6, v_trig_pk=15.0)
    assert 12.0 < m_acc["peak_v"] <= 15.0 and m_acc["failures"] == 0

    # 4. Metallic / Cowbell oscillator bank & BJT VCA decay envelopes (CY, HH, TB, CB, MA, GU)
    vca_specs = {
        "cowbell_vca": {"r_dec": 560.0e3, "c_env": 0.10e-6, "osc_hz": [540.0, 800.0]},
        "metal_beat_vca": {"r_dec": 560.0e3, "c_env": 0.10e-6, "osc_hz": [312.5, 540.0, 795.0]},
        "hihat_closed_vca": {"r_dec": 240.0e3, "c_env": 0.10e-6, "osc_hz": [312.5, 540.0, 795.0]},
        "hihat_open_vca": {"r_dec": 1.80e6, "c_env": 0.10e-6, "osc_hz": [312.5, 540.0, 795.0]},
        "cymbal_vca": {"r_dec": 3.30e6, "c_env": 0.10e-6, "osc_hz": [312.5, 540.0, 795.0]},
        "tambourine_vca": {"r_dec": 720.0e3, "c_env": 0.10e-6, "osc_hz": [312.5, 540.0, 795.0]},
        "maracas_vca": {"r_dec": 180.0e3, "c_env": 0.10e-6, "osc_hz": []},
        "guiro_short_gate": {"r_dec": 1.10e6, "c_env": 0.10e-6, "osc_hz": [36.0]},
        "guiro_long_gate": {"r_dec": 3.30e6, "c_env": 0.10e-6, "osc_hz": [30.0]},
    }
    vca_results = {}
    h_host = 1.0 / HOST_RATE
    for name, sp in vca_specs.items():
        vca = BjtEnvVca(sp["r_dec"], sp["c_env"])
        vca.trigger(1.0)
        n_samp = int(0.40 * HOST_RATE)
        early_pk = 0.0
        late_pk = 0.0
        for i in range(n_samp):
            sig = 3.0 * math.sin(TAU * 1000.0 * i * h_host)
            y = vca.step(sig, h_host)
            if i < int(0.01 * HOST_RATE):
                early_pk = max(early_pk, abs(y))
            if i >= int(0.30 * HOST_RATE):
                late_pk = max(late_pk, abs(y))
        vca_results[name] = {
            "tau_ms": round(vca.tau * 1000.0, 2),
            "osc_hz": sp["osc_hz"],
            "early_peak_v": round(early_pk, 4),
            "late_peak_v": round(late_pk, 6),
            "attenuation_300ms_db": round(db20(max(late_pk, 1.0e-9) / max(early_pk, 1.0e-9)), 2),
        }

    results = {
        "instrument": "Roland CR-78 CompuRhythm (1978, VG-11 Voice Board)",
        "boundary_volts_per_retake_unit": 10.0,
        "board_params": {
            "rails_v": [15.0, -15.0],
            "opamp": "uPC4558C / RC4558 (V_sat = +/-13.5 V, A_ol = 2000)",
            "bjt": "2SC945 / 2SA733",
            "diode": "1S1588 / 1N4148",
            "vt_300k_mv": round(VT_300K * 1000.0, 4),
            "oversample_hz": sr_2x,
        },
        "bridged_t_resonators": resonator_results,
        "bass_drum_convergence": bd_conv,
        "bd_freq_diff_2x_4x_pct": round(bd_freq_diff_2x_4x_pct, 4),
        "bass_drum_accent_saturation": m_acc,
        "bjt_vca_and_metallic_voices": vca_results,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
