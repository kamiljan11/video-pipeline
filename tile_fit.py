#!/usr/bin/env python3
"""tile_fit.py <work dir>: the "breakout" and "face_anchor" of the face tile from the measured height of the head, not guessed.

breakout.py stops the render when the person reaches the top rows of the tile's tall crop in more than 5 % of the frames.
The crop top is y0 = face_px - ch * anchor (framing.tall_crop), face_px the film's fixed face point ((fy + TY) / 2 * H).
This script mattes rough.mkv from the picture's top down to the face point (the same RVM matte, windows and shot cuts as
breakout.py), takes the head's top row per frame, and solves the smallest anchor whose crop top stays above the head in
all but TOP_SHARE / 2 of the frames. A taller breakout is tried when that anchor would sit the face too low in the tile.

Needs rough.mkv (precheck_short.sh makes it) and the matting venv: matte/.venv/bin/python tile_fit.py <work dir>
Exit 0 = the values of the plan pass, 1 = they do not (the ones to write into it are printed), 2 = no fit possible.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ANCHOR_MAX = 0.60  # face point lower than this in the tall box leaves too little chin room in the tile (head_check)
HR_STEP, HR_MAX = 30, 520  # breakout heights tried above the card's own, px of the 1080 x 1920 output
MARGIN_PX = 8  # output px between the crop top and the first row where breakout.py's head_cut would fire


def even(x: float) -> int:
    return round(x / 2) * 2


def fit(face_px: float, head_top: float, w: int, h: int, bw: int, bh: int, hr: int) -> dict:
    """the smallest anchor (0.01 steps) for breakout hr whose crop top is MARGIN_PX output px above head_top (source row
    from which head_cut fires). ok False when the crop would have to start above the picture (head at the picture top)."""
    scale = w / bw  # source rows per output px
    y0_max = head_top - MARGIN_PX * scale
    bt = bh + hr
    ch = min(even(bt * w / bw), h)
    if y0_max < 0:
        return {"breakout": hr, "face_anchor": None, "ok": False, "why": f"head top at source row {head_top:.0f}: no crop fits"}
    anchor = math.ceil((face_px - y0_max) / ch * 100) / 100
    return {"breakout": hr, "face_anchor": anchor, "ok": anchor <= ANCHOR_MAX, "y0_max": round(y0_max)}


def crop_top(face_px: float, w: int, h: int, bw: int, bh: int, hr: int, anchor: float) -> int:
    """framing.tall_crop's crop top (kept here as one line to test against it)"""
    ch = min(even((bh + hr) * w / bw), h)
    return int(min(max(face_px - ch * anchor, 0), h - ch))


def quantile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(q * len(s))))]


def groups(edl: dict) -> dict:
    """assemble.py's split groups with a breakout: (face_box, anchor, zoom, breakout) -> windows "a-b,..." """
    import gfx_types
    out: dict = {}
    for o in edl.get("overlays", []):
        if not o.get("split") or int(o.get("breakout", 0)) <= 0:
            continue
        k = (tuple(o.get("face_box") or gfx_types.SPLIT["face_box"]), float(o.get("face_anchor", 0.58)), float(o.get("face_zoom", 1.0)), int(o["breakout"]))
        out.setdefault(k, []).append(f"{o['at']:.3f}-{o['at'] + o['dur']:.3f}")
    return {k: ",".join(v) for k, v in out.items()}


def top_row(m, alpha: float, cols: float, rows: int) -> int:
    """the first row r of matte m where breakout.head_cut(m[r:]) is true (the mean over rows r..r+rows-1 above alpha in
    more than `cols` of the columns), len(m) when none: a crop starting at row r or lower cuts the hair"""
    import numpy as np
    c = np.cumsum(np.vstack([np.zeros((1, m.shape[1]), np.float64), m.astype(np.float64)]), axis=0)
    win = (c[rows:] - c[:-rows]) / rows  # win[r] = m[r:r+rows].mean(axis=0)
    hit = np.nonzero((win > alpha).mean(axis=1) > cols)[0]
    return int(hit[0]) if len(hit) else len(m)


