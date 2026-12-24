"""One film, two clocks. The picture is drawn on the written clock (the times in script.json); the voice sets the real one.

A warp is a list of points [[real_s, written_s], ...]. A new voice changes only the warp: the 3D plate, the expensive part,
is rendered once and played faster or slower between the points. `film.js` uses the same map in the browser.
"""
from __future__ import annotations

from itertools import pairwise

# how much a finished plate may be slowed down or sped up. Taken from films that were watched and accepted (0.46 to 1.53)
SPEED_MIN, SPEED_MAX = 0.45, 1.55
MIN_PIECE_S = 0.05   # shorter pieces are rounding of the warp points, not a speed anybody sees

Warp = list[list[float]]


def to_written(t: float, warp: Warp) -> float:
    """real seconds -> written seconds; past the last point it stays there, before the first one too"""
    if t <= warp[0][0]:
        return warp[0][1]
    for (r0, w0), (r1, w1) in pairwise(warp):
        if t <= r1:
            return w1 if r1 == r0 else w0 + (w1 - w0) * (t - r0) / (r1 - r0)
    return warp[-1][1]


def to_real(w: float, warp: Warp) -> float:
    """written seconds -> the first real second at which the picture reaches them (a pause of the picture: its start)"""
    if w <= warp[0][1]:
        return warp[0][0]
    for (r0, w0), (r1, w1) in pairwise(warp):
        if w <= w1 and w1 > w0:
            return r0 + (r1 - r0) * (w - w0) / (w1 - w0)
    return warp[-1][0]


def warp_points(written: list[float], real: list[float], written_end: float, real_end: float) -> Warp:
    """beat starts meet beat starts, the ends meet, time never runs backwards"""
    points = [[0.0, 0.0], *[[round(r, 3), w] for r, w in zip(real, written, strict=True)], [round(real_end, 3), written_end]]
    out = [points[0]]
    for p in points[1:]:
        if p[0] > out[-1][0] + 1e-3 and p[1] >= out[-1][1]:
            out.append(p)
    return out


def speeds(warp: Warp) -> list[float]:
    """written seconds per real second of every piece in which the picture moves (a hold is not a speed)"""
    return [(w1 - w0) / (r1 - r0) for (r0, w0), (r1, w1) in pairwise(warp) if r1 - r0 > MIN_PIECE_S and w1 > w0]


def plate_frames(length: float, fps: int, count: int, warp: Warp) -> list[int]:
    """the plate frame (1-based, as Blender counts) for every frame of the film"""
    return [min(max(round(to_written(k / fps, warp) * fps), 0), count - 1) + 1 for k in range(round(length * fps))]
