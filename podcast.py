#!/usr/bin/env python3
"""podcast.py edl.json: the framing pass for a two-person podcast (plan "podcast", ADR-0031), run by face_track.py in its place.

face_track.py frames one speaker. Here the EDL's pieces are cut again where the shot changes (podcast_shots.py), and every
piece gets the fields assemble.py already reads, so the render needs no second code path for a single shot:
- 16:9 "L" / "R": "face" = that person's face, "zoom" = single_zoom: a punch-in from the wide shot (virtual multicam); from
  drift_min_s on, a slow push in / pull out by turns on top of it (single_drift, drift_per_s)
- 16:9 "wide": "face" = between the two faces, "zoom" = wide_zoom (the two-shot)
- 9:16 "L" / "R": "face" = that person's face, the zoom build_edl gave the piece (punch-ins, drift; base 1 = the
  full-height 9:16 window holds one face), its times moved to where the piece starts (shift_zoom)
- 9:16 "stack": "stack" = [[fx, fy] of L, [fx, fy] of R]: assemble.py puts L in the top half and R in the bottom half;
  never under a 9:16 card (the box or circle under it holds one face): the speaker's single shot there
plus "shot", "spk" (who has the floor) and "head" (the box head_check.py looks for). A 16:9 side card (gfx_types.SIDE_BOX)
over a wide shot would cover one person: the shot under it becomes the speaker's single shot (face centred by the crop,
critic C2 knows it, ADR-0031).
The shot rules run on FILM time (only the kept words, joined as the film plays), so the opening wide, the hold and the
cutaways count what the viewer sees; a shot change is moved to the nearest pause between words (each piece fades its
sound in and out over 12 ms in assemble.py: never inside a word).
Speakers come from podcast_faces.py (mouth motion), cached in podcast_spk.json next to the EDL; podcast_fix.json there
overrides stretches by hand ([[t0, t1, "L"|"R"], ...], recording seconds).
"""
import hashlib
import json
import os
import sys
from itertools import pairwise
from pathlib import Path

import edl_guard
import podcast_faces
import podcast_shots
import timeline
from gfx_types import SIDE_BOX

FPS = 30
PUNCH_S = 1.0  # a zoom move shorter than this is a punch on a word (build_edl emph: 0.3 s), longer = a drift
SNAP_S = 1.0  # a shot change moves at most this far to reach a pause between words
ALGO = 2  # bump when podcast_faces' speaker or box logic changes: the cache is then measured again


def ranges_of(segments):
    """the recording stretches the film uses, merged where they touch"""
    out = []
    for s in sorted(segments, key=lambda s: s["in"]):
        if out and s["in"] <= out[-1][1] + 0.05: out[-1][1] = max(out[-1][1], s["out"])
        else: out.append([s["in"], s["out"]])
    return out


def film_starts(segments, exact):
    """film second where each piece starts (timeline.piece_len: whole frames with seg_exact)"""
    acc, out = 0.0, []
    for s in segments:
        out.append(acc); acc += timeline.piece_len(s, exact)
    return out, acc


def film_words(words, spk, segments, starts):
    """the kept words on film time: (from, to, text) and their speakers, in film order"""
    fw, fs = [], []
    for s, f0 in zip(segments, starts, strict=True):
        for (a, b, t), k in zip(words, spk, strict=True):
            if s["in"] <= (a + b) / 2 < s["out"]:
                fw.append((f0 + max(a, s["in"]) - s["in"], f0 + min(b, s["out"]) - s["in"], t)); fs.append(k)
    return fw, fs


def snap(shots, fw, cuts):
    """move every shot change to the nearest pause between words (or piece join) within SNAP_S"""
    gaps = [(x[1] + y[0]) / 2 for x, y in pairwise(fw) if y[0] >= x[1]] + list(cuts)
    if not gaps or len(shots) < 2: return shots
    out = [list(x) for x in shots]
    for i in range(1, len(out)):
        x = out[i][0]; g = min(gaps, key=lambda g: abs(g - x))
        if abs(g - x) <= SNAP_S and out[i - 1][0] < g < out[i][1]: out[i - 1][1] = out[i][0] = round(g, 3)
    return podcast_shots.merge(out)


