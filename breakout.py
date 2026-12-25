#!/usr/bin/env python3
"""breakout.py: the person matte of the speaker tile's tall crop, so the head breaks out over the tile's top edge
(ref study 2026-12-05 cause 4, Richard Eve IVRhHcmFAcE: tile x 90, w 900, top 1330, hair 215-261 px above it; Kamil
2026-12-05 "staraj się mnie wycinać tło na dole" -> "Tak, oba", and again "miałem być wycięty na ekranie").

assemble.py calls it (run with matte/.venv/bin/python) before its filter graph:
  breakout.py --src rough.mkv --crop W:H:X:Y --size w:h --win a-b[,a-b...] --out matte.mkv
--crop/--size = the same crop and scale assemble.py applies to rough.mkv for the tall box (tile + headroom above it);
--win = output seconds the tile is on screen. Writes a gray FFV1 video, frame for frame with rough.mkv: the person's
alpha (Robust Video Matting, behind.py's Matter, edges cleaned like "behind": {"clean": true}) inside the windows,
black outside them. A result for the same arguments and the same rough.mkv is reused (the key is in the file name).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from collections import deque
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from behind import (  # next to this script; Matter needs matte/.venv for onnxruntime
    CHOKE,
    CLEAN_FRAMES,
    FEATHER,
    MODEL_SHA,
    Matter,
    clean_edges,
)

FPS = 30
RATIO = 0.375  # RVM downsample ratio for a ~900 px wide picture (model card: 0.25-0.5 for HD)


def windows(spec: str) -> list[tuple[float, float]]:
    out = []
    for part in spec.split(","):
        a, b = (float(x) for x in part.split("-"))
        if not 0 <= a < b:
            raise ValueError(f"window {part!r}: need 0 <= a < b")
        out.append((a, b))
    return out


def inside(t: float, wins: list[tuple[float, float]], pad: float = 0.2) -> bool:
    return any(a - pad <= t <= b + pad for a, b in wins)


SAMPLE = 8 << 20  # bytes hashed from each end of the source: assemble.py rewrites rough.mkv every run (new mtime, same bytes)


def key(src: Path, args: list[str]) -> str:
    """the source's bytes (size + both ends) and every setting that changes the matte: model, ratio, edge cleaning, the reset warm-up, the restart
    at a cut inside the source (left out of the key, a film kept its old matte and the repair never reached it)"""
    h = hashlib.sha256("|".join([*args, MODEL_SHA, str(RATIO), str((CLEAN_FRAMES, CHOKE, FEATHER, WARM_AHEAD, CUT_DIFF))]).encode())
    size = src.stat().st_size
    with open(src, "rb") as f:
        h.update(str(size).encode()); h.update(f.read(SAMPLE))
        if size > SAMPLE:
            f.seek(max(SAMPLE, size - SAMPLE)); h.update(f.read(SAMPLE))
    return h.hexdigest()[:12]


def frames(src: Path, crop: str, w: int, h: int) -> Iterator[np.ndarray]:
    with subprocess.Popen(["ffmpeg", "-v", "error", "-protocol_whitelist", "file", "-i", str(src), "-vf",
                           f"crop={crop},scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          stdout=subprocess.PIPE) as p:
        assert p.stdout is not None
        while len(b := p.stdout.read(w * h * 3)) == w * h * 3:
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    if p.returncode:
        raise SystemExit(f"breakout: ffmpeg failed reading {src} (rc {p.returncode})")


TOP_ROWS, TOP_ALPHA = 4, 0.5  # the top rows of the tall crop and the alpha that counts as person there
TOP_COLS = 0.02  # a frame is cut when > 2 % of the columns carry person in those rows (hair across the edge)
TOP_SHARE = 0.05  # the head may not touch the crop top in more than 5 % of the tile's frames


def head_cut(m: np.ndarray) -> bool:
    """the person reaches the top edge of the tall crop: the hair is cut flat (Kamil 2026-12-05 "uciąłeś mi pół głowy")"""
    return bool((m[:TOP_ROWS].mean(axis=0) > TOP_ALPHA).mean() > TOP_COLS)


WARM_AHEAD = 8  # frames of the new shot the matte state sees before its first frame (behind.Matter.reset)
CUT_DIFF = 25.0  # mean |grey difference| (0-255, every 8th pixel) of two frames = a cut the EDL does not know: an insert
# baked into the source (2026-12-24): the matte carried the inserted person's outline into the next shot for two frames


def jump(a: np.ndarray, b: np.ndarray) -> bool:
    """a picture change no motion makes: a cut inside the source (insert, splice), where the matte state must restart"""
    ga, gb = a[::8, ::8].mean(axis=2), b[::8, ::8].mean(axis=2)
    return float(np.abs(ga - gb).mean()) > CUT_DIFF


def mattes(src: Path, crop: str, w: int, h: int, wins: list[tuple[float, float]], cuts: frozenset[int] = frozenset()) -> Iterator[np.ndarray]:
    m = Matter(RATIO)
    zero = np.zeros((h, w), np.float32)
    was_in = False
    src_it, ahead = frames(src, crop, w, h), deque[np.ndarray]()
    i, prev = -1, None
    while (fr := ahead.popleft() if ahead else next(src_it, None)) is not None:
        i += 1
        cut_here = prev is not None and jump(prev, fr)
        prev = fr
        if not inside(i / FPS, wins):
            yield zero; was_in = False
            continue
        if i in cuts or cut_here or not was_in:
            # a jump cut, or a window after a gap: the recurrent state still holds an earlier shot; settle it on the next
            # WARM_AHEAD frames of this shot (up to its next cut or the window's end), read ahead and kept for their turn
            while len(ahead) < WARM_AHEAD and (nx := next(src_it, None)) is not None:
                ahead.append(nx)
            shot = [fr]
            for k, f in enumerate(ahead, start=i + 1):
                if k in cuts or not inside(k / FPS, wins) or jump(shot[-1], f):
                    break
                shot.append(f)
            m.reset(shot)
        was_in = True
        yield m(fr)


def cut_frames(spec: str) -> frozenset[int]:
    """--cuts "t,t,..." (output seconds where a shot starts) -> frame indices"""
    return frozenset(round(float(x) * FPS) for x in spec.split(",") if x.strip())


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--crop", required=True); ap.add_argument("--size", required=True)
    ap.add_argument("--win", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cuts", default="", help="output seconds where a new shot starts (rough.mkv's segment starts)")
    a = ap.parse_args(argv)
    src, out = Path(a.src), Path(a.out)
    w, h = (int(x) for x in a.size.split(":"))
    if not (0 < w <= 2160 and 0 < h <= 3840) or len(a.crop.split(":")) != 4 or not all(x.isdigit() for x in a.crop.split(":")):
        raise SystemExit(f"breakout: bad --size {a.size!r} or --crop {a.crop!r}")
    wins = windows(a.win)
    cuts = cut_frames(a.cuts)
    k = key(src, [a.crop, a.size, a.win, a.cuts])
    done = out.with_name(f"{out.stem}.{k}.done")
    if out.exists() and done.exists():
        print(f"breakout: reuse {out}")
        return 0
    tmp = out.with_name(out.stem + ".part.mkv")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(FPS),
                            "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(tmp)], stdin=subprocess.PIPE)
    assert enc.stdin is not None
    n = cut = shown = 0
    for mt in clean_edges(mattes(src, a.crop, w, h, wins, cuts), cuts):
        if inside(n / FPS, wins, pad=0.0):
            shown += 1; cut += head_cut(mt)
        enc.stdin.write((np.clip(mt, 0, 1) * 255).round().astype(np.uint8).tobytes()); n += 1
        if n % 300 == 0:
            print(f"breakout: {n} frames ({n / FPS:.0f} s of picture)", flush=True)  # heartbeat: RVM on the CPU is slow
    enc.stdin.close()
    if enc.wait():
        raise SystemExit(f"breakout: encoding {tmp} failed (rc {enc.returncode})")
    if n == 0 or (wins and n / FPS < max(b for _, b in wins) - 0.5):
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"breakout: {n} frames from {src}, the tile is on screen until {max(b for _, b in wins):.2f} s: source too short")
    if shown and cut / shown > TOP_SHARE:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"breakout: the head touches the top of the crop in {cut}/{shown} frames (hair cut flat): raise the "
                         "card's breakout or face_anchor (face lower in the tall box)")
    os.replace(tmp, out)
    for old in out.parent.glob(f"{out.stem}.*.done"):
        old.unlink()
    done.write_text(f"{n} frames\n")
    print(f"breakout: {n} frames -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
