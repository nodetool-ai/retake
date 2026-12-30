#!/usr/bin/env python3
"""Offline reference circuit simulator for the Sequential Circuits Drumtraks (Model 400, 1984).

Independently solves coupled nodal equations (KCL + trapezoidal capacitor companion +
damped Newton-Raphson) in SI units (volts, amps, farads, ohms, seconds) for:
  1. 8-bit multiplying DAC (AM6080 / DAC0808 class, 256 offset-binary levels) +
     15-step Intel 8253 programmable pitch clock divider with Zero-Order Hold (ZOH) playback
  2. Curtis CEM3320 4-pole low-pass channel filter (4x C_p = 300 pF, R_in = R_f = 100 kOhm,
     Pin 8/9 resonance OTA) frequency response, cutoff sweep, and 2x/4x/8x oversampling convergence
  3. 15-level digital-to-analog VCA scaling (4-bit DAC reference current scaling + accent) &
     TL082 / MC1458 summing amplifier / output buffer saturation behavior on +/-15 V rails

Note on EPROM data:
  Copyrighted Sequential Circuits factory EPROMs are NOT included in this repository.
  All stimulus waveforms here are clean original synthetic test signals / percussion tables
  quantized to 8-bit offset binary [0..255].

Aligned with `references/hardware/drumtraks/rev1/`:
  - +/-15 V regulated analog rails (+5 V digital rail)
  - Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at DAC/VCF/output summing bus.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import (
    HOST_RATE,
    SolverStats,
    TAU,
    TrapCap,
    damped_newton,
    db20,
    measure_harmonics_db,
    measure_tone_dft,
)

# Master clock into Intel 8253 Programmable Interval Timer (2.0 MHz derived from 4.0 MHz Z80 clock)
PIT_MASTER_CLOCK_HZ = 2_000_000.0

# 15-step programmable 8253 integer divider counts (step 0 = lowest pitch, step 7 = nominal ~25.97 kHz, step 14 = highest)
# Spans ~1.17 octaves (~14 semitones) in discrete integer clock divider steps.
PIT_DIVIDERS_15: Tuple[int, ...] = (
    115,  # step 0:  17391.30 Hz
    109,  # step 1:  18348.62 Hz
    103,  # step 2:  19417.48 Hz
    97,   # step 3:  20618.56 Hz
    92,   # step 4:  21739.13 Hz
    87,   # step 5:  22988.51 Hz
    82,   # step 6:  24390.24 Hz
    77,   # step 7:  25974.03 Hz (nominal center)
    73,   # step 8:  27397.26 Hz
    69,   # step 9:  28985.51 Hz
    65,   # step 10: 30769.23 Hz
    61,   # step 11: 32786.89 Hz
    58,   # step 12: 34482.76 Hz
    54,   # step 13: 37037.04 Hz
    51,   # step 14: 39215.69 Hz
)

NOMINAL_AUDIO_VOLTS = 2.0


def pit_clock_hz(tune_step: int) -> float:
    """Return exact 8253 PIT sample clock frequency (Hz) for step in [0..14]."""
    idx = max(0, min(14, tune_step))
    return PIT_MASTER_CLOCK_HZ / float(PIT_DIVIDERS_15[idx])


def quantize_8bit_dac(x_norm: float) -> Tuple[int, float]:
    """Quantize normalized [-1, +1] sample to 8-bit offset binary [0..255] and reconstruct [-1, +1]."""
    clamped = max(-1.0, min(1.0, x_norm))
    code = int(round((clamped + 1.0) * 127.5))
    code = max(0, min(255, code))
    reconstructed = (float(code) - 127.5) / 127.5
    return code, reconstructed


def dac_vca_voltage(
    code_8bit: int,
    level_step: int,
    accent: bool = False,
    v_full_scale: float = NOMINAL_AUDIO_VOLTS,
) -> float:
    """8-bit multiplying DAC (AM6080/DAC0808) with 15-level reference current scaling + accent."""
    lvl = max(0, min(15, level_step))
    if lvl == 0:
        return 0.0
    x_dac = (float(max(0, min(255, code_8bit))) - 127.5) / 127.5
    scale = float(lvl) / 15.0
    acc_mul = 1.35 if accent else 1.0
    return x_dac * v_full_scale * scale * acc_mul


def tl082_output_buffer(v_in: float, v_sat: float = 11.5, asym: float = 0.015) -> float:
    """TL082 / MC1458 summing amp & output buffer on +/-15 V rails with smooth rail saturation.

    Linear for small/nominal signals (|v_in| << v_sat); compresses smoothly toward +/-v_sat
    with slight positive/negative rail asymmetry characteristic of JFET/BJT op-amp outputs.
    """
    u = v_in / v_sat
    th = math.tanh(u)
    # Subtle even-order positive/negative rail asymmetry when driven hard
    return v_sat * (th + asym * (th * th))


class DrumtraksCem3320Vcf:
    """Drumtraks channel CEM3320 4-pole low-pass VCF nodal model (4x 300 pF, 100 kOhm)."""

    def __init__(
        self,
        c_pole: float = 300.0e-12,
        r_f: float = 100.0e3,
        r_leak: float = 500.0e6,
        v_lin: float = 4.0,
        asym_bias_v: float = 0.0005,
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
        assert ok, "Drumtraks CEM3320 DC operating point failed"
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


def run_dac_and_pitch_clock_bench() -> Dict:
    """Verify 8-bit DAC quantization SQNR and 15-step 8253 variable-clock ZOH playback."""
    # 1. 8-bit DAC quantization SQNR on a full-scale 1 kHz sine at nominal 8253 clock (step 7)
    f_clk_nom = pit_clock_hz(7)
    n_rom = 2048
    f_tone_nom = 500.0
    sig_sq = 0.0
    err_sq = 0.0
    rom_codes: List[int] = []
    for i in range(n_rom):
        x_ideal = math.sin(TAU * f_tone_nom * float(i) / f_clk_nom)
        code, x_q = quantize_8bit_dac(x_ideal)
        rom_codes.append(code)
        sig_sq += x_ideal * x_ideal
        diff = x_q - x_ideal
        err_sq += diff * diff
    sqnr_db = 10.0 * math.log10(sig_sq / max(err_sq, 1.0e-15))
    # Theoretical 8-bit full-scale sine SQNR = 6.02*8 + 1.76 = 49.92 dB
    assert 48.0 < sqnr_db < 52.0, f"Unexpected 8-bit DAC SQNR: {sqnr_db} dB"

    # 2. 15-step variable-clock divider ZOH playback frequency tracking at 4x host rate (192 kHz)
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    step_table = []
    for step in [0, 3, 7, 11, 14]:
        f_clk = pit_clock_hz(step)
        expected_f = f_tone_nom * (f_clk / f_clk_nom)
        # Play ROM with Zero-Order Hold (ZOH) phase accumulator advancing at f_clk / sr
        phase = 0.0
        n_samp = int(0.040 * sr)  # 40 ms window
        zoh_buf = []
        for _ in range(n_samp):
            idx = int(phase) % n_rom
            v = dac_vca_voltage(rom_codes[idx], 15, accent=False)
            zoh_buf.append(v)
            phase += f_clk * h
        amp_fund, _ = measure_tone_dft(zoh_buf, sr, expected_f)
        # Measure ZOH clock imaging component at (f_clk - expected_f)
        f_img = f_clk - expected_f
        amp_img, _ = measure_tone_dft(zoh_buf, sr, f_img)
        img_dbc = db20(amp_img / max(amp_fund, 1.0e-12))
        step_table.append(
            {
                "step": step,
                "pit_divider": PIT_DIVIDERS_15[step],
                "clock_hz": round(f_clk, 2),
                "expected_tone_hz": round(expected_f, 2),
                "fundamental_vpk": round(amp_fund, 4),
                "zoh_image_hz": round(f_img, 2),
                "zoh_image_dbc": round(img_dbc, 2),
            }
        )

    assert step_table[-1]["clock_hz"] > step_table[0]["clock_hz"] * 2.0
    assert step_table[2]["fundamental_vpk"] > 1.9

    return {
        "pit_master_clock_hz": PIT_MASTER_CLOCK_HZ,
        "num_tune_steps": len(PIT_DIVIDERS_15),
        "nominal_step": 7,
        "nominal_clock_hz": round(f_clk_nom, 2),
        "dac_bits": 8,
        "dac_levels": 256,
        "full_scale_sine_sqnr_db": round(sqnr_db, 3),
        "variable_clock_zoh_sweep": step_table,
    }


def run_cem3320_channel_filter_bench() -> Dict:
    """Verify CEM3320 4-pole channel filter frequency response and 2x/4x/8x convergence."""
    # 1. Step-size convergence (2x / 4x / 8x) on passband probe
    conv_gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        flt = DrumtraksCem3320Vcf()
        flt.solve_dc(0.0, 2400.0, 0.8)
        n_warm = int(0.015 * sr)
        n_meas = int(0.015 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.25 * math.sin(TAU * 500.0 * i * h)
            y = flt.step(x, 2400.0, 0.8, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 500.0)
        conv_gains[f"{os_fac}x"] = round(db20(amp / 0.25), 5)

    delta_2x_4x = abs(conv_gains["2x"] - conv_gains["4x"])
    delta_4x_8x = abs(conv_gains["4x"] - conv_gains["8x"])
    assert delta_4x_8x < 0.1, f"Drumtraks CEM3320 convergence failed: {delta_4x_8x} dB"

    # 2. 4-pole (24 dB/oct) frequency response at fc = 1800 Hz, k_res = 0.0 (nominal channel filter)
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    fc = 1800.0
    probe_freqs = [225.0, 450.0, 900.0, 1800.0, 3600.0, 7200.0]
    freq_response = []
    for f_probe in probe_freqs:
        flt = DrumtraksCem3320Vcf()
        flt.solve_dc(0.0, fc, 0.0)
        n_warm = int(0.015 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.10 * math.sin(TAU * f_probe * i * h)
            y = flt.step(x, fc, 0.0, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, f_probe)
        freq_response.append(
            {
                "freq_hz": f_probe,
                "gain_db": round(db20(amp / 0.10), 3),
            }
        )

    # Check 4-pole rolloff: at f = fc, 4 identical real poles give -12.04 dB; at 2*fc -> -27.96 dB; at 4*fc -> -49.54 dB
    g_pass = freq_response[0]["gain_db"]
    g_fc = freq_response[3]["gain_db"]
    g_2fc = freq_response[4]["gain_db"]
    g_4fc = freq_response[5]["gain_db"]
    assert abs(g_fc - (-12.04)) < 0.6, f"Unexpected 4-pole gain at fc: {g_fc} dB"
    slope_oct = g_2fc - g_4fc
    assert 20.0 < slope_oct < 24.5, f"Unexpected 4-pole stopband slope: {slope_oct} dB/oct"

    # 3. ZOH anti-imaging attenuation check: CEM3320 at 3200 Hz suppresses 25.97 kHz clock image
    flt_zoh = DrumtraksCem3320Vcf()
    flt_zoh.solve_dc(0.0, 3200.0, 0.4)
    f_clk = pit_clock_hz(7)
    f_sig = 800.0
    n_rom = 1024
    rom = [quantize_8bit_dac(math.sin(TAU * f_sig * i / f_clk))[0] for i in range(n_rom)]
    phase = 0.0
    n_warm = int(0.015 * sr)
    n_meas = int(0.020 * sr)
    raw_zoh = []
    filt_zoh = []
    for i in range(n_warm + n_meas):
        idx = int(phase) % n_rom
        v_dac = dac_vca_voltage(rom[idx], 15, accent=False)
        v_out = flt_zoh.step(v_dac, 3200.0, 0.4, h)
        if i >= n_warm:
            raw_zoh.append(v_dac)
            filt_zoh.append(v_out)
        phase += f_clk * h
    f_img = f_clk - f_sig
    raw_img, _ = measure_tone_dft(raw_zoh, sr, f_img)
    filt_img, _ = measure_tone_dft(filt_zoh, sr, f_img)
    img_suppression_db = db20(raw_img / max(filt_img, 1.0e-12))
    assert img_suppression_db > 45.0, f"CEM3320 ZOH image suppression too low: {img_suppression_db} dB"

    return {
        "convergence_passband_db": conv_gains,
        "delta_2x_4x_db": round(delta_2x_4x, 5),
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "fc_1800hz_4pole_response": freq_response,
        "passband_225hz_db": g_pass,
        "stopband_slope_2fc_to_4fc_db_per_oct": round(slope_oct, 3),
        "zoh_clock_image_suppression_db": round(img_suppression_db, 2),
        "solver_max_iters": flt_zoh.stats.max_iters,
        "solver_retries": flt_zoh.stats.half_step_retries,
        "solver_failures": flt_zoh.stats.failures,
    }


def run_vca_scaling_and_tl082_bench() -> Dict:
    """Verify 15-level digital-to-analog VCA scaling & TL082 output buffer saturation."""
    # 1. 15-level DAC VCA scaling linearity (levels 0, 1, 4, 8, 12, 15, plus 15+accent)
    levels = []
    v_max = dac_vca_voltage(255, 15, accent=False)
    for lvl in [0, 1, 4, 8, 12, 15]:
        v_pk = dac_vca_voltage(255, lvl, accent=False)
        rel_db = -120.0 if lvl == 0 else db20(v_pk / v_max)
        levels.append(
            {
                "level_step": lvl,
                "accent": False,
                "v_peak_v": round(v_pk, 5),
                "rel_to_max_db": round(rel_db, 3),
            }
        )
    v_acc = dac_vca_voltage(255, 15, accent=True)
    levels.append(
        {
            "level_step": 15,
            "accent": True,
            "v_peak_v": round(v_acc, 5),
            "rel_to_max_db": round(db20(v_acc / v_max), 3),
        }
    )
    assert levels[0]["v_peak_v"] == 0.0
    assert abs(levels[1]["v_peak_v"] - NOMINAL_AUDIO_VOLTS / 15.0) < 1.0e-5
    assert abs(levels[5]["v_peak_v"] - NOMINAL_AUDIO_VOLTS) < 1.0e-5
    assert v_acc > v_max * 1.3

    # 2. TL082 / MC1458 output buffer saturation & THD across input drive levels (1 Vpk .. 16 Vpk)
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    f_test = 200.0
    n_samp = int(0.050 * sr)  # exact 10 cycles of 200 Hz
    drive_sweep = []
    for v_drive in [1.0, 2.0, 6.0, 10.0, 16.0]:
        buf = [tl082_output_buffer(v_drive * math.sin(TAU * f_test * i * h)) for i in range(n_samp)]
        hm = measure_harmonics_db(buf, sr, f_test, 5)
        pk = max(abs(x) for x in buf)
        drive_sweep.append(
            {
                "v_in_vpk": v_drive,
                "v_out_vpk": round(pk, 4),
                "h1_dbv": round(hm["abs_dbv"][0], 2),
                "h2_dbc": round(hm["rel_dbc"][1], 2),
                "h3_dbc": round(hm["rel_dbc"][2], 2),
                "thd_pct": round(hm["thd_pct"], 4),
            }
        )

    assert drive_sweep[0]["thd_pct"] < 0.3, "TL082 should be clean at 1 Vpk"
    assert drive_sweep[-1]["thd_pct"] > 5.0, "TL082 should saturate clearly at 16 Vpk overdrive"
    assert drive_sweep[-1]["v_out_vpk"] < 12.0, "TL082 output must stay within +/-15 V rail headroom"

    return {
        "vca_15_level_sweep": levels,
        "tl082_buffer_saturation": drive_sweep,
    }


def main() -> int:
    results = {
        "instrument": "Sequential Circuits Drumtraks (Model 400, 1984)",
        "revision": "rev1",
        "boundary_volts_per_retake_unit": NOMINAL_AUDIO_VOLTS,
        "dac_and_pitch_clock": run_dac_and_pitch_clock_bench(),
        "cem3320_channel_filter": run_cem3320_channel_filter_bench(),
        "vca_scaling_and_tl082": run_vca_scaling_and_tl082_bench(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