def split_points(seg, f0, shots):
    """film-time shot changes inside a piece -> recording seconds, on whole frames from the piece start; the last piece
    keeps the frame count of the piece it came from (timeline.piece_frames rounds each piece: a .5 tie is avoided)"""
    a, b = seg["in"], seg["out"]; total = timeline.piece_frames(seg)
    ns = []
    for x0, _, _ in shots[1:]:
        n = round((x0 - f0) * FPS)
        if 0 < n < total and (not ns or n > ns[-1]): ns.append(n)
    if ns and ns[-1] + timeline.piece_frames({"in": a + ns[-1] / FPS, "out": b}) != total:
        ns[-1] += 1 if ns[-1] + 1 < total else -1
        if len(ns) > 1 and ns[-1] <= ns[-2]: ns.pop()
    return [round(a + n / FPS, 6) for n in ns]


def centre(box):
    x, y, w, h = box
    return [round(x + w / 2, 4), round(y + h / 2, 4)]


def head(box):
    """face box grown for hair and chin (like face_track.py), as x0, y0, x1, y1"""
    x, y, w, h = box
    return [round(v, 4) for v in (x - 0.15 * w, y - 0.6 * h, x + w * 1.15, y + h * 1.25)]


def frame_piece(p, shot, spk, faces, cfg, vertical):
    """the assemble.py fields of one piece; faces {"L": box, "R": box}. One face only: its single shot (a stack would show
    the same person twice). No face: the piece stays as build_edl made it and the report counts it."""
    for k in ("track", "stack", "shot", "spk", "pip_head"): p.pop(k, None)  # a re-run on the same EDL must not keep an old stack
    if not faces: return p
    if len(faces) == 1 and shot in ("stack", "wide", "L", "R"):
        shot = next(iter(faces))
    p["shot"], p["spk"] = shot, spk
    # the corner window over a full-screen card shows who explains (Kamil 2026-11-22: "w prawym dolnym powinna byc osoba
    # ktora akurat tlumaczy"): the speaker's head, not "head" (a wide shot's head is both people's box: the window sat between them)
    if spk in faces: p["pip_head"] = head(faces[spk])
    if shot == "stack":
        p["stack"] = [centre(faces["L"]), centre(faces["R"])]; p["zoom"] = 1.0
        p["face"], p["head"] = centre(faces[spk]), head(faces[spk]); return p
    if shot == "wide":
        (lx, ly), (rx, ry) = centre(faces["L"]), centre(faces["R"])
        p["face"] = [round((lx + rx) / 2, 4), round((ly + ry) / 2, 4)]
        hl, hr = head(faces["L"]), head(faces["R"]); p["head"] = [min(hl[0], hr[0]), min(hl[1], hr[1]), max(hl[2], hr[2]), max(hl[3], hr[3])]
        p["zoom"] = 1.0 if vertical else cfg["wide_zoom"]; return p
    p["face"], p["head"] = centre(faces[shot]), head(faces[shot])
    p["zoom"] = 1.0 if vertical else cfg["single_zoom"]
    return p


def shift_zoom(z, off: float, d: float):
    """build_edl's zoom of a piece cut `off` seconds into its EDL segment, `d` seconds long: its move times are relative
    to the segment start, so they move back by `off`; a move over before the piece starts is its end level, one that starts
    after the piece ends is its start level (assemble.vf_for holds a before t0 and b after t1 the same way)"""
    if not isinstance(z, dict): return z
    if z.get("keys"):
        return {**z, "keys": [[round(t - off, 3), v] for t, v in z["keys"]], "t0": round(z["t0"] - off, 3), "t1": round(z["t1"] - off, 3)}
    t0, t1 = z["t0"] - off, z["t1"] - off
    if t1 <= 0: return z["b"]
    if t0 >= d: return z["a"]
    return {**z, "t0": round(t0, 3), "t1": round(t1, 3)}


def is_punch(z) -> bool:
    """a quick move on a word (build_edl "emph": t1 - t0 under PUNCH_S, or a keyed grammar move), not a slow drift"""
    return isinstance(z, dict) and (bool(z.get("keys")) or z["t1"] - z["t0"] < PUNCH_S)


def scaled(z, k: float):
    """the same move on a k times tighter shot: a punch of 1.0 -> 1.12 on the wide is 1.8 -> 2.016 on a 1.8 single"""
    if not isinstance(z, dict): return round(z * k, 4)
    out = {**z, "a": round(z["a"] * k, 4), "b": round(z["b"] * k, 4)}
    if z.get("keys"): out["keys"] = [[t, round(v * k, 4)] for t, v in z["keys"]]
    return out


