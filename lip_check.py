#!/usr/bin/env python3
"""lip_check: are the lips and the voice of the finished film together, as they were in the recording?

    python3 lip_check.py <edl.json> <final.mp4> [--max-ms 45] [--median-ms 20]

Kamil 2026-11-09 "dalej long ma opoznienie i to jeszcze wieksze": every gate was green (sync_check compares the cut's
SOUND with the plan, av_check the voice packets), none compared the PICTURE with the sound. Measured on film 2026-11-04:
the voice 40 ms late (afftdn 25 ms + three 5 ms limiter look-aheads) and the picture 0-33 ms early on half the pieces
(cut at `-ss in` while the recording's frames sit at 0.033 + k/30) = up to 73 ms, two frames.

For every piece with no card over it (>= MIN_LEN s; with fewer than MIN_PIECES of those, every piece, cards or not): the recording's picture motion (mean frame difference, 96x54 gray)
is found in the film's picture near the planned time, and the recording's voice envelope in the film's sound. desync =
sound lag - picture lag (> 0: the voice after the lips). Only pieces where both match well (r >= R_MIN) count; a zoom
or a crop that changes the motion lowers r and the piece is left out, said, never guessed.

An unzoomed piece of a film shaped like the recording (zoom 1.0, no track or stack) has its picture lag measured on the
pixels themselves (PIX_W x PIX_H gray, each frame minus its mean, least mean difference over the shifts), the motion
measure kept where the pixels do not decide (no clear minimum, the minimum on the edge of the search, a second one almost
as low, or more than two frames from a counted motion measure). r_picture is then the pixel correlation at the found shift. 2026-11-28 dry9: a 2.2 s wide piece at
622.17 s read picture +65.5 ms on motion (little movement, the curve has no sharp peak) and +16.2 ms on pixels against
sound +14.2 ms: a false 51 ms FAIL; five other pieces read the same on both measures within a frame.

A piece whose whole frame does not match is measured once more on the face part alone (FACE_H of the height from the top;
of the recording, the centre strip with the film's shape). A 9:16 short is a crop of the recording with captions and cards
over its lower part, so the whole frames never matched: on 2026-11-15 three shorts (s03, s16, s22) had 0 pieces counted and
the gate had to be switched off for them, while this measure on the same pieces read 0.0-2.1 ms.

Problems (exit 1): median desync over --median-ms, any counted piece over --max-ms, or pieces there but none counted (fewer
than MIN_PIECES counted = WARN; no piece of MIN_LEN s at all = WARN). run_v4.sh: LIP_CHECK=off skips it, logged.
"""
import json
import subprocess
import sys

import numpy as np

import timeline
from av_latency import frame_times, video_start
from sync_check import envelope

FPS = timeline.FPS
MIN_LEN = 2.0  # s of a piece with nothing over it
R_MIN = 0.8
MIN_PIECES = 3  # fewer counted = WARN only: a short has 1-3 pieces without cards, and the fault measured (filters, cut grid)
#                 is the pipeline's, the same in every piece (film 2026-11-04: +40 ms sound in all 16 pieces of the long)
SEARCH = 0.5  # s each side of the planned time
FACE_H = 0.6  # of the frame height, from the top: the face without the captions and the cards under it
PIECES_MAX = 24  # spread over the film: enough for a median, a long is checked in minutes
PIX_W, PIX_H = 160, 90  # pixel match: enough detail for a face and a hand, a 15 s piece is ~6 M floats
PIX_CLEAR = 0.8  # the best shift's difference under this share of the median over the shifts: a clear minimum
PIX_FAR, PIX_SECOND = 2, 0.9  # another local minimum > 2 frames away within 0.9 of the best: ambiguous, not used
PIX_AGREE_MS = 2000 / FPS  # a counted motion measure and the pixels more than two frames apart: the pixels not used


def size(path: str) -> tuple[int, int]:
    """(width, height) of the picture"""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path],
                         capture_output=True, text=True, check=True, timeout=60).stdout.strip().split("x")
    return int(out[0]), int(out[1])


