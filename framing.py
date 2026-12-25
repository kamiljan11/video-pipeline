"""framing.py: "second camera from one" (research ledger L10) for build_edl.py; the ONE place that decides the zoom level
of every EDL piece when a plan asks for "zoom_every_s" or "part_framing".

Without either key build_edl.py keeps its old rule (the level toggles only on a real jump cut) and never calls assign().
With them the level alternates between a wide framing (plan "zooms"[0], 1.0) and a tight one ("zooms"[1], 1.15):
  - zoom_every_s N: no framing lasts longer than N s of film; an existing cut is used when one falls in the second half of
    the run, else the piece is split at a word gap in the window, a sentence end first, then a comma, then the latest gap
    (a cut inside a word would be heard). The split pieces are contiguous: same sound, a new framing.
  - part_framing: the first word of every story part (story.json "parts"[].start_word, or a list of word indices) opens
    a new framing, A (wide) on even parts and B (PART_B, ledger L10: 1.2-1.25) on odd ones.
  - never more than 2 tight framings in a row (L10), a third becomes wide.
face_track.py clamps every level to what keeps the head in frame afterwards (ADR-0012): the head-safe rule wins.
Every piece that starts a framing made here carries "framing" ("every_s" or "part", plus "part": its number)."""
from __future__ import annotations

import json
import re
from collections import deque
from itertools import pairwise
from pathlib import Path

import timeline

PART_B = 1.2  # L10: the tight base framing of an odd story part (1.2-1.25 in the study)
JUMP = 0.8  # s of removed source that counts as a jump cut (build_edl.py's old rule)
MIN_PIECE = 2.0  # s: a framing split never leaves a piece shorter than this (a flash reads as a double cut)
PART_EDGE = 0.5  # s: a part start this close to a piece edge moves the framing to that edge instead of a split
SENTENCE = re.compile(r"[.?!…]$")
CLAUSE = re.compile(r"[,;:–-]$")


class FramingError(ValueError):
    pass


def options(plan: dict, plan_dir: Path, n_words: int) -> dict | None:
    """{"every": seconds or None, "parts": [word index, ...] or None} from the plan; None = neither key (old rule)"""
    every = plan.get("zoom_every_s")
    if every is not None and (isinstance(every, bool) or not isinstance(every, (int, float)) or not 5 <= every <= 120):
        raise FramingError(f"zoom_every_s: seconds 5..120 (L10: a framing change at least this often), got {every!r}")
    pf = plan.get("part_framing", False)
    parts = None
    if pf is True:
        p = plan_dir / "story.json"
        if not p.exists():
            raise FramingError(f"part_framing: true reads the story parts from {p}, which does not exist (or give a list of word indices)")
        try:
            story = json.loads(p.read_text())
        except ValueError as e:
            raise FramingError(f"part_framing: {p}: {e}") from e
        raw = story.get("parts") if isinstance(story, dict) else None
        if not isinstance(raw, list):
            raise FramingError(f'part_framing: {p}: {{"parts": [{{"start_word": i}}, ...]}}')
        parts = [pt.get("start_word") if isinstance(pt, dict) else None for pt in raw]
    elif isinstance(pf, list):
        parts = pf
    elif pf is not False:
        raise FramingError(f"part_framing: true (story.json beside the plan), false or a list of word indices, got {pf!r}")
    if parts is not None:
        valid = [w for w in parts if isinstance(w, int) and not isinstance(w, bool) and 0 <= w < n_words]
        if not parts or len(valid) != len(parts):
            raise FramingError(f"part_framing: every part start is a word index 0..{n_words - 1}, got {parts!r}")
        parts = sorted(set(valid))
    if every is None and parts is None:
        return None
    return {"every": None if every is None else float(every), "parts": parts}


