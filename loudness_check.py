#!/usr/bin/env python3
"""loudness_check.py <video>: the render is as loud as the refs and never clips (ref lesson R58, phase A 2026-12-05).

Refs: integrated -15.9 LUFS [-20.1; -14.0] over 133 shorts; ours: assemble.py ends on loudnorm I=-14 TP=-1, so a render out
of TARGET +- TOL or with a true peak over PEAK_MAX means the master stage did not run or was bypassed. critic.py C7 reads the
same measure. Exit 0 ok, 1 out of the band (named), 2 could not measure.
"""
from __future__ import annotations

import re
import subprocess
import sys

TARGET, TOL, PEAK_MAX = -14.0, 1.0, -1.0  # LUFS, LU, dBTP (assemble.py loudnorm I=-14:TP=-1.0)


def measure(video: str) -> tuple[float, float] | None:
    """(integrated LUFS, true peak dBTP) by ffmpeg ebur128, None when ffmpeg prints no summary"""
    out = subprocess.run(["ffmpeg", "-nostdin", "-i", video, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                         check=False, capture_output=True, text=True).stderr
    i, pk = re.findall(r"I:\s+(-?[\d.]+) LUFS", out), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", out)
    return (float(i[-1]), float(pk[-1])) if i and pk else None


def problems(lufs: float, peak: float) -> list[str]:
    bad = [f"integrated {lufs:g} LUFS, want {TARGET:g} +- {TOL:g}"] if abs(lufs - TARGET) > TOL else []
    return bad + ([f"true peak {peak:g} dBTP > {PEAK_MAX:g}"] if peak > PEAK_MAX else [])


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    m = measure(argv[0])
    if m is None:
        print(f"loudness_check: no ebur128 summary for {argv[0]}", file=sys.stderr)
        return 2
    bad = problems(*m)
    print(f"loudness_check: {m[0]:g} LUFS, peak {m[1]:g} dBTP: " + ("; ".join(bad) if bad else "OK"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