PUNCH_HOLD = 1.0  # a punch is seen at least this long on the face before a card may come in over it
PUNCH_MAX = 1.38  # the tightest punch on the wide shot (build_edl's cap); a single scales it by its own level


def word_punches(z: float, hits: list[dict]) -> "float | dict":
    """the piece's punch-ins (build_edl "word_punches", times from the piece start): on each word the shot jumps back to
    its own level z and pushes in by amt over speed s, held until the next one (editing grammar: snap back, punch again;
    the same keys build_edl's beat grammar writes) or until "until", where a card comes in. One punch = a plain move;
    none = z unchanged"""
    if not hits: return z
    def top(amt: float) -> float: return round(min(z * (1 + amt), z * PUNCH_MAX), 4)
    if len(hits) == 1 and hits[0].get("until") is None:
        h = hits[0]
        return {"a": z, "b": top(h["amt"]), "t0": round(h["t"], 3), "t1": round(h["t"] + h["speed"], 3)}
    keys, cur = [[0.0, z]], z
    for h in hits:
        t = max(h["t"], keys[-1][0] + 0.2)
        if cur != z: keys.append([round(t - 0.034, 3), cur])
        keys += [[round(t, 3), z], [round(t + h["speed"], 3), top(h["amt"])]]
        cur = keys[-1][1]
        if h.get("until") is not None:  # a card comes in: the shot is back on its level on that frame (the card hides the jump)
            keys += [[round(h["until"] - 0.034, 3), cur], [round(h["until"], 3), z]]; cur = z
    return {"a": z, "b": max(v for _, v in keys), "t0": keys[1][0], "t1": keys[2][0], "keys": keys}


def piece_punches(punches: list[dict], no_punch: list[tuple], fa: float, fb: float, stacked: bool) -> tuple[list[dict], int]:
    """the word punches (film times) of the piece [fa, fb) -> (punches in piece time, how many a card would cover).
    A stack takes none (two faces, no zoom); a punch that cannot finish its move before the cut is left out; a card over
    the word or the PUNCH_HOLD after it = no punch; a card later in the piece = "until": back to the shot's level there"""
    if stacked: return [], 0
    hits = [{**h, "t": h["t"] - fa} for h in punches if fa <= h["t"] < fb - h["speed"]]
    ok = [h for h in hits if not any(c0 < fa + h["t"] + h["speed"] + PUNCH_HOLD and fa + h["t"] - 0.2 < c1 for c0, c1 in no_punch)]
    for i, h in enumerate(ok):
        end = fa + ok[i + 1]["t"] if i + 1 < len(ok) else fb
        cut = [c0 for c0, _ in no_punch if fa + h["t"] < c0 < end]
        if cut: h["until"] = round(min(cut) - fa, 3)
    return ok, len(hits) - len(ok)


def piece_zoom(p: dict, carried, ok: "list[dict] | None", vertical: bool, d: float, cfg: dict, drifts: int):
    """the zoom of a framed piece -> (zoom, drift count). ok = its podcast word punches (None: the EDL has none, build_edl
    put its punches on the segments); a single without a punch drifts (16:9) or keeps build_edl's zoom (9:16)"""
    single = p.get("shot") in ("L", "R")
    if ok:
        base = p["zoom"] if isinstance(p["zoom"], (int, float)) else p["zoom"]["a"]
        return word_punches(float(base), ok), drifts
    if ok is None and not vertical and single and is_punch(carried):
        # the punch build_edl put on a word, on the single's own level (long.punch counts it)
        return scaled(carried, cfg["single_zoom"] / carried["a"]), drifts
    if not vertical and single: return single_drift(p["zoom"], d, cfg, drifts), drifts + 1
    if vertical and single: return carried, drifts  # 9:16 single: the punch-ins and drift build_edl gave the words (short.punch)
    return p["zoom"], drifts