def head_tops(rough: Path, w: int, rows: int, bw: int, win: str, cuts: str) -> list[float]:
    """per frame on screen: the first source row (from the picture top) from which breakout.py's head_cut fires"""
    import breakout
    bh_m = even(rows * bw / w)
    wins, cutset = breakout.windows(win), breakout.cut_frames(cuts)
    tops = []
    for n, m in enumerate(breakout.clean_edges(breakout.mattes(rough, f"{w}:{rows}:0:0", bw, bh_m, wins, cutset), cutset)):
        if breakout.inside(n / breakout.FPS, wins, pad=0.0):
            tops.append(top_row(m, breakout.TOP_ALPHA, breakout.TOP_COLS, breakout.TOP_ROWS) * w / bw)
    return tops


def main(argv: list[str]) -> int:
    wd = Path(argv[0] if argv else ".")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import breakout
    import timeline
    edl = json.loads((wd / "edl.json").read_text())
    rough = wd / "rough.mkv"
    if not rough.exists():
        print(f"tile_fit: {rough} missing (precheck_short.sh makes it)"); return 2
    w, h = edl.get("w", 2560), edl.get("h", 1440)
    fy = edl.get("face", [0.5, 0.45])[1]
    if not edl.get("vertical"):
        print("tile_fit: not a vertical film, no breakout tile"); return 0
    ty = edl.get("face_target_y", 0.40)
    face_px = (fy + ty) / 2 * h
    starts, t = [], 0.0
    for sg in edl["segments"]:
        starts.append(t); t += timeline.piece_len(sg, bool(edl.get("seg_exact")))
    cuts = ",".join(f"{c:.3f}" for c in starts[1:])
    rc = 0
    for (box, anc, fz, hr), win in groups(edl).items():
        _bx, _by, bw, bh = box
        if fz < 1.0:
            print(f"tile_fit: FAIL box {list(box)}: breakout needs face_zoom 1.0 (assemble.py refuses it)"); rc = 2; continue
        rows = min(even(face_px), h)
        tops = head_tops(rough, w, rows, bw, win, cuts)
        if not tops:  # no frame of rough.mkv inside the tile's windows: nothing measured, no value to print
            print(f"tile_fit: FAIL box {list(box)}: no frame of rough.mkv in its windows {win[:3]}..."); rc = 2; continue
        head_top = quantile(tops, breakout.TOP_SHARE / 2)
        now = crop_top(face_px, w, h, bw, bh, hr, anc)
        touch = sum(1 for x in tops if now >= x) / max(len(tops), 1)
        best = next((f for f in (fit(face_px, head_top, w, h, bw, bh, r) for r in range(hr, HR_MAX + 1, HR_STEP)) if f["ok"]), None)
        print(f"tile_fit: box {list(box)} breakout {hr} anchor {anc}: head top p{breakout.TOP_SHARE / 2 * 100:.1f} source row "
              f"{head_top:.0f} (p50 {quantile(tops, 0.5):.0f}, {len(tops)} frames), crop top {now}, predicted touch {touch:.0%} "
              f"(gate {breakout.TOP_SHARE:.0%})")
        if touch <= breakout.TOP_SHARE:
            print("tile_fit: ok, keep the values"); continue
        if best is None:
            print(f"tile_fit: FAIL no breakout <= {HR_MAX} with anchor <= {ANCHOR_MAX} keeps the hair: "
                  f"{fit(face_px, head_top, w, h, bw, bh, HR_MAX)}"); rc = 2; continue
        print(f"tile_fit: FAIL set the plan's \"breakout\": {best['breakout']}, \"face_anchor\": {best['face_anchor']} (measured)")
        rc = max(rc, 1)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
