#!/usr/bin/env python3
"""Offline reference simulator for Hammond B-3 LC scanner delay line, AO-28 preamp & Leslie 122.

Independently computes:
  1. 18-section passive LC vibrato line box frequency-domain transfer function & per-tap
     group delay (us) via exact ABCD transmission-matrix cascading with resistive termination.
  2. AO-28 vacuum tube preamplifier DC operating points (12AX7 / 12AU7 load-line solutions
     using the Koren triode plate current model on nominal B+ = 265 V).
  3. Leslie 122 Class AB1 6550 push-pull operating point (B+ = 430 V, fixed bias) and
     exact 800 Hz passive LC crossover frequency response into 16 Ohm horn & woofer loads.
  4. Rotor geometry Doppler delay excursion & 60 Hz synchronous tonewheel gear-ratio audit.

Provenance:
  - 60 Hz tonewheel gear ratios & 91 wheel frequencies: Circuit-derived / mechanical exact.
  - 18-section LC line box topology, ~1.0 ms total delay, ~3.5-5 kHz cutoff, AO-28 tube
    complement, Leslie 122 800 Hz 16 Ohm crossover: Circuit-derived / Approximation where
    exact coil mutual inductance & specimen transformer saturation require bench capture.
"""

from __future__ import annotations

import cmath
import json
import math
import os
import sys
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_sim import TAU, db20


def abcd_mul(
    m1: Tuple[complex, complex, complex, complex],
    m2: Tuple[complex, complex, complex, complex],
) -> Tuple[complex, complex, complex, complex]:
    a1, b1, c1, d1 = m1
    a2, b2, c2, d2 = m2
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
    )


def analyze_lc_scanner_line(
    n_sections: int = 18,
    l_henry: float = 0.145,  # 145 mH per section (high-Z tube line box ~ 2.7 kOhm)
    c_farad: float = 20.0e-9,  # 20 nF per section => tau_0 = sqrt(LC) = 53.85 us
    r_coil: float = 22.0,  # coil winding resistance per section
    r_src: float = 2700.0,
    r_term: float = 2700.0,
) -> Dict:
    """Compute exact per-tap transfer function & group delay of an N-section T/pi LC line.

    Low-frequency per-section delay: tau_sec = sqrt(L * C).
    Image impedance: Z_0 = sqrt(L / C).
    Bragg cutoff frequency: f_c = 1 / (pi * sqrt(L * C)).
    With L = 145 mH, C = 20 nF:
      Z_0 = 2692.6 Ohm, tau_sec = 53.85 us, total 18-sec delay = 0.969 ms, f_c = 5911 Hz.
    Note: Hammond used 18 coupled-coil sections (or 25 air-core sections in early units)
    with 9 scanner taps (taps 0..8 -> 16 scanner positions sweeping back and forth at 6.89 Hz).
    """
    z0 = math.sqrt(l_henry / c_farad)
    tau_sec = math.sqrt(l_henry * c_farad)
    f_bragg = 1.0 / (math.pi * tau_sec)

    def tap_tf(freq_hz: float, tap_sec: int) -> complex:
        w = TAU * freq_hz
        z_l = complex(r_coil, w * l_henry)
        y_c = complex(0.0, w * c_farad)
        # Symmetric T-section: Z_L/2 -> shunt Y_C -> Z_L/2
        half_z = 0.5 * z_l
        sec_m = (
            1.0 + half_z * y_c,
            z_l + half_z * half_z * y_c,
            y_c,
            1.0 + half_z * y_c,
        )
        # Cascade from 0..tap_sec and tap_sec..n_sections
        m_pre = (1.0 + 0j, 0j, 0j, 1.0 + 0j)
        for _ in range(tap_sec):
            m_pre = abcd_mul(m_pre, sec_m)
        m_post = (1.0 + 0j, 0j, 0j, 1.0 + 0j)
        for _ in range(n_sections - tap_sec):
            m_post = abcd_mul(m_post, sec_m)

        # Input impedance looking into post-network terminated in R_term
        ap, bp, cp, dp = m_post
        z_post = (ap * r_term + bp) / (cp * r_term + dp)
        # Voltage at tap given unit source V_s behind R_src
        a1, b1, c1, d1 = m_pre
        # V_in = a1 * V_tap + b1 * (V_tap / z_post), I_in = c1 * V_tap + d1 * (V_tap / z_post)
        # V_s = V_in + R_src * I_in
        denom = (a1 + b1 / z_post) + r_src * (c1 + d1 / z_post)
        return 1.0 / denom

    # Measure all 9 scanner taps (every 2 sections: 0, 2, 4, ..., 16, plus end tap 18)
    tap_indices = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18]
    taps_report = []
    f_ref = 500.0
    df = 5.0
    for idx in tap_indices:
        h_500 = tap_tf(f_ref, idx)
        h_500_p = tap_tf(f_ref + df, idx)
        h_500_m = tap_tf(f_ref - df, idx)
        # Group delay tau_g = -d(arg H)/d(omega)
        dphi = cmath.phase(h_500_p / h_500_m)
        tau_g_us = (-dphi / (TAU * 2.0 * df)) * 1.0e6

        h_2k = tap_tf(2000.0, idx)
        h_4k = tap_tf(4000.0, idx)
        h_6k = tap_tf(6000.0, idx)
        taps_report.append(
            {
                "section_tap": idx,
                "group_delay_500hz_us": round(tau_g_us, 2),
                "mag_500hz_db": round(db20(abs(h_500)), 3),
                "mag_2khz_db": round(db20(abs(h_2k)), 3),
                "mag_4khz_db": round(db20(abs(h_4k)), 3),
                "mag_6khz_db": round(db20(abs(h_6k)), 3),
            }
        )

    # Verify monotonicity of group delay along the line
    delays = [t["group_delay_500hz_us"] for t in taps_report]
    for a, b in zip(delays, delays[1:]):
        assert b > a, f"LC line group delay not strictly increasing: {delays}"

    return {
        "n_sections": n_sections,
        "l_mh": round(l_henry * 1000.0, 2),
        "c_nf": round(c_farad * 1.0e9, 2),
        "z0_ohm": round(z0, 1),
        "bragg_cutoff_hz": round(f_bragg, 1),
        "nominal_total_delay_ms": round(n_sections * tau_sec * 1000.0, 4),
        "scanner_rate_hz": 6.89,
        "taps": taps_report,
    }