def single_drift(z: float, d: float, cfg: dict, n: int) -> "float | dict":
    """16:9 single shot: a slow push in (even n) or pull out (odd n) over the whole piece, so a held face keeps a little
    life (Kamil 2026-11-22: "bardziej sie bawic tymi zoomami ... delikatnie"). The move grows with the piece
    (drift_per_s) up to single_drift and never goes wider than single_zoom, so the face stays as large as in a still shot.
    Pieces under drift_min_s stay still: a move that short reads as a jolt."""
    if d < cfg["drift_min_s"]: return z
    amt = round(min(cfg["single_drift"], cfg["drift_per_s"] * d), 3)
    a, b = (z, round(z + amt, 3)) if n % 2 == 0 else (round(z + amt, 3), z)
    return {"a": a, "b": b, "t0": 0.0, "t1": round(d, 3)}


def specs_of(E):
    f = E.get("gfx_specs")
    specs = json.loads(Path(f).read_text()) if f and os.path.isfile(f) else {}
    return {s.get("id"): s for s in specs} if isinstance(specs, list) else specs


def card_spans(E, specs):
    """film-time spans of 16:9 cards over the side of the picture (they would cover one of the two people)"""
    return [(o["at"], o["at"] + o["dur"]) for o in E.get("overlays", [])
            if (specs.get(o.get("id")) or {}).get("type") in SIDE_BOX and (specs.get(o.get("id")) or {}).get("canvas") != "v"]


def faces_lookup(faces_by_window):
    """{"t0-t1": {"L": box, "R": box}} (recording seconds) -> faces_at(t): the window holding t, else the nearest one"""
    wins = sorted((tuple(map(float, k.split("-"))), v) for k, v in faces_by_window.items())
    def faces_at(t):
        hit = [v for (a, b), v in wins if a - 0.05 <= t <= b + 0.05]
        if hit: return hit[0]
        return min(wins, key=lambda w: min(abs(t - w[0][0]), abs(t - w[0][1])))[1] if wins else {}
    return faces_at


def reframe(E, spk_words, words, faces_by_window, cfg):
    """the EDL with its pieces cut at shot changes and framed; pure (tests call it without video) -> (EDL, shots, report)"""
    vertical, exact = bool(E.get("vertical")), bool(E.get("seg_exact"))
    segs = E["segments"]; starts, _ = film_starts(segs, exact)
    fw, fs = film_words(words, spk_words, segs, starts)
    tn = podcast_shots.turns(fw, fs, cfg)
    if not tn: sys.exit("podcast: no speaker found for any kept word (no faces?): fix with podcast_fix.json")
    shots = podcast_shots.short_shots(tn, cfg) if vertical else podcast_shots.long_shots(tn, cfg)
    shots = snap(shots, fw, starts[1:])
    faces_at = faces_lookup(faces_by_window)
    specs = specs_of(E)
    sides = [] if vertical else card_spans(E, specs)
    # 9:16: a card (split box, corner circle, full card) shows one face cut from the picture under it, so no stack there
    # (both people in a box under the card = two half faces); the end board is after the speech and counts no face
    vcards = [(o["at"], o["at"] + o["dur"]) for o in E.get("overlays", [])
              if vertical and (specs.get(o.get("id")) or {}).get("type") != "end"]
    behind = [(o["at"], o["at"] + o["dur"]) for o in E.get("overlays", []) if (specs.get(o.get("id")) or {}).get("behind")]
    punches, no_punch = E.get("word_punches"), [tuple(x) for x in E.get("punch_off", [])]
    out, report, drifts = [], {"no_face": 0, "behind_on_stack": 0, "stack_under_card": 0, "punches": 0, "punch_under_card": 0}, 0
    for s, f0 in zip(segs, starts, strict=True):
        pts = split_points(s, f0, shots)
        for a, b in zip([s["in"], *pts], [*pts, s["out"]], strict=True):
            p = dict(s); p["in"], p["out"] = a, b
            fa = f0 + (a - s["in"]); fb = fa + timeline.piece_len(p, exact); mid = (fa + fb) / 2
            shot, who = podcast_shots.shot_at(shots, mid), podcast_shots.shot_at(tn, mid)
            if shot == "wide" and any(c0 < fb and fa < c1 for c0, c1 in sides): shot = who
            if shot == "stack" and who in ("L", "R") and any(c0 < fb and fa < c1 for c0, c1 in vcards):
                shot = who; report["stack_under_card"] += 1
            carried = shift_zoom(s.get("zoom", 1.0), a - s["in"], fb - fa)
            faces = faces_at((a + b) / 2)
            if not faces: report["no_face"] += 1
            p = frame_piece(p, shot, who, faces, cfg, vertical)
            ok = None
            if punches is not None:  # podcast word punches (build_edl): on this piece, never with a card over the rest of it
                ok, under = piece_punches(punches, no_punch, fa, fb, bool(p.get("stack")))
                report["punch_under_card"] += under; report["punches"] += len(ok)
            p["zoom"], drifts = piece_zoom(p, carried, ok, vertical, timeline.piece_len(p, exact), cfg, drifts)
            if p.get("stack") and any(c0 < fb and fa < c1 for c0, c1 in behind): report["behind_on_stack"] += 1
            out.append(p)
    if punches is not None:  # on a stack, or too close to a cut to finish its move: said in the report, not lost silently
        report["punch_skipped"] = len(punches) - report["punches"] - report["punch_under_card"]
    E = dict(E); E["segments"] = out
    return E, shots, report