def face_crops(src: tuple[int, int], film: tuple[int, int]) -> tuple[str, str]:
    """ffmpeg crops (recording, film) of the same part of the picture: the top FACE_H of the film, and of the recording the
    top FACE_H of its centre strip shaped like the film (a 9:16 film out of a 16:9 recording: the middle 0.316 of the width)"""
    strip = min(1.0, (film[0] / film[1]) / (src[0] / src[1]))
    return f"crop=iw*{strip:.4f}:ih*{FACE_H}:iw*{(1 - strip) / 2:.4f}:0", f"crop=iw:ih*{FACE_H}:0:0"


def motion(path: str, ss: float, t: float, crop: str = "") -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(ss, 0):.3f}", "-i", path, "-t", f"{t:.3f}", "-an",
                          "-vf", f"{crop + ',' if crop else ''}fps={FPS},scale=96:54,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True, timeout=600).stdout
    f = np.frombuffer(raw, np.uint8)[: len(raw) // (54 * 96) * 54 * 96].reshape(-1, 54, 96).astype(np.float32)
    return np.abs(np.diff(f, axis=0)).mean(axis=(1, 2)) if len(f) > 1 else np.zeros(0)


def frames(path: str, ss: float, t: float) -> np.ndarray:
    """(n, PIX_H, PIX_W) gray frames, each minus its own mean (a grade or a fade does not move the match)"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(ss, 0):.3f}", "-i", path, "-t", f"{t:.3f}", "-an",
                          "-vf", f"fps={FPS},scale={PIX_W}:{PIX_H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True, timeout=600).stdout
    n = PIX_W * PIX_H
    f = np.frombuffer(raw, np.uint8)[: len(raw) // n * n].reshape(-1, PIX_H, PIX_W).astype(np.float32)
    return f - f.mean(axis=(1, 2), keepdims=True)


def pixel_lag(a: np.ndarray, b: np.ndarray, max_lag: int, rate: float) -> tuple[float, float] | None:
    """(ms, r) of where the frames a sit in b (b starting max_lag frames early) by the least mean pixel difference,
    r = correlation of the pixels at that shift (high on a static background, so it does NOT prove the match: the
    minimum does); None when the minimum decides nothing: flat frames, a still picture, the best shift on the edge of
    the search (the true one may lie outside), or a second minimum PIX_FAR frames away almost as low (a periodic gesture)"""
    if len(a) < 3 or len(b) < len(a) or not a.std(): return None
    errs = np.array([float(np.abs(b[k:k + len(a)] - a).mean()) for k in range(min(2 * max_lag, len(b) - len(a)) + 1)])
    i = int(errs.argmin())
    if len(errs) < 3 or i in (0, len(errs) - 1) or errs[i] >= PIX_CLEAR * float(np.median(errs)): return None
    far = [e for j, e in enumerate(errs) if abs(j - i) > PIX_FAR and 0 < j < len(errs) - 1
           and e <= errs[j - 1] and e <= errs[j + 1]]  # other local minima
    if far and errs[i] >= PIX_SECOND * min(far): return None
    k = float(i)
    if (d := errs[i - 1] - 2 * errs[i] + errs[i + 1]) > 0:
        k = i + 0.5 * (errs[i - 1] - errs[i + 1]) / d
    seg = b[i:i + len(a)]
    r = float(np.corrcoef(a.ravel(), seg.ravel())[0, 1]) if seg.std() else 0.0
    return (k - max_lag) / rate * 1000, r


def unzoomed(s: dict, src_shape: tuple[int, int], film_shape: tuple[int, int]) -> bool:
    """the film shows the recording's whole frame in this piece: pixels can be matched as they are"""
    z = s.get("zoom", 1.0)
    same_shape = abs(src_shape[0] * film_shape[1] - src_shape[1] * film_shape[0]) <= 0.01 * src_shape[0] * film_shape[1]
    return isinstance(z, (int, float)) and float(z) == 1.0 and not s.get("track") and not s.get("stack") and same_shape


def lag(a: np.ndarray, b: np.ndarray, max_lag: int, rate: float) -> tuple[float, float]:
    """(ms, r): where a sits in b, b starting max_lag samples early; parabolic refinement between samples"""
    if len(a) < 3 or a.std() == 0 or len(b) < len(a): return 0.0, 0.0
    a = (a - a.mean()) / a.std()
    cs = []
    for k in range(2 * max_lag + 1):
        seg = b[k:k + len(a)]
        if len(seg) < len(a): break
        cs.append(float((a * (seg - seg.mean()) / (seg.std() + 1e-9)).mean()))
    c = np.array(cs); k = float(c.argmax()); i = int(k)
    if 0 < i < len(c) - 1 and (d := c[i - 1] - 2 * c[i] + c[i + 1]):
        k = i + 0.5 * (c[i - 1] - c[i + 1]) / d
    return (k - max_lag) / rate * 1000, float(c.max())


def pieces(edl: dict) -> list[tuple[int, float]]:
    """(segment index, film start) of the pieces with nothing over them, spread over the film; with fewer than MIN_PIECES
    of those, every piece of MIN_LEN s, cards or not, and the match (r >= R_MIN) decides which count.
    2026-11-14: the 2026-11-04 long has cards over 1073 of its 1086 s, so it had 0 pieces and lip_check said OK for every
    long since v5 without measuring; with the cards, 16 of 24 pieces of that long matched (median -18 ms)"""
    segs = edl["segments"]; ex = bool(edl.get("seg_exact")); st = timeline.starts(segs, ex)
    cov = [(o["at"], o["at"] + o["dur"]) for o in edl.get("overlays", [])]
    long_enough = [i for i, s in enumerate(segs) if timeline.piece_len(s, ex) >= MIN_LEN]
    ok = [i for i in long_enough if not any(a < st[i] + timeline.piece_len(segs[i], ex) and b > st[i] for a, b in cov)]
    if len(ok) < MIN_PIECES: ok = long_enough
    pick = sorted({ok[int(j)] for j in np.linspace(0, len(ok) - 1, min(PIECES_MAX, len(ok)))}) if ok else []
    return [(i, st[i]) for i in pick]


def measure(edl: dict, film: str) -> list[dict]:
    """picture_ms / sound_ms: where the recording's moment in + 0.2 s shows up in the film vs the plan (t0 + 0.2 s)"""
    out = []; fv0 = video_start(film); crops: dict[str, tuple[str, str]] = {}
    shapes: dict[str, tuple[int, int]] = {}
    def shape(path: str) -> tuple[int, int]:
        if path not in shapes: shapes[path] = size(path)
        return shapes[path]
    for i, t0 in pieces(edl):
        s = edl["segments"][i]; src = edl["sources"][s["src"]]
        L = timeline.piece_len(s, bool(edl.get("seg_exact"))) - 0.4
        ref, want = s["in"] + 0.2, t0 + 0.2 - SEARCH  # want < 0 on the film's first piece: the window starts at 0
        # frame differences cannot see where inside a frame a window starts: both windows start ON a frame and the
        # offsets of those frames from the asked times are added back (film 2026-11-04: frames at 0.033 + k/30)
        sfr = frame_times(src)  # the recording may be VFR: its real frames, as assemble.py seeks them
        rs = timeline.snap_to(ref, sfr) if sfr else timeline.snap_in(ref, video_start(src))
        fs = timeline.snap_in(max(want, 0.0), fv0)
        pl, pr = lag(motion(src, rs, L), motion(film, fs, L + 2 * SEARCH), int(SEARCH * FPS), FPS)
        by = "motion"
        if unzoomed(s, shape(src), shape(film)):
            px = pixel_lag(frames(src, rs, L), frames(film, fs, L + 2 * SEARCH), int(SEARCH * FPS), FPS)
            # pixels refine a good motion measure (within two frames) or stand alone where motion matched weakly
            if px and px[1] >= R_MIN and (pr < R_MIN or abs(px[0] - pl) <= PIX_AGREE_MS): (pl, pr), by = px, "pixels"
        if pr < R_MIN:  # the whole frames do not match: the face part alone, the better match of the two is kept
            cs, cf = crops.setdefault(src, face_crops(shape(src), shape(film)))
            pl2, pr2 = lag(motion(src, rs, L, cs), motion(film, fs, L + 2 * SEARCH, cf), int(SEARCH * FPS), FPS)
            if pr2 > pr: pl, pr = pl2, pr2
        pl += ((fs - want) - (rs - ref)) * 1000
        ws = max(want, 0.0)
        sl, sr = lag(envelope(src, ref, L), envelope(film, ws, L + 2 * SEARCH), int(SEARCH * 1000), 1000)
        sl += (ws - want) * 1000
        out.append({"t": round(t0, 2), "picture_ms": round(float(pl), 1), "r_picture": round(pr, 2), "picture_by": by, "sound_ms": round(float(sl), 1),
                    "r_sound": round(sr, 2), "desync_ms": round(float(sl - pl), 1)})
    return out


def judge(rows: list[dict], max_ms: float, median_ms: float) -> list[str]:
    good = [r for r in rows if r["r_picture"] >= R_MIN and r["r_sound"] >= R_MIN]
    if not rows:  # no piece of MIN_LEN s at all: nothing to compare, said in main, no FAIL
        return []
    if not good:  # pieces there, none matched: a zoom or crop changed the motion, or picture and sound are off
        return [f"lips not measurable: 0 of {len(rows)} pieces matched (r >= {R_MIN}); rows above, LIP_CHECK=off with a reason to skip"]
    bad = []
    med = float(np.median([r["desync_ms"] for r in good]))
    if abs(med) > median_ms: bad.append(f"voice {'after' if med > 0 else 'before'} the lips by {abs(med):.0f} ms (median of {len(good)} pieces)")
    bad += [f"{r['t']:.2f} s: voice {'after' if r['desync_ms'] > 0 else 'before'} the lips by {abs(r['desync_ms']):.0f} ms"
            for r in good if abs(r["desync_ms"]) > max_ms]
    return bad


def _opt(args: list[str], name: str, default: float) -> float:
    """--name value: taken out of args"""
    if name not in args: return default
    i = args.index(name); v = float(args[i + 1]); del args[i:i + 2]
    return v


def main(argv: list[str]) -> int:
    args = list(argv)
    max_ms, median_ms = _opt(args, "--max-ms", 45.0), _opt(args, "--median-ms", 20.0)
    if len(args) != 2: print(__doc__, file=sys.stderr); return 2
    with open(args[0], encoding="utf-8") as f: edl = json.load(f)
    rows = measure(edl, args[1])
    for r in rows:
        mark = "" if r["r_picture"] >= R_MIN and r["r_sound"] >= R_MIN else "  (not counted: weak match)"
        print(f"  {r['t']:8.2f} s  picture {r['picture_ms']:+6.1f} ms  sound {r['sound_ms']:+6.1f} ms  desync {r['desync_ms']:+6.1f} ms  ({r.get('picture_by', 'motion')}){mark}")
    bad = judge(rows, max_ms, median_ms)
    good = [r["desync_ms"] for r in rows if r["r_picture"] >= R_MIN and r["r_sound"] >= R_MIN]
    print(f"lips: {len(good)}/{len(rows)} pieces counted, median {np.median(good) if good else float('nan'):+.1f} ms, "
          f"{len(bad)} problems {'OK' if not bad else 'FAIL'}")
    if not rows: print(f"  WARN lips: no piece of {MIN_LEN:.0f} s, not measured (the long measures the same code)")
    if 0 < len(good) < MIN_PIECES: print(f"  WARN lips: only {len(good)} piece(s) counted (a median wants {MIN_PIECES})")
    for b in bad: print(f"  problem: {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
