#!/usr/bin/env python3
"""tile_head.py <work dir>: the speaker's head in the face tile of a 9:16 short, measured on the recording before any render.

head_check.py asks on the finished film whether the chin keeps CHIN_AIR px of 1920 over the bottom of the tile. build_edl.py used
to estimate that from the card's face_anchor and a fixed chin, which does not see the speaker lean in: a card passed every check on
the plan and failed after the render, its chin 9 px too low (2026-12-19).

Both sides take ONE measurement (head_measure.py) of the same picture, the tall box of the tile: head_check from the film, this file from the
recording, at the pixels the EDL puts there (source_region: piece -> source second, the zoom of the piece as in assemble.vf_for, the
crop of the tile as in framing.tall_crop). Recording and render agreed within 2 px on the three cards measured on both.

  frame_cards(edl, wd)  for build_edl.py: each card's face_anchor from its worst 0.3 s, lowered from the card's own value only as
                        far as the chin needs, and measured again at the new crop. The hair under the top of the tall box stays
                        with breakout.py (its matte) and tile_fit.py
  whole_check(edl, wd, faces)   the rules of head_check for the time the speaker fills the frame: the sides, the hair, the chin
  python3 tile_head.py --landmarks <picture> ...   the rows of the eyes, the nose and the mouth, for measuring another speaker
  python3 tile_head.py <work dir>   for precheck_short.sh: names the card and the film second. Exit 0 ok, 1 FAIL, 2 nothing
                        measured (the recording cannot be read, no face in a window)
Cache: <work dir>/tile_head.faces.json (recording + size + mtime -> second, region, box, detector sizes -> face in output px).
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import framing
import gfx_types
import timeline
from head_measure import (
    CHIN_AIR,
    DET_SCALES,
    RUN,
    SIDE_AIR,
    STEP_FRAMES,
    TOP_AIR,
    TOP_EDGE,
    WHOLE_DET,
    detect_tile,
    detect_whole,
    face_air,
    head_top,
    run_worst,
    side_air,
    tall_box,
    tile_frames,
    verdict_line,
)

MARGIN_PX = 8  # frame_cards leaves this much more: recording and render differ by a few px
FIT_ROUNDS = 3  # frame_cards: measure, move the anchor, measure again at the new crop
CACHE = "tile_head.faces.json"
DEFAULT_ANCHOR = 0.58  # assemble.py's face_anchor when a split overlay has none


def zoom_at(z, t_rel: float) -> float:
    """the piece's zoom t_rel s into it, as assemble.vf_for renders it (number, or dict a->b smoothstep t0..t1, or keys)"""
    if not isinstance(z, dict):
        return float(z)
    keys = z.get("keys")
    if keys:
        if t_rel <= keys[0][0]:
            return float(keys[0][1])
        for (ta, za), (tb, zb) in itertools.pairwise(keys):
            if t_rel < tb:
                u = min(max((t_rel - ta) / max(tb - ta, 0.001), 0.0), 1.0)
                return za + (zb - za) * u * u * (3 - 2 * u)
        return float(keys[-1][1])
    t0, t1 = z["t0"], max(z["t1"], z["t0"] + 0.05)
    u = min(max((t_rel - t0) / (t1 - t0), 0.0), 1.0)
    return z["a"] + (z["b"] - z["a"]) * u * u * (3 - 2 * u)


def tile_geom(o: dict, w: int, h: int, face_px: float) -> dict:
    """the split tile's crop for overlay o (assemble.py's split group): box, breakout rows, crop rows of rough.mkv"""
    _bx, by, bw, bh = o.get("face_box") or gfx_types.SPLIT["face_box"]
    hr = int(o.get("breakout", 0))
    anc = float(o.get("face_anchor", DEFAULT_ANCHOR))
    bt, ch, y0 = framing.tall_crop(w, h, face_px, bw, bh, hr, anc)
    return {"by": by, "bh": bh, "hr": hr, "bt": bt, "ch": ch, "y0": y0, "anc": anc}


def to_out(r_px: float, g: dict) -> float:
    """a rough.mkv row (px of h) in the 1080x1920 output: the tall box (tile + breakout) from by - hr, scaled bt / ch"""
    return g["by"] - g["hr"] + (r_px - g["y0"]) * g["bt"] / g["ch"]


