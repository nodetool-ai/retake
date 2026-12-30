#!/usr/bin/env python3
"""Offline reference circuit simulator for the Linn Electronics LinnDrum (LM-2, 1982).

Independently solves the hybrid digital-analog signal chain in SI units
(volts, amps, farads, ohms, seconds):
  1. AMD AM6070 8-bit mu-255 companding DAC transfer curve, monotonicity,
     chord step-doubling, and quantization SNR across -36..0 dBFS
  2. Variable sample-rate clock VCO + binary address counter ZOH aliasing
     across the LinnDrum tuning range (14 kHz .. 42 kHz, nominal 28 kHz)
  3. Curtis CEM3320 4-pole dynamic VCF on Toms/Congas (4x 300 pF, 100 kOhm,
     RC filter-envelope sweep, and 2x/4x/8x step-size convergence < 0.1 dB)
  4. Discrete analog VCA RC decay + hardware Hi-Hat choke discharge +
     2-pole Sallen-Key reconstruction LPF response across LinnDrum voice groups

Aligned with `references/hardware/linndrum/rev1/`:
  - +5 V digital logic rail, +/-15 V regulated analog rails
  - Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at voice output.
  - Note: No copyrighted Linn factory EPROM data is used; clean deterministic
    test waveforms drive the exact AM6070 + analog circuit chain.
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
    measure_tone_dft,
    solve_linear,
)

NOMINAL_AUDIO_VOLTS = 2.0
AM6070_MAX_LINEAR = 8031.0
NOMINAL_CLK_HZ = 28000.0


# ============================================================================
# 1. AMD AM6070 8-Bit Mu-255 Companding DAC (Exact Piecewise-Linear Model)
# ============================================================================

def am6070_decode_linear(code: int) -> int:
    """Decode an 8-bit AM6070 mu-law byte to signed 13-bit linear integer [-8031, +8031].

    Bit layout:
      - Bit 7 (0x80): sign (1 = positive, 0 = negative)
      - Bits 6..4 (0x70): 3-bit chord C in [0..7]
      - Bits 3..0 (0x0F): 4-bit step  M in [0..15]
    Magnitude formula (AMD AM6070 / Bell mu-255):
      mag = ((2 * M + 33) << C) - 33
    """
    b = code & 0xFF
    sign = 1 if (b & 0x80) != 0 else -1
    chord = (b >> 4) & 0x07
    step = b & 0x0F
    mag = ((2 * step + 33) << chord) - 33
    return sign * mag


def am6070_decode_volts(code: int, v_fs: float = NOMINAL_AUDIO_VOLTS) -> float:
    """Decode an 8-bit AM6070 byte to I-to-V output voltage in [-v_fs, +v_fs]."""
    return (am6070_decode_linear(code) / AM6070_MAX_LINEAR) * v_fs


# Precompute sorted 128-entry magnitude table for exact nearest-level encoding
_AM6070_MAGS: List[int] = [
    ((2 * (idx & 0x0F) + 33) << ((idx >> 4) & 0x07)) - 33 for idx in range(128)
]


def am6070_encode_unit(x: float) -> int:
    """Encode normalized float x in [-1.0, +1.0] to nearest 8-bit AM6070 code."""
    sign_bit = 0x80 if x >= 0.0 else 0x00
    target = min(max(abs(x), 0.0), 1.0) * AM6070_MAX_LINEAR
    lo, hi = 0, 127
    while lo < hi:
        mid = (lo + hi) // 2
        if _AM6070_MAGS[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    best = lo
    if best > 0 and abs(target - _AM6070_MAGS[best - 1]) < abs(_AM6070_MAGS[best] - target):
        best -= 1
    return sign_bit | best


# ============================================================================
# 2. Analog Circuit Blocks (RC Envelope, Sallen-Key 2-Pole LPF, CEM3320 VCF)
# ============================================================================

class RcDecayEnv:
    """Trapezoidal companion solver for a 1st-order RC decay envelope with optional choke."""

    def __init__(self, c_farad: float, r_ohm: float, v_init: float = 0.0) -> None:
        self.c = TrapCap(c_farad, v_init)
        self.r_ohm = max(r_ohm, 1.0)
        self.v = v_init

    def trigger(self, v_peak: float) -> None:
        self.v = v_peak
        self.c = TrapCap(self.c.c, v_peak)
        self.c.i_prev = -v_peak / self.r_ohm

    def step(self, h: float, r_override: float | None = None) -> float:
        r_eff = max(r_override if r_override is not None else self.r_ohm, 1.0)
        g_r = 1.0 / r_eff
        g_c, i_hist = self.c.companion(h)
        v_now = i_hist / (g_c + g_r)
        self.c.commit(v_now, h)
        self.v = v_now
        return v_now


class SallenKeyLpf2:
    """Unity-gain 2-pole Sallen-Key reconstruction LPF solved via exact trapezoidal KCL.

    Topology (TL074 unity-gain buffer):
      v_in --[R1]--> v_a --[R2]--> v_b (= v_out)
                      |             |
                     [C1] to v_out [C2] to AGND
    KCL at v_a: (v_a - v_in)/R1 + (v_a - v_b)/R2 + i_C1(v_a - v_b) = 0
    KCL at v_b: (v_b - v_a)/R2 + i_C2(v_b) = 0
    """

    def __init__(self, fc_hz: float, q: float = 0.70710678, r_ohm: float = 10.0e3) -> None:
        self.r1 = r_ohm
        self.r2 = r_ohm
        w0 = TAU * fc_hz
        # Equal-R Sallen-Key: w0 = 1 / (R * sqrt(C1 * C2)), Q = 0.5 * sqrt(C1 / C2)
        c2 = 1.0 / (2.0 * q * w0 * r_ohm)
        c1 = 4.0 * q * q * c2
        self.c1 = TrapCap(c1, 0.0)
        self.c2 = TrapCap(c2, 0.0)
        self.v_a = 0.0
        self.v_b = 0.0

    def step(self, v_in: float, h: float) -> float:
        g1 = 1.0 / self.r1
        g2 = 1.0 / self.r2
        gc1, ih1 = self.c1.companion(h)
        gc2, ih2 = self.c2.companion(h)
        # (g1 + g2 + gc1) * v_a - (g2 + gc1) * v_b = g1 * v_in + ih1
        # -g2 * v_a + (g2 + gc2) * v_b = ih2
        a00 = g1 + g2 + gc1
        a01 = -(g2 + gc1)
        a10 = -g2
        a11 = g2 + gc2
        b0 = g1 * v_in + ih1
        b1 = ih2
        sol = solve_linear([[a00, a01], [a10, a11]], [b0, b1])
        assert sol is not None, "Sallen-Key 2x2 solve failed"
        va, vb = sol[0], sol[1]
        self.c1.commit(va - vb, h)
        self.c2.commit(vb, h)
        self.v_a = va
        self.v_b = vb
        return vb


class LinnCem3320Vcf:
    """LinnDrum Tom/Conga CEM3320 4-pole low-pass VCF (4x 300 pF, 100 kOhm, low resonance)."""

    def __init__(
        self,
        c_pole: float = 300.0e-12,
        r_f: float = 100.0e3,
        r_leak: float = 500.0e6,
        i_comp: float = 40.0e-6,
    ) -> None:
        self.c_pole = c_pole
        self.r_f = r_f
        self.g_leak = 1.0 / r_leak
        self.i_comp = i_comp
        self.caps = [TrapCap(c_pole, 0.0) for _ in range(4)]
        self.v_nodes = [0.0, 0.0, 0.0, 0.0]
        self.stats = SolverStats()

    def control_gain(self, fc_hz: float) -> float:
        return TAU * fc_hz * self.r_f * self.c_pole

    def _cell_i(self, i_sum: float, ai: float) -> Tuple[float, float]:
        u = i_sum / self.i_comp
        th = math.tanh(u)
        s2 = max(1.0e-12, 1.0 - th * th)
        return ai * self.i_comp * th, ai * s2

    def solve_dc(self, v_in: float, fc_hz: float, k_res: float = 0.0) -> List[float]:
        ai = self.control_gain(fc_hz)

        def eval_dc(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            i_sums = [
                (v_in - v[0] - k_res * v[3]) / self.r_f,
                (v[0] - v[1]) / self.r_f,
                (v[1] - v[2]) / self.r_f,
                (v[2] - v[3]) / self.r_f,
            ]
            for s in range(4):
                i_cell, g_cell = self._cell_i(i_sums[s], ai)
                gm = g_cell / self.r_f
                res[s] = self.g_leak * v[s] - i_cell
                jac[s][s] = self.g_leak + gm
                if s == 0:
                    jac[0][3] += k_res * gm
                else:
                    jac[s][s - 1] -= gm
            return res, jac

        sol, ok, _ = damped_newton(self.v_nodes, eval_dc, i_scale=1.0e-12, max_iters=16)
        assert ok, "LinnDrum CEM3320 DC solve failed"
        self.v_nodes = sol
        for s in range(4):
            self.caps[s] = TrapCap(self.c_pole, sol[s])
        return sol[:]

    def _step_once(self, v_in: float, fc_hz: float, k_res: float, h: float) -> bool:
        ai = self.control_gain(fc_hz)
        comps = [c.companion(h) for c in self.caps]
        v_fb_lim = 2.4

        def eval_4(v: List[float]) -> Tuple[List[float], List[List[float]]]:
            res = [0.0] * 4
            jac = [[0.0] * 4 for _ in range(4)]
            th_fb = math.tanh(v[3] / v_fb_lim)
            v_fb = v_fb_lim * th_fb
            dv_fb = max(1.0e-9, 1.0 - th_fb * th_fb)
            i_sums = [
                (v_in - v[0] - k_res * v_fb) / self.r_f,
                (v[0] - v[1]) / self.r_f,
                (v[1] - v[2]) / self.r_f,
                (v[2] - v[3]) / self.r_f,
            ]
            for s in range(4):
                g_c, i_hist = comps[s]
                i_cell, g_cell = self._cell_i(i_sums[s], ai)
                gm = g_cell / self.r_f
                res[s] = (g_c * v[s] - i_hist) + self.g_leak * v[s] - i_cell
                jac[s][s] = g_c + self.g_leak + gm
                if s == 0:
                    jac[0][3] += k_res * dv_fb * gm
                else:
                    jac[s][s - 1] -= gm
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


def analog_ota_vca(v_sig: float, env_norm: float, v_lin: float = 1.6) -> float:
    """Soft-saturating discrete/OTA VCA stage (CA3080 / CEM3360 class)."""
    g = max(0.0, env_norm)
    if g <= 1.0e-12:
        return 0.0
    return g * v_lin * math.tanh(v_sig / v_lin)


# ============================================================================
# 3. Verification Benches
# ============================================================================

def run_am6070_dac_bench() -> Dict:
    """Verify AM6070 8-bit mu-law transfer curve, monotonicity, chord steps, and SNR."""
    pos_vals = [am6070_decode_linear(0x80 | i) for i in range(128)]
    neg_vals = [am6070_decode_linear(i) for i in range(128)]

    # Strict monotonicity and exact odd symmetry
    for i in range(127):
        assert pos_vals[i + 1] > pos_vals[i], f"Non-monotonic positive code at {i}"
        assert neg_vals[i + 1] < neg_vals[i], f"Non-monotonic negative code at {i}"
    for i in range(128):
        assert pos_vals[i] == -neg_vals[i], f"Asymmetry at code {i}"
    assert pos_vals[0] == 0 and pos_vals[127] == 8031

    # Chord step sizes must double cleanly: 2, 4, 8, 16, 32, 64, 128, 256
    chord_steps = []
    for c in range(8):
        v0 = am6070_decode_linear(0x80 | (c << 4) | 0)
        v1 = am6070_decode_linear(0x80 | (c << 4) | 1)
        step = v1 - v0
        assert step == (2 << c), f"Chord {c} step mismatch: {step}"
        chord_steps.append(step)

    # Quantization SNR across input levels (-36 dBFS .. 0 dBFS) for 1 kHz sine at 28 kHz
    snr_sweep = []
    n_samp = 2800  # 100 ms at 28 kHz (exact 100 cycles of 1 kHz)
    for db_in in [0.0, -12.0, -24.0, -36.0]:
        amp = 10.0 ** (db_in / 20.0)
        sig_sq = 0.0
        err_sq = 0.0
        for i in range(n_samp):
            x = amp * math.sin(TAU * 1000.0 * i / NOMINAL_CLK_HZ)
            code = am6070_encode_unit(x)
            xq = am6070_decode_linear(code) / AM6070_MAX_LINEAR
            sig_sq += x * x
            e = xq - x
            err_sq += e * e
        snr_db = 10.0 * math.log10(sig_sq / max(err_sq, 1.0e-18))
        assert snr_db > 33.0, f"AM6070 SNR too low at {db_in} dBFS: {snr_db:.2f} dB"
        snr_sweep.append({"input_dbfs": db_in, "snr_db": round(snr_db, 2)})

    # Spot-check key chord boundaries in volts (v_fs = 2.0 V)
    spot_codes = [0x80, 0x81, 0x90, 0xA0, 0xC0, 0xE0, 0xFF]
    spot_table = [
        {
            "code_hex": f"0x{c:02X}",
            "linear": am6070_decode_linear(c),
            "volts": round(am6070_decode_volts(c), 6),
        }
        for c in spot_codes
    ]

    return {
        "codes": 256,
        "max_linear": int(AM6070_MAX_LINEAR),
        "v_fs_volts": NOMINAL_AUDIO_VOLTS,
        "chord_steps_linear": chord_steps,
        "monotonic": True,
        "spot_codes": spot_table,
        "snr_vs_level": snr_sweep,
    }


def run_variable_clock_zoh_bench() -> Dict:
    """Verify variable sample-rate clock ZOH pitch shift and aliasing across 14..42 kHz."""
    # Synthesize a clean 3.5 kHz sine table stored at nominal 28 kHz (8 samples/cycle)
    f_table_nom = 3500.0
    table_len = 2800
    rom = [
        am6070_encode_unit(0.85 * math.sin(TAU * f_table_nom * n / NOMINAL_CLK_HZ))
        for n in range(table_len)
    ]

    sr_sim = HOST_RATE * 4.0  # 192 kHz oversampled analog domain
    h = 1.0 / sr_sim
    n_tot = int(0.060 * sr_sim)
    n_skip = int(0.020 * sr_sim)

    sweep = []
    for f_clk in [14000.0, 21000.0, 28000.0, 42000.0]:
        f_expected = f_table_nom * (f_clk / NOMINAL_CLK_HZ)
        f_image = abs(f_clk - f_expected)

        lpf = SallenKeyLpf2(fc_hz=9500.0, q=0.70710678)
        clk_phase = 0.0
        addr = 0
        v_hold = am6070_decode_volts(rom[0])

        raw_buf = []
        flt_buf = []
        for i in range(n_tot):
            clk_phase += f_clk * h
            while clk_phase >= 1.0:
                clk_phase -= 1.0
                addr = (addr + 1) % table_len
                v_hold = am6070_decode_volts(rom[addr])
            v_flt = lpf.step(v_hold, h)
            if i >= n_skip:
                raw_buf.append(v_hold)
                flt_buf.append(v_flt)

        a_fund_raw, _ = measure_tone_dft(raw_buf, sr_sim, f_expected)
        a_img_raw, _ = measure_tone_dft(raw_buf, sr_sim, f_image)
        a_fund_flt, _ = measure_tone_dft(flt_buf, sr_sim, f_expected)
        a_img_flt, _ = measure_tone_dft(flt_buf, sr_sim, f_image)

        img_ratio_raw_db = db20(a_img_raw / max(a_fund_raw, 1.0e-12))
        img_ratio_flt_db = db20(a_img_flt / max(a_fund_flt, 1.0e-12))

        assert a_fund_raw > 1.3, f"Fundamental missing at f_clk={f_clk}"
        # At 14 kHz clock, image is at 12.25 kHz (audible ZOH grit!)
        if f_clk <= 21000.0:
            assert img_ratio_raw_db > -25.0, "ZOH clock image missing"
        # Reconstruction LPF must attenuate the high-frequency ZOH image
        assert img_ratio_flt_db < img_ratio_raw_db - 2.0

        sweep.append(
            {
                "f_clk_hz": f_clk,
                "pitch_ratio": round(f_clk / NOMINAL_CLK_HZ, 4),
                "f_fundamental_hz": round(f_expected, 2),
                "f_primary_image_hz": round(f_image, 2),
                "raw_fund_vpk": round(a_fund_raw, 4),
                "raw_image_dbc": round(img_ratio_raw_db, 2),
                "filtered_image_dbc": round(img_ratio_flt_db, 2),
            }
        )

    return {"nominal_clk_hz": NOMINAL_CLK_HZ, "table_freq_nom_hz": f_table_nom, "clock_sweep": sweep}


def run_cem3320_tom_conga_bench() -> Dict:
    """Verify CEM3320 4-pole dynamic VCF on Toms/Congas: 2x/4x/8x convergence + envelope sweep."""
    # 1. Step-size convergence (2x / 4x / 8x)
    conv_gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        flt = LinnCem3320Vcf()
        flt.solve_dc(0.0, 1200.0, 0.35)
        n_warm = int(0.020 * sr)
        n_meas = int(0.020 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 0.40 * math.sin(TAU * 300.0 * i * h)
            y = flt.step(x, 1200.0, 0.35, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 300.0)
        conv_gains[f"{os_fac}x"] = round(db20(amp / 0.40), 5)

    delta_2x_4x = abs(conv_gains["2x"] - conv_gains["4x"])
    delta_4x_8x = abs(conv_gains["4x"] - conv_gains["8x"])
    assert delta_4x_8x < 0.1, f"LinnDrum CEM3320 convergence failed: {delta_4x_8x} dB"

    # 2. Dynamic Tom/Conga RC filter envelope sweep (4800 Hz -> 320 Hz, C = 1.0 uF, R = 68 kOhm)
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    f_env = RcDecayEnv(1.0e-6, 68.0e3)
    f_env.trigger(1.0)
    flt_dyn = LinnCem3320Vcf()
    flt_dyn.solve_dc(0.0, 4800.0, 0.25)

    n_dyn = int(0.160 * sr)
    early_end = int(0.020 * sr)
    late_start = int(0.110 * sr)
    early_sq = 0.0
    late_sq = 0.0
    for i in range(n_dyn):
        ev = f_env.v if i == 0 else f_env.step(h)
        fc_t = 320.0 * ((4800.0 / 320.0) ** ev)
        t_s = i * h
        # Quantized 8-bit mu-law multi-tone probe (160 Hz body + 1800 Hz attack overtone)
        raw_sig = 0.55 * math.sin(TAU * 160.0 * t_s) + 0.35 * math.sin(TAU * 1800.0 * t_s)
        v_dac = am6070_decode_volts(am6070_encode_unit(raw_sig))
        y = flt_dyn.step(v_dac, fc_t, 0.25, h)
        if i < early_end:
            early_sq += y * y
        elif i >= late_start:
            late_sq += y * y

    early_rms = math.sqrt(early_sq / max(early_end, 1))
    late_rms = math.sqrt(late_sq / max(n_dyn - late_start, 1))
    assert early_rms > late_rms * 1.15
    assert flt_dyn.stats.failures == 0

    return {
        "convergence_passband_db": conv_gains,
        "delta_2x_4x_db": round(delta_2x_4x, 5),
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "dynamic_tom_sweep_4800hz_to_320hz": {
            "c_filt_uf": 1.0,
            "r_filt_kohm": 68.0,
            "tau_ms": 68.0,
            "early_rms_v": round(early_rms, 5),
            "late_rms_v": round(late_rms, 5),
            "sweep_ratio_db": round(db20(early_rms / max(late_rms, 1.0e-12)), 2),
            "max_newton_iters": flt_dyn.stats.max_iters,
            "retries": flt_dyn.stats.half_step_retries,
            "failures": flt_dyn.stats.failures,
        },
    }


def run_vca_decay_and_reconstruction_bench() -> Dict:
    """Verify analog VCA RC decay, hardware Hi-Hat choke, and 2-pole Sallen-Key LPFs."""
    sr = HOST_RATE * 4.0
    h = 1.0 / sr

    # 1. Hi-Hat RC decay envelope & hardware choke discharge (C_hh = 2.2 uF)
    c_hh = 2.2e-6
    r_open = 220.0e3   # tau = 484 ms
    r_closed = 22.0e3  # tau = 48.4 ms
    r_choke = 1.0e3    # tau = 2.2 ms rapid transistor discharge on closed-hat trigger

    env_open = RcDecayEnv(c_hh, r_open)
    env_closed = RcDecayEnv(c_hh, r_closed)
    env_choked = RcDecayEnv(c_hh, r_open)
    env_open.trigger(1.0)
    env_closed.trigger(1.0)
    env_choked.trigger(1.0)

    n_sim = int(0.120 * sr)
    choke_idx = int(0.050 * sr)  # Choke at 50 ms
    check_idx = int(0.065 * sr)  # Measure 15 ms after choke (65 ms)
    v_open_65 = 0.0
    v_closed_65 = 0.0
    v_choked_65 = 0.0

    for i in range(n_sim):
        vo = env_open.v if i == 0 else env_open.step(h)
        vc = env_closed.v if i == 0 else env_closed.step(h)
        r_eff = r_choke if i >= choke_idx else r_open
        vk = env_choked.v if i == 0 else env_choked.step(h, r_override=r_eff)
        if i == check_idx:
            v_open_65 = vo
            v_closed_65 = vc
            v_choked_65 = vk

    choke_drop_db = db20(v_open_65 / max(v_choked_65, 1.0e-12))
    assert choke_drop_db > 45.0, f"Hi-hat choke attenuation insufficient: {choke_drop_db:.2f} dB"
    assert v_open_65 > v_closed_65 * 2.5

    # 2. 2-Pole Sallen-Key reconstruction LPF across the 3 voice filter groups
    groups = [
        ("bass_lpf_4000hz", 4000.0),
        ("snare_clap_lpf_9500hz", 9500.0),
        ("hat_cymbal_lpf_13000hz", 13000.0),
    ]
    lpf_results = []
    for name, fc in groups:
        gains = {}
        for f_probe in [500.0, fc, 28000.0]:
            lpf = SallenKeyLpf2(fc_hz=fc, q=0.70710678)
            n_warm = int(0.010 * sr)
            n_meas = int(0.010 * sr)
            buf = []
            for i in range(n_warm + n_meas):
                x = 1.0 * math.sin(TAU * f_probe * i * h)
                y = lpf.step(x, h)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, sr, f_probe)
            gains[f"{int(f_probe)}hz_db"] = round(db20(amp), 3)
        # Verify Butterworth -3 dB at fc and strong clock-rate attenuation at 28 kHz
        assert abs(gains[f"{int(fc)}hz_db"] - (-3.01)) < 0.25
        assert gains["28000hz_db"] < -12.0
        lpf_results.append({"group": name, "fc_hz": fc, "response_db": gains})

    # 3. Analog OTA VCA transfer check
    vca_lin = analog_ota_vca(0.5, 1.0)
    vca_half = analog_ota_vca(0.5, 0.5)
    assert abs(vca_lin - 2.0 * vca_half) < 1.0e-12

    return {
        "hihat_rc_decay_and_choke": {
            "c_hh_uf": 2.2,
            "r_open_kohm": 220.0,
            "r_closed_kohm": 22.0,
            "r_choke_kohm": 1.0,
            "open_at_65ms_norm": round(v_open_65, 5),
            "closed_at_65ms_norm": round(v_closed_65, 5),
            "choked_at_65ms_norm": round(v_choked_65, 6),
            "choke_attenuation_db": round(choke_drop_db, 2),
        },
        "reconstruction_lpf_groups": lpf_results,
        "ota_vca_linearity_at_0_5v": {
            "env_1_0_v": round(vca_lin, 5),
            "env_0_5_v": round(vca_half, 5),
        },
    }


def main() -> int:
    results = {
        "instrument": "Linn Electronics LinnDrum (LM-2, 1982)",
        "revision": "rev1",
        "boundary_volts_per_retake_unit": NOMINAL_AUDIO_VOLTS,
        "am6070_mulaw_dac": run_am6070_dac_bench(),
        "variable_clock_zoh_aliasing": run_variable_clock_zoh_bench(),
        "cem3320_tom_conga_vcf": run_cem3320_tom_conga_bench(),
        "analog_vca_decay_and_reconstruction": run_vca_decay_and_reconstruction_bench(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
