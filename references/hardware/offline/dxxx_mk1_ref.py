#!/usr/bin/env python3
"""Offline integer reference & 32-algorithm vector generator for Yamaha DX7 Mk1 (YM21280 OPS).

Aligned with `references/hardware/dxxx/mk1/arithmetic.md` and `@dxxx` (`dxxx_ops.blood`):
  - Master clock: 9.4265 MHz crystal / 2 = 4.71325 MHz OPS clock; 96 slots/sample (16 voices x 6 ops)
    => native sample rate = 9,426,500 / 192 = 49,096.354166... Hz
  - Option A (Ken Shirriff die-level YM21280 OPS bit widths):
      * 12-bit phase (bits 11:10 = quadrant, bits 9:0 = 1024-entry quarter-wave index)
      * 1024-entry 14-bit unsigned log-sine ROM (Q4.10):
            LOGSIN[i] = round(-log2(sin((i + 0.5) * pi / 2048)) * 1024)
      * 12-bit unsigned attenuation (Q4.8 -> shifted left by 2 to Q4.10) + saturating 14-bit log sum
      * 1024-entry exponential fractional ROM (10-bit frac -> 10-bit residual + leading 1024):
            EXP_FRAC[f] = round((2^(1 - (f + 1) / 1024) - 1) * 1024)
            mant_13 = (1024 + EXP_FRAC[f]) << 2   # [4096..8188]
            mag_13  = 0 if int_part >= 13 else (mant_13 >> int_part)
            out_14  = -mag_13 if sign_neg else mag_13   # signed 14-bit [-8188..+8188]
      * 2-stage feedback shift register: (fb1 + fb2) >> (9 - fb) for fb in 1..7 (0 when fb == 0)
      * Slot-ordered execution OP6 (5) down to OP1 (0) across all 32 DX7 algorithms
      * BA9221 12-bit two's-complement DAC word + 2-bit SF gain-scaling exponent
        (factors 1, 2, 4, 8 -> shifts 0..3 -> 14-bit pseudo-floating-point output).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from typing import Dict, List, Tuple

MASTER_XTAL_HZ = 9426500.0
OPS_CLOCK_HZ = MASTER_XTAL_HZ / 2.0  # 4,713,250 Hz
CYCLES_PER_SAMPLE = 96  # 16 voices * 6 operators
NATIVE_SAMPLE_RATE_HZ = MASTER_XTAL_HZ / 192.0  # 49096.354166... Hz

# 1024-entry quarter-wave 14-bit unsigned log-sine table (Q4.10)
LOGSIN_TABLE: List[int] = [
    int(round(-math.log2(math.sin((i + 0.5) * math.pi / 2048.0)) * 1024.0))
    for i in range(1024)
]

# 1024-entry 10-bit exponential residual table (leading 1024 implicit -> 11-bit [1024..2047])
EXP_FRAC_TABLE: List[int] = [
    int(round(((2.0 ** (1.0 - (f + 1) / 1024.0)) - 1.0) * 1024.0))
    for f in range(1024)
]


def ops_eval_operator(phase_12: int, atten_12: int) -> Tuple[int, Dict[str, int]]:
    """Evaluate one YM21280 OPS operator step in pure integer arithmetic."""
    p = phase_12 & 0xFFF
    quadrant = (p >> 10) & 0x3
    idx_10 = p & 0x3FF
    if quadrant & 1:
        idx_10 = 1023 - idx_10
    sign_neg = (quadrant >> 1) & 1

    logsin_14 = LOGSIN_TABLE[idx_10]
    atten_q410 = (atten_12 & 0xFFF) << 2
    log_sum = min(0x3FFF, logsin_14 + atten_q410)

    int_part = log_sum >> 10
    frac_part = log_sum & 0x3FF

    mant_11 = 1024 + EXP_FRAC_TABLE[frac_part]
    mant_13 = mant_11 << 2  # range [4096..8188]
    mag = 0 if int_part >= 13 else (mant_13 >> int_part)
    out = -mag if sign_neg else mag
    return out, {
        "phase_12": p,
        "quadrant": quadrant,
        "idx_10": idx_10,
        "sign_neg": sign_neg,
        "logsin_14": logsin_14,
        "log_sum_14": log_sum,
        "exp_int": int_part,
        "exp_frac": frac_part,
        "mant_11": mant_11,
        "mag_13": mag,
        "out_14": out,
    }


def feedback_mod_phase(fb1: int, fb2: int, fb_level: int) -> int:
    """Two-stage feedback shift register: (fb1 + fb2) >> (9 - fb) for fb in 1..7."""
    if fb_level <= 0:
        return 0
    fb_c = min(7, fb_level)
    return (fb1 + fb2) >> (9 - fb_c)


def mod_out_to_phase(op_out_14: int) -> int:
    """Convert 14-bit signed modulator output to 12-bit phase modulation delta (>> 1)."""
    return op_out_14 >> 1


O1, O2, O3, O4, O5, O6 = 1, 2, 4, 8, 16, 32
DX7_ALGORITHMS: List[Tuple[int, int, int, List[int]]] = [
    (O1 | O3, 5, 5, [O2, 0, O4, O5, O6, 0]),  # Alg 1
    (O1 | O3, 1, 1, [O2, 0, O4, O5, O6, 0]),  # Alg 2
    (O1 | O4, 5, 5, [O2, O3, 0, O5, O6, 0]),  # Alg 3
    (O1 | O4, 5, 3, [O2, O3, 0, O5, O6, 0]),  # Alg 4 (3-op feedback loop OP4 -> OP6)
    (O1 | O3 | O5, 5, 5, [O2, 0, O4, 0, O6, 0]),  # Alg 5
    (O1 | O3 | O5, 5, 4, [O2, 0, O4, 0, O6, 0]),  # Alg 6 (2-op feedback loop OP5 -> OP6)
    (O1 | O3, 5, 5, [O2, 0, O4 | O5, 0, O6, 0]),  # Alg 7
    (O1 | O3, 3, 3, [O2, 0, O4 | O5, 0, O6, 0]),  # Alg 8
    (O1 | O3, 1, 1, [O2, 0, O4 | O5, 0, O6, 0]),  # Alg 9
    (O1 | O4, 2, 2, [O2, O3, 0, O5 | O6, 0, 0]),  # Alg 10
    (O1 | O4, 5, 5, [O2, O3, 0, O5 | O6, 0, 0]),  # Alg 11
    (O1 | O3, 1, 1, [O2, 0, O4 | O5 | O6, 0, 0, 0]),  # Alg 12
    (O1 | O3, 5, 5, [O2, 0, O4 | O5 | O6, 0, 0, 0]),  # Alg 13
    (O1 | O3, 5, 5, [O2, 0, O4, O5 | O6, 0, 0]),  # Alg 14
    (O1 | O3, 1, 1, [O2, 0, O4, O5 | O6, 0, 0]),  # Alg 15
    (O1, 5, 5, [O2 | O3 | O5, 0, O4, 0, O6, 0]),  # Alg 16
    (O1, 1, 1, [O2 | O3 | O5, 0, O4, 0, O6, 0]),  # Alg 17
    (O1, 2, 2, [O2 | O3 | O4, 0, 0, O5, O6, 0]),  # Alg 18
    (O1 | O4 | O5, 5, 5, [O2, O3, 0, O6, O6, 0]),  # Alg 19
    (O1 | O2 | O4, 2, 2, [O3, O3, 0, O5 | O6, 0, 0]),  # Alg 20
    (O1 | O2 | O4 | O5, 2, 2, [O3, O3, 0, O6, O6, 0]),  # Alg 21
    (O1 | O3 | O4 | O5, 5, 5, [O2, 0, O6, O6, O6, 0]),  # Alg 22
    (O1 | O2 | O4 | O5, 5, 5, [0, O3, 0, O6, O6, 0]),  # Alg 23
    (O1 | O2 | O3 | O4 | O5, 5, 5, [0, 0, O6, O6, O6, 0]),  # Alg 24
    (O1 | O2 | O3 | O4 | O5, 5, 5, [0, 0, 0, O6, O6, 0]),  # Alg 25
    (O1 | O2 | O4, 5, 5, [0, O3, 0, O5 | O6, 0, 0]),  # Alg 26
    (O1 | O2 | O4, 2, 2, [0, O3, 0, O5 | O6, 0, 0]),  # Alg 27
    (O1 | O3 | O6, 4, 4, [O2, 0, O4, O5, 0, 0]),  # Alg 28
    (O1 | O2 | O3 | O5, 5, 5, [0, 0, O4, 0, O6, 0]),  # Alg 29
    (O1 | O2 | O3 | O6, 4, 4, [0, 0, O4, O5, 0, 0]),  # Alg 30
    (O1 | O2 | O3 | O4 | O5, 5, 5, [0, 0, 0, 0, O6, 0]),  # Alg 31
    (O1 | O2 | O3 | O4 | O5 | O6, 5, 5, [0, 0, 0, 0, 0, 0]),  # Alg 32
]


def ba9221_encode(voice_sum: int) -> Tuple[int, int]:
    """Encode signed OPS accumulator into BA9221 12-bit signed word + 2-bit SF exponent.

    BA9221 12-bit two's-complement DAC [-2048..+2047] with 2-bit SF gain-scaling
    exponent (factors 1, 2, 4, 8 -> right shifts 0, 1, 2, 3 -> 14-bit pseudo-FP range
    [-16384..+16376]). Values outside 14-bit signed saturate at +/-2047 with sf_exp=3.
    """
    clamped = max(-16384, min(16383, voice_sum))
    sf_exp = 0
    val = clamped
    while (val < -2048 or val > 2047) and sf_exp < 3:
        val >>= 1
        sf_exp += 1
    val = max(-2048, min(2047, val))
    return val, sf_exp


def run_algorithm_vector(
    alg_idx: int,
    fb_level: int = 5,
    n_samples: int = 8,
    phase_incs: List[int] | None = None,
    attens: List[int] | None = None,
) -> Dict:
    if phase_incs is None:
        phase_incs = [97, 131, 173, 211, 257, 307]
    if attens is None:
        attens = [0, 128, 64, 192, 96, 160]

    carrier_mask, fb_dest, fb_src, mod_masks = DX7_ALGORITHMS[alg_idx]
    phases = [0] * 6
    fb1 = 0
    fb2 = 0
    cycle_traces = []
    carrier_outs = []

    for s in range(n_samples):
        op_outs = [0] * 6
        car_sum = 0
        for op in range(5, -1, -1):
            phases[op] = (phases[op] + phase_incs[op]) & 0xFFF
            mod_delta = 0
            mm = mod_masks[op]
            if mm:
                for src in range(op + 1, 6):
                    if mm & (1 << src):
                        mod_delta += mod_out_to_phase(op_outs[src])
            if op == fb_dest and fb_level > 0:
                mod_delta += feedback_mod_phase(fb1, fb2, fb_level)
            eff_phase = (phases[op] + mod_delta) & 0xFFF
            val, _ = ops_eval_operator(eff_phase, attens[op])
            op_outs[op] = val
            if carrier_mask & (1 << op):
                car_sum += val

        fb2 = fb1
        fb1 = op_outs[fb_src]
        dac_word, sf_exp = ba9221_encode(car_sum)
        carrier_outs.append(car_sum)
        if s < 2:
            cycle_traces.append(
                {
                    "sample": s,
                    "op_outs_op1_to_op6": op_outs[:],
                    "carrier_sum": car_sum,
                    "dac_word_12": dac_word,
                    "sf_exp_2bit": sf_exp,
                    "fb1_next": fb1,
                    "fb2_next": fb2,
                }
            )

    return {
        "algorithm_1based": alg_idx + 1,
        "carrier_mask": carrier_mask,
        "fb_dest_op": fb_dest + 1,
        "fb_src_op": fb_src + 1,
        "fb_level": fb_level,
        "first_two_cycles": cycle_traces,
        "carrier_sums_8": carrier_outs,
    }


def main() -> int:
    boundary_phases = [0, 1, 512, 1023, 1024, 1025, 2047, 2048, 2049, 3071, 3072, 4095]
    single_op_boundary = [ops_eval_operator(p, 0)[1] for p in boundary_phases]

    for k in range(1024):
        q0, _ = ops_eval_operator(k, 0)
        q1, _ = ops_eval_operator(2047 - k, 0)
        q2, _ = ops_eval_operator(2048 + k, 0)
        q3, _ = ops_eval_operator(4095 - k, 0)
        assert q0 == q1 and q2 == -q0 and q3 == -q0

    atten_sweep = []
    for att in [0, 64, 128, 256, 512, 1024, 2048, 3072, 3328, 4095]:
        out, info = ops_eval_operator(1023, att)
        atten_sweep.append(
            {
                "atten_12": att,
                "expected_db": round(-att * (6.0205999 / 256.0), 3),
                "out_14": out,
                "exp_int": info["exp_int"],
                "exp_frac": info["exp_frac"],
            }
        )

    fb_sweep = {
        f"fb_{fb}": run_algorithm_vector(0, fb_level=fb, n_samples=16)["carrier_sums_8"][:8]
        for fb in range(8)
    }

    # BA9221 boundary transition vectors (near zero & SF scaling thresholds +/-2047, +/-4095, +/-8191)
    ba9221_vectors = []
    for sample_val in [-16384, -8192, -4096, -2049, -2048, -1, 0, 1, 2047, 2048, 4095, 4096, 8191, 8192, 16383]:
        w12, sf = ba9221_encode(sample_val)
        ba9221_vectors.append(
            {
                "in_sum": sample_val,
                "dac_word_12": w12,
                "sf_exp_2bit": sf,
                "scale_factor": 1 << sf,
                "reconstructed": w12 << sf,
            }
        )

    all_32 = [run_algorithm_vector(a, fb_level=5, n_samples=8) for a in range(32)]
    assert all_32[3]["carrier_sums_8"] != all_32[2]["carrier_sums_8"]
    assert all_32[5]["carrier_sums_8"] != all_32[4]["carrier_sums_8"]

    payload = {
        "convention": "Option A (Ken Shirriff YM21280 die-level 12-bit phase, 1024-entry 14-bit log-sin, 1024-entry exp)",
        "timing": {
            "master_xtal_hz": MASTER_XTAL_HZ,
            "ops_clock_hz": OPS_CLOCK_HZ,
            "cycles_per_sample": CYCLES_PER_SAMPLE,
            "native_sample_rate_hz": round(NATIVE_SAMPLE_RATE_HZ, 6),
        },
        "table_checksums": {
            "logsin_1024_sha256": hashlib.sha256(json.dumps(LOGSIN_TABLE).encode()).hexdigest()[:16],
            "exp_frac_1024_sha256": hashlib.sha256(json.dumps(EXP_FRAC_TABLE).encode()).hexdigest()[:16],
        },
        "single_op_boundary_vectors": single_op_boundary,
        "attenuation_sweep_at_peak": atten_sweep,
        "ba9221_dac_vectors": ba9221_vectors,
        "feedback_0_to_7_alg1": fb_sweep,
        "all_32_algorithms": all_32,
    }

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dxxx_mk1_vectors.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")

    summary = {
        "convention": payload["convention"],
        "timing": payload["timing"],
        "table_checksums": payload["table_checksums"],
        "vectors_file": "references/hardware/offline/dxxx_mk1_vectors.json",
        "single_op_peak_phase_1023": single_op_boundary[3],
        "single_op_neg_peak_phase_3071": single_op_boundary[9],
        "attenuation_256_minus6db": atten_sweep[3],
        "alg1_sample0_1": all_32[0]["first_two_cycles"],
        "alg4_3op_fb_sample0_1": all_32[3]["first_two_cycles"],
        "alg5_epiano_sample0_1": all_32[4]["first_two_cycles"],
        "alg6_2op_fb_sample0_1": all_32[5]["first_two_cycles"],
        "alg32_6carriers_sample0_1": all_32[31]["first_two_cycles"],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
