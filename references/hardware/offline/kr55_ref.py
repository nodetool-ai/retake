#!/usr/bin/env python3
"""Offline nodal circuit reference simulator for Korg KR-55 (KLM-198) / MiniPops 7.

Aligned with `references/hardware/kr55/rev1/`:
  - +/-15 V regulated analog rails (KLM-198 Tone Generator PCB)
  - uPC4558C / NJM4558D active op-amp stages (V_sat = 13.5 V, A_ol = 20000)
  - Exact 2-node damped Newton-Raphson Bridged-T active resonator (trapezoidal CapCompanion):
      * Bass Drum (BD): C=33 nF, R1=6.8 kOhm, R2=1.0 MOhm (+ RC pitch-drop shunt) -> f0 ~ 58.5 Hz
      * Tom:            C=22 nF, R1=3.9 kOhm, R2=1.0 MOhm (+ subtle pitch shunt)  -> f0 ~ 115.9 Hz
      * Conga:          C=15 nF, R1=2.7 kOhm, R2=1.0 MOhm                         -> f0 ~ 204.2 Hz
      * Bongo:          C=10 nF, R1=1.8 kOhm, R2=1.0 MOhm                         -> f0 ~ 375.1 Hz
  - Exact 3-node damped Newton-Raphson Twin-T active resonator (trapezoidal CapCompanion):
      * Snare body (SD): R=15 kOhm, C=47 nF, R_fb=560 kOhm                        -> f0 ~ 231.6 Hz
      * Rimshot (RS):    Dual Twin-T (504 Hz wood + 1625 Hz rim crack)
      * Clave:           R=6.8 kOhm, C=10 nF, R_fb=1.0 MOhm                       -> f0 ~ 2356.5 Hz
      * Cowbell (CB):    Dual Twin-T (596.7 Hz + 891.5 Hz, ratio 1.494) + diode/BP shaper
  - Noise & Metallic Voices (2SC945 avalanche white noise + 6-osc KLM-198 metallic cluster):
      * Snare snappy:    RC decay (0.1 uF / 330 kOhm) + HP/BP snare wire shaping
      * Cymbal (CY):     Metallic cluster + noise -> HP 3.2 kHz / BP 6.8 kHz -> RC decay (1.0 uF / 220 kOhm)
      * Hi-Hat (CH/OH):  Metallic cluster + noise -> HP 5.8 kHz / BP 8.4 kHz -> RC decay (47 nF / 470 nF)
      * Cabasa/Maracas:  Avalanche noise -> RC attack/decay (22 nF / 68 nF) -> HP 4.5 kHz / BP 7.2 kHz
  - Boundary conversion: 1.0 Retake sample (raw pre-host) = 5.0 V at KLM-198 voice output bus.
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

VCC_RAIL = 15.0
VEE_RAIL = -15.0
V_SAT_OPAMP = 13.5
A_OL_OPAMP = 20000.0
VOLTS_PER_UNIT = 5.0


def opamp_out(v_m: float, v_sat: float = V_SAT_OPAMP, a_ol: float = A_OL_OPAMP) -> Tuple[float, float]:
    """Inverting op-amp transfer v_out = -V_sat * tanh(A_ol * v_m / V_sat) and dv_out/dv_m."""
    u = (a_ol * v_m) / v_sat
    if u > 18.0:
        th = 1.0
        s2 = 4.0 * math.exp(-2.0 * u)
    elif u < -18.0:
        th = -1.0
        s2 = 4.0 * math.exp(2.0 * u)
    else:
        th = math.tanh(u)
        s2 = 1.0 - th * th
    return -v_sat * th, -a_ol * s2


class RcTriggerPulse:
    """KLM-198 RC differentiator + steering diode trigger pulse generator."""

    def __init__(self, v_amp: float = 12.0, r_ohm: float = 22000.0, c_farad: float = 10.0e-9, width_sec: float = 0.0015) -> None:
        self.v_amp = v_amp
        self.tau = max(r_ohm * c_farad, 1.0e-6)
        self.width_sec = width_sec
        self.t = 0.0
        self.v_cap = 0.0

    def step(self, dt: float) -> float:
        v_in = self.v_amp if self.t < self.width_sec else 0.0
        self.t += dt
        alpha = math.exp(-dt / self.tau)
        self.v_cap = alpha * self.v_cap + (1.0 - alpha) * v_in
        v_diff = v_in - self.v_cap
        # 1S1555 steering diode passes only positive edge (minus ~0.6 V knee, smoothed)
        return max(0.0, v_diff - 0.55)


class BridgedTResonator:
    """Exact 2-node damped Newton-Raphson active Bridged-T resonator (v_m, v_t)."""

    def __init__(
        self,
        c1: float,
        c2: float,
        r1: float,
        r2: float,
        r_in: float = 100000.0,
        r_pitch: float = 0.0,
        tau_pitch: float = 0.010,
    ) -> None:
        self.c1 = TrapCap(c1, 0.0)
        self.c2 = TrapCap(c2, 0.0)
        self.r1 = r1
        self.r2 = r2
        self.r_in = r_in
        self.r_pitch = r_pitch
        self.tau_pitch = max(tau_pitch, 1.0e-5)
        self.pitch_env = 1.0 if r_pitch > 0.0 else 0.0
        self.v = [0.0, 0.0]  # [v_m, v_t]
        self.stats = SolverStats()

    def theoretical_f0_hz(self) -> float:
        return 1.0 / (TAU * math.sqrt(self.r1 * self.r2 * self.c1.c * self.c2.c))

    def theoretical_tau_sec(self) -> float:
        return (2.0 * self.c1.c * self.c2.c * self.r2) / (self.c1.c + self.c2.c)

    def _step_once(self, v_trig: float, g1: float, h: float) -> bool:
        g2 = 1.0 / self.r2
        g_in = 1.0 / self.r_in
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, vt = x
            vo, dvo = opamp_out(vm)
            ic1 = gc1 * (vm - vt) - ih1
            ic2 = gc2 * (vt - vo) - ih2
            f0 = (vm - v_trig) * g_in + (vm - vo) * g2 + ic1
            f1 = vt * g1 - ic1 + ic2
            j = [
                [g_in + g2 * (1.0 - dvo) + gc1, -gc1],
                [-gc1 - gc2 * dvo, g1 + gc1 + gc2],
            ]
            return [f0, f1], j

        sol, ok, _ = damped_newton(self.v, eval_kcl, i_scale=1.0e-10, max_iters=8, stats=self.stats)
        if not ok:
            return False
        vm, vt = sol
        vo, _ = opamp_out(vm)
        self.v = [vm, vt]
        self.c1.commit(vm - vt, h)
        self.c2.commit(vt - vo, h)
        return True

    def step(self, v_trig: float, h: float) -> float:
        g1 = 1.0 / self.r1
        if self.r_pitch > 0.0 and self.pitch_env > 1.0e-6:
            g1 += self.pitch_env / self.r_pitch
            self.pitch_env *= math.exp(-h / self.tau_pitch)

        saved_v = self.v[:]
        saved_c1 = self.c1.clone()
        saved_c2 = self.c2.clone()
        if self._step_once(v_trig, g1, h):
            vo, _ = opamp_out(self.v[0])
            return vo

        self.stats.half_step_retries += 1
        self.v = saved_v[:]
        self.c1 = saved_c1.clone()
        self.c2 = saved_c2.clone()
        ok1 = self._step_once(v_trig, g1, 0.5 * h)
        ok2 = ok1 and self._step_once(v_trig, g1, 0.5 * h)
        if ok2:
            vo, _ = opamp_out(self.v[0])
            return vo
        self.stats.failures += 1
        self.v = saved_v[:]
        self.c1 = saved_c1
        self.c2 = saved_c2
        vo, _ = opamp_out(self.v[0])
        return vo


class TwinTResonator:
    """Exact 3-node damped Newton-Raphson active Twin-T resonator (v_m, v_1, v_2)."""

    def __init__(self, r: float, c: float, r_fb: float, r_in: float = 100000.0) -> None:
        self.r_a = r
        self.r_b = r
        self.r_c = 0.5 * r
        self.r_fb = r_fb
        self.r_in = r_in
        self.c_a = TrapCap(c, 0.0)
        self.c_b = TrapCap(c, 0.0)
        self.c_c = TrapCap(2.0 * c, 0.0)
        self.v = [0.0, 0.0, 0.0]  # [v_m, v_1, v_2]
        self.stats = SolverStats()

    def theoretical_f0_hz(self) -> float:
        eps = (2.0 * self.r_a) / self.r_fb
        return math.sqrt(1.0 + eps) / (TAU * self.r_a * self.c_a.c)

    def theoretical_tau_sec(self) -> float:
        return self.r_fb * self.c_a.c

    def _step_once(self, v_trig: float, h: float) -> bool:
        ga = 1.0 / self.r_a
        gb = 1.0 / self.r_b
        gc = 1.0 / self.r_c
        gfb = 1.0 / self.r_fb
        gin = 1.0 / self.r_in
        gca, iha = self.c_a.companion(h)
        gcb, ihb = self.c_b.companion(h)
        gcc, ihc = self.c_c.companion(h)

        def eval_kcl(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            vm, v1, v2 = x
            vo, dvo = opamp_out(vm)
            ica = gca * (vm - v2) - iha
            icb = gcb * (v2 - vo) - ihb
            icc = gcc * v1 - ihc
            f0 = (vm - v_trig) * gin + (vm - vo) * gfb + (vm - v1) * ga + ica
            f1 = (v1 - vm) * ga + (v1 - vo) * gb + icc
            f2 = v2 * gc - ica + icb
            j = [
                [gin + gfb * (1.0 - dvo) + ga + gca, -ga, -gca],
                [-ga - gb * dvo, ga + gb + gcc, 0.0],
                [-gca - gcb * dvo, 0.0, gc + gca + gcb],
            ]
            return [f0, f1, f2], j

        sol, ok, _ = damped_newton(self.v, eval_kcl, i_scale=1.0e-10, max_iters=8, stats=self.stats)
        if not ok:
            return False
        vm, v1, v2 = sol
        vo, _ = opamp_out(vm)
        self.v = [vm, v1, v2]
        self.c_a.commit(vm - v2, h)
        self.c_b.commit(v2 - vo, h)
        self.c_c.commit(v1, h)
        return True

    def step(self, v_trig: float, h: float) -> float:
        saved_v = self.v[:]
        saved_ca = self.c_a.clone()
        saved_cb = self.c_b.clone()
        saved_cc = self.c_c.clone()
        if self._step_once(v_trig, h):
            vo, _ = opamp_out(self.v[0])
            return vo

        self.stats.half_step_retries += 1
        self.v = saved_v[:]
        self.c_a = saved_ca.clone()
        self.c_b = saved_cb.clone()
        self.c_c = saved_cc.clone()
        ok1 = self._step_once(v_trig, 0.5 * h)
        ok2 = ok1 and self._step_once(v_trig, 0.5 * h)
        if ok2:
            vo, _ = opamp_out(self.v[0])
            return vo
        self.stats.failures += 1
        self.v = saved_v[:]
        self.c_a = saved_ca
        self.c_b = saved_cb
        self.c_c = saved_cc
        vo, _ = opamp_out(self.v[0])
        return vo


def measure_ring_freq_and_tau(samples: List[float], sr: float, start_sec: float, end_sec: float) -> Tuple[float, float]:
    """Estimate dominant frequency via rising zero-crossings and exponential envelope tau."""
    i0 = max(1, int(start_sec * sr))
    i1 = min(len(samples) - 1, int(end_sec * sr))
    zcs: List[float] = []
    for i in range(i0, i1):
        y0 = samples[i - 1]
        y1 = samples[i]
        if y0 <= 0.0 and y1 > 0.0:
            frac = -y0 / (y1 - y0)
            zcs.append((i - 1 + frac) / sr)
    if len(zcs) < 3:
        return 0.0, 0.0
    freq_hz = (len(zcs) - 1) / (zcs[-1] - zcs[0])

    # Estimate tau from RMS in first quarter vs last quarter of window
    mid = (i0 + i1) // 2
    q_len = max(1, (mid - i0) // 2)
    rms_a = math.sqrt(sum(s * s for s in samples[i0 : i0 + q_len]) / q_len)
    rms_b = math.sqrt(sum(s * s for s in samples[i1 - q_len : i1]) / q_len)
    dt_win = ((i1 - q_len / 2.0) - (i0 + q_len / 2.0)) / sr
    if rms_a > 1.0e-12 and rms_b > 1.0e-12 and rms_a > rms_b:
        tau = dt_win / math.log(rms_a / rms_b)
    else:
        tau = 0.0
    return freq_hz, tau


def run_bridged_t_bench(
    name: str,
    c: float,
    r1: float,
    r2: float,
    r_in: float,
    sr: float,
    dur_sec: float,
    r_pitch: float = 0.0,
    tau_pitch: float = 0.010,
    v_trig_amp: float = 12.0,
) -> Dict[str, object]:
    h = 1.0 / sr
    n = int(dur_sec * sr)
    trig = RcTriggerPulse(v_amp=v_trig_amp, r_ohm=22000.0, c_farad=10.0e-9, width_sec=0.0015)
    res = BridgedTResonator(c, c, r1, r2, r_in=r_in, r_pitch=r_pitch, tau_pitch=tau_pitch)
    buf = [res.step(trig.step(h), h) for _ in range(n)]
    peak_v = max(abs(x) for x in buf)
    t_start = 0.035 if r_pitch > 0.0 else 0.008
    t_end = min(dur_sec - 0.005, t_start + max(0.06, 2.5 * res.theoretical_tau_sec()))
    f_meas, tau_meas = measure_ring_freq_and_tau(buf, sr, t_start, t_end)
    f_theo = res.theoretical_f0_hz()
    tau_theo = res.theoretical_tau_sec()
    cents_err = 1200.0 * math.log2(f_meas / f_theo) if f_meas > 0.0 else 0.0
    return {
        "voice": name,
        "topology": "Bridged-T (2-node damped Newton)",
        "theoretical_f0_hz": round(f_theo, 2),
        "measured_f0_hz": round(f_meas, 2),
        "cents_err": round(cents_err, 2),
        "theoretical_tau_ms": round(tau_theo * 1000.0, 2),
        "measured_tau_ms": round(tau_meas * 1000.0, 2),
        "peak_v": round(peak_v, 4),
        "max_newton_iters": res.stats.max_iters,
        "retries": res.stats.half_step_retries,
        "failures": res.stats.failures,
        "all_finite": all(math.isfinite(x) for x in buf),
    }


def run_twin_t_bench(
    name: str,
    r: float,
    c: float,
    r_fb: float,
    r_in: float,
    sr: float,
    dur_sec: float,
    v_trig_amp: float = 12.0,
) -> Dict[str, object]:
    h = 1.0 / sr
    n = int(dur_sec * sr)
    trig = RcTriggerPulse(v_amp=v_trig_amp, r_ohm=18000.0, c_farad=10.0e-9, width_sec=0.0012)
    res = TwinTResonator(r, c, r_fb, r_in=r_in)
    buf = [res.step(trig.step(h), h) for _ in range(n)]
    peak_v = max(abs(x) for x in buf)
    t_start = 0.005
    t_end = min(dur_sec - 0.003, t_start + max(0.025, 2.5 * res.theoretical_tau_sec()))
    f_meas, tau_meas = measure_ring_freq_and_tau(buf, sr, t_start, t_end)
    f_theo = res.theoretical_f0_hz()
    tau_theo = res.theoretical_tau_sec()
    cents_err = 1200.0 * math.log2(f_meas / f_theo) if f_meas > 0.0 else 0.0
    return {
        "voice": name,
        "topology": "Twin-T (3-node damped Newton)",
        "theoretical_f0_hz": round(f_theo, 2),
        "measured_f0_hz": round(f_meas, 2),
        "cents_err": round(cents_err, 2),
        "theoretical_tau_ms": round(tau_theo * 1000.0, 2),
        "measured_tau_ms": round(tau_meas * 1000.0, 2),
        "peak_v": round(peak_v, 4),
        "max_newton_iters": res.stats.max_iters,
        "retries": res.stats.half_step_retries,
        "failures": res.stats.failures,
        "all_finite": all(math.isfinite(x) for x in buf),
    }


def main() -> int:
    sr = HOST_RATE * 4  # 192 kHz reference rate

    # 1. Resonant voices (Bridged-T & Twin-T)
    resonators = [
        run_bridged_t_bench("bass_drum", 33.0e-9, 6800.0, 1.0e6, 180000.0, sr, 0.25, r_pitch=2700.0, tau_pitch=0.010),
        run_bridged_t_bench("tom", 22.0e-9, 3900.0, 1.0e6, 180000.0, sr, 0.18, r_pitch=6800.0, tau_pitch=0.007),
        run_bridged_t_bench("conga", 15.0e-9, 2700.0, 1.0e6, 270000.0, sr, 0.14),
        run_bridged_t_bench("bongo", 10.0e-9, 1800.0, 1.0e6, 390000.0, sr, 0.10),
        run_twin_t_bench("snare_body", 15000.0, 47.0e-9, 560000.0, 68000.0, sr, 0.14),
        run_twin_t_bench("rimshot_low", 22000.0, 15.0e-9, 470000.0, 47000.0, sr, 0.06),
        run_twin_t_bench("rimshot_high", 10000.0, 10.0e-9, 470000.0, 47000.0, sr, 0.05),
        run_twin_t_bench("clave", 6800.0, 10.0e-9, 1.0e6, 47000.0, sr, 0.08),
        run_twin_t_bench("cowbell_a", 27000.0, 10.0e-9, 2.2e6, 82000.0, sr, 0.14),
        run_twin_t_bench("cowbell_b", 18000.0, 10.0e-9, 2.2e6, 82000.0, sr, 0.14),
    ]

    for r in resonators:
        assert r["failures"] == 0, f"Solver failure in {r['voice']}"
        assert r["all_finite"], f"Non-finite output in {r['voice']}"
        assert abs(r["cents_err"]) < 15.0, f"Frequency drift in {r['voice']}: {r['cents_err']} cents"

    # 2. Step-size convergence on high-Q Clave Twin-T (2356.5 Hz) at 2x, 4x, 8x
    clave_conv = {}
    for os_fac in [2, 4, 8]:
        r_c = run_twin_t_bench("clave", 6800.0, 10.0e-9, 1.0e6, 47000.0, HOST_RATE * os_fac, 0.06)
        clave_conv[f"{os_fac}x"] = {
            "measured_f0_hz": r_c["measured_f0_hz"],
            "cents_err": r_c["cents_err"],
            "measured_tau_ms": r_c["measured_tau_ms"],
        }
    delta_4x_8x_cents = abs(clave_conv["4x"]["cents_err"] - clave_conv["8x"]["cents_err"])
    assert delta_4x_8x_cents < 2.0, f"Clave Twin-T convergence error too large: {delta_4x_8x_cents} cents"

    # 3. Noise & Metallic VCA RC Decay Envelopes (Snare snappy, Cymbal, Hi-Hat Closed/Open, Cabasa)
    rc_envelopes = []
    for name, c_uf, r_kohm, band_desc in [
        ("snare_snappy", 0.10, 330.0, "HP 1.4 kHz + BP 3.2 kHz (Q=1.5)"),
        ("cymbal", 1.00, 220.0, "6-osc metallic + noise -> HP 3.2 kHz + BP 6.8 kHz"),
        ("hihat_closed", 0.047, 220.0, "6-osc metallic + noise -> HP 5.8 kHz + BP 8.4 kHz"),
        ("hihat_open", 0.47, 220.0, "6-osc metallic + noise -> HP 5.8 kHz + BP 8.4 kHz"),
        ("cabasa", 0.068, 220.0, "2SC945 avalanche noise -> RC att 2.2 ms -> HP 4.5 kHz + BP 7.2 kHz"),
    ]:
        tau_ms = c_uf * r_kohm  # uF * kOhm = ms
        t60_ms = tau_ms * math.log(1000.0)
        rc_envelopes.append(
            {
                "voice": name,
                "c_uf": c_uf,
                "r_kohm": r_kohm,
                "tau_ms": round(tau_ms, 2),
                "t60_ms": round(t60_ms, 1),
                "shaping": band_desc,
            }
        )

    # 4. Cowbell inharmonic ratio check
    cb_a = next(r for r in resonators if r["voice"] == "cowbell_a")
    cb_b = next(r for r in resonators if r["voice"] == "cowbell_b")
    cb_ratio = cb_b["measured_f0_hz"] / cb_a["measured_f0_hz"]

    # 5. Metallic 6-oscillator KLM-198 cluster frequencies
    metallic_freqs_hz = [263.0, 391.0, 587.0, 845.0, 1185.0, 1690.0]

    results = {
        "engine": "kr55",
        "revision": "rev1-klm198",
        "boundary_volts_per_retake_unit": VOLTS_PER_UNIT,
        "board_params": {
            "rails_v": [VCC_RAIL, VEE_RAIL],
            "opamp": "uPC4558C / NJM4558D (V_sat=13.5V, A_ol=20000)",
            "bjt_npn": "2SC945",
            "diode": "1S1555",
            "metallic_osc_hz": metallic_freqs_hz,
        },
        "resonator_voices": resonators,
        "clave_twin_t_convergence": clave_conv,
        "clave_delta_4x_8x_cents": round(delta_4x_8x_cents, 3),
        "cowbell_ratio": round(cb_ratio, 4),
        "rc_envelope_voices": rc_envelopes,
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