def part_pieces(segs: list, W: list, starts: list[int] | None) -> list[list]:
    """segs ([s0, s1, kind]) as pieces [s0, s1, part number or None, split?]: a piece is split in the word gap before each
    part's first word (or the part is pinned to the piece edge it sits next to)"""
    pieces = [[s0, s1, None, False] for s0, s1, _ in segs]
    for n, w in enumerate(starts or []):
        tw = W[w][0]
        c = (W[w - 1][1] + tw) / 2 if w > 0 else tw
        k = next((i for i, p in enumerate(pieces) if p[1] > tw), None)
        if k is None:  # the part starts after the last kept word: nothing of it is in the film
            continue
        s0, s1 = pieces[k][0], pieces[k][1]
        if c - s0 < PART_EDGE:
            pieces[k][2] = n
        elif s1 - c < PART_EDGE:
            if k + 1 < len(pieces): pieces[k + 1][2] = n
        else:
            c = round(c, 3)
            pieces[k:k + 1] = [[s0, c, pieces[k][2], pieces[k][3]], [c, s1, n, True]]
    return pieces


def cut_point(W: list, s0: float, s1: float, lo: float, hi: float) -> float | None:
    """source time of the best word gap inside the piece with lo <= gap <= hi: a sentence end, then a clause end, then the
    latest gap (closest to when the change is due); None = no gap there"""
    best = None
    for i in range(len(W) - 1):
        a, b = W[i][1], W[i + 1][0]
        if a < s0 or b > s1:
            continue
        m = max(a, min((a + b) / 2, b))
        if not lo <= m <= hi:
            continue
        t = W[i][2].strip()
        score = (2 if SENTENCE.search(t) else 1 if CLAUSE.search(t) else 0, m)
        if best is None or score > best:
            best = score
    return None if best is None else round(best[1], 3)


def assign(pieces: list[list], W: list, zooms: list, opts: dict, exact: bool, every_cut: bool = False) -> tuple[list[dict], dict]:
    """EDL segments with their zoom level, and a report {"every_s", "parts", "changes", "max_still"} for the EDL"""
    wide = zooms[0]
    tight = zooms[1] if len(zooms) > 1 and zooms[1] > wide + 0.01 else round(wide + 0.15, 3)
    part_b = max(PART_B, tight)
    every = opts["every"]

    def is_tight(z: float) -> bool:
        return z > wide + 0.01

    q: deque[tuple[float, float, int | None, bool, str | None]] = deque((p[0], p[1], p[2], p[3], None) for p in pieces)
    out: list[dict] = []
    level = None; changed_at = 0.0; acc = 0.0; prev_end = None; tight_run = 0; changes = 0; longest = 0.0
    while q:
        s0, s1, part, split, why = q.popleft()
        d = timeline.piece_len({"in": round(s0, 3), "out": round(s1, 3)}, exact)
        mark = None
        if part is not None:
            new, mark = (wide if part % 2 == 0 else part_b), "part"
        elif level is None:
            new = wide
        elif why == "every_s":
            new, mark = (wide if is_tight(level) else tight), "every_s"
        elif prev_end is not None and (s0 - prev_end > JUMP or every_cut):
            new = wide if is_tight(level) else tight
        elif every and not split and prev_end is not None and s0 > prev_end + 1e-6 and acc + d - changed_at > every \
                and acc - changed_at >= every / 2:
            new, mark = (wide if is_tight(level) else tight), "every_s"  # an existing (pause) cut, before splitting a word gap
        else:
            new = level
        if level is not None and new != level and is_tight(new) and is_tight(level) and tight_run >= 2:
            new = wide  # L10: at most 2 tight framings in a row
        carry: dict = {}
        if level is not None and new == level and split and out:
            # a part split that changes nothing (part A after a wide piece): no cut, the previous piece goes on
            prev = out.pop()
            carry = {k: prev[k] for k in ("framing", "part") if k in prev}
            s0, acc = prev["in"], timeline.total(out, exact)
            d = timeline.piece_len({"in": round(s0, 3), "out": round(s1, 3)}, exact)
            mark = None
        elif level is None or new != level:
            if level is not None:
                changes += 1
                longest = max(longest, acc - changed_at)
            tight_run = (tight_run + 1 if level is not None and is_tight(level) else 1) if is_tight(new) else 0
            changed_at = acc
        else:
            mark = None
        level = new
        if every and acc + d - changed_at > every:
            target = changed_at + every - acc  # offset into this piece where the change is due
            hi = min(s1 - MIN_PIECE, s0 + max(target, MIN_PIECE))
            lo = min(hi, s0 + max(MIN_PIECE, target - every / 2))
            c = cut_point(W, s0, s1, lo, hi) if hi >= s0 + MIN_PIECE else None
            if c is not None:
                q.appendleft((c, s1, None, True, "every_s"))
                s1 = c
        seg = {"src": "A", "in": round(s0, 3), "out": round(s1, 3), "zoom": new, **carry}
        if mark:
            seg["framing"] = mark
            if mark == "part": seg["part"] = part
        out.append(seg)
        acc = timeline.total(out, exact)
        prev_end = s1
    longest = max(longest, acc - changed_at)
    return out, {"every_s": every, "parts": len(opts["parts"] or []), "changes": changes, "max_still": round(longest, 2)}


