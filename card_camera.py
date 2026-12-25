"""card_camera.py <plan.json> [--cam <scene_cam.json>]: the camera path of every scene card, held to Kamil's rule
(2026-12-24: "czasami zoomujesz elementy narysowane bez sensu czasami sie zapętla"; on one card the camera went to a drawing, back,
to the same drawing again and back, and hid the row he was speaking about; another card zoomed out for a piece that fitted):

- the camera of a card moves only TO a piece: one coming in (or growing) on its word, or a close-up of the piece said;
- each piece is zoomed onto at most once: never back to a piece already shown close;
- at most one wide view back over pieces already shown, as the card's last move;
- no move without a reason (a zoom-out for a piece that already fits the frame);
- the piece of the words being said is in frame while they are said.

The camera is read as render.mjs builds it: scene_check.mjs --cam writes every scene's stops (what each frames), its
transform sampled every 0.1 s and the pieces' boxes, measured in Chrome (gfx/scene_lib.mjs sceneFit / frameStops). The words
come from the plan's word times through the cut (scene_map.film_clock, card_second) and the scene map's thoughts (which
pieces draw which words). Exit 1 with every problem named, 0 when clean. Runs after scene_check in run_short.sh, before the
render."""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import scene_map

CAM_FILE = "scene_cam.json"  # scene_check.mjs --cam writes it next to the specs
TOL_V, TOL_H = 24, 4  # px a piece may run past the free area: scene_lib soloKeys (9:16 against its free area, 16:9 the view)
SEEN = 0.9  # share of a piece's box inside the free area to count as in frame (a prop's label may graze the edge)
MOVED_Z, MOVED_PX = 0.02, 12  # a stop that changes the zoom by less and shifts the frame by fewer px does not move
SAID_LEAD = 0.15  # s: a part timed on its word lands up to this long after the word starts (scene_map WORD_LEAD band)
ENTER_EPS = 0.6  # s: a piece that came in (or grew) this long before a grow stop is what that stop moves to (scene_lib GAP)
OVERLAY = ("stamp", "check", "ring", "cursor", "line")  # marks on a piece: their words are about the piece they mark (= gfx/scene_lib.mjs OVERLAY_KINDS)


def _num(v, d: float = 0.0) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d


def shift_at(sh, t: float) -> float:
    """compose_lib composeLayout's slide of a piece along its row: [[t, dx]], piecewise linear, as scene_lib boxAt dxAt"""
    if not isinstance(sh, list) or not sh: return 0.0
    if t <= sh[0][0]: return float(sh[0][1])
    for (a0, v0), (a1, v1) in itertools.pairwise(sh):
        if t <= a1: return float(v1) if a1 <= a0 else v0 + (v1 - v0) * (t - a0) / (a1 - a0)
    return float(sh[-1][1])


def box_at(p: dict, t: float) -> dict:
    """a piece's box at card second t: a big word that grows on its verb is 1.3x from verb_at on (scene_check grownRect),
    moved along its row by compose_lib's slide ("shift"; 2026-12-24: a piece measured where its row ends, 93 px left of
    where it stood alone, was called out of frame while the camera framed it)"""
    g = p.get("grown")
    b = g if g and t >= _num(g.get("at")) - 1e-6 else p
    dx = shift_at(p.get("shift"), t)
    return {**b, "x": _num(b.get("x")) + dx} if dx else b


def shown_share(b: dict, z: float, dx: float, dy: float, safe: dict, tol: float) -> float:
    """share of box b (world px) inside the free area grown by tol, under scene px = world px * z + d"""
    x0, y0, x1, y1 = b["x"] * z + dx, b["y"] * z + dy, (b["x"] + b["w"]) * z + dx, (b["y"] + b["h"]) * z + dy
    w = max(0.0, min(x1, safe["x"] + safe["w"] + tol) - max(x0, safe["x"] - tol))
    h = max(0.0, min(y1, safe["y"] + safe["h"] + tol) - max(y0, safe["y"] - tol))
    area = max(1e-9, (x1 - x0) * (y1 - y0))
    return w * h / area


def stop_xf(s: dict) -> tuple[float, float, float]:
    """a resting stop as (z, dx, dy): scene_lib camKeyframes translate(-x z, -y z) scale(z)"""
    z = _num(s.get("z"), 1.0)
    return z, -_num(s.get("x")) * z, -_num(s.get("y")) * z


