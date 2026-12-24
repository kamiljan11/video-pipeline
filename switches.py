#!/usr/bin/env python3
"""Screen switches of a 16:9 film: one soft change, every layer of a screen together, nothing left on a frame.

Kamil 2026-12-14 (dry of the koszt AI long, NOTES_LOG 198): "jak przelaczasz sie na longu miedzy ekranami to rob to jakos
plynniej ... nie w tym samym czasie sie rzeczy przenosza i zostaja jakies czesci na mili sekundy ... bramke postawic".
What the dry showed, frame by frame: the corner circle came 0.25 s after its card and left 0.3 s before it (a pop both
ways), a source window cut in hard, and between two screens the bare face flashed for 0-0.9 s (59 of 101 switches).

A screen = a card (EDL "overlays") or a source window (EDL "srcwin"). The rules, all decided here:
- a screen that ends less than MIN_FACE_S before the next one starts does not go back to the face: it stays until the next
  one is in ("under": the next covers the frame, the old one is cut hidden) or leaves while the next comes ("with")
- the corner circle is on for the whole span of its screens and fades with them (circle_spans, alpha_expr: assemble.py)
- a source window fades like a card (source_window.filters reads "fade_in" / "fade_out" / "end")

  python3 switches.py check <edl.json>            the plan: no short face flash between two screens (exit 1 + list)
  python3 switches.py frames <film.mp4> <edl.json>  the picture: no layer pops in one frame at a switch (exit 1 + list)
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

SWITCH_S = 0.35  # a screen's fade, in and out (gfx/count_lib.mjs FADE_OUT; a full card's own entry takes the same 11 frames)
UNDER_S = 0.4  # a screen under an incoming one that covers the frame is held this long after its start (the new one is in)
MIN_FACE_S = 1.0  # a face shot shorter than this between two screens is a flash, not a shot
REACH_S = 0.5  # a screen that starts more than this before another one ends lies over it on purpose (a lower third on a card)
TAIL_FRAMES = 11  # frames at the end of a card file that carry its own fade-out (0.35 s at 30 fps, one spare)
EASE_POW = 0.6  # the circle's fade-in follows a card's CSS "ease" over SWITCH_S: (1 - cos(pi * p^EASE_POW)) / 2, within 0.07 of it
FPS = 30


def screens(edl: dict) -> list[dict]:
    """every screen of the film in start order: {"id", "at", "end", "opaque" (covers the frame), "z" (drawn over lower z),
    "pip" (the corner circle is on), "ref" (its EDL entry), "win" (a source window)}"""
    out = [{"id": e["id"], "at": e["at"], "end": e.get("end", e["at"] + e["dur"]), "opaque": True, "z": 0, "pip": True, "ref": e, "win": True}
           for e in edl.get("srcwin") or []]
    out += [{"id": o.get("id", f"card{k}"), "at": o["at"], "end": o["at"] + o["dur"], "opaque": bool(o.get("pip")), "z": 1 + k,
             "pip": bool(o.get("pip")), "ref": o, "win": False}
            for k, o in enumerate(edl.get("overlays") or []) if "dur" in o]
    return sorted(out, key=lambda s: (s["at"], s["z"]))


def _next(a: dict, sc: list[dict]) -> dict | None:
    """the screen `a` hands the frame to: the first one that starts after it and not more than REACH_S before its end"""
    return next((b for b in sc if b is not a and b["at"] > a["at"] and b["at"] >= a["end"] - REACH_S), None)


def _hidden(a: dict, sc: list[dict]) -> bool:
    """`a` ends under a screen that covers the frame: nobody sees it leave"""
    return any(c is not a and c["opaque"] and c["z"] > a["z"] and c["at"] < a["end"] - REACH_S and c["end"] > a["end"] for c in sc)


def _pairs(sc: list[dict], busy: Sequence[tuple[float, float]]):
    """(a, b, gap) for every screen `a` that leaves less than MIN_FACE_S before `b` comes, seen, with no b-roll between"""
    for a in sc:
        b = _next(a, sc)
        if b is None or b["at"] - a["end"] >= MIN_FACE_S or _hidden(a, sc):
            continue
        if any(x < b["at"] and y > a["end"] for x, y in busy if b["at"] > a["end"]):
            continue
        yield a, b, b["at"] - a["end"]


def join(edl: dict, busy: Sequence[tuple[float, float]] = ()) -> list[str]:
    """Joins every short switch of the EDL in place. Cards get a new "dur" and "switch": "under" (the file's own fade-out is
    dropped, the last full frame held, cut under the next screen) or "with" (held, then faded while the next one comes);
    windows get "end" and "fade_out" / "fade_in". Returns "a -> b mode ±s" per switch."""
    sc, log = screens(edl), []
    for a, b, gap in list(_pairs(sc, list(busy))):
        if a["z"] > b["z"]:  # a card over an incoming window: the card fades, the window is already under it
            mode = "with"
            if a["opaque"]: b["ref"]["fade_in"] = False
        else:
            mode = "under" if b["opaque"] else "with"
        end = round(b["at"] + (UNDER_S if mode == "under" else SWITCH_S), 3)
        if a["win"]:
            a["ref"]["end"] = end; a["ref"]["fade_out"] = mode == "with"
        else:
            a["ref"]["dur"] = round(end - a["at"], 3); a["ref"]["switch"] = mode
        log.append(f"{a['id']} -> {b['id']} {mode} {end - a['end']:+.2f}")
        a["end"] = end
    return log


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:05.2f}"


def problems(edl: dict) -> list[str]:
    """the plan gate: every switch that would still show the face for a blink, and every circle that is not its screen's"""
    out, sc = [], screens(edl)
    busy = [(x["at"], x["at"] + x["dur"]) for x in edl.get("broll") or [] if isinstance(x, dict) and "at" in x and "dur" in x]
    for a, b, gap in _pairs(sc, busy):  # the same b-roll spans build_edl gives join(): a switch it left alone is no flash
        joined = (a["ref"].get("switch") in ("under", "with")) if not a["win"] else "end" in a["ref"]
        if joined and min(abs(a["end"] - b["at"] - UNDER_S), abs(a["end"] - b["at"] - SWITCH_S)) < 0.002:
            continue
        out.append(f"{_mmss(b['at'])} {a['id']} -> {b['id']}: the face shows for {max(gap, 0):.2f} s between two screens "
                   f"(under {MIN_FACE_S} s is a flash): join them (switches.join in build_edl.py) or leave {MIN_FACE_S} s of face")
    return out


