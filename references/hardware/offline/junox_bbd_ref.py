#!/usr/bin/env python3
"""Offline reference simulator for Roland Juno-60 MN3009 clocked 2-phase BBD chorus.

Implements an explicit 256-stage MN3009 two-phase charge-transfer model:
  - Continuous clock phase integration inside every 48 kHz host sample
  - Exact two-phase (Phi1 / Phi2) bucket transfer across 256 stages => delay = N / (2 * f_clk) = 128 / f_clk
  - Band-limited (cubic Lagrange) input sampling at exact sub-sample clock edge instants
  - Anti-aliasing input LPF + output reconstruction LPF (2nd + 1st order ~10 kHz)
  - Optional finite charge-transfer efficiency (CTE) loss & bias-dependent soft clipping
  - Verifies fixed-clock delay accuracy (zero factor-of-2 error), full L/R modulation
    trajectories for Chorus I (0.513 Hz), II (0.863 Hz), I+II (9.75 Hz), wet spectra
    at clock extremes, and mono fold-down cancellation.

Provenance:
  - MN3009 stage count (256), two-phase delay law N/(2*f_clk), dual MN3009/MN3101
    stereo architecture: Circuit-derived from Panasonic MN3009 datasheet & Roland
    Juno-60 Service Notes (board OPH189).
  - Exact LFO rates (0.513 / 0.863 / 9.75 Hz) and delay bounds (1.66-5.35 ms):
    Measured equivalent from published Juno-60 chorus measurements; unverified on
    local bench hardware.
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import HOST_RATE, TAU, db20, measure_tone_dft


class BiquadLP:
    def __init__(self, fc_hz: float, q: float = 0.70710678, sr: float = HOST_RATE) -> None:
        w0 = TAU * fc_hz / sr
        cw = math.cos(w0)
        sw = math.sin(w0)
        alpha = sw / (2.0 * q)
        a0 = 1.0 + alpha
        self.b0 = ((1.0 - cw) * 0.5) / a0
        self.b1 = (1.0 - cw) / a0
        self.b2 = ((1.0 - cw) * 0.5) / a0
        self.a1 = (-2.0 * cw) / a0
        self.a2 = (1.0 - alpha) / a0
        self.z1 = 0.0
        self.z2 = 0.0

    def process(self, x: float) -> float:
        y = self.b0 * x + self.z1
        self.z1 = self.b1 * x - self.a1 * y + self.z2
        self.z2 = self.b2 * x - self.a2 * y
        return y


class OnePoleLP:
    def __init__(self, fc_hz: float, sr: float = HOST_RATE) -> None:
        self.c = 1.0 - math.exp(-TAU * fc_hz / sr)
        self.y = 0.0

    def process(self, x: float) -> float:
        self.y += self.c * (x - self.y)
        return self.y


class Mn3009ClockedBbd:
    """Explicit 256-stage MN3009 two-phase Bucket Brigade Device.

    Two-phase clock operation:
      - Each clock period T_clk = 1 / f_clk has two half-cycles (edges at rate 2 * f_clk):
        * Edge A (Phi1 rising): input sampled into stage 0; odd->even transfers (2k-1 -> 2k)
        * Edge B (Phi2 rising): even->odd transfers (2k -> 2k+1); stage 255 latches to output
      - After 256 half-cycles (= 128 full clock cycles), a charge packet reaches the output,
        so exact delay T_d = 256 / (2 * f_clk) = 128 / f_clk.
    """

    def __init__(
        self,
        stages: int = 256,
        cte_loss: float = 0.0,
        clean_mode: bool = True,
        sr: float = HOST_RATE,
    ) -> None:
        assert stages % 2 == 0 and stages >= 4
        self.stages = stages
        self.cte_loss = cte_loss  # per-transfer charge-smear fraction (0 in clean mode)
        self.clean_mode = clean_mode
        self.sr = sr
        self.buf = [0.0] * stages
        self.phase = 0.0  # counts half-cycles; integer crossing = one Phi1 or Phi2 edge
        self.toggle = 0  # 0 = Phi1, 1 = Phi2
        self.out_hold = 0.0
        self.in_hist = [0.0, 0.0, 0.0, 0.0]  # x[n-3], x[n-2], x[n-1], x[n]

    def _interp_input(self, frac: float) -> float:
        """Cubic Catmull-Rom interpolation between x[n-2] (frac=0) and x[n-1] (frac=1)."""
        x0, x1, x2, x3 = self.in_hist
        t = frac
        c0 = x1
        c1 = 0.5 * (x2 - x0)
        c2 = x0 - 2.5 * x1 + 2.0 * x2 - 0.5 * x3
        c3 = 0.5 * (x3 - x0) + 1.5 * (x1 - x2)
        return ((c3 * t + c2) * t + c1) * t + c0

    def _clock_edge(self, x_edge: float) -> None:
        eps = 0.0 if self.clean_mode else self.cte_loss
        if not self.clean_mode:
            # Bias-dependent soft BBD headroom saturation (~1.4 Vrms nominal)
            x_edge = 1.4 * math.tanh(x_edge / 1.4)
        b = self.buf
        n = self.stages
        if self.toggle == 0:
            # Phi1: odd -> even (from back to front) and sample input into stage 0
            for k in range(n - 2, 0, -2):
                b[k] = (1.0 - eps) * b[k - 1] + eps * b[k]
            b[0] = (1.0 - eps) * x_edge + eps * b[0]
            self.toggle = 1
        else:
            # Phi2: even -> odd (from back to front) and latch stage N-1 to output S&H
            for k in range(n - 1, 0, -2):
                b[k] = (1.0 - eps) * b[k - 1] + eps * b[k]
            self.out_hold = b[n - 1]
            self.toggle = 0

    def tick(self, x_now: float, f_clk_hz: float) -> float:
        """Advance one host sample (1/sr) with exact sub-sample edge integration."""
        self.in_hist[0] = self.in_hist[1]
        self.in_hist[1] = self.in_hist[2]
        self.in_hist[2] = self.in_hist[3]
        self.in_hist[3] = x_now

        # Two clock edges per clock cycle => edge rate = 2 * f_clk
        edges_per_sample = (2.0 * f_clk_hz) / self.sr
        p_start = self.phase
        p_end = p_start + edges_per_sample

        # Integrate output as time-weighted average of zero-order-held segments across sample
        acc = 0.0
        prev_u = 0.0
        edge_idx = math.floor(p_start) + 1
        while edge_idx <= p_end:
            u = (edge_idx - p_start) / edges_per_sample  # fractional time in [0, 1]
            acc += (u - prev_u) * self.out_hold
            x_edge = self._interp_input(u)
            self._clock_edge(x_edge)
            prev_u = u
            edge_idx += 1
        acc += (1.0 - prev_u) * self.out_hold
        self.phase = p_end - math.floor(p_end)
        return acc


def verify_fixed_clock_delays() -> List[Dict]:
    """Verify exact N/(2*f_clk) delay across 4 fixed clocks with zero factor-of-2 error."""
    results = []
    # Use a low-frequency 100 Hz sine so phase lag cleanly measures group delay
    # without ambiguity (100 Hz period = 10 ms; max delay = 5.12 ms).
    f_probe = 100.0
    for f_clk in [25000.0, 50000.0, 77108.0, 100000.0]:
        bbd = Mn3009ClockedBbd(stages=256, clean_mode=True)
        n_warm = 2400
        n_meas = 4800  # 10 exact cycles of 100 Hz
        ref_buf = []
        out_buf = []
        for i in range(n_warm + n_meas):
            x = math.sin(TAU * f_probe * i / HOST_RATE)
            y = bbd.tick(x, f_clk)
            if i >= n_warm:
                ref_buf.append(x)
                out_buf.append(y)
        amp_in, ph_in = measure_tone_dft(ref_buf, HOST_RATE, f_probe)
        amp_out, ph_out = measure_tone_dft(out_buf, HOST_RATE, f_probe)
        dphi = ph_in - ph_out
        while dphi < 0.0:
            dphi += TAU
        while dphi >= TAU:
            dphi -= TAU
        # Subtract 1.0 sample latency of cubic Catmull-Rom interpolation centered at x[n-2]..x[n-1]
        # (x[n-2] is 2 samples behind x[n], plus 0.5 sample ZOH average => ~1.5 samples = 0.03125 ms)
        meas_total_ms = (dphi / (TAU * f_probe)) * 1000.0
        interp_offset_ms = (1.5 / HOST_RATE) * 1000.0
        meas_bbd_ms = meas_total_ms - interp_offset_ms
        theo_ms = (256.0 / (2.0 * f_clk)) * 1000.0
        err_ms = abs(meas_bbd_ms - theo_ms)
        assert err_ms < 0.05, f"Fixed clock delay error too large at {f_clk} Hz: {err_ms} ms"
        results.append(
            {
                "f_clk_hz": f_clk,
                "theoretical_delay_ms": round(theo_ms, 4),
                "measured_bbd_delay_ms": round(meas_bbd_ms, 4),
                "error_ms": round(err_ms, 4),
                "gain_db_100hz": round(db20(amp_out / amp_in), 4),
            }
        )
    return results


def verify_frequency_response_at_extremes() -> Dict:
    """Measure BBD + anti-alias/reconstruction LPF magnitude at min & max Chorus I clocks."""
    # Chorus I bounds: 1.66 ms (f_clk = 77.11 kHz) to 5.35 ms (f_clk = 23.93 kHz)
    clocks = {
        "max_clock_77.1kHz_1.66ms": 128.0 / 0.00166,
        "mid_clock_36.5kHz_3.505ms": 128.0 / 0.003505,
        "min_clock_23.9kHz_5.35ms": 128.0 / 0.00535,
    }
    test_freqs = [200.0, 1000.0, 3000.0, 6000.0, 10000.0, 14000.0]
    out: Dict[str, Dict] = {}
    for label, f_clk in clocks.items():
        resp = {}
        for f_hz in test_freqs:
            pre = BiquadLP(10500.0, 0.70710678)
            bbd = Mn3009ClockedBbd(stages=256, cte_loss=0.0004, clean_mode=False)
            post2 = BiquadLP(10200.0, 0.70710678)
            post1 = OnePoleLP(10200.0)
            n_warm = 2400
            n_meas = 2400
            buf = []
            for i in range(n_warm + n_meas):
                x = 0.25 * math.sin(TAU * f_hz * i / HOST_RATE)
                y = post1.process(post2.process(bbd.tick(pre.process(x), f_clk)))
                if i >= n_warm:
                    buf.append(y)
            amp, _ = measure_tone_dft(buf, HOST_RATE, f_hz)
            resp[f"{int(f_hz)}Hz_db"] = round(db20(amp / 0.25), 3)
        out[label] = resp
    return out


def verify_modulation_modes() -> Dict:
    """Compute delay/clock trajectories and stereo correlation for Chorus I, II, I+II."""
    modes = {
        "chorus_I": {"rate_hz": 0.513, "min_ms": 1.66, "max_ms": 5.35, "sine_blend": 0.08, "wet": 0.62},
        "chorus_II": {"rate_hz": 0.863, "min_ms": 1.54, "max_ms": 5.15, "sine_blend": 0.10, "wet": 0.68},
        "chorus_I_II": {"rate_hz": 9.750, "min_ms": 2.75, "max_ms": 3.65, "sine_blend": 0.75, "wet": 0.66},
    }
    summary = {}
    for name, cfg in modes.items():
        center_ms = 0.5 * (cfg["min_ms"] + cfg["max_ms"])
        depth_ms = 0.5 * (cfg["max_ms"] - cfg["min_ms"])
        f_clk_min = 128.0 / (cfg["max_ms"] * 1.0e-3)
        f_clk_max = 128.0 / (cfg["min_ms"] * 1.0e-3)

        # Simulate 0.5 s of 440 Hz tone through anti-phase L/R MN3009 lines
        bbd_l = Mn3009ClockedBbd(stages=256, clean_mode=True)
        bbd_r = Mn3009ClockedBbd(stages=256, clean_mode=True)
        pre = BiquadLP(10500.0)
        post_l = BiquadLP(10200.0)
        post_r = BiquadLP(10200.0)
        n_tot = int(0.5 * HOST_RATE)
        sum_ll = 0.0
        sum_rr = 0.0
        sum_lr = 0.0
        sum_mono = 0.0
        phase = 0.0
        dry_g = 1.0 - 0.34 * cfg["wet"]
        wet_g = 0.88 * cfg["wet"]

        for i in range(n_tot):
            x = 0.3 * math.sin(TAU * 440.0 * i / HOST_RATE)
            phase = (phase + cfg["rate_hz"] / HOST_RATE) % 1.0
            tri = (4.0 * phase - 1.0) if phase < 0.5 else (3.0 - 4.0 * phase)
            sv = math.sin(TAU * (phase - 0.25))
            lfo = (1.0 - cfg["sine_blend"]) * tri + cfg["sine_blend"] * sv
            d_l_s = (center_ms + depth_ms * lfo) * 1.0e-3
            d_r_s = (center_ms - depth_ms * lfo) * 1.0e-3
            x_pre = pre.process(x)
            wl = post_l.process(bbd_l.tick(x_pre, 128.0 / d_l_s))
            wr = post_r.process(bbd_r.tick(x_pre, 128.0 / d_r_s))
            # Juno-60 sums dry + wet (wet inverted on one channel in some revisions; keep L/R anti-phase delay)
            yl = dry_g * x + wet_g * wl
            yr = dry_g * x + wet_g * wr
            if i >= 2400:
                sum_ll += yl * yl
                sum_rr += yr * yr
                sum_lr += yl * yr
                m = 0.5 * (yl + yr)
                sum_mono += m * m

        corr = sum_lr / max(math.sqrt(sum_ll * sum_rr), 1.0e-15)
        n_eff = n_tot - 2400
        rms_l = math.sqrt(sum_ll / n_eff)
        rms_mono = math.sqrt(sum_mono / n_eff)
        summary[name] = {
            "lfo_rate_hz": cfg["rate_hz"],
            "period_s": round(1.0 / cfg["rate_hz"], 4),
            "delay_min_ms": cfg["min_ms"],
            "delay_max_ms": cfg["max_ms"],
            "f_clk_min_hz": round(f_clk_min, 1),
            "f_clk_max_hz": round(f_clk_max, 1),
            "stereo_correlation_440hz": round(corr, 4),
            "mono_folddown_db_vs_L": round(db20(rms_mono / max(rms_l, 1.0e-15)), 3),
        }
    return summary


def main() -> int:
    results = {
        "fixed_clock_delay_verification": verify_fixed_clock_delays(),
        "frequency_response_at_clock_extremes": verify_frequency_response_at_extremes(),
        "modulation_modes": verify_modulation_modes(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