def sample_xf(samples: list, t: float) -> tuple[float, float, float]:
    """the sampled camera nearest card second t (scene_check sampleCamera: [t, scale, dx, dy] every 0.1 s)"""
    c = min(samples, key=lambda q: abs(q[0] - t))
    return float(c[1]), float(c[2]) if len(c) > 2 else 0.0, float(c[3]) if len(c) > 3 else 0.0


def on_card(el: dict | None, t: float) -> bool:
    """el ({"win": [first moment, gone]}, scene_check window_) is on the card at t"""
    if not el: return False
    a, b = el.get("win") or [0.0, 1e9]
    return a <= t + 1e-6 and t < b - 1e-6


def said_pieces(els: list[dict], ids: list[str], t: float) -> list[str]:
    """the pieces a word at card second t is about: of its thought's pieces (a mark stands for the piece it marks) the ones
    on the card whose latest change (scene_map.change_times: entrance, timed rows, items, acts, "<x>_at") is the most recent
    by t + SAID_LEAD: a number said is the bar row that lands on it, not the drawing beside the bars"""
    by = {e.get("id"): e for e in els if isinstance(e, dict) and e.get("id")}
    want: list[str] = []
    for i in ids:
        e = by.get(i)
        if e is None: continue
        j = e.get("on") if e.get("k") in OVERLAY and isinstance(e.get("on"), str) else i
        j = str(j).split(".")[0]
        if j in by and j not in want: want.append(j)
    last: dict[str, float] = {}
    for i in want:
        e = by[i]
        ts = [x for x in scene_map.change_times(e) if x <= t + SAID_LEAD]
        gone = e.get("gone")
        if not ts or (isinstance(gone, (int, float)) and gone <= t): continue
        last[i] = max(ts)
    if not last: return []
    top = max(last.values())
    return [i for i, v in last.items() if v >= top - 0.05]


NAME_MIN = 4  # letters two words share at the start to name the same thing ("czasem" ~ "czasie", "tekst" ~ "tekstem")
ENTER_WINDOW = 1.0  # a piece that came in this long before the move started is the move's reason
NAME_LEAD = 0.3  # a word this close before or after the camera's move still counts as said with it
NAME_KEYS = ("label", "t", "text", "title", "sub", "name")
NAME_LISTS = ("items", "steps", "rows", "lines", "segments", "cards", "parts")
# the language of the film, as data: "names_nothing" = words that name nothing on a card (only, through, before...), "phrases" =
# fixed phrases whose last word names nothing either ("in the meantime" is not about a clock)
WORDS = json.loads((Path(__file__).resolve().parent / "style" / "camera_words.json").read_text(encoding="utf-8"))
NAME_STOP = frozenset(WORDS["names_nothing"])


def _tokens(text: str) -> list[str]:
    """words and numbers of a text, function words left out; "3-4 h" -> ["3", "4", "h"]"""
    return [w for w in re.findall(r"[^\W_]+", str(text).lower()) if w not in NAME_STOP]


def piece_names(el: dict) -> list[str]:
    """the words that name a piece: its label, big text, title, and the texts of its rows (items, steps, rows, lines...)"""
    out: list[str] = []

    def walk(v, depth: int = 0) -> None:
        if depth > 3: return
        if isinstance(v, str): out.extend(_tokens(v)); return
        if isinstance(v, dict):
            for k in NAME_KEYS:
                if isinstance(v.get(k), str): out.extend(_tokens(v[k]))
            for k in NAME_LISTS:
                if isinstance(v.get(k), list):
                    for it in v[k]: walk(it, depth + 1)
        elif isinstance(v, list):
            for it in v: walk(it, depth + 1)
    walk(el)
    return out


def _same_word(w: str, n: str) -> bool:
    """a short word or a number names only itself ("kod", "AI", "3"); a longer one by its first NAME_MIN letters"""
    if len(w) < NAME_MIN or len(n) < NAME_MIN or w.isdigit() or n.isdigit(): return w == n
    return w[:NAME_MIN] == n[:NAME_MIN]


def names(word: str, el: dict) -> bool:
    """the spoken word names the piece: it is one of the piece's own words, or starts like one (NAME_MIN letters)"""
    own = piece_names(el)
    return any(_same_word(w, n) for w in _tokens(word) for n in own)