def chin_air(chin_r: float, g: dict) -> float:
    """px between the chin (rough.mkv row) and the tile's bottom edge in the output"""
    return g["by"] + g["bh"] - to_out(chin_r, g)


def fit_anchor(chin_r: float, o: dict, w: int, h: int, face_px: float, air: float = CHIN_AIR + MARGIN_PX) -> tuple[float, str]:
    """the largest face_anchor (0.01 steps, never above the card's own) that keeps `air` px under the worst chin, and the
    why. Lowering it moves the face up in the tile (the crop starts lower in rough.mkv)."""
    g = tile_geom(o, w, h, face_px)
    if chin_air(chin_r, g) >= air:
        return g["anc"], "ok"
    # chin_air >= air  <=>  y0 >= chin_r - (bh + hr - air) * ch / bt; y0 = face_px - ch * anc (inside the picture)
    y0_min = chin_r - (g["bh"] + g["hr"] - air) * g["ch"] / g["bt"]
    if y0_min > h - g["ch"]:
        return g["anc"], f"no crop keeps {air:.0f} px under the chin (rough row {chin_r:.0f})"
    anc = math.floor((face_px - y0_min) / g["ch"] * 100) / 100
    return anc, f"lowered for the chin (worst frame rough row {chin_r:.0f})"


def card_spans(edl: dict, o: dict) -> list[tuple[dict, float, float, float]]:
    """(segment, source in, source out, film time of the source in) for each piece the card's window covers"""
    out, t = [], 0.0
    a, b = o["at"], o["at"] + o["dur"]
    for sg in edl["segments"]:
        d = timeline.piece_len(sg, bool(edl.get("seg_exact")))
        lo, hi = max(a, t), min(b, t + d)
        if hi > lo and not sg.get("stack"):
            out.append((sg, sg["in"] + lo - t, sg["in"] + hi - t, lo))
        t += d
    return out


