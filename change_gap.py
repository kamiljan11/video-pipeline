"""change_gap.py <work dir>: no two big changes of the picture closer than the fastest cadence of the reference channels, read from
the plan (gfx_specs.json, edl.json) before any render. A camera came back to its card 0.05 s before the next card came in
(2026-12-19): two changes that close look like one jerk, and a measurement of the finished film sees them as one.

Big changes: a card coming in or going out (overlay at / at + dur) and a "cam": "grow" card's focus moves (the middle
of each move, as scene_fit.pace counts them). MIN_GAP = the refs' band p10 of change_major.interval_s.p50
(style/ref_bands.json, "all"): the fastest median cadence a ref creator uses. Exit 1 = a pair closer than that, named."""
from __future__ import annotations

import json
import sys
from itertools import pairwise
from pathlib import Path

import scene_fit  # FOCUS_MOVE: one number for the planner and this check

HERE = Path(__file__).resolve().parent

SWAP = 0.3  # s: one card out and the next in this close is one swap (plans overlap them by 0.05-0.2 s)


def min_gap(bands: Path = HERE / "style" / "ref_bands.json") -> float:
    return float(json.loads(bands.read_text())["bands"]["all"]["change_major.interval_s.p50"]["p10"])


def changes(specs: list[dict], overlays: list[dict]) -> list[tuple[float, str]]:
    by = {s.get("id"): s for s in specs}
    ev: list[tuple[float, str]] = []
    for o in overlays:
        sp = by.get(o.get("id"))
        if not sp or "dur" not in o: continue
        a, d = float(o["at"]), float(o["dur"])
        ev += [(a, f"{o['id']} in"), (a + d, f"{o['id']} out")]
        for t, _n, fd in sp.get("focus") or []:
            ev += [(a + t - scene_fit.FOCUS_MOVE / 2, f"{o['id']} focus in"), (a + t + fd - scene_fit.FOCUS_MOVE / 2, f"{o['id']} focus out")]
    ev.sort()
    merged: list[tuple[float, str]] = []
    for t, what in ev:
        edge = not what.endswith(("focus in", "focus out"))
        last_edge = bool(merged) and not merged[-1][1].endswith(("focus in", "focus out"))
        if merged and edge and last_edge and t - merged[-1][0] < SWAP: merged[-1] = (merged[-1][0], merged[-1][1] + " + " + what)
        else: merged.append((t, what))
    return merged


def too_close(ev: list[tuple[float, str]], gap: float) -> list[str]:
    return [f"{b[0] - a[0]:.2f} s between {a[1]} ({a[0]:.2f} s) and {b[1]} ({b[0]:.2f} s)"
            for a, b in pairwise(ev) if b[0] - a[0] < gap]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__); return 2
    w = Path(argv[0])
    try:
        specs = json.loads((w / "gfx_specs.json").read_text()); ovs = json.loads((w / "edl.json").read_text()).get("overlays", [])
    except (OSError, json.JSONDecodeError) as e:
        print(f"change_gap: cannot read the plan in {w}: {e}"); return 2
    gap = min_gap(); bad = too_close(changes(specs, ovs), gap)
    for b in bad: print(f"FAIL change_gap {b} (min {gap:g} s, refs p10)")
    if not bad: print(f"ok change_gap: no two big changes closer than {gap:g} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