# a word inside a fixed phrase names nothing ("w tym czasie", meanwhile, brought an hourglass in, 2026-12-24): the words before
# it, then the word's first letters
NAME_PHRASES = tuple((tuple(before), head) for *before, head in (p.split() for p in WORDS["phrases"]))


def in_phrase(words: list[str], i: int) -> bool:
    """the i-th spoken word is the end of a fixed phrase ("w tym czasie", "od czasu", "na czas")"""
    w = re.sub(r"[^\w]", "", words[i].lower())
    for before, head in NAME_PHRASES:
        if w.startswith(head) and i >= len(before) and \
                tuple(re.sub(r"[^\w]", "", x.lower()) for x in words[i - len(before):i]) == before:
            return True
    return False


def named_between(el: dict, said: list[tuple[float, str]], t0: float, t1: float) -> bool:
    words = [w for _, w in said]
    return any(t0 - NAME_LEAD <= t <= t1 + NAME_LEAD and not in_phrase(words, i) and names(w, el)
               for i, (t, w) in enumerate(said))


def moves(a: dict, b: dict, safe: dict) -> bool:
    """stop b moves the camera from stop a (zoom or the frame's centre)"""
    za, zb = _num(a.get("z"), 1.0), _num(b.get("z"), 1.0)
    if abs(zb - za) > MOVED_Z * za: return True
    cx, cy = safe["x"] + safe["w"] / 2, safe["y"] + safe["h"] / 2  # the world point in the middle of the free area
    (az, adx, ady), (bz, bdx, bdy) = stop_xf(a), stop_xf(b)
    wa, wb = ((cx - adx) / az, (cy - ady) / az), ((cx - bdx) / bz, (cy - bdy) / bz)
    return max(abs(wa[0] - wb[0]), abs(wa[1] - wb[1])) * bz > MOVED_PX


def whole(p: dict, t: float, s: dict, safe: dict) -> float:
    """share of piece p (its box at t) inside the free area under resting stop s, no tolerance"""
    return shown_share(box_at(p, t), *stop_xf(s), safe, 0)


def path_problems(card: dict) -> list[str]:
    """the stops of one card against the rule: no piece zoomed twice, no going back, one wide view back at the end only,
    no move without a reason. card = one entry of scene_check --cam (stops, pieces with "win")"""
    cid, safe, stops = card["id"], card["safe"], card.get("stops") or []
    tol = TOL_V if card.get("canvas") == "v" else TOL_H
    pieces = {p["id"]: p for p in card.get("pieces") or []}

    def visible(s: dict, t: float) -> set[str]:
        z, dx, dy = stop_xf(s)
        return {i for i, p in pieces.items() if on_card(p, t) and p.get("k") not in OVERLAY and shown_share(box_at(p, t), z, dx, dy, safe, tol) >= SEEN}

    def fresh(i: str, t0: float, t1: float) -> bool:  # came in or grew since the last stop (up to a grow stop's lead)
        p = pieces[i]
        ev = [_num((p.get("win") or [0])[0])] + ([_num(p["grown"]["at"])] if p.get("grown") else [])
        return any(t0 - 1e-6 < x <= t1 + ENTER_EPS for x in ev)

    out: list[str] = []
    moving = [0] + [k for k in range(1, len(stops)) if moves(stops[k - 1], stops[k], safe)]
    zoomed: dict[str, float] = {}  # piece -> card second it was shown close
    backs: list[float] = []
    for n, k in enumerate(moving[1:], 1):
        a, s = stops[moving[n - 1]], stops[k]
        ta, t = _num(a.get("t")), _num(s.get("t"))
        before, now = visible(a, t), visible(s, t)
        gained, lost = now - before, before - now
        new = sorted(i for i in gained if fresh(i, ta, t))
        last = n == len(moving) - 1
        if new: continue  # a move to a piece that came in (or grew) on its word
        if not lost:  # wider over pieces already shown, or a move that shows nothing new
            if not gained:
                # a piece cut by a few px (inside the tolerance) brought wholly into the frame is a reason to move
                if any(whole(pieces[i], t, a, safe) < 0.999 <= whole(pieces[i], t, s, safe) for i in now): continue
                came = sorted(i for i in now if fresh(i, ta, t))  # came in on this stop, already in the last framing
                why = f"zooms out for {', '.join(came)}, already in the frame before" if came and _num(s.get("z"), 1.0) < _num(a.get("z"), 1.0) \
                    else "moves with nothing new to show"
                out.append(f"{cid}: at {t:.2f} s the camera {why} (zoom {_num(a.get('z'), 1):.2f} -> {_num(s.get('z'), 1):.2f}): hold the framing")
                continue
            backs.append(t)
            if backs[:-1]:
                out.append(f"{cid}: at {t:.2f} s the camera goes back to the wide view again (already at {backs[0]:.2f} s): one wide view, at the end")
            elif not last:
                out.append(f"{cid}: at {t:.2f} s the camera goes back to {', '.join(sorted(gained))} already shown and moves on after: the one wide view comes last")
            continue
        # a close-up (fewer pieces in frame) or a pan to pieces already on the card: its subject is what it now frames
        subject = sorted(now if not gained else gained)
        again = [i for i in subject if i in zoomed]
        if again:
            out.append(f"{cid}: at {t:.2f} s the camera goes back to {', '.join(again)}, already shown close at {zoomed[again[0]]:.2f} s: each piece once")
        if backs:
            out.append(f"{cid}: at {t:.2f} s the camera closes onto {', '.join(subject)} after going back wide at {backs[0]:.2f} s: the wide view comes last")
        for i in subject: zoomed.setdefault(i, t)
    return out


