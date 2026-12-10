#!/usr/bin/env python3
"""ref_catalog.py: every screen of every reference short, one frame each, for the screen-type catalogue (clone method v2).

Kamil 2026-12-05: "myśl o skali tego, jak robimy, i ile realnie musisz tej skali wprowadzić, żeby mieć duży % tego, że mamy
tak samo lub lepiej". docs/designs/2026-12-05-clone-method.md › Scale: a screen type used in 5 % of shorts is missed in 27
shorts with 25 % chance, in 120 with 0.2 %, so ALL 120 shorts are catalogued (frames only, no render).

  ref_catalog.py frames <ref dir> <out dir>     -> <out>/<creator>/<id>/NNN.jpg + screens.json + sheet.jpg (numbered tiles)
  ref_catalog.py report <out dir>               -> type shares over all labelled shorts (labels.json next to screens.json)

A screen = a shot between hard cuts (style_measure.scene_cuts, ffmpeg scene > 0.30); a shot longer than SPLIT_S is cut into
equal parts (the drawing changes inside a long shot without a hard cut). Its frame is taken in the middle.
labels.json = {"screens": [{"n": 1, "type": "<one of TYPES>"}, ...]} written by the labelling pass (a critic per sheet).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

import style_measure

SPLIT_S = 3.0      # a shot longer than this is more than one screen
MIN_SHOT_S = 0.25  # a flash shorter than this is not a screen of its own (it joins the shot before)
TILE_W = 240
# the closed list of screen types the labelling pass picks from (our layouts and piece families, plus what refs show)
TYPES = ("face_full", "face_text", "split_graphic_face", "graphic_full", "real_screenshot", "screen_recording", "broll",
         "number_stat", "chart", "list_cards", "diagram_flow", "code_terminal", "chat_ui", "meme_sticker", "title_card",
         "end_card", "other")


def screens(cuts: list[float], dur: float, split_s: float = SPLIT_S, min_shot: float = MIN_SHOT_S) -> list[tuple[float, float]]:
    """cut times + duration -> [(t0, t1)] of each screen"""
    edges = [0.0]
    for c in sorted(cuts):
        if c - edges[-1] >= min_shot and dur - c >= min_shot:
            edges.append(c)
    edges.append(dur)
    out = []
    for a, b in pairwise(edges):
        k = max(1, math.ceil((b - a) / split_s - 1e-9))
        out += [(round(a + (b - a) * i / k, 3), round(a + (b - a) * (i + 1) / k, 3)) for i in range(k)]
    return out


def shares(labelled: list[list[str]]) -> dict:
    """labels per short -> share of screens and share of shorts per type (a type in few shorts is the long tail)"""
    screens_n = Counter(t for short in labelled for t in short)
    shorts_n = Counter(t for short in labelled for t in set(short))
    total = sum(screens_n.values())
    return {t: {"screens_pct": round(100 * screens_n[t] / total, 1), "shorts_pct": round(100 * shorts_n[t] / len(labelled), 1)}
            for t in sorted(screens_n, key=lambda t: -screens_n[t])} if total else {}


def frames(ref: Path, out: Path) -> int:
    vids = sorted(p for p in ref.glob("*/*.mp4"))
    for n, v in enumerate(vids, 1):
        d = out / v.parent.name / v.stem
        if (d / "sheet.jpg").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        dur = style_measure.probe(str(v))[3]
        sc = screens(style_measure.scene_cuts(str(v)), dur)
        for i, (a, b) in enumerate(sc, 1):
            subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-ss", f"{(a + b) / 2:.3f}", "-i", str(v), "-frames:v", "1",
                            "-vf", f"scale={TILE_W}:-2,drawtext=text='{i}':x=8:y=8:fontsize=34:fontcolor=yellow:box=1:boxcolor=black@0.7",
                            "-q:v", "4", str(d / f"{i:03d}.jpg")], check=True)
        cols = 8
        subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", str(d / "[0-9]*.jpg"),
                        "-vf", f"tile={cols}x{math.ceil(len(sc) / cols)}:padding=4", "-frames:v", "1", "-q:v", "4", str(d / "sheet.jpg")],
                       check=True)
        (d / "screens.json").write_text(json.dumps({"video": str(v), "creator": v.parent.name, "dur": dur,
                                                    "screens": [{"n": i, "t0": a, "t1": b} for i, (a, b) in enumerate(sc, 1)]}))
        print(f"[{n}/{len(vids)}] {v.parent.name}/{v.stem}: {len(sc)} screens", flush=True)
    return len(vids)


def report(out: Path) -> int:
    labelled, missing, bad = [], [], []
    for sj in sorted(out.glob("*/*/screens.json")):
        lj = sj.with_name("labels.json")
        if not lj.exists():
            missing.append(sj.parent); continue
        n = len(json.loads(sj.read_text())["screens"])
        lab = json.loads(lj.read_text()).get("screens", [])
        types = [x.get("type") for x in lab]
        if len(types) != n or any(t not in TYPES for t in types):
            bad.append(f"{sj.parent}: {len(types)} labels for {n} screens or a type off the list"); continue
        labelled.append(types)
    for b in bad: print("BAD", b)
    print(json.dumps({"shorts_labelled": len(labelled), "shorts_missing": len(missing), "shares": shares(labelled)}, indent=1))
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[1] == "frames":
        frames(Path(argv[2]), Path(argv[3])); return 0
    if len(argv) == 3 and argv[1] == "report":
        return report(Path(argv[2]))
    print(__doc__, file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
