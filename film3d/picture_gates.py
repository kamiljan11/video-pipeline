"""Gates on the finished picture. Each returns a list of problems, [] = passed; what cannot be measured raises an error
and is never read as a pass.

Every one of them is here because a film went wrong in that way:
  jumps        a white frame between two shots, one frame of the wrong scene
  first_frame  the film opened on one frame of the second shot; players show frame 0 before play
  standing     a plate that stood still for seconds under a moving voice
  colours      a second accent colour that crept in from a picture
  text_clear   a headline over a lit sign of the 3D set, white letters on a white ring, a caption under a card
  playable     the index at the end of the file: the player starts late
"""
from __future__ import annotations

import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np

from film3d import clock

JUMP, NEAR_CUT_S = 25.0, 0.25             # grey levels between two frames; distance to a planned cut
OTHER_SHOT = 12.0                         # mean difference of frames 0 and 5: a cut is about 36, motion about 1
STILL_PIXEL, STILL_SHARE = 6, 0.0005      # a frame is still when under 0.05 % of its pixels change by over 6 levels
CONTRAST_MIN = 3.0                        # WCAG 2, large text
LETTERS_FROM_W = 540                      # a narrower film blurs small letters into their ground
TIMEOUT_S = 1800


def frames(film: Path, fps: float, w: int, h: int, colour: bool = False, count: int | None = None, every: int = 0) -> np.ndarray:
    """pictures of the film: fps a second, or its first `count` frames, or exactly every n-th frame"""
    limit = ["-frames:v", str(count)] if count else ["-fps_mode", "passthrough"] if every else []
    rate = "" if count else f"select=not(mod(n\\,{every}))," if every else f"fps={fps},"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", f"{rate}scale={w}:{h}:flags=area", *limit, "-pix_fmt",
                          "rgb24" if colour else "gray", "-f", "rawvideo", "-"], check=True, capture_output=True, timeout=TIMEOUT_S).stdout
    shape = (-1, h, w, 3) if colour else (-1, h, w)
    got = np.frombuffer(raw, np.uint8).reshape(shape)
    if len(got) < 2:
        raise ValueError(f"{film.name}: fewer than two frames to measure")
    return got


def jumps(film: Path, fps: int, cuts: list[float]) -> list[str]:
    light = frames(film, fps, 68, 120).mean(axis=(1, 2))
    return [f"{k / fps:.2f} s: the light jumps from {a:.0f} to {b:.0f} and the scene plans no cut there"
            for k, (a, b) in enumerate(pairwise(light), start=1)
            if abs(b - a) > JUMP and not any(abs(k / fps - c) <= NEAR_CUT_S for c in cuts)]


def first_frame(film: Path) -> list[str]:
    f = frames(film, 0, 64, 114, count=6)
    if len(f) < 6:
        raise ValueError(f"{film.name}: fewer than six frames")
    d = float(np.abs(f[0].astype(int) - f[5]).mean())
    return [f"frame 0 is another shot than frame 5 ({d:.0f} grey levels apart)"] if d > OTHER_SHOT else []


def still(film: Path, fps: int = 15) -> np.ndarray:
    f = frames(film, fps, 180, 320)
    return np.array([(np.abs(b.astype(np.int16) - a) > STILL_PIXEL).mean() < STILL_SHARE for a, b in pairwise(f)])


def longest(mask: np.ndarray) -> int:
    run = best = 0
    for x in mask:
        run = run + 1 if x else 0
        best = max(best, run)
    return best