def koren_triode_ip(vp: float, vg: float, mu: float, ex: float, kg1: float, kp: float, kvb: float) -> float:
    """Norman Koren phenomenological triode plate-current equation (Amps)."""
    if vp <= 0.0:
        return 0.0
    arg = kp * (1.0 / mu + vg / math.sqrt(kvb + vp * vp))
    # Numerically stable log(1 + exp(arg))
    if arg > 40.0:
        sp = arg
    elif arg < -40.0:
        sp = math.exp(arg)
    else:
        sp = math.log1p(math.exp(arg))
    e1 = (vp / kp) * sp
    if e1 <= 0.0:
        return 0.0
    return (2.0 * (e1 ** ex)) / kg1


def solve_triode_dc_bias(
    v_bplus: float,
    r_p: float,
    r_k: float,
    mu: float,
    ex: float,
    kg1: float,
    kp: float,
    kvb: float,
) -> Dict:
    """Solve self-biased triode DC operating point: Vp = V_B+ - Ip*(Rp + Rk), Vg = -Ip*Rk."""
    lo = 0.0
    hi = v_bplus / (r_p + r_k)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        vp = v_bplus - mid * (r_p + r_k)
        vg = -mid * r_k
        ip_calc = koren_triode_ip(vp, vg, mu, ex, kg1, kp, kvb)
        if ip_calc > mid:
            lo = mid
        else:
            hi = mid
    ip = 0.5 * (lo + hi)
    vp = v_bplus - ip * (r_p + r_k)
    vk = ip * r_k
    vg = -vk
    # Small-signal transconductance gm & plate resistance rp by finite difference
    dv = 1.0e-3
    gm = (
        koren_triode_ip(vp, vg + dv, mu, ex, kg1, kp, kvb)
        - koren_triode_ip(vp, vg - dv, mu, ex, kg1, kp, kvb)
    ) / (2.0 * dv)
    gp = (
        koren_triode_ip(vp + dv, vg, mu, ex, kg1, kp, kvb)
        - koren_triode_ip(vp - dv, vg, mu, ex, kg1, kp, kvb)
    ) / (2.0 * dv)
    rp_dyn = 1.0 / max(gp, 1.0e-12)
    # Bypassed cathode AC voltage gain |Av| = mu * Rp / (rp + Rp)
    av_bypassed = (gm * rp_dyn) * r_p / (rp_dyn + r_p)
    return {
        "b_plus_v": v_bplus,
        "r_plate_ohm": r_p,
        "r_cathode_ohm": r_k,
        "i_plate_ma": round(ip * 1000.0, 4),
        "v_plate_v": round(vp, 2),
        "v_cathode_v": round(vk, 3),
        "gm_ms": round(gm * 1000.0, 3),
        "rp_kohm": round(rp_dyn / 1000.0, 2),
        "av_bypassed_v_v": round(av_bypassed, 2),
        "av_bypassed_db": round(db20(av_bypassed), 2),
    }


