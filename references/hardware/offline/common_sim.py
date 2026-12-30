#!/usr/bin/env python3
"""Shared offline circuit/DSP numerical utilities for Retake hardware references.

Uses only the Python standard library so every verification script runs
deterministically without third-party dependencies.
"""

from __future__ import annotations

import math
from typing import Callable, List, Sequence, Tuple

TAU = 2.0 * math.pi
VT_300K = 0.02585199  # Thermal voltage kT/q at 300 K (26.85 C) in volts
HOST_RATE = 48000.0


def solve_linear(a: List[List[float]], b: List[float]) -> List[float] | None:
    """Solve A x = b via Gaussian elimination with partial pivoting."""
    n = len(b)
    aug = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = col
        best = abs(aug[col][col])
        for r in range(col + 1, n):
            v = abs(aug[r][col])
            if v > best:
                best = v
                piv = r
        if best < 1.0e-18 or not math.isfinite(best):
            return None
        if piv != col:
            aug[col], aug[piv] = aug[piv], aug[col]
        diag = aug[col][col]
        for r in range(col + 1, n):
            factor = aug[r][col] / diag
            if factor == 0.0:
                continue
            for c in range(col, n + 1):
                aug[r][c] -= factor * aug[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = aug[r][n]
        for c in range(r + 1, n):
            s -= aug[r][c] * x[c]
        x[r] = s / aug[r][r]
        if not math.isfinite(x[r]):
            return None
    return x


class SolverStats:
    """Tracks Newton iteration counts, damping events, half-step retries, and failures."""

    def __init__(self) -> None:
        self.calls = 0
        self.total_iters = 0
        self.max_iters = 0
        self.damped_steps = 0
        self.half_step_retries = 0
        self.failures = 0


def damped_newton(
    x0: Sequence[float],
    eval_fn: Callable[[List[float]], Tuple[List[float], List[List[float]]]],
    v_scale: float = 1.0e-6,
    i_scale: float = 1.0e-9,
    is_current_eq: Sequence[bool] | None = None,
    max_iters: int = 8,
    stats: SolverStats | None = None,
) -> Tuple[List[float], bool, int]:
    """Damped Newton solver matching Section B of references/component-modelling.md.

    - Separate voltage/current residual scaling
    - Up to `max_iters` (default 8) iterations with backtracking damping when residual grows
    - Returns (solution, converged, iterations_used)
    """
    n = len(x0)
    x = list(x0)
    if is_current_eq is None:
        scales = [i_scale] * n
    else:
        scales = [i_scale if flag else v_scale for flag in is_current_eq]

    def norm_res(res: Sequence[float]) -> float:
        return max(abs(res[k]) / scales[k] for k in range(n))

    if stats is not None:
        stats.calls += 1

    res, jac = eval_fn(x)
    cur_err = norm_res(res)
    if cur_err <= 1.0:
        return x, True, 0

    for it in range(1, max_iters + 1):
        rhs = [-r for r in res]
        dx = solve_linear(jac, rhs)
        if dx is None:
            if stats is not None:
                stats.total_iters += it
                stats.max_iters = max(stats.max_iters, it)
            return x, False, it

        alpha = 1.0
        accepted = False
        for _ in range(6):
            cand = [x[k] + alpha * dx[k] for k in range(n)]
            if not all(math.isfinite(v) for v in cand):
                alpha *= 0.5
                continue
            cand_res, cand_jac = eval_fn(cand)
            cand_err = norm_res(cand_res)
            if cand_err < cur_err or cand_err <= 1.0:
                x = cand
                res = cand_res
                jac = cand_jac
                cur_err = cand_err
                accepted = True
                if alpha < 1.0 and stats is not None:
                    stats.damped_steps += 1
                break
            alpha *= 0.5

        if not accepted:
            if stats is not None:
                stats.total_iters += it
                stats.max_iters = max(stats.max_iters, it)
            return x, False, it

        if cur_err <= 1.0:
            if stats is not None:
                stats.total_iters += it
                stats.max_iters = max(stats.max_iters, it)
            return x, True, it

    if stats is not None:
        stats.total_iters += max_iters
        stats.max_iters = max(stats.max_iters, max_iters)
    return x, cur_err <= 1.0, max_iters


class TrapCap:
    """Trapezoidal companion model for a linear capacitor C.

    i[n] = (2*C/h) * (v[n] - v[n-1]) - i[n-1]
         = g_eq * v[n] - i_hist
    where g_eq = 2*C/h and i_hist = g_eq * v[n-1] + i[n-1].
    """

    def __init__(self, c_farads: float, v_init: float = 0.0) -> None:
        self.c = c_farads
        self.v_prev = v_init
        self.i_prev = 0.0

    def clone(self) -> "TrapCap":
        cp = TrapCap(self.c, self.v_prev)
        cp.i_prev = self.i_prev
        return cp

    def companion(self, h: float) -> Tuple[float, float]:
        g_eq = 2.0 * self.c / h
        i_hist = g_eq * self.v_prev + self.i_prev
        return g_eq, i_hist

    def current(self, v_now: float, h: float) -> float:
        g_eq, i_hist = self.companion(h)
        return g_eq * v_now - i_hist

    def commit(self, v_now: float, h: float) -> None:
        i_now = self.current(v_now, h)
        self.v_prev = v_now
        self.i_prev = i_now


def measure_tone_dft(
    samples: Sequence[float], sample_rate: float, freq_hz: float
) -> Tuple[float, float]:
    """Single-frequency Hann-windowed DFT returning (peak_amplitude, phase_rad)."""
    n = len(samples)
    re = 0.0
    im = 0.0
    w_sum = 0.0
    omega = TAU * freq_hz / sample_rate
    for i, x in enumerate(samples):
        w = 0.5 - 0.5 * math.cos(TAU * i / n)
        w_sum += w
        ang = omega * i
        re += x * w * math.cos(ang)
        im -= x * w * math.sin(ang)
    amp = 2.0 * math.hypot(re, im) / max(w_sum, 1.0e-15)
    phase = math.atan2(im, re)
    return amp, phase


def measure_harmonics_db(
    samples: Sequence[float],
    sample_rate: float,
    f0_hz: float,
    max_harmonic: int = 5,
) -> dict:
    """Measure fundamental and harmonics H1..H_max (peak volts & dBc relative to H1)."""
    amps: List[float] = []
    for k in range(1, max_harmonic + 1):
        fk = k * f0_hz
        if fk >= 0.49 * sample_rate:
            amps.append(0.0)
        else:
            a, _ = measure_tone_dft(samples, sample_rate, fk)
            amps.append(a)
    h1 = max(amps[0], 1.0e-15)
    abs_dbv = [20.0 * math.log10(max(a, 1.0e-15)) for a in amps]
    rel_dbc = [20.0 * math.log10(max(a, 1.0e-15) / h1) for a in amps]
    thd_sq = sum(a * a for a in amps[1:])
    thd_pct = 100.0 * math.sqrt(thd_sq) / h1
    return {
        "amps": amps,
        "abs_dbv": abs_dbv,
        "rel_dbc": rel_dbc,
        "thd_pct": thd_pct,
    }


def db20(val: float) -> float:
    return 20.0 * math.log10(max(abs(val), 1.0e-15))