def standing(film: Path, reference: Path | None, max_still_s: float, max_share: float = 0.15) -> list[str]:
    """With a reference film (one that you like the motion of): the film may stand still only where the reference does too,
    both laid on one relative time. Without one: no stretch longer than max_still_s."""
    fps = 15
    own = still(film, fps)
    if reference:
        ref = still(reference, fps)
        own = own & ~ref[np.minimum(np.arange(len(own)) * len(ref) // len(own), len(ref) - 1)]
        if own.mean() > max_share:
            return [f"the picture stands still where the reference moves, in {own.mean():.0%} of the film (allowed {max_share:.0%})"]
    run = longest(own) / fps
    return [f"the picture stands still for {run:.1f} s (allowed {max_still_s:.1f} s)"] if run > max_still_s else []


def hues(rgb: np.ndarray) -> np.ndarray:
    """hue in degrees of the pixels with a clear colour"""
    x = rgb.reshape(-1, 3).astype(np.float32) / 255
    top, span = x.max(1), x.max(1) - x.min(1)
    keep = (top >= 0.2) & (span >= 0.3 * top) & (span > 0)
    (r, g, b), top, span = x[keep].T, top[keep], span[keep]
    return np.where(top == r, ((g - b) / span) % 6, np.where(top == g, (b - r) / span + 2, (r - g) / span + 4)) * 60 % 360


def colours(film: Path, family: list[float], max_off: float = 0.08) -> list[str]:
    """the family of hues carries the film, one more band of 30 degrees may be its accent, the rest is a mistake"""
    h = np.concatenate([hues(f) for f in frames(film, 1, 90, 160, colour=True)])
    if len(h) < 1000:
        return []                                  # a grey film has no wrong colour
    ours = (h >= family[0]) & (h <= family[1])
    problems = []
    if ours.mean() < 0.5:
        problems.append(f"only {ours.mean():.0%} of the coloured picture is in the film's own colours (at least 50 %)")
    rest = h[~ours]
    bands = [((rest - a) % 360 < 30).sum() for a in range(0, 360, 10)]
    off = (len(rest) - max(bands)) / len(h)
    if off > max_off:
        problems.append(f"{off:.0%} of the coloured picture is neither the film's colours nor its one accent (allowed {max_off:.0%})")
    return problems


def contrast(px: np.ndarray) -> float:
    """WCAG contrast of the two classes of grey (letters and ground), split where they differ most"""
    v = px.astype(float).ravel()
    counts, edges = np.histogram(v, bins=64, range=(0, 256))
    mids = (edges[:-1] + edges[1:]) / 2
    low, low_sum = np.cumsum(counts)[:-1], np.cumsum(counts * mids)[:-1]
    high, high_sum = counts.sum() - low, (counts * mids).sum() - low_sum
    with np.errstate(divide="ignore", invalid="ignore"):
        between = np.nan_to_num(low * high * (low_sum / low - high_sum / high) ** 2)
    if not between.max():
        return 1.0
    cut = edges[int(np.argmax(between)) + 1]
    c = v / 255
    light = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    a, b = light[v < cut].mean(), light[v >= cut].mean()
    return float((b + 0.05) / (a + 0.05))


def words_to_judge(track: dict) -> list[tuple[int, str, list]]:
    """[(reading, id, [word, x0, y0, x1, y1]), ...]: every word that is ever shown, at every reading at which it is not
    clearer just before or just after. A word that fades in is judged when it is there, one that pulses at each of its peaks."""
    shows: dict[tuple[str, str, int], list[tuple[int, float, list]]] = {}
    for k, moment in enumerate(track["frames"]):
        for x in moment["texts"]:
            times: dict[str, int] = {}               # "the boat and the sea": the second "the" is a word of its own
            for box in x["words"]:
                times[box[0]] = times.get(box[0], 0) + 1
                shows.setdefault((x["id"], box[0], times[box[0]]), []).append((k, x["opacity"], box))
    out = []
    for (name, _, _), readings in shows.items():
        run: list[tuple[int, float, list]] = []
        for reading in [*readings, None]:
            if run and (reading is None or reading[0] - run[-1][0] > 1):       # it was away in between: a show of its own
                clear = [0.0, *(opacity for _, opacity, _ in run), 0.0]
                out += [(k, name, box) for i, (k, opacity, box) in enumerate(run, start=1) if opacity >= min(0.95, max(clear[i - 1], clear[i + 1]) - 0.01)]
                run = []
            if reading is not None:
                run.append(reading)
    return out


def text_clear(film: Path, track: dict, signs: dict | None, warp: list, letters: bool = True) -> list[str]:
    """headlines and cards never over a sign of the 3D set, and every word, captions too, readable in the finished picture.
    letters=False: the film is too small to judge its letters (under LETTERS_FROM_W wide), only the signs are compared"""
    scale = 2
    f = frames(film, 0, 1080 // scale, 1920 // scale, every=track["every"])
    if abs(len(f) - len(track["frames"])) > 1:
        raise ValueError(f"{film.name} and the page do not belong together: {len(f)} pictures, {len(track['frames'])} readings")
    found: dict[tuple[str, str], str] = {}
    for moment in track["frames"] if signs else []:
        t = moment["t"]
        for x in moment["texts"]:
            if signs and x["id"] != "caption":
                plate = min(round(clock.to_written(t, warp) * signs["fps"]), len(signs["frames"]) - 1)
                for name, x0, y0, x1, y1 in signs["frames"][plate]:
                    if min(x["x1"], x1) > max(x["x0"], x0) and min(x["y1"], y1) > max(x["y0"], y0):
                        found.setdefault((x["id"], name), f"{t:.1f} s: #{x['id']} lies over the sign {name!r} of the 3D set")
    for k, name, (word, x0, y0, x1, y1) in words_to_judge(track) if letters else []:
        left, top, right, bottom = max(0, x0), max(0, y0), min(1080, x1), min(1920, y1)
        inside = max(0, right - left) * max(0, bottom - top)
        if k < len(f) and inside >= 0.9 * (x1 - x0) * (y1 - y0):       # a word that is only coming in is judged when it is there
            box = f[k][top // scale:bottom // scale, left // scale:right // scale]
            if box.size and (c := contrast(box)) < CONTRAST_MIN:
                found.setdefault((name, "contrast"), f"{track['frames'][k]['t']:.1f} s: {word!r} in #{name} has a contrast of {c:.1f} "
                                                     f"(at least {CONTRAST_MIN}), or something lies over it")
    return list(found.values())


def playable(film: Path) -> list[str]:
    """the index (moov) stands before the media (mdat), so the film starts at once"""
    size = film.stat().st_size
    with film.open("rb") as fh:
        while len(head := fh.read(8)) == 8:
            length, kind, used = int.from_bytes(head[:4], "big"), head[4:], 8
            if length == 1:                        # a 64-bit length follows
                length, used = int.from_bytes(fh.read(8), "big"), 16
            if kind == b"moov":
                return []
            if kind == b"mdat" or length < used or fh.tell() - used + length > size:
                break
            fh.seek(length - used, 1)
    return ["the file has its index at the end: players start it late"]