def said_problems(card: dict, els: list[dict], words: list[tuple[float, list[str]]]) -> list[str]:
    """every word's piece in frame while it is said: words = [(card second, ids of its thought's pieces)]. A word said while
    the camera moves to a stop is held to the stop it moves to (a piece comes in on its word as the camera makes room)"""
    cid, safe, samples, stops = card["id"], card["safe"], card.get("samples") or [], card.get("stops") or []
    if not samples: return []
    tol = TOL_V if card.get("canvas") == "v" else TOL_H
    pieces = {p["id"]: p for p in card.get("pieces") or []}
    out: list[str] = []
    seen: set[tuple[str, int]] = set()
    for t, ids in words:
        for i in said_pieces(els, ids, t):
            p = pieces.get(i)
            if p is None or not on_card(p, t) or (i, round(t * 2)) in seen: continue
            ok = shown_share(box_at(p, t), *sample_xf(samples, t), safe, tol) >= SEEN
            if not ok:
                nxt = next((s for s in stops if _num(s.get("t")) >= t), None)
                if nxt is not None and _num(nxt.get("t")) - _num(nxt.get("move"), 0.9) <= t:
                    ok = shown_share(box_at(p, t), *stop_xf(nxt), safe, tol) >= SEEN
            if not ok:
                seen.add((i, round(t * 2)))
                out.append(f"{cid}: at {t:.2f} s the words are about {i}, and the camera has it out of frame: frame the piece being said")
    return out


def move_word_problems(card: dict, els: list[dict], said: list[tuple[float, str]]) -> list[str]:
    """the camera may close in on a piece only while the words that name it are said (its label or its big text, within the
    move's time); otherwise it holds (Kamil 2026-12-24: on two cards it flew to a drawing while he spoke of something else).
    A piece that comes in (or grows) on its word, and the way back to the whole card, are not close-ups.
    said = [(card second, spoken word)]"""
    cid, safe, stops = card["id"], card["safe"], card.get("stops") or []
    by = {e.get("id"): e for e in els if isinstance(e, dict) and e.get("id")}
    pieces = {p["id"]: p for p in card.get("pieces") or []}
    out: list[str] = []
    for k in range(1, len(stops)):
        a, s = stops[k - 1], stops[k]
        # a close-up or a pan at the same zoom; a move that widens is the way back, held by path_problems
        if not moves(a, s, safe) or _num(s.get("z"), 1.0) < _num(a.get("z"), 1.0) * (1 - MOVED_Z): continue
        ta, t = _num(a.get("t")), _num(s.get("t"))
        t0 = t - _num(s.get("move"), 0.9)
        keep = [str(i) for i in s.get("keep") or [] if i in by]
        if lost := [str(i) for i in s.get("keep") or [] if i not in by and not str(i).startswith("#")]:
            out.append(f"{cid}: at {t0:.2f}-{t:.2f} s the camera closes in on {', '.join(lost)}, not a piece of this card's spec: its words cannot be compared")
        # the move that makes room for a piece coming in (or growing) right now: its entrance in the move or just before it
        came = [i for i in keep if i in pieces and any(max(ta, t0 - ENTER_WINDOW) < x <= t + ENTER_EPS for x in
                [_num((pieces[i].get("win") or [0])[0])] + ([_num(pieces[i]["grown"]["at"])] if pieces[i].get("grown") else []))]
        if not keep or came: continue
        if any(named_between(by[i], said, t0, t) for i in keep): continue
        heard = " ".join(w for x, w in said if t0 - NAME_LEAD <= x <= t + NAME_LEAD)
        out.append(f"{cid}: at {t0:.2f}-{t:.2f} s the camera closes in on {', '.join(keep)} while the words are "
                   f"\"{heard}\": move to a piece only on the words that name it, else hold")
    return out