def words_of(E):
    f = E.get("words")
    if not f or not os.path.isfile(f): sys.exit(f"podcast: the EDL needs \"words\" (the plan's .cw.json), got {f!r}")
    return [(x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000, x["text"]) for x in json.loads(Path(f).read_text())["transcription"]]


def probe(src):
    import cv2
    cap = cv2.VideoCapture(src); w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT); cap.release()
    if not w or not h: sys.exit(f"podcast: cannot read the size of {src}")
    return int(w), int(h)


def cache_key(src, ranges, words, cfg):
    """the speaker cache is valid for this recording, these stretches, these words (times and text) and this algorithm"""
    return hashlib.md5(json.dumps([ALGO, src, os.path.getsize(src), os.path.getmtime(src), ranges, words, cfg["detect_fps"],
                                   cfg["face_every_s"], cfg["mouth_ratio"]]).encode()).hexdigest()


def write_atomic(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp"); tmp.write_text(text); os.replace(tmp, path)


def main(edl_p):
    E = json.loads(Path(edl_p).read_text())
    try:
        edl_guard.check(E)  # before ffmpeg and OpenCV open the source: the same rules as assemble.py (ADR-0006)
    except edl_guard.EdlError as e:
        sys.exit(f"podcast.py {edl_p}: {e}")
    work = os.path.dirname(os.path.abspath(edl_p))
    over = E["podcast"] if isinstance(E.get("podcast"), dict) else {}
    cfg = podcast_shots.load_cfg(over)
    src = E["sources"]["A"]; words = words_of(E)
    E["src_w"], E["src_h"] = probe(src)  # assemble.py crops in recording pixels (default 2560x1440 is wrong for 4K)
    ranges = ranges_of(E["segments"])
    key = cache_key(src, ranges, words, cfg)
    cache_p = Path(work) / "podcast_spk.json"
    cache = json.loads(cache_p.read_text()) if cache_p.is_file() else {}
    if cache.get("key") != key:
        print(f"podcast: measuring faces and mouths in {len(ranges)} stretches, {sum(b - a for a, b in ranges):.0f} s of recording", flush=True)
        samples, boxes = podcast_faces.analyse(src, ranges, cfg)
        cache = {"key": key, "spk": podcast_faces.word_speakers(words, samples, cfg["mouth_ratio"]), "faces": boxes}
        write_atomic(cache_p, json.dumps(cache))
    spk = podcast_faces.apply_fix(words, cache["spk"], podcast_faces.load_fix(work))
    E["stack_zoom"] = E.get("stack_zoom", cfg["stack_zoom"])
    E, shots, rep = reframe(E, spk, words, cache["faces"], cfg)
    write_atomic(Path(edl_p), json.dumps(E, ensure_ascii=False, indent=1))
    used = [i for i, (a, b, _) in enumerate(words) if any(r0 <= (a + b) / 2 < r1 for r0, r1 in ranges)]
    unsure = sum(1 for i in used if spk[i] == "?")
    count = {k: sum(1 for x in shots if x[2] == k) for k in ("wide", "L", "R", "stack")}
    print(f"podcast: {len(E['segments'])} pieces, shots {count}, words without a clear speaker {unsure}/{len(used)}"
          + (" (check podcast_fix.json)" if used and unsure / len(used) > 0.2 else "")
          + (f", {rep['no_face']} pieces without a face (left as built)" if rep["no_face"] else "")
          + (f", {rep['behind_on_stack']} stack pieces under a 'behind' card (the matte follows the full picture, check them)"
             if rep["behind_on_stack"] else ""))


if __name__ == "__main__":
    main(sys.argv[1])
