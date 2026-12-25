#!/usr/bin/env python3
"""short_shots: no shot of SHOT_MIN frames or fewer between two cuts, over the whole rendered film.

    python3 short_shots.py <film.mp4>        exit 1 and the list of short shots (second, frames), 0 = none

Kamil 2026-12-24: "jak przechodzisz z ekranu ... do tego ekranu spowrotem ... glowa moja pusta". The cards started one frame
before the face box and the cut-out head and ended one frame before them, so every card left a shot of one frame: a card with
nobody in it, or two heads (15 of them in four shorts; fixed in framing.card_frames_window). A cut is a large change of the whole
picture, or of its lower half where the speaker is, from one frame to the next, on a grey copy of 54 x 96."""
from __future__ import annotations

import subprocess
import sys
from itertools import pairwise

import numpy as np

SHOT_MIN = 10       # a shot of this many frames or fewer between two cuts fails (a blink the viewer reads as a glitch)
CUT_ALL = 14.0      # mean grey change of the whole 54x96 frame that counts as a cut
CUT_LOW = 18.0      # ... or of its lower half (rows 52-95): the speaker tile and the head
SMALL = (54, 96)


def cuts(frames: np.ndarray) -> list[int]:
    """frame indices where a new shot starts (frames: n x 96 x 54 grey, int)"""
    d = np.abs(np.diff(frames.astype(int), axis=0))
    whole = d.mean((1, 2)); low = d[:, 52:, :].mean((1, 2))
    return sorted({int(i) + 1 for i in np.where((whole > CUT_ALL) | (low > CUT_LOW))[0]})


def short_shots(frames: np.ndarray, fps: float = 30.0, limit: int = SHOT_MIN) -> list[tuple[float, int]]:
    """(start second, frames) of every shot of `limit` frames or fewer that lies between two cuts"""
    c = cuts(frames)
    return [(round(a / fps, 2), b - a) for a, b in pairwise(c) if b - a <= limit]


def read_small(path: str) -> tuple[np.ndarray, float]:
    fps = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    n, d = (fps.split("/") + ["1"])[:2]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "4", "-i", path, "-vf", f"scale={SMALL[0]}:{SMALL[1]}", "-pix_fmt", "gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SMALL[1], SMALL[0]), float(n) / float(d)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: short_shots.py <film.mp4>"); return 2
    try:
        frames, fps = read_small(argv[1])
    except (subprocess.CalledProcessError, OSError) as e:  # missing or broken file
        print(f"FAIL short_shots: nothing measured, cannot read {argv[1]}: {e}"); return 2
    if len(frames) < 2:  # nothing measured is not a pass
        print(f"FAIL short_shots: nothing measured ({len(frames)} frames read from {argv[1]})"); return 2
    bad = short_shots(frames, fps)
    if bad:
        print(f"FAIL short_shots: {len(bad)} shot(s) of <= {SHOT_MIN} frames between two cuts (second, frames): {bad}: a card "
              f"and its face box or cut-out head out of step, or a cut next to another")
        return 1
    print(f"short_shots ok: {len(cuts(frames))} cuts, no shot of <= {SHOT_MIN} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