def card_said(cw_texts: list[str], times: list[float], under: list[float]) -> list[tuple[float, str]]:
    """[(card second, word)] of every word said over the card"""
    out = []
    for w, x in zip(cw_texts, times):
        if (s := scene_map.card_second(under, x)) is not None: out.append((s, w))
    return out


def card_words(thoughts: list[dict], card: str, times: list[float], under: list[float]) -> list[tuple[float, list[str]]]:
    """[(card second, the thought's pieces)] for every word of the card's thoughts, on the film clock"""
    out = []
    for b in thoughts:
        if b.get("card") != card or not isinstance(b.get("w"), (list, tuple)): continue
        for w in range(int(b["w"][0]), int(b["w"][1]) + 1):
            if 0 <= w < len(times) and (s := scene_map.card_second(under, times[w])) is not None:
                out.append((s, list(b.get("pieces") or [])))
    return sorted(out)


def check(work: Path, plan: dict, cam_path: Path) -> list[str]:
    """every problem of the work dir's scene cards"""
    specs_p = work / plan.get("gfx_specs", "gfx_specs.json")
    if not cam_path.exists(): return [f"no {cam_path.name}: run node gfx/scene_check.mjs {specs_p.name} --cam {cam_path.name} first"]
    cam = json.loads(cam_path.read_text())
    if cam.get("sha256") != hashlib.sha256(specs_p.read_bytes()).hexdigest():
        return [f"{cam_path.name} was measured on another {specs_p.name}: run scene_check --cam again"]
    specs = json.loads(specs_p.read_text())
    by = {s.get("id"): s for s in specs if isinstance(s, dict)}
    cw = json.loads((work / plan.get("words", "base.cw.json")).read_text())
    times = scene_map.word_times(cw)
    smap = json.loads((work / plan["scene_map"]).read_text()) if plan.get("scene_map") else {}
    try: under, _ = scene_map.film_clock(work, plan, specs, times)
    except ValueError as e: return [str(e)]
    out: list[str] = []
    for card in cam.get("cards") or []:
        out += path_problems(card)
        sp = by.get(card["id"]) or {}
        if under is None: out.append(f"{card['id']}: no cut yet (edl.json): the words cannot be timed on the card"); continue
        if card["id"] in under:
            els = [*(card.get("held") or []), *(sp.get("els") or [])]  # the pieces kept from the card before come first, as they are drawn
            out += said_problems(card, els, card_words(smap.get("thoughts") or [], card["id"], times, under[card["id"]]))
            out += move_word_problems(card, els, card_said(scene_map.word_texts(cw), times, under[card["id"]]))
    return out


def main(argv: list[str]) -> int:
    args = list(argv)
    cam = None
    if "--cam" in args:
        k = args.index("--cam"); cam = args[k + 1] if k + 1 < len(args) else None; del args[k:k + 2]
    if len(args) != 1 or (cam is None and "--cam" in argv):
        print("usage: card_camera.py <plan.json> [--cam scene_cam.json]", file=sys.stderr); return 2
    plan_p = Path(args[0]).resolve()
    work, plan = plan_p.parent, json.loads(plan_p.read_text())
    bad = check(work, plan, work / (cam or CAM_FILE))
    for b in bad: print(f"CAMERA {b}")
    print(f"card_camera: {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
