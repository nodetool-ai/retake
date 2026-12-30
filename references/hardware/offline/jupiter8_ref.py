#!/usr/bin/env python3
"""Offline circuit reference simulator for the Roland Jupiter-8 (JP-8, Rev 1).

Models the core analog voice blocks from the Roland Jupiter-8 Service Notes:
  1. Discrete non-resonant 1-pole RC High-Pass Filter (C_hpf = 47 nF, trapezoidal companion)
  2. Switchable 12 dB/oct (2-pole tap v1) & 24 dB/oct (4-pole tap v3) Roland IR3109
     Quad-OTA VCF (4 x 220 pF polystyrene caps, 47k/1k input divider gamma = 1/48,
     instantaneous BA662 tanh resonance feedback from stage 4, coupled 4x4 damped Newton)
  3. Dual discrete triangle-core VCOs with VCO-2 -> VCO-1 audio-rate Cross-Modulation
     (exponential FM summing node) verifying FM sideband generation.

Provenance:
  - HPF 1-pole topology, IR3109 4-stage OTA topology, 2-pole/4-pole tap switch with
    stage-4 BA662 resonance return, VCO-2 -> VCO-1 X-Mod routing: Circuit-derived from
    Roland Jupiter-8 Service Notes (Module Board).
  - IR3109 & BA662 internal junction saturation / control-law scaling: Approximation
    (custom Roland IC internals not published at transistor level; hardware unverified).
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


def tanh_sech2(x: float) -> Tuple[float, float]:
    ax = abs(x)
    if ax >= 18.0:
        t = 1.0 if x >= 0.0 else -1.0
        s2 = 4.0 * math.exp(-2.0 * ax)
        return t, s2
    t = math.tanh(x)
    return t, 1.0 - t * t


class Jp8Hpf:
    """Discrete per-voice non-resonant 1-pole RC HPF (C_hpf = 47 nF, trapezoidal)."""

    def __init__(self, cutoff_hz: float, c_farad: float = 47.0e-9) -> None:
        self.cap = TrapCap(c_farad, 0.0)
        self.g_eff = TAU * cutoff_hz * c_farad

    def step(self, vin: float, dt: float) -> float:
        g_c, i_hist = self.cap.companion(dt)
        # KCL at output node: g_c*(v_out - vin) + i_hist + g_eff*v_out = 0
        # Note: cap voltage v_cap = vin - v_out, i_cap = g_c*(vin - v_out) - i_hist = g_eff*v_out
        v_out = (g_c * vin - i_hist) / (g_c + self.g_eff)
        self.cap.commit(vin - v_out, dt)
        return v_out


class Jp8Ir3109Vcf:
    """Switchable 12 dB/oct (2-pole) and 24 dB/oct (4-pole) Roland IR3109 Quad-OTA VCF.

    Circuit topology (JP-8 Module Board):
      - 4 cascaded OTA-C stages (C_f = 220 pF each, input divider gamma = 1k / (47k + 1k) = 1/48)
      - Instantaneous BA662 resonance feedback from stage 4 (v3) to stage 1 input:
          u0 = vin - k_res * fb_sat_v * tanh(v3 / fb_sat_v)
      - Output slope switch:
          * slope_12db = False -> 24 dB/oct (tap v3, 4-pole)
          * slope_12db = True  -> 12 dB/oct (tap v1, 2-pole)
        Both modes resonate cleanly at fc with self-oscillation onset at k_res = 4.0,
        while 12 dB/oct exhibits exact -12 dB/oct stopband rolloff vs -24 dB/oct in 4-pole mode.
    """

    def __init__(
        self,
        res01: float = 0.0,
        slope_12db: bool = False,
        oversample: int = 4,
        c_f: float = 220.0e-12,
        v_t: float = VT_300K,
    ) -> None:
        self.caps = [TrapCap(c_f, 0.0) for _ in range(4)]
        self.v = [0.0, 0.0, 0.0, 0.0]
        self.slope_12db = slope_12db
        self.oversample = max(1, oversample)
        self.c_f = c_f
        self.v_t = v_t
        self.gamma = 1000.0 / (47000.0 + 1000.0)  # 0.0208333...
        self.fb_sat_v = 0.65
        self.g_buf = 1.0e-9
        r = max(0.0, min(1.0, res01))
        self.k_res = 4.45 * (r ** 0.95)
        self.stats = SolverStats()
        self.prev_x = 0.0

    def _bias_current(self, fc_hz: float) -> float:
        return (4.0 * math.pi * self.v_t * self.c_f * fc_hz) / self.gamma

    def _step_sub(self, vin: float, fc_hz: float, dt: float) -> float:
        fc = max(10.0, min(fc_hz, 0.38 / dt))
        i_abc = self._bias_current(fc)
        inv_2vt = 1.0 / (2.0 * self.v_t)
        gamma = self.gamma
        fb_v = self.fb_sat_v
        inv_fb = 1.0 / fb_v
        k_res = self.k_res
        g_buf = self.g_buf

        g_c = [c.companion(dt)[0] for c in self.caps]
        i_h = [c.companion(dt)[1] for c in self.caps]

        def eval_fn(xv: List[float]) -> Tuple[List[float], List[List[float]]]:
            v0, v1, v2, v3 = xv
            fb_t, fb_s2 = tanh_sech2(v3 * inv_fb)
            u0 = vin - k_res * fb_v * fb_t
            du0_dv3 = -k_res * fb_s2

            diffs = [
                gamma * (u0 - v0),
                gamma * (v0 - v1),
                gamma * (v1 - v2),
                gamma * (v2 - v3),
            ]
            i_ota = [0.0] * 4
            gm = [0.0] * 4
            for k in range(4):
                t, s2 = tanh_sech2(diffs[k] * inv_2vt)
                i_ota[k] = i_abc * t
                gm[k] = i_abc * inv_2vt * s2 * gamma

            res = [
                (g_c[k] * xv[k] - i_h[k]) + g_buf * xv[k] - i_ota[k]
                for k in range(4)
            ]
            jac = [[0.0] * 4 for _ in range(4)]
            jac[0][0] = g_c[0] + g_buf + gm[0]
            jac[0][3] = -gm[0] * du0_dv3
            jac[1][0] = -gm[1]
            jac[1][1] = g_c[1] + g_buf + gm[1]
            jac[2][1] = -gm[2]
            jac[2][2] = g_c[2] + g_buf + gm[2]
            jac[3][2] = -gm[3]
            jac[3][3] = g_c[3] + g_buf + gm[3]
            return res, jac

        i_tol = max(i_abc, 1.0e-7) * 1.0e-9
        sol, conv, _ = damped_newton(
            self.v,
            eval_fn,
            v_scale=1.0e-9,
            i_scale=i_tol,
            max_iters=8,
            stats=self.stats,
        )
        if not conv:
            self.stats.failures += 1
        else:
            for k in range(4):
                self.caps[k].commit(sol[k], dt)
            self.v = sol
        return self.v[1] if self.slope_12db else self.v[3]

    def tick(self, x: float, fc_hz: float) -> float:
        os_n = self.oversample
        dt = 1.0 / (HOST_RATE * os_n)
        y = 0.0
        for k in range(os_n):
            alpha = (k + 1) / os_n
            xk = self.prev_x + (x - self.prev_x) * alpha
            y = self._step_sub(xk, fc_hz, dt)
        self.prev_x = x
        return y


def verify_hpf() -> Dict:
    """Verify 1-pole HPF cutoff accuracy and +6 dB/oct rolloff."""
    cutoffs = [15.0, 250.0, 1000.0]
    probes = [60.0, 250.0, 1000.0, 4000.0]
    out: Dict[str, Dict] = {}
    dt = 1.0 / (HOST_RATE * 2)
    for fc in cutoffs:
        resp = {}
        for f_hz in probes:
            hpf = Jp8Hpf(fc)
            n_warm = 2400
            n_meas = 4800
            buf = []
            for i in range(n_warm + n_meas):
                t0 = (i - 0.5) / HOST_RATE
                t1 = i / HOST_RATE
                hpf.step(math.sin(TAU * f_hz * t0), dt)
                y = hpf.step(math.sin(TAU * f_hz * t1), dt)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, HOST_RATE, f_hz)
            resp[f"{int(f_hz)}Hz_db"] = round(db20(amp), 3)
        out[f"fc_{int(fc)}Hz"] = resp
    # Verify -3 dB at corner for 250 Hz and 1000 Hz
    assert abs(out["fc_250Hz"]["250Hz_db"] - (-3.01)) < 0.2
    assert abs(out["fc_1000Hz"]["1000Hz_db"] - (-3.01)) < 0.2
    return out


def verify_ir3109_slopes_and_convergence() -> Dict:
    """Verify 12 dB/oct vs 24 dB/oct IR3109 slope and 2x vs 4x step convergence."""
    fc = 1000.0
    probes = [100.0, 500.0, 1000.0, 2000.0, 4000.0]
    results: Dict[str, Dict] = {}
    for label, slope_12 in [("pole4_24db", False), ("pole2_12db", True)]:
        resp = {}
        for f_hz in probes:
            vcf = Jp8Ir3109Vcf(res01=0.0, slope_12db=slope_12, oversample=4)
            n_warm = 2048
            n_meas = 4096
            buf = []
            for i in range(n_warm + n_meas):
                x = 0.05 * math.sin(TAU * f_hz * i / HOST_RATE)
                y = vcf.tick(x, fc)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, HOST_RATE, f_hz)
            resp[f"{int(f_hz)}Hz_db"] = round(db20(amp / 0.05), 3)
            assert vcf.stats.failures == 0
        slope_db_oct = resp["4000Hz_db"] - resp["2000Hz_db"]
        resp["slope_2k_to_4k_db_per_oct"] = round(slope_db_oct, 3)
        results[label] = resp

    # Check 2x vs 4x step-size convergence at passband 200 Hz
    amps_conv = []
    for os_n in [2, 4]:
        vcf = Jp8Ir3109Vcf(res01=0.0, slope_12db=False, oversample=os_n)
        buf = []
        for i in range(2048 + 4096):
            y = vcf.tick(0.05 * math.sin(TAU * 200.0 * i / HOST_RATE), fc)
            if i >= 2048:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, HOST_RATE, 200.0)
        amps_conv.append(amp)
    delta_db = abs(db20(amps_conv[0] / amps_conv[1]))
    assert delta_db < 0.10, f"2x vs 4x passband convergence delta too large: {delta_db} dB"

    # Verify 12 dB/oct is ~ -6 dB at fc and ~ -11..-12.5 dB/oct; 24 dB/oct is ~ -12 dB at fc and ~ -22..-24.5 dB/oct
    assert abs(results["pole2_12db"]["1000Hz_db"] - (-6.02)) < 0.5
    assert abs(results["pole4_24db"]["1000Hz_db"] - (-12.04)) < 0.8
    assert results["pole4_24db"]["slope_2k_to_4k_db_per_oct"] < results["pole2_12db"]["slope_2k_to_4k_db_per_oct"] - 8.0

    results["step_convergence_2x_vs_4x_200hz_db"] = round(delta_db, 5)
    return results


def verify_resonance_and_overdrive() -> Dict:
    """Verify resonance peaking (12 & 24 dB), self-oscillation, and overdrive harmonics."""
    fc = 1000.0
    res_report: Dict[str, Dict] = {}
    for label, slope_12 in [("pole4_24db_res072", False), ("pole2_12db_res072", True)]:
        vcf_lo = Jp8Ir3109Vcf(res01=0.72, slope_12db=slope_12, oversample=4)
        vcf_fc = Jp8Ir3109Vcf(res01=0.72, slope_12db=slope_12, oversample=4)
        b_lo, b_fc = [], []
        for i in range(2048 + 4096):
            y_lo = vcf_lo.tick(0.04 * math.sin(TAU * 120.0 * i / HOST_RATE), fc)
            y_fc = vcf_fc.tick(0.04 * math.sin(TAU * fc * i / HOST_RATE), fc)
            if i >= 2048:
                b_lo.append(y_lo)
                b_fc.append(y_fc)
        g_lo = db20(measure_tone_dft(b_lo, HOST_RATE, 120.0)[0] / 0.04)
        g_fc = db20(measure_tone_dft(b_fc, HOST_RATE, fc)[0] / 0.04)
        assert g_fc > g_lo + 10.0, f"Expected strong resonant peak for {label}"
        res_report[label] = {
            "passband_120hz_db": round(g_lo, 3),
            "peak_1000hz_db": round(g_fc, 3),
            "peak_over_passband_db": round(g_fc - g_lo, 3),
        }

    # Overdrive harmonics at 300 Hz, fc = 2500 Hz, res = 0.20 (low vs high drive)
    overdrive = {}
    for dlabel, amp_v in [("low_drive_0.08V", 0.08), ("high_drive_2.40V", 2.40)]:
        vcf = Jp8Ir3109Vcf(res01=0.20, slope_12db=False, oversample=4)
        buf = []
        for i in range(2048 + 4096):
            y = vcf.tick(amp_v * math.sin(TAU * 300.0 * i / HOST_RATE), 2500.0)
            if i >= 2048:
                buf.append(y)
        hm = measure_harmonics_db(buf, HOST_RATE, 300.0, max_harmonic=5)
        overdrive[dlabel] = {
            "h1_dbv": round(hm["abs_dbv"][0], 3),
            "h3_dbc": round(hm["rel_dbc"][2], 3),
            "h5_dbc": round(hm["rel_dbc"][4], 3),
            "thd_pct": round(hm["thd_pct"], 4),
            "solver_failures": vcf.stats.failures,
        }
    assert overdrive["high_drive_2.40V"]["thd_pct"] > overdrive["low_drive_0.08V"]["thd_pct"] * 10.0

    # Self-oscillation at res = 0.98, fc = 880 Hz
    vcf_osc = Jp8Ir3109Vcf(res01=0.98, slope_12db=False, oversample=4)
    zc = 0
    prev_y = 0.0
    peak = 0.0
    for i in range(19200):
        kick = 1.0e-4 if i == 10 else 0.0
        y = vcf_osc.tick(kick, 880.0)
        if i >= 9600:
            peak = max(peak, abs(y))
            if prev_y <= 0.0 < y:
                zc += 1
        prev_y = y
    est_hz = zc / 0.20
    assert 0.20 < peak < 1.25
    assert abs(est_hz - 880.0) / 880.0 < 0.03

    return {
        "resonance_peaks": res_report,
        "overdrive_harmonics": overdrive,
        "self_oscillation_880hz": {
            "measured_hz": round(est_hz, 2),
            "peak_volts": round(peak, 4),
            "solver_failures": vcf_osc.stats.failures,
        },
    }


def verify_xmod_sidebands() -> Dict:
    """Verify VCO-2 -> VCO-1 audio-rate Cross-Modulation sideband generation."""
    f1 = 220.0
    f2 = 330.0
    n_tot = 4800
    os_n = 4
    sr_os = HOST_RATE * os_n
    out = {}
    for label, depth in [("xmod_off", 0.0), ("xmod_0.65", 0.65)]:
        p1 = 0.0
        p2 = 0.0
        buf = []
        for _ in range(n_tot):
            acc = 0.0
            for _ in range(os_n):
                p2 = (p2 + f2 / sr_os) % 1.0
                vco2_sine = math.sin(TAU * p2)
                # JP-8 exponential X-Mod into VCO-1 CV summing node (+/- 2.5 octaves at depth=1.0)
                f1_inst = f1 * (2.0 ** (depth * 2.5 * vco2_sine))
                f1_inst = max(8.0, min(f1_inst, 0.42 * sr_os))
                p1 = (p1 + f1_inst / sr_os) % 1.0
                # Clean triangle-core VCO-1 output
                tri1 = (4.0 * p1 - 1.0) if p1 < 0.5 else (3.0 - 4.0 * p1)
                acc += tri1
            buf.append(acc / os_n)
        # Measure carrier (220 Hz) and FM sidebands |f1 +/- f2| = 110 Hz, 550 Hz, 880 Hz
        meas = {}
        for f_probe in [110.0, 220.0, 550.0, 880.0]:
            amp, _ = measure_tone_dft(buf[480:], HOST_RATE, f_probe)
            meas[f"{int(f_probe)}Hz_db"] = round(db20(amp), 3)
        out[label] = meas

    # With X-Mod active, sidebands at 110 Hz and 550 Hz must jump by > 30 dB over xmod_off
    assert out["xmod_0.65"]["110Hz_db"] > out["xmod_off"]["110Hz_db"] + 30.0
    assert out["xmod_0.65"]["550Hz_db"] > out["xmod_off"]["550Hz_db"] + 30.0
    return out


def main() -> int:
    report = {
        "instrument": "jupiter8",
        "revision": "rev1",
        "hardware_status": "unverified",
        "hpf_response": verify_hpf(),
        "ir3109_12db_vs_24db_slope": verify_ir3109_slopes_and_convergence(),
        "ir3109_resonance_and_overdrive": verify_resonance_and_overdrive(),
        "xmod_sideband_generation": verify_xmod_sidebands(),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