def circle_spans(edl: dict) -> list[tuple[float, float, str]]:
    """when the corner circle is on: (from, to, curve of its fade-in) per run of screens with a circle, runs that touch
    joined ("ease" = a card's entry, "lin" = a window's)"""
    out: list[list] = []
    for s in (x for x in screens(edl) if x["pip"]):
        if out and s["at"] <= out[-1][1] + 0.002:
            out[-1][1] = max(out[-1][1], s["end"])
        else:
            out.append([s["at"], s["end"], "lin" if s["win"] else "ease"])
    return [(round(a, 3), round(b, 3), c) for a, b, c in out]


def alpha_expr(spans: list[tuple[float, float, str]], E: str = "\\") -> str:
    """ffmpeg expression (variable T) of the circle's opacity 0..1: in over SWITCH_S from each span's start, out over its last
    SWITCH_S, as the screen under it. E: the escape before every comma of a filter graph."""
    c = f"{E},"
    parts = []
    for a, b, curve in spans:
        p = f"clip((T-{a:.3f})/{SWITCH_S}{c}0{c}1)"
        fin = f"(1-cos(PI*pow({p}{c}{EASE_POW})))/2" if curve == "ease" else p
        parts.append(f"between(T{c}{a:.3f}{c}{b:.3f})*min({fin}{c}clip(({b:.3f}-T)/{SWITCH_S}{c}0{c}1))")
    return "+".join(parts) or "0"


# --- the picture gate -----------------------------------------------------------------------------------------------------
GRID = (16, 9)  # tiles of the frame the jumps are measured in
FFMPEG_TIMEOUT = 300  # s to read the frames around one switch
POP = 26.0  # mean grey levels (0..255) a tile may jump in ONE frame with still frames before and after it
STILL = 0.34  # ... "still": both neighbours changed less than this share of the jump (a fade spreads over 10 frames)
POP_TILES = 14  # tiles that jump together (of 144): the corner circle is 19-22, a window the frame; a word written on its beat is 2-12
AROUND = (0.25, 0.75)  # seconds before / after a screen's start and end that are looked at