def piece_crop(edl: dict, sg: dict, t_src: float, sw: int, sh: int) -> tuple[float, float, float, float]:
    """the recording's pixels (x, y, w, h, source px) that fill the output frame at source time t_src: the piece's crop at
    its zoom, centred on its face point (framing.crop_face; a "track" moves x), as assemble.vf_for cuts it. A dict zoom
    (a punch) is cut inside a first full-height crop of zoom 1 (vf_for's "pre" crop), so its window stays in that crop"""
    fx, fy = framing.crop_face(sg, edl)
    vert = bool(edl.get("vertical"))
    ty = edl.get("face_target_y", 0.40 if vert else None)
    tr = sg.get("track") if vert else None  # vf_for: TX only `if vertical and track`; a 16:9 piece stays static at fx
    if tr:  # assemble.track_expr: the crop's centre x, piecewise linear in the piece's time
        t_rel = t_src - sg["in"]
        fx = tr[0][1] if t_rel < tr[0][0] else tr[-1][1]
        for (t0, x0), (t1, x1) in itertools.pairwise(tr):
            if t0 <= t_rel < t1:
                fx = x0 + (x1 - x0) * (t_rel - t0) / max(t1 - t0, 0.001)
                break
    zz = sg.get("zoom", 1.0)
    z = zoom_at(zz, t_src - sg["in"])
    cw, chs = (sh * 9 / 16 / z, sh / z) if vert else (sw / z, sh / z)
    lo, hi = 0.0, float(sw)
    if isinstance(zz, dict) and vert:  # vf_for: a first 9:16 crop rw wide, the punch cut inside it
        rw = int(sh * 9 / 16) // 2 * 2
        if tr:  # pre crop centred on the track (clamped to the frame), the punch centred in it (rfx 0.5)
            lo = min(max(fx * sw - rw / 2, 0.0), sw - rw); fx = (lo + rw / 2) / sw
        else:
            lo = float(int(min(max(fx * sw - rw / 2, 0), sw - rw)) // 2 * 2)
        hi = lo + rw
    xs = min(max(fx * sw - cw / 2, lo), hi - cw)
    ys = min(max(fy * sh - chs * (ty if ty is not None else fy), 0.0), sh - chs)
    return xs, ys, cw, chs


def source_region(edl: dict, sg: dict, t_src: float, o: dict, sw: int, sh: int) -> tuple[float, float, float, float]:
    """the recording's pixels (x, y, w, h, source px) that end up in the split tile's tall box at source time t_src: the
    piece's 9:16 crop at its zoom (piece_crop) -> rough.mkv rows y0..y0+ch of the tile crop (framing.tall_crop)"""
    w, h = edl.get("w", 1080), edl.get("h", 1920)
    xs, ys, cw, chs = piece_crop({**edl, "vertical": True}, sg, t_src, sw, sh)  # a split tile exists only in a 9:16 film
    g = tile_geom(o, w, h, face_px(edl))
    return xs, ys + g["y0"] / h * chs, cw, g["ch"] / h * chs


class Faces:
    """detect_tile on the recording's region under a tile, per film frame, cached per recording, region and time"""

    def __init__(self, cache: Path):
        self.p = cache
        try:
            self.cache = json.loads(self.p.read_text()) if self.p.exists() else {}
        except (OSError, ValueError):
            self.cache = {}
        self.dirty = False

    @staticmethod
    def key(src: str) -> str:
        """the recording's real file, size and mtime: a link that now points to a repaired recording must not reuse old boxes"""
        real = Path(src).resolve()
        st = real.stat()
        return f"{real}|{st.st_size}|{st.st_mtime_ns}|v3"

    def read(self, src: str, items: list[tuple[float, tuple[float, float, float, float]]], o: dict | None) -> list[dict | None]:
        """faces for (source time, source region) items, in order: a split tile's (o) in output px (detect_tile), or with
        o None the whole frame's in frame fractions (detect_whole, head_check's whole-frame detector)"""
        c = self.cache.setdefault(self.key(src), {})
        tag = f"{tall_box(o)}|{DET_SCALES}" if o is not None else f"whole|{WHOLE_DET}"
        ks = [f"{t:.3f}|{','.join(f'{v:.1f}' for v in r)}|{tag}" for t, r in items]
        miss = [(t, r, k) for (t, r), k in zip(items, ks, strict=True) if k not in c]
        if miss:
            self._read(src, miss, o, c)
        return [c.get(k) for k in ks]

    def _read(self, src: str, miss: list, o: dict | None, c: dict) -> None:
        import cv2
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            raise OSError(f"cannot read {src}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        todo = sorted(miss, key=lambda m: m[0])
        cap.set(cv2.CAP_PROP_POS_MSEC, max(todo[0][0] - 0.5, 0) * 1000)
        i = 0
        while i < len(todo):
            if not cap.grab():
                break
            ft = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if ft + 0.5 / fps < todo[i][0]:
                continue
            while i < len(todo) and todo[i][0] < ft - 0.5 / fps:  # a time the decoder skipped: no frame for it
                c[todo[i][2]] = None; i += 1
            fr = None
            while i < len(todo) and abs(ft - todo[i][0]) <= 0.5 / fps:
                if fr is None:
                    ok, fr = cap.retrieve()
                    if not ok:
                        fr = None
                x, y, w, h = todo[i][1]
                face = None
                if fr is not None:
                    x0, y0 = max(round(x), 0), max(round(y), 0)
                    reg = fr[y0:round(y + h), x0:round(x + w)]
                    face = (detect_tile(reg, o) if o is not None else detect_whole(reg)) if reg.size else None
                c[todo[i][2]] = face; i += 1
        for _t, _r, k in todo[i:]:
            c[k] = None
        cap.release()
        self.dirty = True

    def save(self) -> None:
        if self.dirty:
            tmp = self.p.with_suffix(".part")
            tmp.write_text(json.dumps(self.cache))
            tmp.replace(self.p)


def samples(edl: dict, o: dict, faces: Faces) -> list[tuple[float, dict | None]]:
    """(film time, face in output px or None) for each tile_frames frame of the card, from the recording"""
    import cv2
    spans = card_spans(edl, o)
    out: list[tuple[float, dict | None]] = []
    by_src: dict[str, list] = {}
    dims: dict[str, tuple[int, int]] = {}
    for n in tile_frames(o):
        t = n / 30
        for sg, a, b, t_film in spans:
            if t_film - 1e-6 <= t < t_film + (b - a) - 1e-6:
                src = edl["sources"].get(sg.get("src", "A"), edl["sources"]["A"])
                if src not in dims:
                    cap = cv2.VideoCapture(src)
                    if not cap.isOpened():
                        raise OSError(f"cannot read {src}")
                    dims[src] = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
                    cap.release()
                ts = a + t - t_film
                by_src.setdefault(src, []).append((len(out), ts, source_region(edl, sg, ts, o, *dims[src])))
                out.append((round(t, 3), None))
                break
    for src, items in by_src.items():
        got = faces.read(src, [(ts, r) for _i, ts, r in items], o)
        for (i, _ts, _r), face in zip(items, got, strict=True):
            out[i] = (out[i][0], face)
    return out


def measure(edl: dict, o: dict, faces: Faces) -> dict | None:
    """a card's numbers, the same ones head_check takes on the render: chin, head top and sides, each at its worst 0.3 s"""
    ss = samples(edl, o, faces)
    air = run_worst([(t, face_air(f, o) if f else None) for t, f in ss])
    top = run_worst([(t, head_top(f) if f else None) for t, f in ss])
    # head_check judges the side edge on the whole frame inside a tile card too: the tile face in output px / the width
    side = run_worst([(t, side_air({"x": f["x"] / 1080, "w": f["w"] / 1080}) if f else None) for t, f in ss])
    if air is None or top is None or side is None:
        return None
    return {"air": air[0], "t": air[1], "top": top[0], "t_top": top[1], "side": side[0], "t_side": side[1],
            "n": sum(1 for _t, f in ss if f)}


def to_rough(out_px: float, g: dict) -> float:
    """an output row inside the tall box as a rough.mkv row (to_out's inverse)"""
    return g["y0"] + (out_px - g["by"] + g["hr"]) * g["ch"] / g["bt"]


def split_tiles(edl: dict) -> list[dict]:
    """the overlays assemble.py cuts a face tile for from the picture (face_zoom 1: the tile's rows map 1:1)"""
    if not edl.get("vertical") or edl.get("podcast", False) is not False:
        return []
    return [o for o in edl.get("overlays", []) if o.get("split") and float(o.get("face_zoom", 1.0)) >= 1.0]


def face_px(edl: dict) -> float:
    return (edl.get("face", [0.5, 0.45])[1] + edl.get("face_target_y", 0.40)) / 2 * edl.get("h", 1920)


def frame_cards(edl: dict, wd: Path) -> list[str]:
    """build_edl.py: each split card's face_anchor from its worst 0.3 s. The recording's region under the tile depends on
    the anchor, so the card is measured again at the new anchor (up to FIT_ROUNDS times). Changes edl["overlays"] in place;
    returns the notes"""
    tiles = split_tiles(edl)
    if not tiles:
        return []
    if not Path(edl["sources"]["A"]).is_file():
        return [f"tile_head: {edl['sources']['A']} missing: the framing of the tiles was not measured"]
    w, h, fp = edl.get("w", 1080), edl.get("h", 1920), face_px(edl)
    faces, notes = Faces(wd / CACHE), []
    try:
        for o in tiles:
            a0 = float(o.get("face_anchor", DEFAULT_ANCHOR))
            why, m = "ok", None
            for _ in range(FIT_ROUNDS):
                m = measure(edl, o, faces)
                if m is None:
                    break
                g = tile_geom(o, w, h, fp)
                if m["air"] >= CHIN_AIR + MARGIN_PX:
                    break
                anc, why = fit_anchor(to_rough(g["by"] + g["bh"] - m["air"], g), o, w, h, fp)
                if anc == float(o.get("face_anchor", DEFAULT_ANCHOR)):
                    break
                o["face_anchor"] = anc
            if m is None:
                notes.append(f"tile_head: {o['id']}: no face in its window, face_anchor kept"); continue
            anc = float(o.get("face_anchor", DEFAULT_ANCHOR))
            if anc != a0:
                notes.append(f"tile_head: {o['id']} face_anchor {a0} -> {anc}: {why} at film {m['t']:.1f} s (chin {m['air']:.0f} px)")
            elif why != "ok":
                notes.append(f"tile_head: {o['id']}: {why} at film {m['t']:.1f} s")
    finally:
        faces.save()
    return notes


def check(edl: dict, wd: Path, cache: Path | None = None) -> int:
    tiles = split_tiles(edl)
    faces, rc = Faces(cache or wd / CACHE), 0
    try:
        if not tiles:
            print("tile_head: no split face tile in the EDL")
        rc = whole_check(edl, wd, faces)  # every non-stack piece is assemble.vf_for's crop, podcast too (film_piece skips stacks)
        for o in tiles:
            m = measure(edl, o, faces)
            if m is None:
                print(f"FAIL {o['id']} ({o['at']:.1f}-{o['at'] + o['dur']:.1f} s): no face found in the recording under the card: nothing measured"); rc = max(rc, 2); continue
            print(verdict_line("plan", o, m["air"], m["t"]))
            bad = m["air"] < CHIN_AIR or m["top"] < TOP_EDGE or m["side"] < SIDE_AIR
            print(f"{'FAIL' if bad else 'ok'} {o['id']} ({o['at']:.1f}-{o['at'] + o['dur']:.1f} s, face_anchor {o.get('face_anchor', DEFAULT_ANCHOR)}, {m['n']} frames): "
                  f"chin {m['air']:.0f} px over the tile's bottom edge at film {m['t']:.1f} s (worst {RUN * STEP_FRAMES / 30:.1f} s, want >= {CHIN_AIR}), "
                  f"head top (landmarks) at y {m['top']:.0f} at film {m['t_top']:.1f} s (want >= {TOP_EDGE:.0f}), "
                  f"head side gap {m['side']:.3f} at film {m['t_side']:.1f} s (want >= {SIDE_AIR})")
            if bad:
                rc = max(rc, 1)
    finally:
        faces.save()
    return rc


def face_spans(edl: dict, wd: Path) -> tuple[list, list]:
    """head_check's windows from the EDL: skip = full-screen cards without the speaker (no face_box) and stock b-roll; dense =
    the other face-box cards (face_zoom < 1), measured on the render only. One function for both gates (head_check imports it)"""
    specs: dict = {}
    try:
        sp = Path(edl["gfx_specs"])
        specs = {s["id"]: s for s in json.loads((sp if sp.is_absolute() else wd / sp).read_text())}
    except (OSError, ValueError, KeyError, TypeError):
        pass  # no specs file (or gfx_specs null): no graphics to skip
    full = [o for o in edl.get("overlays", []) if gfx_types.is_full(specs.get(o["id"], {}))]
    skip = [(o["at"], o["at"] + o["dur"]) for o in full if not specs.get(o["id"], {}).get("face_box")]
    skip += [(b["at"], b["at"] + b["dur"]) for b in edl.get("broll", [])]
    tiles = split_tiles(edl)
    dense = [(o["at"], o["at"] + o["dur"]) for o in full if specs.get(o["id"], {}).get("face_box") and o not in tiles]
    return skip, dense


def film_piece(edl: dict, t: float) -> tuple[dict, float] | None:
    """(segment, source time) shown at film time t, None in a stacked (podcast) piece or past the end"""
    t0 = 0.0
    for sg in edl["segments"]:
        d = timeline.piece_len(sg, bool(edl.get("seg_exact")))
        if t0 - 1e-6 <= t < t0 + d - 1e-6:
            return (None if sg.get("stack") else (sg, sg["in"] + t - t0))
        t0 += d
    return None


def whole_samples(edl: dict, wd: Path, faces: Faces) -> list[tuple[float, dict | None]]:
    """(film time, whole-frame face or None) every STEP_FRAMES-th film frame where the speaker fills the frame: outside
    head_check's skip windows (+-0.3 s), the split tiles (their own rule above) and the other face-box cards"""
    import cv2
    skip, dense = face_spans(edl, wd)
    away = [(a - 0.3, b + 0.3) for a, b in skip] + [(o["at"], o["at"] + o["dur"]) for o in split_tiles(edl)] + dense
    total = sum(timeline.piece_len(sg, bool(edl.get("seg_exact"))) for sg in edl["segments"])
    out: list[tuple[float, dict | None]] = []
    by_src: dict[str, list] = {}
    dims: dict[str, tuple[int, int]] = {}
    for n in range(math.ceil(0.5 * 30), math.floor((total - 0.5) * 30) + 1):
        t = n / 30
        if n % STEP_FRAMES or any(a <= t <= b for a, b in away):
            continue
        hit = film_piece(edl, t)
        if hit is None:
            continue
        sg, ts = hit
        src = edl["sources"].get(sg.get("src", "A"), edl["sources"]["A"])
        if src not in dims:
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                raise OSError(f"cannot read {src}")
            dims[src] = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
            cap.release()
        by_src.setdefault(src, []).append((len(out), ts, piece_crop(edl, sg, ts, *dims[src])))
        out.append((round(t, 3), None))
    for src, items in by_src.items():
        got = faces.read(src, [(ts, r) for _i, ts, r in items], None)
        for (i, _ts, _r), face in zip(items, got, strict=True):
            out[i] = (out[i][0], face)
    return out


def whole_check(edl: dict, wd: Path, faces: Faces) -> int:
    """head_check's rules for the whole frame, from the recording: the sides (SIDE_AIR), the head top (head_top >= TOP_AIR) and,
    in a 9:16 film, the chin (box bottom >= CHIN_AIR of 1920), each on its worst 0.3 s. A short passed every check on its plan
    and failed after the render, the head over the right edge (2026-12-19): the plan had the face at 0.5 of the width, the
    speaker sat at 0.52-0.56, and a punch-in of 1.12 did the rest; only the tiles were looked at"""
    ss = whole_samples(edl, wd, faces)
    if not ss:  # head_check's rule: a film that is cards from start to end has nothing to check and passes
        print("whole frame: no full-face time outside cards, nothing to check"); return 0
    side = run_worst([(t, side_air(f) if f else None) for t, f in ss])
    top = run_worst([(t, head_top(f) if f else None) for t, f in ss])
    vert = bool(edl.get("vertical"))
    chin = run_worst([(t, (1 - (f["y"] + f["h"])) * 1920 if f else None) for t, f in ss]) if vert else None
    n = sum(1 for _t, f in ss if f)
    if side is None or top is None:
        print(f"FAIL whole frame: no face in {len(ss)} full-face frames of the recording: nothing measured"); return 2
    bad = side[0] < SIDE_AIR or top[0] < TOP_AIR or (chin is not None and chin[0] < CHIN_AIR)
    print(f"{'FAIL' if bad else 'ok'} whole frame ({n} of {len(ss)} frames): head side gap {side[0]:.3f} at film {side[1]:.1f} s "
          f"(want >= {SIDE_AIR}), head top (landmarks) {top[0]:.3f} at film {top[1]:.1f} s (want >= {TOP_AIR})"
          + (f", chin {chin[0]:.0f} px at film {chin[1]:.1f} s (want >= {CHIN_AIR})" if chin else ""))
    return 1 if bad else 0


DENSE_STEP = 0.1  # s, inside the face tile of a card: a grid of 1.5 s missed a lean-in of half a second


def sample_times(dur: float, step: float, skip: list, dense: list) -> list[float]:
    """the regular grid every step s plus every DENSE_STEP s inside the dense windows, minus the skipped spans"""
    ts = {round(0.5 + k * step, 2) for k in range(int(max(dur - 1, 0) / step) + 1)}
    for a, b in dense:
        ts |= {round(a + k * DENSE_STEP, 2) for k in range(int((b - a) / DENSE_STEP) + 1)}
    return sorted(t for t in ts if 0.5 <= t < dur - 0.5 and not any(a - 0.3 <= t <= b + 0.3 for a, b in skip))


def landmark_rows(picture: Path) -> dict[str, float] | None:
    """for measuring another speaker (docs/another-speaker.md): the rows, in px of the picture, where the detector sees the eyes,
    the nose and the mouth; None when it sees no face"""
    import cv2
    img = cv2.imread(str(picture))
    if img is None:
        raise OSError(f"cannot read {picture}")
    f = detect_whole(img)
    if f is None:
        return None
    lm, h = f["lm"], img.shape[0]
    return {"eyes": round((lm[0][1] + lm[1][1]) / 2 * h, 1), "nose": round(lm[2][1] * h, 1), "mouth": round((lm[3][1] + lm[4][1]) / 2 * h, 1)}


def main(argv: list[str]) -> int:
    if argv[:1] == ["--landmarks"]:
        if not argv[1:]:
            print("usage: tile_head.py --landmarks <picture> [...]"); return 2
        seen = 0
        for a in argv[1:]:
            r = landmark_rows(Path(a)); seen += r is not None
            print(f"{a}: " + (", ".join(f"{k} {v:g}" for k, v in r.items()) if r else "no face found"))
        return 0 if seen else 2
    wd = Path(argv[0] if argv else ".").resolve()
    edl = json.loads((wd / "edl.json").read_text())
    try:
        return check(edl, wd)
    except OSError as e:
        print(f"tile_head: {e}: nothing measured"); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

