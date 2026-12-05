#!/usr/bin/env python3
"""text_scale.py: how big the words on a short are, measured on the frames (tesseract word boxes), vs the references.

Clone test 2026-12-05 (docs/designs/2026-12-05-clone-test.md): one top short per creator rebuilt with our pieces; the
gap in all 9 was size. Tallest word per frame, px of a 1080-wide frame: refs p50 50-84, p90 85-146; ours (i6b) 48 / 54.
A frame with a word >= HERO_PX: refs 28-89 % of frames (median ~50), ours 5 %. Every ref card has 1-3 hero words.

  python3 text_scale.py <video.mp4> [more.mp4 ...] [--json out.json]   one row per video
Report only (observe; proportionality rule): exit 0 after a measured run, 2 = usage / tesseract missing.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from style_diff import pct

HERO_PX = 60  # a word at least this tall (1080-wide frame) = a hero word; refs have one in ~half the frames
MIN_CONF, MIN_LETTERS = 70.0, 3  # tesseract noise: short or unsure boxes are not words


def word_heights(tsv: str) -> list[int]:
    """tesseract tsv -> heights of real words (confidence >= MIN_CONF, >= MIN_LETTERS letters)"""
    hs = []
    for line in tsv.splitlines()[1:]:
        c = line.split("\t")
        if len(c) < 12 or not c[11].strip():
            continue
        try:
            conf, h = float(c[10]), int(c[9])
        except ValueError:
            continue
        if conf >= MIN_CONF and sum(ch.isalpha() for ch in c[11]) >= MIN_LETTERS:
            hs.append(h)
    return hs


def q(xs: Sequence[float], p: float) -> float:
    """the same percentile as style_diff.pct (linear between ranks), so both tools speak one convention"""
    return pct(list(xs), p) if xs else 0


def summary(frames: list[list[int]]) -> dict:
    """frames = word heights per sampled frame -> tallest word p50 / p90, share of frames with a hero word"""
    tallest = [max(f) for f in frames if f]
    words = [h for f in frames for h in f]
    return {"frames": len(frames), "with_text": len(tallest), "tallest_p50": q(tallest, 0.5), "tallest_p90": q(tallest, 0.9),
            "word_p50": q(words, 0.5) if words else 0,
            "hero_share": round(sum(m >= HERO_PX for m in tallest) / len(frames), 2) if frames else 0.0}


def measure(video: str, fps: float = 1.0) -> dict:
    d = Path(tempfile.mkdtemp(prefix="text_scale-"))
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={fps},scale=1080:-2", str(d / "f_%04d.png")], check=True)
        frames, failed = [], 0
        for f in sorted(d.glob("f_*.png")):
            try:
                r = subprocess.run(["tesseract", str(f), "-", "--psm", "11", "tsv"], capture_output=True, text=True, timeout=60, check=False)
            except subprocess.TimeoutExpired:  # a hung OCR frame is a failed frame, not the end of the measurement
                failed += 1
                continue
            if r.returncode != 0:  # a crashed OCR is not a frame without words (pg-review 2026-12-05): it is left out and counted
                failed += 1
                continue
            frames.append(word_heights(r.stdout))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return {**summary(frames), "ocr_failed": failed}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="text_scale.py")
    ap.add_argument("videos", nargs="+"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    if not shutil.which("tesseract"):
        print("text_scale: tesseract not found", file=sys.stderr)
        return 2
    rows = {v: measure(v) for v in a.videos}
    print(f"| video | tallest word p50 / p90 px | median word px | frames with a word >= {HERO_PX} px |")
    print("|---|---|---|---|")
    for v, s in rows.items():
        print(f"| {Path(v).name} | {s['tallest_p50']} / {s['tallest_p90']} | {s['word_p50']} | {round(100 * s['hero_share'])} % |"
              + (f" OCR failed on {s['ocr_failed']} frames" if s["ocr_failed"] else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