def _greys(video: str, t0: float, dur: float) -> list[bytes]:
    w, h = GRID[0] * 10, GRID[1] * 10
    # the film's own frames, one by one: an fps filter after the seek doubled some and dropped others (a fade read as steps)
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(t0, 0):.3f}", "-t", f"{dur:.3f}", "-i", video, "-fps_mode", "passthrough", "-vf",
                            f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=False, timeout=FFMPEG_TIMEOUT)
    except subprocess.TimeoutExpired:
        sys.exit(f"switches: ffmpeg did not read {video} at {t0:.2f} s in {FFMPEG_TIMEOUT} s")
    if r.returncode:
        sys.exit(f"switches: ffmpeg cannot read {video}: {r.stderr.decode(errors='replace')[:200]}")
    n = w * h
    return [r.stdout[i:i + n] for i in range(0, len(r.stdout) - n + 1, n)]


def _tiles(f: bytes) -> list[float]:
    w = GRID[0] * 10
    out = []
    for ty in range(GRID[1]):
        for tx in range(GRID[0]):
            s = 0
            for y in range(ty * 10, ty * 10 + 10):
                s += sum(f[y * w + tx * 10:y * w + tx * 10 + 10])
            out.append(s / 100)
    return out


def pops(tiles: Sequence[Sequence[float]]) -> list[tuple[int, int]]:
    """(frame index, tiles that jumped) for every frame where POP_TILES or more tiles change by POP grey levels at once and
    stand still before and after: a layer that was cut in or out, not faded"""
    d = [[abs(x - y) for x, y in zip(p, q, strict=True)] for p, q in zip(tiles[1:], tiles, strict=False)]
    out = []
    for i in range(1, len(d) - 1):
        n = sum(1 for k, j in enumerate(d[i]) if j >= POP and d[i - 1][k] < STILL * j and d[i + 1][k] < STILL * j)
        if n >= POP_TILES: out.append((i + 1, n))
    return out


def cut_times(edl: dict) -> list[float]:
    """film seconds of the cuts between the recording's pieces (a jump of the face there is the cut, not a layer)"""
    import timeline
    t, out = 0.0, []
    for s in edl["segments"][:-1]:
        t += timeline.piece_len(s, edl.get("seg_exact", False))
        out.append(t)
    return out


def frame_problems(video: str, edl: dict) -> list[str]:
    cuts, out, seen = cut_times(edl), [], set()
    marks = sorted({round(t, 3) for s in screens(edl) for t in (s["at"], s["end"])})
    for m in marks:
        t0 = max(m - AROUND[0], 0)
        fr = [_tiles(f) for f in _greys(video, t0, AROUND[0] + AROUND[1])]
        for i, n in pops(fr):
            t = t0 + i / FPS
            if any(abs(t - c) < 1.5 / FPS for c in cuts) or any(abs(t - x) < 2.5 / FPS for x in seen):
                continue
            seen.add(t)
            who = min(screens(edl), key=lambda s: min(abs(s["at"] - t), abs(s["end"] - t)))
            out.append(f"{_mmss(t)} near {who['id']}: {n} tiles of the frame change in one frame (a layer cut in or out, not faded)")
    return out


def main(argv: list[str]) -> int:
    if (len(argv), argv[1:2]) not in ((3, ["check"]), (4, ["frames"])):
        print(__doc__, file=sys.stderr); return 2
    edl = json.loads(Path(argv[-1]).read_text())
    if edl.get("vertical") or edl.get("h", 0) > edl.get("w", 1):  # a short's cards follow its own formats and cuts
        print("switches: a 9:16 film, not checked"); return 0
    what = "switches" if argv[1] == "check" else "switch frames"
    bad = problems(edl) if argv[1] == "check" else frame_problems(argv[2], edl)
    for b in bad: print(f"{what}: {b}")
    print(f"{what}: {'FAILED ' + str(len(bad)) if bad else 'ok'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