def _level(z) -> float:
    return z.get("b", z.get("a", 1.0)) if isinstance(z, dict) else float(z)


def _rises(z: dict) -> list[float]:
    """piece times where a quick punch-in starts (a rise of > 0.1 in under 1 s), keyframed or a single move"""
    keys = z.get("keys") or [[0.0, z["a"]], [z["t0"], z["a"]], [z["t1"], z["b"]]]
    return [ta for (ta, va), (tb, vb) in pairwise(keys) if vb > va + 0.1 and tb - ta < 1.0]


def hook_punch(out: list[dict], boxed: set, at: float, exact: bool, window: float = 0.25, amt: float = 0.2,
               speed: float = 0.3) -> dict:
    """plan "hook_pos": "mid" (ledger S8): a picture change when the hook title leaves, at `at` (hook_dur) +-window s of
    film time. A zoom step or punch already there is kept; else a punch-in (amt, speed as an emphasis in build_edl.py) is
    put into the piece on screen then, never under a card that covers the face (boxed). Returns {"at", "seg", "how"} or
    {"at": None, "why"}; the piece it went into gets "hook_punch": true. face_track.py may still clamp it (head first)."""
    starts = timeline.starts(out, exact)
    for k, sg in enumerate(out):
        z = sg["zoom"]
        if k and abs(starts[k] - at) <= window and abs(_level(out[k - 1]["zoom"]) - (z["a"] if isinstance(z, dict) else z)) >= 0.08:
            return {"at": round(starts[k], 3), "seg": k, "how": "zoom_step"}
        hits = [t for t in _rises(z) if abs(starts[k] + t - at) <= window] if isinstance(z, dict) else []
        if hits:
            return {"at": round(starts[k] + hits[0], 3), "seg": k, "how": "punch"}
    k = next((i for i, s in enumerate(starts) if s <= at < s + timeline.piece_len(out[i], exact)), None)
    if k is None:
        return {"at": None, "why": f"the film ends before {at:g} s"}
    why = "a card covers the face then"
    for kk in (k, k + 1, k - 1):
        if not 0 <= kk < len(out) or kk in boxed:
            continue
        sg, d = out[kk], timeline.piece_len(out[kk], exact)
        rel = min(max(at - starts[kk], 0.05), d - speed - 0.05)
        if rel < 0.05 or abs(starts[kk] + rel - at) > window:
            why = "no piece long enough for a punch then"
            continue
        z = sg["zoom"]
        if not isinstance(z, dict):
            sg["zoom"] = {"a": z, "b": round(min(z + amt, 1.38), 3), "t0": round(rel, 3), "t1": round(rel + speed, 3)}
        elif z.get("keys") or z["t1"] - z["t0"] < 1.0:  # a punch already in the piece: snap back to its level, punch again
            keys = z.get("keys") or [[0.0, z["a"]], [z["t0"], z["a"]], [z["t1"], z["b"]]]
            if rel < keys[-1][0] + 0.2:
                why = "another move runs then"
                continue
            keys += [[round(rel - 0.034, 3), keys[-1][1]], [round(rel, 3), z["a"]], [round(rel + speed, 3), round(min(z["a"] + amt, 1.38), 3)]]
            z["keys"] = keys; z["b"] = max(v for _, v in keys)
        else:  # the slow drift of a long shot: the punch takes its place (as an emphasis does)
            sg["zoom"] = {"a": z["a"], "b": round(min(z["a"] + amt, 1.38), 3), "t0": round(rel, 3), "t1": round(rel + speed, 3)}
        sg["hook_punch"] = True
        return {"at": round(starts[kk] + rel, 3), "seg": kk, "how": "punch"}
    return {"at": None, "why": why}


