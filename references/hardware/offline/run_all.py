#!/usr/bin/env python3
"""Master runner executing all 15 Retake offline hardware circuit/DSP reference scripts."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

SCRIPTS = [
    ("prophetx_filters_ref.py", "Prophet-5 Rev 3 (CEM3320) & Rev 2 (SSM2040)"),
    ("junox_bbd_ref.py", "Juno-60 MN3009 Clocked 2-Phase BBD Chorus"),
    ("moogx_ladder_ref.py", "Minimoog Model D Mixer + 4-Stage Ladder"),
    ("hammondx_b3_ref.py", "Hammond B-3 LC Scanner + AO-28 + Leslie 122"),
    ("dxxx_mk1_ref.py", "Yamaha DX7 Mk1 Integer OPS & 32-Algorithm Vectors"),
    ("tr808_ref.py", "Roland TR-808 Rhythm Composer (Rev 1)"),
    ("tr606_ref.py", "Roland TR-606 Drumatix (Rev 1, PCB 052H260)"),
    ("cr78_ref.py", "Roland CR-78 CompuRhythm (1978, VG-11 Voice Board)"),
    ("sdsv_ref.py", "Simmons SDS-V (1981) Analog Drum Synthesizer"),
    ("dr110_ref.py", "Boss DR-110 Dr. Rhythm Graphic (1983)"),
    ("kr55_ref.py", "Korg KR-55 (KLM-198) / MiniPops 7"),
    ("tr909_ref.py", "Roland TR-909 Rhythm Composer (Rev 1, 1983)"),
    ("linndrum_ref.py", "Linn Electronics LinnDrum (LM-2, 1982)"),
    ("dmx_ref.py", "Oberheim DMX (1981)"),
    ("drumtraks_ref.py", "Sequential Circuits Drumtraks (Model 400, 1984)"),
]


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    all_ok = True
    print("=== Retake Hardware Offline Reference Suite ===")
    for script, title in SCRIPTS:
        path = os.path.join(here, script)
        t0 = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, path], capture_output=True, text=True, check=False
        )
        dt = time.perf_counter() - t0
        if proc.returncode != 0:
            all_ok = False
            print(f"[FAIL] {script} ({dt:.2f}s): {proc.stderr.strip()}")
            continue
        data = json.loads(proc.stdout)
        print(f"[PASS] {script} ({dt:.2f}s) -- {title} (top-level keys: {list(data.keys())})")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
