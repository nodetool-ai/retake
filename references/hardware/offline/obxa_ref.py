#!/usr/bin/env python3
"""Offline reference circuit simulator for the Oberheim OB-Xa (Rev 1 Voice Card).

Independently solves coupled nodal equations (KCL + trapezoidal capacitor companion +
damped Newton-Raphson) in SI units (volts, amps, farads, ohms, seconds) for:
  1. CEM3320 2-pole (12 dB/oct, Oberheim switched bandpass-feedback) vs 4-pole (24 dB/oct)
     small-signal transfer slopes across passband, cutoff, and stopband frequencies
  2. Resonance peak behavior and passband bass retention (2-pole unity DC vs 4-pole 1/(1+k))
     plus self-oscillation onset in both modes
  3. Large-signal saturation & harmonic spectrum (H1..H5, THD) across rising input drive
  4. Step-size convergence (2x / 4x / 8x internal rate, requiring < 0.1 dB passband change)
  5. Deterministic per-voice trim spread (cutoff, pole caps, detune, pan-pot stereo layout)

Aligned with `references/hardware/obxa/rev1/` and `instruments/obxa.blood`:
  - Power rails: +/-15.0 V regulated analog
  - CEM3320 pole capacitors: 4x C_p = 300 pF polystyrene, R_in = R_f = 100 kOhm,
    R_leak = 500 MOhm, I_comp = 40 uA, Pin 8 resonance OTA (2*V_T differential limiting)
  - 2-pole mode: Stages 1-2 active, positive bandpass feedback (v0 - v1) via Pin 8 OTA
    -> H_2p(s) = 1 / ((s/wc)^2 + (2 - k2)*(s/wc) + 1), -12 dB/oct, 0 dB DC bass retention
  - 4-pole mode: Stages 1-4 active, negative feedback (-v3) via Pin 8 OTA
    -> H_4p(s) = 1 / ((1 + s/wc)^4 + k4), -24 dB/oct, 1/(1+k4) DC attenuation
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


def _splitmix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return (x ^ (x >> 31)) & 0xFFFFFFFFFFFFFFFF


def _unit_uniform(seed: int, voice_idx: int, comp_id: int) -> float:
    """Deterministic uniform value in [-1, 1) keyed strictly by (unit_seed, voice_idx, comp_id)."""
    h = _splitmix64(seed ^ 0x554E4954434F4D50)
    h = _splitmix64(h ^ (voice_idx + 1))
    h = _splitmix64(h ^ (comp_id + 1))
    return ((h >> 11) / float(1 << 53)) * 2.0 - 1.0


class ObxaCem3320Filter:
    """Oberheim OB-Xa switchable 2-pole (12 dB/oct) / 4-pole (24 dB/oct) CEM3320 VCF."""

    def __init__(
        self,
        poles: int = 4,
        c_poles: Tuple[float, float, float, float] = (300.0e-12,) * 4,
        r_f: Tuple[float, float, float, float] = (100.0e3,) * 4,
        r_in: float = 100.0e3,
        r_leak: float = 500.0e6,
        i_comp: float = 40.0e-6,
        cell_asym: float = 0.010,
        res_atten: float = 0.015,
        v_t: float = VT_300K,
    ) -> None:
        assert poles in (2, 4), "OB-Xa CEM3320 supports 2-pole or 4-pole mode only"
        self.poles = poles
        self.c_poles = list(c_poles)
        self.r_f = list(r_f)
        self.r_in = r_in
        self.g_leak = 1.0 / r_leak
        self.i_comp = i_comp
        self.cell_asym = cell_asym
        self.res_atten = res_atten
        self.v_t = v_t
        self.caps = [TrapCap(c_poles[i], 0.0) for i in range(poles)]
        self.v_nodes = [0.0] * poles
        self.stats = SolverStats()

    def control_gain(self, fc_hz: float) -> float:
        """Current-gain ratio A_i = 2*pi*fc * R_f_nom * C_p_nom."""
        return TAU * fc_hz * 100.0e3 * 300.0e-12

    def _cell_current(self, i_sum: float, ai: float) -> Tuple[float, float]:
        u = i_sum / self.i_comp
        th = math.tanh(u)
        sech2 = max(1.0e-12, 1.0 - th * th)
        asym = self.cell_asym * th * th
        dasym = 2.0 * self.cell_asym * th * sech2
        return ai * self.i_comp * (th + asym), ai * (sech2 + dasym)

    def _res_ota(self, v_fb: float, k_res: float) -> Tuple[float, float]:
        two_vt = 2.0 * self.v_t
        g_res_base = k_res / self.r_in
        i_tail = g_res_base * (two_vt / self.res_atten)
        u = (self.res_atten * v_fb) / two_vt
        th = math.tanh(u)
        sech2 = max(1.0e-12, 1.0 - th * th)
        i_res = i_tail * th
        di_dvfb = (i_tail / two_vt) * sech2 * self.res_atten
        return i_res, di_dvfb

    def _eval_system(
        self,
        v: List[float],
        v_in: float,
        ai: float,
        k_res: float,
        comps: List[Tuple[float, float]] | None,
    ) -> Tuple[List[float], List[List[float]]]:
        n = self.poles
        res = [0.0] * n
        jac = [[0.0] * n for _ in range(n)]

        if n == 2:
            # OB-Xa 2-pole mode: positive bandpass feedback (v[0] - v[1]) through Pin 8 OTA
            i_res, di_res = self._res_ota(v[0] - v[1], k_res)
            i_sum0 = (v_in / self.r_in) - (v[0] / self.r_f[0]) + i_res
            i0, g0 = self._cell_current(i_sum0, ai)

            i_sum1 = (v[0] - v[1]) / self.r_f[1]
            i1, g1 = self._cell_current(i_sum1, ai)

            if comps is None:
                ic0 = gc0 = ic1 = gc1 = 0.0
            else:
                gc0, ih0 = comps[0]
                gc1, ih1 = comps[1]
                ic0 = gc0 * v[0] - ih0
                ic1 = gc1 * v[1] - ih1

            res[0] = ic0 + self.g_leak * v[0] - i0
            res[1] = ic1 + self.g_leak * v[1] - i1

            # d(i0)/dv0 = g0 * (-1/r_f0 + di_res), d(i0)/dv1 = g0 * (-di_res)
            jac[0][0] = gc0 + self.g_leak + g0 * (1.0 / self.r_f[0] - di_res)
            jac[0][1] = g0 * di_res

            gm1 = g1 / self.r_f[1]
            jac[1][0] = -gm1
            jac[1][1] = gc1 + self.g_leak + gm1
            return res, jac

        # OB-Xa 4-pole mode: negative feedback (-v[3]) through Pin 8 OTA
        i_res, di_res = self._res_ota(v[3], k_res)
        i_sum0 = (v_in / self.r_in) - (v[0] / self.r_f[0]) - i_res
        i0, g0 = self._cell_current(i_sum0, ai)

        i_sums = [
            i_sum0,
            (v[0] - v[1]) / self.r_f[1],
            (v[1] - v[2]) / self.r_f[2],
            (v[2] - v[3]) / self.r_f[3],
        ]
        cells = [(i0, g0)] + [self._cell_current(i_sums[s], ai) for s in range(1, 4)]

        for s in range(4):
            i_cell, g_cell = cells[s]
            if comps is None:
                ic = gc = 0.0
            else:
                gc, ih = comps[s]
                ic = gc * v[s] - ih
            res[s] = ic + self.g_leak * v[s] - i_cell
            jac[s][s] = gc + self.g_leak + g_cell / self.r_f[s]
            if s == 0:
                jac[0][3] = g_cell * di_res
            else:
                jac[s][s - 1] = -g_cell / self.r_f[s]
        return res, jac

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float) -> List[float]:
        ai = self.control_gain(fc_hz)
        sol, ok, _ = damped_newton(
            self.v_nodes,
            lambda v: self._eval_system(v, v_in, ai, k_res, None),
            i_scale=1.0e-12,
            max_iters=16,
        )
        assert ok, f"OB-Xa {self.poles}-pole DC operating point failed"
        self.v_nodes = sol
        for s in range(self.poles):
            self.caps[s] = TrapCap(self.c_poles[s], sol[s])
        return sol[:]

    def _step_once(self, v_in: float, fc_hz: float, k_res: float, h: float) -> bool:
        ai = self.control_gain(fc_hz)
        comps = [cap.companion(h) for cap in self.caps]
        i_sc = max(1.0e-11, comps[0][0] * 1.0e-9)
        sol, ok, _ = damped_newton(
            self.v_nodes,
            lambda v: self._eval_system(v, v_in, ai, k_res, comps),
            i_scale=i_sc,
            max_iters=8,
            stats=self.stats,
        )
        if not ok:
            return False
        self.v_nodes = sol
        for s in range(self.poles):
            self.caps[s].commit(sol[s], h)
        return True

    def step(self, v_in: float, fc_hz: float, k_res: float, h: float) -> float:
        saved_v = self.v_nodes[:]
        saved_c = [c.clone() for c in self.caps]
        if self._step_once(v_in, fc_hz, k_res, h):
            return self.v_nodes[-1]
        self.stats.half_step_retries += 1
        self.v_nodes = saved_v[:]
        self.caps = [c.clone() for c in saved_c]
        ok1 = self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, fc_hz, k_res, 0.5 * h)
        if ok2:
            return self.v_nodes[-1]
        self.stats.failures += 1
        self.v_nodes = saved_v[:]
        self.caps = saved_c
        return self.v_nodes[-1]


def measure_slope_response(poles: int, fc: float = 1000.0) -> Dict:
    """Measure small-signal magnitude response across passband, cutoff, and stopband."""
    sr = HOST_RATE * 4
    h = 1.0 / sr
    freqs = [100.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0]
    gains_db: Dict[str, float] = {}
    amp_in = 0.02

    for f_test in freqs:
        flt = ObxaCem3320Filter(poles=poles)
        flt.solve_dc(0.0, fc, 0.0)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = amp_in * math.sin(TAU * f_test * i * h)
            y = flt.step(x, fc, 0.0, h)
            if i >= n_warm:
                buf.append(y)
        amp_out, _ = measure_tone_dft(buf, sr, f_test)
        gains_db[f"{int(f_test)}Hz"] = round(db20(amp_out / amp_in), 3)

    slope_2k_4k = gains_db["4000Hz"] - gains_db["2000Hz"]
    slope_4k_8k = gains_db["8000Hz"] - gains_db["4000Hz"]
    return {
        "poles": poles,
        "fc_hz": fc,
        "gains_db": gains_db,
        "slope_2k_to_4k_db_per_oct": round(slope_2k_4k, 3),
        "slope_4k_to_8k_db_per_oct": round(slope_4k_8k, 3),
    }


def measure_resonance_behavior(poles: int, fc: float = 1000.0) -> Dict:
    """Measure passband (125 Hz) vs cutoff (1000 Hz) gain across resonance settings + self-osc onset."""
    sr = HOST_RATE * 4
    h = 1.0 / sr
    amp_in = 0.02
    k_vals = [0.0, 0.5, 1.0, 1.5, 1.8] if poles == 2 else [0.0, 1.0, 2.0, 3.0, 3.6]
    sweep = []

    for k in k_vals:
        row: Dict[str, float] = {"k_res": k}
        for label, f_probe in [("passband_125hz_db", 125.0), ("cutoff_1khz_db", fc)]:
            flt = ObxaCem3320Filter(poles=poles)
            flt.solve_dc(0.0, fc, k)
            n_warm = int(0.024 * sr)
            n_meas = int(0.016 * sr)
            buf = []
            for i in range(n_warm + n_meas):
                x = amp_in * math.sin(TAU * f_probe * i * h)
                y = flt.step(x, fc, k, h)
                if i >= n_warm:
                    buf.append(y)
            amp_out, _ = measure_tone_dft(buf, sr, f_probe)
            row[label] = round(db20(amp_out / amp_in), 3)
        sweep.append(row)

    # Self-oscillation onset probe
    k_probe_list = (
        [1.80, 1.95, 2.05, 2.15, 2.25]
        if poles == 2
        else [3.80, 3.95, 4.05, 4.15, 4.30]
    )
    osc_onset = None
    osc_peak_v = 0.0
    for k_test in k_probe_list:
        flt = ObxaCem3320Filter(poles=poles)
        flt.solve_dc(0.0, fc, k_test)
        peak_tail = 0.0
        n_tot = int(0.100 * sr)
        for i in range(n_tot):
            kick = 0.05 if i < 6 else 0.0
            y = flt.step(kick, fc, k_test, h)
            if i > n_tot - 4000:
                peak_tail = max(peak_tail, abs(y))
        if peak_tail > 0.05 and osc_onset is None:
            osc_onset = k_test
            osc_peak_v = peak_tail
            break

    return {
        "poles": poles,
        "fc_hz": fc,
        "resonance_sweep": sweep,
        "self_osc_onset_k": osc_onset,
        "self_osc_tail_peak_v": round(osc_peak_v, 4),
    }


def measure_large_signal_saturation(poles: int) -> Dict:
    """Measure H1..H5 harmonics and THD across rising drive levels (0.05 V, 1.0 V, 3.5 V)."""
    sr = HOST_RATE * 4
    h = 1.0 / sr
    fc = 1000.0
    f0 = 250.0
    k_res = 1.2 if poles == 2 else 2.4
    rows = []

    for label, v_amp in [("clean_0.05V", 0.05), ("nominal_1.0V", 1.0), ("overdrive_3.5V", 3.5)]:
        flt = ObxaCem3320Filter(poles=poles)
        flt.solve_dc(0.0, fc, k_res)
        n_warm = int(0.024 * sr)
        n_meas = int(0.032 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = v_amp * math.sin(TAU * f0 * i * h)
            y = flt.step(x, fc, k_res, h)
            if i >= n_warm:
                buf.append(y)
        hm = measure_harmonics_db(buf, sr, f0, 5)
        rows.append(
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
    return {"poles": poles, "fc_hz": fc, "f0_hz": f0, "k_res": k_res, "levels": rows}


def measure_step_size_convergence(poles: int) -> Dict:
    """Verify < 0.1 dB passband change between 2x, 4x, and 8x internal step sizes."""
    fc = 1200.0
    k_res = 1.0 if poles == 2 else 2.0
    f0 = 300.0
    amp_in = 0.05
    gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        flt = ObxaCem3320Filter(poles=poles)
        flt.solve_dc(0.0, fc, k_res)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = amp_in * math.sin(TAU * f0 * i * h)
            y = flt.step(x, fc, k_res, h)
            if i >= n_warm:
                buf.append(y)
        amp_out, _ = measure_tone_dft(buf, sr, f0)
        gains[f"{os_fac}x"] = round(db20(amp_out / amp_in), 5)

    d24 = abs(gains["2x"] - gains["4x"])
    d48 = abs(gains["4x"] - gains["8x"])
    assert d48 < 0.1, f"OB-Xa {poles}-pole failed step-size convergence: {d48} dB"
    return {
        "poles": poles,
        "passband_gains_db": gains,
        "delta_2x_4x_db": round(d24, 5),
        "delta_4x_8x_db": round(d48, 5),
    }


def measure_voice_trim_spread(unit_seed: int = 0x4F42584152455631) -> Dict:
    """Report deterministic 8-voice OB-Xa voice-card component tolerances and pan-pot layout."""
    pan_layout = [-0.85, 0.85, -0.55, 0.55, -0.25, 0.25, -0.70, 0.70]
    voices = []
    for k in range(8):
        vco1_cents = round(_unit_uniform(unit_seed, k, 200) * 11.0, 2)
        vco2_cents = round(_unit_uniform(unit_seed, k, 201) * 13.0, 2)
        cutoff_semi = round(_unit_uniform(unit_seed, k, 130) * 1.15, 3)
        cp0_pf = round(300.0 * (1.0 + _unit_uniform(unit_seed, k, 100) * 0.020), 2)
        cp1_pf = round(300.0 * (1.0 + _unit_uniform(unit_seed, k, 101) * 0.020), 2)
        pan_pot = round(max(-1.0, min(1.0, pan_layout[k] + _unit_uniform(unit_seed, k, 221) * 0.04)), 3)
        voices.append(
            {
                "voice_card": k,
                "vco1_detune_cents": vco1_cents,
                "vco2_detune_cents": vco2_cents,
                "vcf_cutoff_trim_semitones": cutoff_semi,
                "c_p0_pf": cp0_pf,
                "c_p1_pf": cp1_pf,
                "pan_pot": pan_pot,
            }
        )
    return {
        "unit_seed_hex": hex(unit_seed),
        "voice_count": 8,
        "voices": voices,
    }


def main() -> int:
    slope_2p = measure_slope_response(2)
    slope_4p = measure_slope_response(4)
    # Sanity assertions: 4-pole stopband slope must be ~2x steeper than 2-pole
    assert slope_2p["slope_4k_to_8k_db_per_oct"] < -10.5
    assert slope_2p["slope_4k_to_8k_db_per_oct"] > -13.5
    assert slope_4p["slope_4k_to_8k_db_per_oct"] < -21.5
    assert slope_4p["slope_4k_to_8k_db_per_oct"] > -26.0

    res_2p = measure_resonance_behavior(2)
    res_4p = measure_resonance_behavior(4)
    # 2-pole retains passband bass (~0 dB) under resonance; 4-pole drops bass significantly
    assert res_2p["resonance_sweep"][3]["passband_125hz_db"] > -1.0
    assert res_4p["resonance_sweep"][3]["passband_125hz_db"] < -10.0

    results = {
        "instrument": "Oberheim OB-Xa (Rev 1 Voice Card)",
        "hardware_validation_status": "unverified",
        "boundary_volts_per_retake_unit": 2.0,
        "transfer_slopes": {
            "two_pole_12db": slope_2p,
            "four_pole_24db": slope_4p,
        },
        "resonance_behavior": {
            "two_pole_12db": res_2p,
            "four_pole_24db": res_4p,
        },
        "large_signal_saturation": {
            "two_pole_12db": measure_large_signal_saturation(2),
            "four_pole_24db": measure_large_signal_saturation(4),
        },
        "step_size_convergence": {
            "two_pole_12db": measure_step_size_convergence(2),
            "four_pole_24db": measure_step_size_convergence(4),
        },
        "voice_card_trim_spread": measure_voice_trim_spread(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