def apply_seg_zoom(segs: list[dict], seg_zoom: dict) -> list[str]:
    """plan "seg_zoom" {"<source in, 2 decimals>": zoom}: the shot's base level. A punch already on the shot (build_edl emph:
    {"a", "b", "t0", "t1"}) keeps its push from the new base (D1 2026-12-05: the override replaced the punch with a flat 1.0
    and short.punch counted 0). Changes segs in place; returns the source in-points it set."""
    done = []
    for sg in segs:
        ov = seg_zoom.get(f"{sg['in']:.2f}")
        if ov is None: continue
        z = sg.get("zoom")
        if isinstance(z, dict) and "a" in z and "b" in z:  # every level of the punch moves by the same step (beat keys too)
            d = ov - z["a"]
            sg["zoom"] = {**z, "a": ov, "b": round(z["b"] + d, 4)}
            if "keys" in z: sg["zoom"]["keys"] = [[t, round(v + d, 4)] for t, v in z["keys"]]
        else:
            sg["zoom"] = ov
        done.append(f"{sg['in']:.2f}")
    return done


def flat_under_cards(segs: list[dict], ovs: list[dict], min_overlap: float = 0.25) -> list[str]:
    """zoom 1.0 on every segment a split, split_full or corner card overlaps (the face is then in a box or a circle: refs zoom
    only the full-screen face, Kamil 2026-12-05); segs in output order, ovs with "at"/"dur" in output time. Returns the
    changed segments' source in-points ("%.2f"). A card that covers less than min_overlap s of the segment (its lead-in
    in the segment's last frames) leaves the zoom: the face is still full screen for the rest of it."""
    acc, flat = 0.0, []
    for sg in segs:
        d = sg["out"] - sg["in"]
        boxes = [o for o in ovs if (o.get("split") or o.get("corner") or o.get("layout") == "split_full")
                 and min(o["at"] + o.get("dur", 0), acc + d) - max(o["at"], acc) >= min(min_overlap, d)]
        z = sg.get("zoom", 1.0)
        # a punch on the full-screen face that is back at 1.0 before the first box of its shot (build_edl emph) stays
        if isinstance(z, dict) and z.get("keys") and boxes and z["keys"][-1][1] == 1.0 and z["keys"][-1][0] <= min(o["at"] for o in boxes) - acc + 1e-6:
            acc += d; continue
        if z != 1.0 and boxes:
            sg["zoom"] = 1.0
            flat.append(f"{sg['in']:.2f}")
        acc += d
    return flat


def tall_crop(w: int, h: int, face_y: float, bw: int, bh: int, hr: int, anc: float) -> tuple[int, int, int]:
    """the speaker tile with its head breakout (assemble.py "breakout"): the box bw x bh plus hr rows above it come from
    ONE crop of the w x h picture, so the tile is the bottom bh rows of the tall picture and the head above it lines up.
    anc = where the face point (face_y px in the picture) sits in the tall box height. Returns (tall box height, source rows
    of the crop (even, <= h), crop top (inside the picture))."""
    bt = bh + hr
    ch = min(round(bt * w / bw / 2) * 2, h)
    y0 = int(min(max(face_y - ch * anc, 0), h - ch))
    return bt, ch, y0


