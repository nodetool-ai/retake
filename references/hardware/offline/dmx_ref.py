#!/usr/bin/env python3
"""Offline reference circuit simulator for the Oberheim DMX (1981) digital/analog drum machine.

Independently solves the DMX hardware signal chain in SI units (volts, amps, farads, ohms, seconds):
  1. AMD AM6070 / PMI DAC-76 8-bit sign-magnitude mu-255 companding DAC transfer law
     (8 chords x 16 steps, 0..8031 normalized current units, 72.07 dB dynamic range)
  2. Per-voice variable-clock counter playback & Zero-Order Hold (ZOH) staircase output
     across tuned-down (14 kHz), nominal (25 kHz), and tuned-up (36 kHz) sample clocks
  3. Analog voice-card 3-pole reconstruction low-pass filter (RC pre-filter + 2-pole
     Sallen-Key Butterworth LPF with TL072 +/-13.5 V rail saturation), solved via coupled
     3-node KCL + trapezoidal CapCompanion + damped Newton-Raphson with 2x/4x/8x convergence
  4. Discrete BJT / OTA VCA envelope & 3-level velocity/accent scaling (Soft/Med/Loud)
     plus Hi-Hat analog RC decay (Closed/Accent/Open) and transistor choke discharge

Note: Copyrighted Oberheim factory EPROM dumps are NOT used. Deterministic synthetic
test signals drive the exact hardware DAC + ZOH + voice-card analog signal chain.

Aligned with `references/hardware/dmx/rev1/`:
  - +/-15 V regulated analog rails, +5 V digital rail
  - Boundary conversion: 1.0 Retake sample (raw) = 2.0 V peak at voice card output.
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
)

NOMINAL_AUDIO_VOLTS = 2.0
OPAMP_CLIP_V = 13.5
AM6070_MAX_LEVEL = 8031.0

# 3-level DMX velocity / accent resistor-ladder gains (Soft / Med / Loud)
DYNAMICS_GAINS = {
    "Soft": 10.0 ** (-9.5 / 20.0),   # ~0.33497 (-9.5 dB)
    "Med": 10.0 ** (-3.5 / 20.0),    # ~0.66834 (-3.5 dB)
    "Loud": 1.0,                     #  1.00000 ( 0.0 dB)
}


# ============================================================================
# 1. AMD AM6070 / PMI DAC-76 8-Bit Companding DAC
# ============================================================================

def am6070_decode_level(mag7: int) -> int:
    """Exact AM6070 / DAC-76 7-bit magnitude (chord c in 0..7, step s in 0..15) -> 0..8031."""
    mag7 = max(0, min(127, int(mag7)))
    chord = (mag7 >> 4) & 0x07
    step = mag7 & 0x0F
    return ((2 * step + 33) << chord) - 33


def am6070_decode_volts(code: int, v_fs: float = NOMINAL_AUDIO_VOLTS) -> float:
    """Decode 8-bit sign-magnitude AM6070 code (bit 7 = sign: 0=pos, 1=neg) to Volts."""
    code = int(code) & 0xFF
    sign = -1.0 if (code & 0x80) else 1.0
    mag = am6070_decode_level(code & 0x7F)
    return sign * v_fs * (mag / AM6070_MAX_LEVEL)


def am6070_encode(x_norm: float) -> int:
    """Encode normalized linear sample in [-1.0, +1.0] to nearest 8-bit AM6070 code."""
    sign_bit = 0x80 if x_norm < 0.0 else 0x00
    target = min(abs(x_norm), 1.0) * AM6070_MAX_LEVEL
    best_m = 0
    best_err = abs(target - 0.0)
    # Monotonic binary search over 0..127
    lo, hi = 0, 127
    while lo <= hi:
        mid = (lo + hi) // 2
        val = float(am6070_decode_level(mid))
        err = abs(target - val)
        if err < best_err:
            best_err = err
            best_m = mid
        if val < target:
            lo = mid + 1
        elif val > target:
            hi = mid - 1
        else:
            return sign_bit | mid
    return sign_bit | best_m


# ============================================================================
# 2. Voice-Card 3-Pole Reconstruction LPF (RC Pre-Filter + Sallen-Key LPF)
# ============================================================================

def opamp_clip(v: float, v_rail: float = OPAMP_CLIP_V) -> Tuple[float, float]:
    """Smooth C1 TL072 op-amp output rail saturation (+/-13.5 V on +/-15 V rails)."""
    inv_r = 1.0 / max(v_rail, 1.0)
    th = math.tanh(v * inv_r)
    sech2 = max(1.0e-9, 1.0 - th * th)
    return v_rail * th + 1.0e-4 * v, sech2 + 1.0e-4


class DmxVoiceCardLpf:
    """Coupled 3-node KCL model of DMX voice-card 3-pole analog reconstruction LPF:
    - Stage 1: passive RC anti-imaging pre-filter (R1, C1)
    - Stage 2: unity-gain Sallen-Key 2-pole Butterworth LPF (R2, R3, C2, C3) with TL072 rail clip
    """

    def __init__(self, fc_hz: float, q_sk: float = 0.70710678) -> None:
        self.fc_hz = fc_hz
        self.q_sk = q_sk
        # Component sizing (SI units): R1 = 1 kOhm, R2 = R3 = 10 kOhm
        # (R1 << R2 minimizes inter-stage loading while preserving exact physical coupling)
        self.r1 = 1.0e3
        self.r2 = 10.0e3
        self.r3 = 10.0e3
        w0 = TAU * fc_hz
        # Pre-filter pole at ~1.5 * fc_hz to roll off clock images without sagging passband
        self.c1 = 1.0 / (TAU * (1.5 * fc_hz) * self.r1)
        # Sallen-Key equal-R Butterworth/Bessel sizing: C2 = 2*Q/(w0*R), C3 = 1/(2*Q*w0*R)
        c_base = 1.0 / (w0 * self.r2)
        self.c2 = 2.0 * q_sk * c_base
        self.c3 = c_base / (2.0 * q_sk)

        self.g1 = 1.0 / self.r1
        self.g2 = 1.0 / self.r2
        self.g3 = 1.0 / self.r3

        self.cap1 = TrapCap(self.c1, 0.0)
        self.cap2 = TrapCap(self.c2, 0.0)
        self.cap3 = TrapCap(self.c3, 0.0)
        self.v = [0.0, 0.0, 0.0]  # [v1, v2, v3]
        self.stats = SolverStats()

    def _step_once(self, v_in: float, h: float) -> bool:
        gc1, ih1 = self.cap1.companion(h)
        gc2, ih2 = self.cap2.companion(h)
        gc3, ih3 = self.cap3.companion(h)
        g1, g2, g3 = self.g1, self.g2, self.g3

        def eval_3(x: List[float]) -> Tuple[List[float], List[List[float]]]:
            v1, v2, v3 = x[0], x[1], x[2]
            vo, dvo = opamp_clip(v3)
            ic1 = gc1 * v1 - ih1
            ic2 = gc2 * (v2 - vo) - ih2
            ic3 = gc3 * v3 - ih3

            r0 = g1 * (v1 - v_in) + ic1 + g2 * (v1 - v2)
            r1 = g2 * (v2 - v1) + g3 * (v2 - v3) + ic2
            r2 = g3 * (v3 - v2) + ic3

            jac = [
                [g1 + gc1 + g2, -g2, 0.0],
                [-g2, g2 + g3 + gc2, -g3 - gc2 * dvo],
                [0.0, -g3, g3 + gc3],
            ]
            return [r0, r1, r2], jac

        sol, ok, _ = damped_newton(
            self.v, eval_3, i_scale=1.0e-10, max_iters=8, stats=self.stats
        )
        if not ok:
            return False
        self.v = sol
        vo, _ = opamp_clip(sol[2])
        self.cap1.commit(sol[0], h)
        self.cap2.commit(sol[1] - vo, h)
        self.cap3.commit(sol[2], h)
        return True

    def step(self, v_in: float, h: float) -> float:
        saved_v = self.v[:]
        saved_c = (self.cap1.clone(), self.cap2.clone(), self.cap3.clone())
        if self._step_once(v_in, h):
            vo, _ = opamp_clip(self.v[2])
            return vo
        self.stats.half_step_retries += 1
        self.v = saved_v[:]
        self.cap1, self.cap2, self.cap3 = (c.clone() for c in saved_c)
        ok1 = self._step_once(v_in, 0.5 * h)
        ok2 = ok1 and self._step_once(v_in, 0.5 * h)
        if ok2:
            vo, _ = opamp_clip(self.v[2])
            return vo
        self.stats.failures += 1
        self.v = saved_v[:]
        self.cap1, self.cap2, self.cap3 = saved_c
        vo, _ = opamp_clip(self.v[2])
        return vo


# ============================================================================
# 3. Discrete BJT / OTA VCA & RC Decay / Choke Envelope
# ============================================================================

class DmxRcChokeEnv:
    """Trapezoidal companion RC decay envelope with transistor choke shunt (Hi-Hat card)."""

    def __init__(self, c_farad: float = 1.0e-6, r_decay_ohm: float = 390.0e3, r_choke_ohm: float = 2.2e3) -> None:
        self.cap = TrapCap(c_farad, 0.0)
        self.r_decay = max(r_decay_ohm, 1.0)
        self.r_choke = max(r_choke_ohm, 1.0)
        self.choked = False
        self.v = 0.0

    def trigger(self, v_peak: float) -> None:
        self.choked = False
        self.v = v_peak
        self.cap = TrapCap(self.cap.c, v_peak)
        self.cap.i_prev = -v_peak / self.r_decay

    def choke(self) -> None:
        self.choked = True

    def step(self, h: float) -> float:
        g_c, i_hist = self.cap.companion(h)
        g_r = (1.0 / self.r_decay) + ((1.0 / self.r_choke) if self.choked else 0.0)
        v_now = i_hist / (g_c + g_r)
        self.cap.commit(v_now, h)
        self.v = v_now
        return v_now


def dmx_ota_vca(v_sig: float, ctrl_gain: float, v_lin: float = 2.4) -> float:
    """Discrete BJT / OTA VCA (CEM3360 / CA3080 class) with soft differential-pair limiting."""
    g = max(0.0, ctrl_gain)
    if g <= 1.0e-12:
        return 0.0
    return g * v_lin * math.tanh(v_sig / v_lin)


# ============================================================================
# Verification Benches
# ============================================================================

def run_am6070_dac_bench() -> Dict:
    """Verify AM6070 / DAC-76 8-bit companding DAC transfer law & quantization SNR."""
    levels = [am6070_decode_level(m) for m in range(128)]
    # Check strict monotonicity and exact 0..8031 endpoints
    assert levels[0] == 0
    assert levels[127] == 8031
    for i in range(1, 128):
        assert levels[i] > levels[i - 1], f"Non-monotonic DAC code at {i}"

    # Verify exact chord step sizes (2, 4, 8, 16, 32, 64, 128, 256)
    chord_steps = []
    for c in range(8):
        base = c * 16
        step_sz = levels[base + 1] - levels[base]
        expected = 2 << c
        assert step_sz == expected, f"Chord {c} step {step_sz} != {expected}"
        chord_steps.append(step_sz)

    # Verify odd symmetry across sign bit
    for m in range(1, 128):
        vp = am6070_decode_volts(m)
        vn = am6070_decode_volts(0x80 | m)
        assert abs(vp + vn) < 1.0e-12

    dyn_range_db = db20(levels[127] / float(levels[1]))

    # Quantization SNR across 40 dB input level range (sine at 1 kHz, 25 kHz sample rate)
    fs = 25000.0
    n = 1000
    snr_table = []
    for level_db in [-3.0, -20.0, -40.0]:
        amp = 10.0 ** (level_db / 20.0)
        sig_sq = 0.0
        err_sq = 0.0
        for i in range(n):
            x = amp * math.sin(TAU * 1000.0 * i / fs)
            code = am6070_encode(x)
            y = am6070_decode_volts(code, 1.0)
            sig_sq += x * x
            e = y - x
            err_sq += e * e
        snr_db = 10.0 * math.log10(sig_sq / max(err_sq, 1.0e-18))
        snr_table.append({"input_dbfs": level_db, "snr_db": round(snr_db, 2)})

    # Companding DAC must maintain > 32 dB SNR even at -40 dBFS (linear 8-bit would be ~9.8 dB)
    assert all(row["snr_db"] > 32.0 for row in snr_table), f"Low companding SNR: {snr_table}"

    return {
        "max_level": levels[127],
        "min_nonzero_level": levels[1],
        "dynamic_range_db": round(dyn_range_db, 3),
        "chord_step_sizes": chord_steps,
        "quantization_snr": snr_table,
    }


def run_variable_clock_zoh_bench() -> Dict:
    """Verify variable-clock counter playback & ZOH staircase output before/after LPF."""
    sr = HOST_RATE * 4.0  # 192 kHz
    h = 1.0 / sr
    n_tot = int(0.040 * sr)
    n_skip = int(0.015 * sr)
    f_sig = 1000.0

    # Pre-encode 1 cycle/table of synthetic 1 kHz sine at nominal 25 kHz EPROM rate
    f_nom = 25000.0
    rom_len = 2500
    rom = [am6070_encode(0.8 * math.sin(TAU * f_sig * k / f_nom)) for k in range(rom_len)]

    clocks = [14000.0, 25000.0, 36000.0]
    clock_results = []
    for f_clk in clocks:
        lpf = DmxVoiceCardLpf(fc_hz=5500.0)
        clk_phase = 0.0
        idx = 0
        v_hold = am6070_decode_volts(rom[0])
        raw_buf = []
        flt_buf = []
        for n in range(n_tot):
            clk_phase += f_clk * h
            while clk_phase >= 1.0:
                clk_phase -= 1.0
                idx = (idx + 1) % rom_len
                v_hold = am6070_decode_volts(rom[idx])
            v_flt = lpf.step(v_hold, h)
            if n >= n_skip:
                raw_buf.append(v_hold)
                flt_buf.append(v_flt)

        f_out = f_sig * (f_clk / f_nom)
        f_img = f_clk - f_out
        fund_raw, _ = measure_tone_dft(raw_buf, sr, f_out)
        img_raw, _ = measure_tone_dft(raw_buf, sr, f_img)
        fund_flt, _ = measure_tone_dft(flt_buf, sr, f_out)
        img_flt, _ = measure_tone_dft(flt_buf, sr, f_img)

        img_suppression_db = db20(img_raw / max(img_flt, 1.0e-12))
        assert fund_raw > 1.2, f"Expected ~1.6 V fundamental at {f_clk} Hz, got {fund_raw}"
        assert img_suppression_db > 12.0, f"LPF did not suppress ZOH image at {f_clk} Hz"

        clock_results.append(
            {
                "f_clk_hz": f_clk,
                "pitched_fundamental_hz": round(f_out, 2),
                "first_zoh_image_hz": round(f_img, 2),
                "raw_fund_v": round(fund_raw, 4),
                "raw_image_v": round(img_raw, 4),
                "lpf_fund_v": round(fund_flt, 4),
                "lpf_image_v": round(img_flt, 4),
                "image_suppression_db": round(img_suppression_db, 2),
            }
        )

    return {"clock_sweep": clock_results}


def run_voice_card_lpf_bench() -> Dict:
    """Verify 3-pole voice-card reconstruction LPF step-size convergence & per-card responses."""
    # 1. Step-size convergence (2x / 4x / 8x) on Snare card LPF (fc = 6000 Hz)
    conv_gains = {}
    for os_fac in [2, 4, 8]:
        sr = HOST_RATE * os_fac
        h = 1.0 / sr
        lpf = DmxVoiceCardLpf(fc_hz=6000.0)
        n_warm = int(0.010 * sr)
        n_meas = int(0.010 * sr)
        buf = []
        for i in range(n_warm + n_meas):
            x = 1.0 * math.sin(TAU * 2000.0 * i * h)
            y = lpf.step(x, h)
            if i >= n_warm:
                buf.append(y)
        amp, _ = measure_tone_dft(buf, sr, 2000.0)
        conv_gains[f"{os_fac}x"] = round(db20(amp / 1.0), 5)

    delta_2x_4x = abs(conv_gains["2x"] - conv_gains["4x"])
    delta_4x_8x = abs(conv_gains["4x"] - conv_gains["8x"])
    assert delta_4x_8x < 0.1, f"Voice-card LPF convergence failed: {delta_4x_8x} dB"

    # 2. Per-card frequency response at 4x oversampling
    sr = HOST_RATE * 4.0
    h = 1.0 / sr
    cards = [
        ("Bass", 2200.0),
        ("Tom", 3800.0),
        ("Snare", 6000.0),
        ("HiHat", 9500.0),
    ]
    card_responses = []
    max_iters = 0
    total_retries = 0
    total_failures = 0
    for name, fc in cards:
        probes = {"passband_300hz": 300.0, "at_fc": fc, "clock_25khz": 25000.0}
        meas = {}
        for label, f_probe in probes.items():
            lpf = DmxVoiceCardLpf(fc_hz=fc)
            n_warm = int(0.008 * sr)
            n_meas = int(0.010 * sr)
            buf = []
            for i in range(n_warm + n_meas):
                x = 1.0 * math.sin(TAU * f_probe * i * h)
                y = lpf.step(x, h)
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, sr, f_probe)
            meas[label + "_db"] = round(db20(amp), 3)
            max_iters = max(max_iters, lpf.stats.max_iters)
            total_retries += lpf.stats.half_step_retries
            total_failures += lpf.stats.failures
        assert meas["passband_300hz_db"] > -0.5
        assert meas["clock_25khz_db"] < -18.0
        card_responses.append({"card": name, "fc_hz": fc, **meas})

    assert total_failures == 0
    return {
        "convergence_2khz_db": conv_gains,
        "delta_2x_4x_db": round(delta_2x_4x, 5),
        "delta_4x_8x_db": round(delta_4x_8x, 5),
        "card_responses": card_responses,
        "max_newton_iters": max_iters,
        "retries": total_retries,
        "failures": total_failures,
    }


def run_vca_dynamics_and_choke_bench() -> Dict:
    """Verify Soft/Med/Loud 3-level scaling and Hi-Hat RC decay + transistor choke."""
    sr = HOST_RATE * 4.0
    h = 1.0 / sr

    # 1. 3-level Soft / Med / Loud VCA output levels (1 kHz 1.0 Vpk input)
    dyn_levels = []
    for label in ["Soft", "Med", "Loud"]:
        g = DYNAMICS_GAINS[label]
        v_out = dmx_ota_vca(1.0, g)
        dyn_levels.append(
            {
                "level": label,
                "ctrl_gain": round(g, 5),
                "vca_out_v": round(v_out, 5),
                "rel_to_loud_db": round(db20(v_out / dmx_ota_vca(1.0, 1.0)), 2),
            }
        )
    assert dyn_levels[0]["vca_out_v"] < dyn_levels[1]["vca_out_v"] < dyn_levels[2]["vca_out_v"]

    # 2. Hi-Hat RC decay envelopes (Closed 22 ms, Accent 42 ms, Open 390 ms)
    hh_decays = []
    for mode, r_ohm in [("Closed", 22.0e3), ("Accent", 42.0e3), ("Open", 390.0e3)]:
        env = DmxRcChokeEnv(c_farad=1.0e-6, r_decay_ohm=r_ohm)
        env.trigger(1.0)
        tau = 1.0e-6 * r_ohm
        idx_tau = int(round(tau * sr))
        v_at_tau = 0.0
        for i in range(1, idx_tau + 1):
            v_at_tau = env.step(h)
        err = abs(v_at_tau - math.exp(-1.0))
        assert err < 1.0e-3
        hh_decays.append(
            {
                "mode": mode,
                "tau_ms": round(tau * 1.0e3, 2),
                "v_at_1tau": round(v_at_tau, 5),
                "exact_1_over_e": round(math.exp(-1.0), 5),
                "error": round(err, 7),
            }
        )

    # 3. Open Hi-Hat choked at t = 50 ms (R_choke = 2.2 kOhm, tau_choke = 2.2 ms)
    env_open = DmxRcChokeEnv(c_farad=1.0e-6, r_decay_ohm=390.0e3, r_choke_ohm=2.2e3)
    env_open.trigger(1.0)
    idx_choke = int(round(0.050 * sr))
    idx_after_10ms = int(round(0.060 * sr))
    v_pre_choke = 0.0
    v_post_choke_10ms = 0.0
    for i in range(1, idx_after_10ms + 1):
        if i == idx_choke:
            v_pre_choke = env_open.v
            env_open.choke()
        v = env_open.step(h)
        if i == idx_after_10ms:
            v_post_choke_10ms = v
    choke_drop_db = db20(v_pre_choke / max(v_post_choke_10ms, 1.0e-12))
    assert choke_drop_db > 35.0, f"Hi-Hat choke drop too small: {choke_drop_db} dB"

    return {
        "dynamics_3_level": dyn_levels,
        "hihat_rc_decays": hh_decays,
        "hihat_choke_at_50ms": {
            "v_before_choke": round(v_pre_choke, 5),
            "v_10ms_after_choke": round(v_post_choke_10ms, 6),
            "attenuation_10ms_db": round(choke_drop_db, 2),
        },
    }


def main() -> int:
    results = {
        "instrument": "Oberheim DMX (1981)",
        "revision": "rev1",
        "boundary_volts_per_retake_unit": NOMINAL_AUDIO_VOLTS,
        "am6070_dac": run_am6070_dac_bench(),
        "variable_clock_zoh": run_variable_clock_zoh_bench(),
        "voice_card_lpf": run_voice_card_lpf_bench(),
        "vca_dynamics_and_choke": run_vca_dynamics_and_choke_bench(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