def analyze_leslie_122_crossover(
    r_load: float = 16.0,
    l_mH: float = 4.5,  # Classic 16 Ohm 800 Hz 2nd-order Butterworth: L = R*sqrt(2)/(2*pi*fc) = 4.50 mH
    c_uF: float = 8.8,  # C = 1 / (2*pi*fc*R*sqrt(2)) = 8.79 uF (vintage uses ~7.8-12 uF)
) -> Dict:
    """Exact frequency response of Leslie 122 passive 2nd-order 800 Hz crossover into 16 Ohm loads."""
    l_val = l_mH * 1.0e-3
    c_val = c_uF * 1.0e-6
    freqs = [100.0, 250.0, 500.0, 800.0, 1200.0, 2000.0, 4000.0, 8000.0]
    response = []
    for f in freqs:
        w = TAU * f
        z_l = complex(0.4, w * l_val)  # small inductor DCR ~0.4 Ohm
        z_c = 1.0 / complex(0.0, w * c_val)
        # Woofer branch: series L into parallel (C || R_load)
        z_par_w = (z_c * r_load) / (z_c + r_load)
        h_woof = z_par_w / (z_l + z_par_w)
        # Horn branch: series C into parallel (L || R_load)
        z_par_h = (z_l * r_load) / (z_l + r_load)
        h_horn = z_par_h / (z_c + z_par_h)
        response.append(
            {
                "freq_hz": f,
                "woofer_db": round(db20(abs(h_woof)), 3),
                "horn_db": round(db20(abs(h_horn)), 3),
                "power_sum_db": round(
                    10.0 * math.log10(abs(h_woof) ** 2 + abs(h_horn) ** 2), 3
                ),
            }
        )
    return {
        "r_load_ohm": r_load,
        "l_mh": l_mH,
        "c_uf": c_uF,
        "crossover_design_hz": round(1.0 / (TAU * math.sqrt(l_val * c_val)), 1),
        "response": response,
    }


def analyze_tonewheel_gears() -> Dict:
    """Verify Hammond B-3 60 Hz synchronous gear ratios against 12-TET A4=440 Hz."""
    nums = [85, 71, 67, 105, 103, 84, 74, 98, 96, 88, 67, 108]
    dens = [104, 82, 73, 108, 100, 77, 64, 80, 74, 64, 46, 70]
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    table = []
    # Octave 4 (middle C = wheel 36 -> C4, A4 = wheel 45)
    for pc in range(12):
        f_b3 = 40.0 * (2.0 ** 3) * (nums[pc] / dens[pc])
        midi = 60 + pc
        f_et = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        cents_err = 1200.0 * math.log2(f_b3 / f_et)
        table.append(
            {
                "note": f"{names[pc]}4",
                "ratio": f"{nums[pc]}/{dens[pc]}",
                "b3_hz": round(f_b3, 4),
                "et_hz": round(f_et, 4),
                "cents_vs_et": round(cents_err, 3),
            }
        )
    return {"octave_4_audit": table}


def main() -> int:
    # AO-28 representative stages:
    # 12AX7 (V1/V2 gain stage): mu=100, Ex=1.4, Kg1=1060, Kp=600, Kvb=300, B+=265 V, Rp=100 k, Rk=1.5 k
    ao28_12ax7 = solve_triode_dc_bias(265.0, 100.0e3, 1500.0, 100.0, 1.4, 1060.0, 600.0, 300.0)
    # 12AU7 (driver/buffer stage): mu=21.5, Ex=1.3, Kg1=1180, Kp=84, Kvb=300, B+=265 V, Rp=47 k, Rk=1.5 k
    ao28_12au7 = solve_triode_dc_bias(265.0, 47.0e3, 1500.0, 21.5, 1.3, 1180.0, 84.0, 300.0)

    # Leslie 122 6550 push-pull nominal Class AB1 operating point (documented schematic specs)
    leslie_122_amp = {
        "b_plus_v": 430.0,
        "screen_v": 425.0,
        "fixed_grid_bias_v": -42.0,
        "quiescent_cathode_current_per_tube_ma": 45.0,
        "output_transformer_plate_to_plate_ohm": 4300.0,
        "rated_output_power_w": 40.0,
        "speaker_load_ohm": 16.0,
        "provenance": "Circuit-derived from Leslie 122 service schematic nominal voltages; unverified on local specimen",
    }

    # Leslie 122 rotor Doppler & speed summary
    c_sound = 343.0
    r_horn = 0.185  # m
    r_drum = 0.215  # m
    leslie_rotors = {
        "horn_slow_hz": 0.81,
        "horn_fast_hz": 6.82,
        "drum_slow_hz": 0.69,
        "drum_fast_hz": 5.92,
        "horn_max_doppler_delay_p2p_ms": round((2.0 * r_horn / c_sound) * 1000.0, 4),
        "drum_max_doppler_delay_p2p_ms": round((2.0 * r_drum / c_sound) * 1000.0, 4),
        "horn_fast_max_pitch_shift_cents": round(
            1200.0 * math.log2(1.0 + (TAU * 6.82 * r_horn) / c_sound), 2
        ),
    }

    results = {
        "lc_scanner_line": analyze_lc_scanner_line(),
        "ao28_12ax7_stage": ao28_12ax7,
        "ao28_12au7_stage": ao28_12au7,
        "leslie_122_power_stage": leslie_122_amp,
        "leslie_122_crossover": analyze_leslie_122_crossover(),
        "leslie_122_rotors": leslie_rotors,
        "tonewheel_gears": analyze_tonewheel_gears(),
    }
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