def card_hold(dur: float, frames: int, fps: float = 30.0) -> float:
    """Seconds the card's last frame must be held so its file fills its EDL window. snap_to_cuts moves a start onto the cut
    and lengthens "dur" by the move, but the .mov was rendered from the spec's shorter dur: the file then ended up to 0.15 s
    before the face box / captions of its window did (Kamil 2026-12-05 i8b 19.6 s: 3 frames of the split face tile over the
    full-frame face, "cos glitchuje"). Under half a frame = 0 (rounding)."""
    gap = dur - frames / fps
    return round(gap, 3) if gap > 0.5 / fps else 0.0


def card_frames_window(at: float, dur: float, fps: float = 30.0) -> tuple[int, int]:
    """The output frames a card owns: [first, end) on the frame grid, the same frames for the card itself, its face box and the
    cut-out head. A card starts at "at" seconds, which is mostly off the grid (9.483 s = frame 284.49): ffmpeg put the card
    (-itsoffset) on the nearest frame (284) while the box and the head (enable=between(t,at,at+dur)) started on the next one
    (285), so at both ends one frame showed a card with nobody in it or two heads (Kamil 2026-12-24: "glowa moja pusta").
    Here the first frame is the first one at or after "at" and the end the first one at or after at + dur: a frame shows the
    card exactly when at <= t < at + dur, as the captions do."""
    eps = 1e-6
    first = int(-(-(at * fps - eps) // 1))
    end = int(-(-((at + dur) * fps - eps) // 1))
    return first, max(first + 1, end)


def frames_between(at: float, dur: float, cut_end: float = 0.0, fps: float = 30.0, esc: str = "\\") -> str:
    """ffmpeg enable= over a card's own frames (face box, cut-out head, corner), cut_end seconds earlier at the end: half-frame
    margins, so float time never adds or drops a frame at either end. esc = the comma escape of the filter graph."""
    a, b = card_frames_window(at, dur, fps)
    b = max(a + 1, b - round(cut_end * fps))
    return f"between(t{esc},{(a - 0.5) / fps:.4f}{esc},{(b - 0.5) / fps:.4f})"


def snap_to_cuts(segs: list[dict], ovs: list[dict], snap: float, exact: bool = False) -> list[str]:
    """A card ("at", "dur" in output seconds) that starts less than `snap` after a cut (a segment start, 0 included) starts on
    it and keeps its end, and one that ends less than `snap` from a later cut ends on it: the frames between would show
    another format for a blink. Changes ovs in place; returns "id -d s" / "id end ±d s" for each moved card.
    exact = seg_exact: cuts and the end of the talk on whole frames (timeline.piece_len), as build_edl places the cards; raw
    lengths ended 36 ms after the last whole frame and left 0.036 s of an end card of 2 s (2026-12-16)."""
    cuts, t = [], 0.0
    for s in segs:
        cuts.append(t)
        t += timeline.piece_len(s, exact)
    moved = []
    for o in ovs:
        c = max((c for c in cuts if c <= o["at"] + 1e-9), default=None)
        if c is not None and 1e-6 < o["at"] - c < snap:
            d = round(o["at"] - c, 3)
            o["at"], o["dur"] = round(c, 3), round(o["dur"] + d, 3)
            moved.append(f"{o.get('id')} -{d:g} s")
        # its end too: a card ending less than `snap` before or after a cut (not the film's end) ends on it, so the next shot
        # starts clean (i5: a split card 6 ms over the next shot's punch-in, or 4 ms of bare face before the next card)
        end = o["at"] + o["dur"]
        # the end card starts AT the talk's end, its "at" rounded to ms: up to 0.5 ms under t is still "at the end", not
        # "over it" (D3 2026-12-05: at 42.439 < t 42.4394 cut the 2 s end card to 0 s)
        if end > t + 1e-6 and o["at"] < t - 1e-3:
            # past the talk (i6: the speaker tile ran 0.6 s over the recording's end, breakout.py had no frames for it)
            moved.append(f"{o.get('id')} end -{round(end - t, 3):g} s (talk ends)")
            o["dur"] = round(t - o["at"], 3)
            continue
        e = min((c for c in cuts[1:] if abs(c - end) < snap), key=lambda c: abs(c - end), default=None)
        if e is not None and abs(e - end) > 1e-6 and e > o["at"]:
            d = round(e - end, 3)
            o["dur"] = round(e - o["at"], 3)
            moved.append(f"{o.get('id')} end {d:+g} s")
    return moved


PUSH_STEP = 0.08  # a second moment in one shot pushes in this much more (never back out and in again: a pulse)
ZOOM_CAP = 1.38


def push_on(zoom: dict, t0: float, speed: float, step: float = PUSH_STEP, cap: float = ZOOM_CAP) -> bool:
    """the next moment in a shot that is already punched in pushes in a step from where the camera is, from t0 (at least
    0.2 s after its last key); it never snaps back to the shot's level and punches again: that dip-and-punch read as the
    screen pulsing (Kamil 2026-12-06 "tez bylo pulsowanie ekranu"; film_check zoom_pulse). False = at the cap, no move"""
    keys = zoom.get("keys") or [[0.0, zoom["a"]], [zoom["t0"], zoom["a"]], [zoom["t1"], zoom["b"]]]
    t0 = max(t0, keys[-1][0] + 0.2); cur = keys[-1][1]; new = round(min(cur + step, cap), 3)
    if new - cur < 0.03:
        return False
    zoom["keys"] = [*keys, [round(t0, 3), cur], [round(t0 + speed, 3), new]]
    zoom["b"] = max(v for _, v in zoom["keys"])
    return True



BREATH_REST_S = 2.5    # a shot that holds its level this long after its last move keeps easing in (shorter: nothing to see)
BREATH_RATE = 0.02     # zoom a second: under film_check zoom_breath max_rate, so it is felt and not seen as a zoom
BREATH_MAX = 0.05      # the most a shot eases on after its punch


def _free_span(d: float, covers: list[tuple[float, float]]) -> tuple[float, float]:
    """the longest stretch of a shot (0..d) nothing lies over"""
    best, at = (0.0, 0.0), 0.0
    for a, b in [*sorted(covers), (d, d)]:
        if a - at > best[1] - best[0]:
            best = (at, min(a, d))
        at = max(at, b)
    return best


def breathe_on(segs: list[dict], ovs: list[dict], exact: bool = False, cap: float = ZOOM_CAP) -> list[str]:
    """every shot of the face on the whole screen keeps breathing (Kamil 2026-12-14 "na full screenie ... lekkiego pulsowania
    ekranu ... malo zauwazalnego okiem ale bardziej wciaga"; in one long 170 of 260 s of face stood still: shots that held
    after their punch-in, and shots that hold one level because a card shares them). The ease is always IN (never back out,
    2026-12-07 "nie potrzebny byl powrot"), BREATH_RATE a second, BREATH_MAX at most, under the cap:
    - a punched shot with no card over it eases on from its last move to its end (not after a move that ends lower);
    - a shot that holds one level eases over its longest stretch with nothing over it, and stands still under the card.
    Changes segs in place; returns the changed shots' source in-points."""
    done = []
    spans = [(o["at"], o["at"] + o["dur"]) for o in ovs]
    for sg, st in zip(segs, timeline.starts(segs, exact), strict=True):
        z, d = sg.get("zoom"), timeline.piece_len(sg, exact)
        covers = [(max(a, st) - st, min(b, st + d) - st) for a, b in spans if a < st + d and b > st]
        if isinstance(z, dict):
            if covers:
                continue
            if not (len(z.get("keys") or []) >= 2 or all(k in z for k in ("a", "b", "t0", "t1"))):
                continue  # not a move this pass knows: left as it is
            keys = [list(k) for k in z.get("keys") or [[0.0, z["a"]], [z["t0"], z["a"]], [z["t1"], z["b"]]]]
            (t_last, last), before = keys[-1], keys[-2][1]
            rest = d - t_last
            amp = round(min(BREATH_MAX, BREATH_RATE * rest, cap - last), 3)
            if rest < BREATH_REST_S or last < before or amp < 0.015:
                continue
            z["keys"] = [*keys, [round(d, 3), round(last + amp, 3)]]
            z["b"] = max(v for _, v in z["keys"])
        elif isinstance(z, (int, float)):
            t0, t1 = _free_span(d, covers)
            amp = round(min(BREATH_MAX, BREATH_RATE * (t1 - t0), cap - z), 3)
            if t1 - t0 < BREATH_REST_S or amp < 0.015:
                continue
            sg["zoom"] = {"a": z, "b": round(z + amp, 3), "t0": round(t0, 3), "t1": round(t1, 3)}
        else:
            continue
        done.append(f"{sg['in']:.2f}")
    return done


# the zoom grammar of the face shots, applied after every other zoom pass (build_edl): talking-head editors change the
# framing ON a cut or with one push that then holds; they never punch in just before a cut, never cut out and punch back in,
# and never zoom out inside a shot except to hand the face to a card (Kamil 2026-12-07 review of the long: 1213.5 "zoom in
# i nagle uciecie na zoom out i in", 1352.1 "zooming jest popsuty", 2024.5 "nie potrzebny byl powrot i znowu")
LATE_RISE_S = 1.5   # a punch that starts this close to its shot's end is cut away before it reads: dropped
EARLY_RISE_S = 0.8  # a punch this soon after a cut that went out (wider): the cut takes the punch's level instead
MIN_STEP = 0.08     # a framing change on a cut smaller than this reads as a glitch, not a jump cut: it grows to a full step
QUICK_S = 1.0       # a move faster than this is a punch / a snap back; a slower one is the drift of a long shot and stays
FALL_TO_CARD_S = 0.5  # a zoom out inside a shot stays only when a card comes within this after it


def _keys(z) -> list[list[float]]:
    if not isinstance(z, dict):
        return [[0.0, float(z)]]
    return [list(k) for k in z.get("keys") or [[0.0, z["a"]], [z["t0"], z["a"]], [z["t1"], z["b"]]]]


def _from_keys(keys: list[list[float]]):
    # a key between two of the same level is a no-op, so is a last key that only repeats the level before it
    keys = [k for i, k in enumerate(keys) if i == 0 or k[1] != keys[i - 1][1] or (i + 1 < len(keys) and keys[i + 1][1] != k[1])]
    vals = [v for _, v in keys]
    if max(vals) - min(vals) < 1e-6:
        return round(vals[0], 4)
    if len(keys) == 3 and keys[0][1] == keys[1][1] and keys[0][0] == 0.0:  # one move: the plain {a, b, t0, t1} form
        return {"a": keys[0][1], "b": keys[2][1], "t0": keys[1][0], "t1": keys[2][0]}
    if len(keys) == 2 and keys[0][0] == 0.0:
        return {"a": keys[0][1], "b": keys[1][1], "t0": 0.0, "t1": keys[1][0]}
    rise = next(((ta, tb) for (ta, va), (tb, vb) in pairwise(keys) if vb != va), (0.0, keys[-1][0]))
    return {"a": keys[0][1], "b": max(vals), "t0": rise[0], "t1": rise[1], "keys": keys}


def tidy_moves(segs: list[dict], ovs: list[dict], exact: bool = False) -> list[str]:
    """the zoom grammar above, on segs in output order (ovs "at"/"dur" in output time). Per shot: (1) a zoom out inside it
    (a quick one, under QUICK_S) holds the level instead, unless a card starts within FALL_TO_CARD_S of its end (the hand-off to it, build_edl emph); (2) a punch (quick)
    that starts under LATE_RISE_S before the shot ends is dropped; (3) a punch under EARLY_RISE_S after a cut that went out
    (wider: in, cut out, in again) starts at its top level on the cut; (4) a cut that changes the framing by less than MIN_STEP changes it
    by MIN_STEP the same way (the other way at 1.0 / ZOOM_CAP; the rest of the shot moves with it). A cut that keeps the
    level exactly is left as planned. Changes segs in place; returns one
    "<source in> <rule>" per change."""
    starts = timeline.starts(segs, exact)
    boxes = [o["at"] for o in ovs]  # any card: a split / corner one takes the face, a side or full one comes over it
    done, prev = [], None
    for sg, st in zip(segs, starts, strict=True):
        d = timeline.piece_len(sg, exact)
        keys, why = _keys(sg.get("zoom", 1.0)), []
        for i in range(1, len(keys)):  # (1) no zoom out inside a shot, unless a card takes the face
            if keys[i][1] < keys[i - 1][1] - 1e-6 and keys[i][0] - keys[i - 1][0] < QUICK_S and not any(-0.1 <= b - (st + keys[i][0]) <= FALL_TO_CARD_S for b in boxes):
                keys[i][1] = keys[i - 1][1]; why.append("no zoom out")
        rises = [(i, keys[i - 1][0]) for i in range(1, len(keys)) if keys[i][1] > keys[i - 1][1] + 0.03 and keys[i][0] - keys[i - 1][0] < QUICK_S]
        for i, t in reversed(rises):  # (2) no punch just before the cut
            if t > d - LATE_RISE_S and t > 0.01:
                lv = keys[i - 1][1]
                for k in keys[i:]:
                    k[1] = min(k[1], lv)
                why.append("late punch")
        cut_moved = prev is not None and prev - keys[0][1] >= 0.03  # the cut went out (wider) and the shot punches back in
        first = next((i for i, _ in rises), None)
        if cut_moved and first is not None and keys[first - 1][0] < EARLY_RISE_S:  # (3) the cut does the punch
            top = keys[first][1]
            keys = [[0.0, top]] + [k for k in keys[first + 1:]]
            why.append("punch on the cut")
        step = keys[0][1] - prev if prev is not None else 0.0
        if prev is not None and 1e-6 < abs(step) < MIN_STEP:  # (4) no twitch of a cut: a jump cut changes the framing by a full step
            to = prev + MIN_STEP if step > 0 else prev - MIN_STEP
            if not 1.0 - 1e-6 <= to <= ZOOM_CAP:  # no room that way: the other way
                to = prev - MIN_STEP if step > 0 else prev + MIN_STEP
            if 1.0 - 1e-6 <= to <= ZOOM_CAP:
                dv = to - keys[0][1]
                keys = [[t, round(min(max(v + dv, 1.0), ZOOM_CAP), 4)] for t, v in keys]
                why.append("full step")
        if why:
            sg["zoom"] = _from_keys(keys)
            done.append(f"{sg['in']:.2f} {'+'.join(dict.fromkeys(why))}")
        prev = _keys(sg["zoom"])[-1][1]
    return done


FILM_FACE_DEFAULT = (0.5, 0.45)  # assemble.py's crop centre when the EDL names no "face" (16:9 and old EDLs)


def crop_face(seg: dict, edl: dict) -> tuple[float, float]:
    """the source point assemble.vf_for centres a piece's crop on: the piece's own "face" (face_track), else the EDL's
    film-wide "face", else FILM_FACE_DEFAULT. assemble.py names its cached pieces by this too, so another film-wide face cuts
    them again (2026-12-19: a corrected face went on rendering the old crop)"""
    f = seg.get("face") or edl.get("face") or FILM_FACE_DEFAULT
    return float(f[0]), float(f[1])
