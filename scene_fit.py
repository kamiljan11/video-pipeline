"""scene_fit.py: the film-wide timing pass of a film's card builder (gen_long.py, a short's gen.py; pass 2, once the EDL has
the cards' film times). In the repository since 2026-12-14: without it every short failed short.scene_hold (a finished
screen gone 0.4 s after its last drawing).
1. A card stays on screen as long as film_check needs to read it (film_check.reading_need) and every drawn piece stays
   >= 3 s (long.scene_hold), as far as the next card leaves room.
2. Separate screens (gfx_types.is_full) closer than T s are joined into one block (the first holds its last frame until
   the next comes in): Kamil 5.11 'zbyt często przenosimy się na osobny ekran' (long.screen_switches <= 1.5 a minute) and
   the speaker comes back for >= 3 s between two blocks (long.speaker_back). T grows from there until the film has few
   enough blocks a minute. Both numbers are those of style/checklist.json.
   hold() (2026-12-14): a finished drawn screen stays SCENE_HOLD s; the next screen starts that much later (plan "lead").
A scene held longer by 1. or 2. still has to change on the word (long.scene_beat <= 2.5 s): the card's builder gives it a real change,
nothing here fills a still tail."""
import copy
import json
from itertools import pairwise

import card_camera  # the camera path rule (Kamil 2026-12-24): which piece a word is about
import film_check
import gfx_events
import gfx_types
import scene_map

PILLS = ("lower",)  # cards that sit in a corner over anything (the part tag is a chap with chap_style part_tag)
CHECKS = {i["id"]: i for i in json.loads(film_check.CHECKLIST.read_text(encoding="utf-8"))["items"]}  # one number for this tool and the check


def _pill(sp: dict) -> bool:
    return sp.get("type") in PILLS or gfx_types.is_part_tag(sp)


def fit(specs: list[dict], edl_path) -> list[str]:
    """changes specs' "dur" in place from the film times in edl_path; returns what it changed (one line each)"""
    if not edl_path.exists(): return ["fit: no EDL yet (pass 1)"]
    ovs = {o["id"]: o for o in json.loads(edl_path.read_text()).get("overlays", [])}
    by = {s["id"]: s for s in specs if s["id"] in ovs}
    order = sorted(by, key=lambda i: ovs[i]["at"])
    at = {i: ovs[i]["at"] for i in order}
    total = max((ovs[i]["at"] + ovs[i]["dur"] for i in order), default=1.0)
    log = []

    def room(i: str) -> float:  # seconds until the next card that is not a corner pill
        k = order.index(i)
        nxt = [at[j] for j in order[k + 1:] if not _pill(by[j])]
        return (nxt[0] - at[i] - 0.05) if nxt else 1e9

    for i in order:
        sp = by[i]
        if sp.get("type") in film_check.UNTIMED or _pill(sp): continue
        need = film_check.reading_need(sp)
        for e in sp.get("els") or []:
            if e.get("gone") is None: need = max(need, float(e.get("at") or 0) + 3.05)
        if sp.get("type") == "scene":  # the finished screen stays SCENE_HOLD s after its last drawing move (long.scene_hold)
            need = max(need, film_check.scene_last_in(sp) + film_check.SCENE_HOLD + 0.05)
        if sp["dur"] < need:
            new = round(min(need, max(sp["dur"], room(i))), 3)
            if new > sp["dur"]: log.append(f"read {i}: {sp['dur']:.2f} -> {new:.2f} s (needs {need:.2f})"); sp["dur"] = new
    for i in order:  # a drawn piece that comes in < 3 s before its scene must end comes in up to 1.2 s before its word
        sp = by[i]
        for e in sp.get("els") or []:
            late = float(e.get("at") or 0) + 3.05 - sp["dur"]
            if e.get("gone") is None and 0 < late <= 1.2:
                e["at"] = round(float(e["at"]) - late, 3); log.append(f"hold {i}.{e.get('id')}: in {late:.2f} s earlier")
    T, most = float(CHECKS["long.speaker_back"]["value"]), CHECKS["long.screen_switches"]["value"] - 0.05
    while True:
        full = [i for i in order if gfx_types.is_full(by[i])]
        joined = 0
        for a, b in pairwise(full):
            gap = at[b] - (at[a] + by[a]["dur"])
            between = [j for j in order if at[a] < at[j] < at[b] and not _pill(by[j]) and not gfx_types.is_full(by[j])]
            if 0 < gap < T and not between:
                by[a]["dur"] = round(at[b] - at[a], 3); joined += 1
        spans = []
        for i in full:
            s, e = at[i], at[i] + by[i]["dur"]
            if spans and s <= spans[-1][1] + 0.05: spans[-1][1] = max(spans[-1][1], e)
            else: spans.append([s, e])
        per_min = len(spans) / (total / 60)
        if per_min <= most or T >= 15: break
        T += 1.0
    log.append(f"blocks: {len(spans)} separate-screen blocks = {per_min:.2f} a minute (joined gaps < {T:g} s)")
    # 3. (removed 2026-12-06: pulses on a held tail are the lazy motion Kamil rejected; scene_beat fails a still tail,
    #    the card gets a real change on a word instead)
    back = sorted((b[0] - a[1], a[1]) for a, b in pairwise(spans))
    log.append(f"speaker back, shortest: {', '.join(f'{d:.1f} s at {t:.0f} s' for d, t in back[:5])}")
    return log


# ---- the finished screen stays (long.scene_hold, Kamil 2026-12-14 "jak juz narysujesz wszystko na danym ekranie i to znika
# ... czasami znika za szybko") ----
# He speaks on without a pause, so a screen whose last drawing lands on the last word of its thought can only stay if the
# next screen comes later: the next drawn card starts HOLD s after this one is finished (its own pieces keep their film
# times, the ones said before it starts come in with it), a cited page / his tool starts on a later word. A quote typed on
# his words cannot move: the card before it ends MIN_FACE s before the quote and the miss is printed.
HOLD = film_check.SCENE_HOLD + 0.05
PIECE_UP = 3.05  # film_check.scene_hold min_s 3.0: a piece stays that long from its "at" to the end of its card
MIN_FACE = 1.05  # switches.MIN_FACE_S 1.0 (a card closer than that to the next screen is joined to it: on screen together) + 0.05 for the cut's rounding
WITH_CARD = 0.06  # s: a piece timed this early is drawn with its card (scene_check: a card bare for > 0.05 s is a blank flash)
PROP_DUR = film_check.ACT_DUR  # gfx/prop_acts.mjs DUR, one copy
LIST_T0 = tuple(k for k in film_check.TIMED_LISTS if k != "steps")  # [[s, ...]]; "steps" is walked on its own below
SKIP_KEYS = ("svg", "img", "can", "html", "d", "x", "y", "w", "h", "size", "rot", "v", "b", "from", "to", "n", "cols", "cell", "cps")


def finished(sp: dict) -> float:
    """card second of a scene's last drawing move: what film_check.scene_last_in counts (a piece in, an act with its length,
    a written value) and every other change scene_beat sees on the word (a bar, a timeline piece, a comment, a row lit)"""
    ev = [t for t in film_check.Film.scene_events(sp, gestures=False) if t >= 0]
    return max([film_check.scene_last_in(sp), *ev])


def _times(node, visit) -> None:
    """calls visit(holder, key) for every time of a scene piece (gfx/scene_lib.mjs shiftPiece + the acts of a prop)"""
    if isinstance(node, list):
        for x in node: _times(x, visit)
        return
    if not isinstance(node, dict): return
    for k, v in list(node.items()):
        if k in SKIP_KEYS: continue
        if isinstance(v, bool): continue
        if isinstance(v, (int, float)):
            if k in ("at", "gone", "dim", "unveil", "out_start") or k.endswith("_at"): visit(node, k)
        elif k == "pulse_at" and isinstance(v, list):
            for n in range(len(v)): visit(v, n)
        elif k == "words" and isinstance(v, list):
            for x in v:
                if isinstance(x, list) and len(x) > 1 and isinstance(x[1], (int, float)): visit(x, 1)
        elif k in LIST_T0 and isinstance(v, list):
            for x in v:
                if isinstance(x, list) and x and isinstance(x[0], (int, float)) and not isinstance(x[0], bool): visit(x, 0)
        elif k == "steps" and isinstance(v, list) and v and isinstance(v[0], list):
            for x in v:
                if x and isinstance(x[0], (int, float)): visit(x, 0)
        else: _times(v, visit)


def shift(sp: dict, d: float, step: float = 0.3) -> int:
    """a scene that starts d s later: every time inside it d s earlier, so each piece keeps its film second. What was said
    before the new start comes in with the card, in its old order, a step every `step` s. Returns how many such moves."""
    slots: list[tuple] = []
    _times(sp.get("els") or [], lambda h, k: slots.append((h, k)))
    early = sorted({h[k] for h, k in slots if h[k] - d < -1e-6 and h[k] > WITH_CARD})  # times that fall before the new start
    new: dict[float, float] = {}; prev = 0.0; pushed = True  # old time -> new time, the order of the moves kept: a move
    for t in sorted({h[k] for h, k in slots if h[k] > WITH_CARD}):  # right after a displaced one waits its step too
        n = max(t - d, prev + step) if pushed else t - d
        pushed = n > t - d + 1e-6; prev = n; new[t] = round(n, 3)
    for h, k in slots:
        if h[k] > WITH_CARD: h[k] = new[h[k]]  # with the card from its first frame: stays
    for e in sp.get("els") or []:  # a part of a drawing does one thing at a time (gfx/prop_acts.mjs checkActs): the act after
        part_end: dict[str, float] = {}; end = -1.0  # a late one waits for it
        cans = [c for c in (e.get("can") if isinstance(e.get("can"), list) else [e.get("can")]) if isinstance(c, dict)]
        for a in e.get("acts") or []:
            if not isinstance(a, dict) or not isinstance(a.get("at"), (int, float)): continue
            own = next((c for c in cans if a.get("do") in (c.get("acts") or {})), None)
            if own is not None:
                a["at"] = round(max(a["at"], part_end.get(own["part"], -1.0)), 3)
                part_end[own["part"]] = a["at"] + float(a.get("d") or own["acts"][a["do"]][2]) + 0.01
            else:
                a["at"] = round(max(a["at"], end), 3)
                end = a["at"] + float(a.get("d") or PROP_DUR.get(str(a.get("do")), 0.6)) + 0.01
    return len(early)


def hold(specs: list[dict], starts: list[int], film_t, windows: list[dict], lead: float, chap_last: dict[str, float],
         leads0: dict[str, float] | None = None) -> tuple[dict[str, float], list[str]]:
    """specs / starts in film order. Returns ({card id: its own plan "lead"}, log). Moves the "word" of a window in place.
    chap_last: {chap card id: the latest film second it may start (the part's first word + film_check.CHAP_LAG)};
    leads0: cards that already have their own lead (a quote that comes in before its first word)"""
    leads: dict[str, float] = dict(leads0 or {})
    at = [film_t(w) + leads.get(sp["id"], lead) for sp, w in zip(specs, starts)]
    log: list[str] = []
    start0, plan = list(at), [float(sp.get("dur") or 0) for sp in specs]  # as planned: the order of the film, and what a card asked for
    least: dict[str, float] = {}  # a card that was made to wait -> the shortest it may stay

    def last_word(x: dict) -> int:
        """the word a window may start on at the latest: its first mark or step"""
        return min([m["word"] for m in x.get("marks") or []] + [s["word"] for s in (x.get("demo") or {}).get("steps", []) if "word" in s]
                   + [x["end_word"] - 8])

    def after(i: int) -> int | None:
        """the next screen: no corner tag, and not one planned for the same second"""
        return next((k for k in range(i + 1, len(specs)) if not _pill(specs[k]) and start0[k] > start0[i]), None)

    def shortest(B: dict) -> float:
        return float(B["dur"]) if B.get("type") == "chap" else min(float(B["dur"]), film_check.reading_need(B))

    def latest_end(j: int) -> float:
        """the last film second card j may leave: before the latest start of the next screen, before a window's last word"""
        k = after(j)
        end = 1e9 if k is None else latest(k) - (MIN_FACE if specs[k].get("type") == "maxim" else 0.05)
        return min([end] + [film_t(last_word(x)) - 0.35 for x in windows if film_t(x["word"]) > start0[j]])

    def latest(j: int) -> float:
        """the last film second card j may start: it and the cards after it still get their shortest time, drawn to the end, before
        the next screen that cannot move (2026-12-25: a card between a late drawing and a cited page was left with -1.93 s)"""
        B, end = specs[j], latest_end(j) if specs[j].get("type") in ("scene", "chap") else 0.0
        t = min(end - shortest(B), chap_last.get(B["id"], 1e9))
        if t <= at[j]: return at[j]
        if B.get("type") == "scene" and end < 1e8:  # what was said before the later start comes in a step at a time: that takes time too
            while t > at[j]:
                moved = copy.deepcopy(B); shift(moved, t - at[j])
                if t + finished(moved) <= end: break
                t -= 0.05
        return max(at[j], t)

    def later(j: int, d: float, why: str) -> float:
        """card j starts d s later, at most at its latest(); returns the delay made"""
        B = specs[j]
        d = min(d, latest(j) - at[j])
        if d <= 0.02: return 0.0
        least[B["id"]] = shortest(B)
        n = shift(B, d) if B.get("type") == "scene" else 0
        if B.get("type") == "scene": B["dur"] = round(B["dur"] - d, 3)
        at[j] += d; leads[B["id"]] = round(at[j] - film_t(starts[j]), 3)
        log.append(f"hold {why}: {B['id']} starts {d:.2f} s later" + (f" ({n} early moves come in with it)" if n else ""))
        return d

    for i, A in enumerate(specs):
        j = after(i)
        if A.get("type") == "maxim":  # a quote stands alone while it is typed and read (long.maxim_quotes): the next card of
            need = max(A["dur"], film_check.reading_need(A)); end = at[i] + need  # any kind comes MIN_FACE s after it
            if j is not None and at[j] < end + MIN_FACE:
                if specs[j].get("type") in ("scene", "chap"): later(j, end + MIN_FACE - at[j], A["id"])
                if at[j] < end + MIN_FACE - 0.005:
                    log.append(f"QUOTE NOT ALONE {A['id']}: {specs[j]['id']} comes {at[j] - end:.2f} s after it (wants {MIN_FACE:g} s)")
                need = max(A["dur"], min(need, at[j] - 0.05 - at[i]))  # held longer, but never into the next screen
            pages = [film_t(x["word"]) - 0.35 - at[i] for x in windows if film_t(x["word"]) > start0[i]]
            A["dur"] = round(max(A["dur"], min([need, *pages])), 3)
            continue
        if A.get("type") != "scene" and not (A.get("type") == "chap" and A["id"] in least): continue
        scene = A.get("type") == "scene"
        if scene:
            need = at[i] + finished(A) + HOLD  # film second the finished screen may leave
            # and every piece is up PIECE_UP s (long.scene_hold: a piece drawn and gone at once is not read)
            need = max([need] + [at[i] + float(e.get("at") or 0) + PIECE_UP for e in A.get("els") or [] if e.get("gone") is None] + [at[i] + least.get(A["id"], 0.0)])
        else: need = at[i] + A["dur"]  # a part's title that was made to wait: the next screen waits for it in turn
        limit, wall = 1e9, ""  # wall = what stands there
        if j is not None:
            B = specs[j]
            if at[j] < need + 0.05 and B.get("type") in ("scene", "chap"): later(j, need + 0.05 - at[j], A["id"])
            limit, wall = at[j] - (MIN_FACE if B.get("type") == "maxim" else 0.05), B["id"]
        for x in windows:  # a cited page or his tool: on a later word, never past its first mark or step
            t0 = film_t(x["word"])
            if t0 <= start0[i]: continue
            first, w = last_word(x), x["word"]
            while w < first and film_t(w) < need + 0.35: w += 1
            if w != x["word"]:
                log.append(f"hold {A['id']}: window {x['id']} starts on word {w} (was {x['word']}), {film_t(w) - t0:.2f} s later"); x["word"] = w
            t = max(film_t(w) - 0.35, min(at[i] + A["dur"], film_t(w)))
            if t < limit: limit, wall = t, f"window {x['id']}"
        if not scene: continue
        new = round(min(max(A["dur"], need - at[i], film_check.reading_need(A)), limit - at[i]), 3)
        if new <= 0 or new < min(plan[i], finished(A)):
            raise SystemExit(f"scene_fit: card {A['id']} would leave after {new:.2f} s, its last piece comes in at {finished(A):.2f} s, and the next "
                             f"screen ({wall}) cannot come later: start {A['id']} earlier, take a piece out, or move the next screen")
        if new < need - at[i] - 0.02:
            log.append(f"HOLD SHORT {A['id']}: finished at {finished(A):.2f} s, stays {new - finished(A):.2f} s (the next screen cannot move)")
        if abs(new - A["dur"]) > 0.001:
            log.append(f"hold {A['id']}: {A['dur']:.2f} -> {new:.2f} s"); A["dur"] = new
    return leads, log


# ---- the same rule in a vertical short (2026-12-14: every short failed short.scene_hold, 0.2-1.6 s held) ----
# A short's cards run back to back or with a short face beat between them, so hold() as it is broke other gates (the face
# beat shrank to 0.1 s, a card went over the last sentence, a panel stood still > 3 s, the next card's pieces came in after
# their words). hold_short() holds a finished screen only as far as these rules let it:
# - panel: a panel >= 4 s moves at least every PANEL_EVERY s (short.panel_moves); the held tail runs from the last move
# - face: a face beat between two cards stays >= FACE_MIN s (short.speaker_back 0.75 s) or the cards are joined
# - last: nothing over the last sentence (short.last_face: a card ending > 0.2 s after its first word)
# - sync: the next card starts later only while every piece of it still lands on a word of its thought (scene_map.py
#   SYNC_EARLY / SYNC_LATE)
# - reset: a picture event stays 4-5 s in (short.attention_reset)
# What cannot be held is printed as "HOLD SHORT <card>: <why>": the fix is in the short's content (the last piece lands on
# an earlier word of the same thought, or the thought gets a face beat).
PANEL_EVERY = 2.98  # film_check.panel_moves every 3 s, 0.02 s for the cut's rounding
FACE_MIN = CHECKS["short.speaker_back"]["value"] + 0.05  # 0.05 s for the cut's rounding
LAST_FACE = 0.15  # film_check.last_line_on_face: a card may end up to 0.2 s after the last sentence starts
SYNC_IN = 0.1  # s kept inside scene_map's sync window (word times settle on the second pass)
RESET = (4.0, 5.0)  # film_check.attention_reset
STEP = 0.15  # s between the moves said before a later start (they come in with the card): a short's card holds a few
# moves 0.15-0.25 s apart; the long's 0.3 s step spread them over > 1 s and each delayed card pushed the next one further
SHORT_SCENE_MIN = CHECKS["short.reading"]["args"]["scene_min"]  # a short's scene is read in 3 s
GATE_HOLD = film_check.SCENE_HOLD - 0.04  # film_check.scene_hold fails a screen whole < SCENE_HOLD - 0.05 s


def panel_last(sp: dict) -> float:
    """card second of a scene's last move as short.panel_moves sees it (gfx_events: the camera, a cursor, typing, a mark,
    the drawing's own acts)"""
    tm = gfx_events.scene_times(sp)
    return max([0.0, *[t for t in tm["moves"] + tm["acts"] if 0 <= t <= float(sp.get("dur") or 0)]])


def _synced(sp: dict, at: float, spans: dict[str, list[float]]) -> set[str]:
    """ids of the mapped pieces of scene sp (on screen from film second at) that land or change on a word of their thought
    (scene_map.problems: a word said before the card starts or after it ends has no card second): spans {piece id: film
    seconds of its thought's words}"""
    ok, end = set(), at + float(sp.get("dur") or 0)
    for e in sp.get("els") or []:
        said = [t for t in spans.get(e.get("id"), []) if at <= t <= end]
        if not isinstance(e.get("at"), (int, float)): continue
        if any(s - scene_map.SYNC_EARLY + SYNC_IN <= at + t <= s + scene_map.SYNC_LATE - SYNC_IN for s in said for t in scene_map.change_times(e)):
            ok.add(e["id"])
    return ok


def gate_len(sp: dict) -> float:
    """the shortest length of scene sp that short.scene_hold and short.reading pass"""
    return max([film_check.scene_last_in(sp) + GATE_HOLD, film_check.reading_need(sp, scene_min=SHORT_SCENE_MIN)]
               + [float(e.get("at") or 0) + PIECE_UP for e in sp.get("els") or [] if e.get("gone") is None])  # min_s 3.0, strict


def _events(specs: list[dict], at: list[float]) -> list[float]:
    """film seconds something lands on the picture: a card start, a drawn piece or act (film_check.picture_events)"""
    ev = []
    for sp, a in zip(specs, at):
        ev.append(a)
        if sp.get("type") == "scene": ev += [a + t for t in film_check.Film.scene_events(sp) if 0 <= t <= float(sp.get("dur") or 0)]
    return ev


def hold_short(specs: list[dict], starts: list, film_t, lead: float, last_at: float, thoughts: list[dict],
               leads0: dict[str, float] | None = None, word_text=None) -> tuple[dict[str, float], list[str]]:
    """specs / starts in film order (a start "END" = the end board after the last word, left alone). film_t(word) = film
    second of a word; last_at = film second of the last sentence's first word; thoughts = the scene map's thoughts
    ({"card", "pieces", "w": [first word, last word]}). Returns ({card id: its own plan "lead"}, log)."""
    leads: dict[str, float] = dict(leads0 or {})
    n = len(specs)
    # build_edl: a card comes in at max(0, its word + lead); the end board after the last word is left alone
    at = [max(0.0, film_t(w) + leads.get(sp["id"], lead)) if w != "END" else 1e9 for sp, w in zip(specs, starts)]
    spans: dict[str, dict[str, list[float]]] = {}
    for b in thoughts:
        if b.get("card") and isinstance(b.get("w"), (list, tuple)):
            for p in b.get("pieces") or []: spans.setdefault(b["card"], {})[p] = [film_t(w) for w in range(b["w"][0], b["w"][1] + 1)]
    log: list[str] = []
    reset_ok = any(RESET[0] <= t <= RESET[1] for t in _events(specs, at))

    def max_later(j: int, want: float) -> tuple[float, str]:
        """the longest delay <= want of card j that keeps its pieces on their words, its own hold and reading time (as far
        as its end may go: the last sentence, its panel moves) and the attention reset; and what stopped a longer one"""
        B = specs[j]
        if B.get("type") != "scene": return 0.0, f"{B['id']} is a {B.get('type')} card (its marks are timed on its words)"
        mine = spans.get(B["id"], {})
        before = _synced(B, at[j], mine)
        end_now = at[j] + B["dur"]
        d, why = round(want, 2), ""
        while d > 0.02:
            trial = copy.deepcopy(B); shift(trial, d, STEP); trial["dur"] = round(trial["dur"] - d, 3)
            ats = at[:j] + [at[j] + d] + at[j + 1:]
            lost = before - _synced(trial, at[j] + d, mine)
            reset = not reset_ok or any(RESET[0] <= t <= RESET[1] for t in _events(specs[:j] + [trial] + specs[j + 1:], ats))
            end_max = max(end_now, min(last_at + LAST_FACE, at[j] + d + panel_last(trial) + PANEL_EVERY))
            fits = at[j] + d + gate_len(trial) <= end_max + 1e-6
            if not lost and reset and fits: return d, why
            why = why or (f"{B['id']}.{min(lost)} would come in after its words" if lost else "the attention reset 4-5 s" if not reset
                          else f"{B['id']} would be too short to hold and read")
            d = round(d - 0.05, 2)
        return 0.0, why

    def later(j: int, d: float, why: str) -> None:
        B = specs[j]
        k = shift(B, d, STEP)
        B["dur"] = round(B["dur"] - d, 3); at[j] += d; leads[B["id"]] = round(at[j] - film_t(starts[j]), 3)
        log.append(f"hold {why}: {B['id']} starts {d:.2f} s later" + (f" ({k} early moves come in with it)" if k else ""))

    for i, A in enumerate(specs):
        if A.get("type") != "scene" or starts[i] == "END": continue
        dur0 = A["dur"]
        gate = gate_len(A)
        want = max(dur0, finished(A) + HOLD, gate + 0.04)
        why = []
        cap_panel = panel_last(A) + PANEL_EVERY if dur0 + 1e-6 >= 4.0 or want >= 4.0 else 1e9
        if want > cap_panel: want = cap_panel; why.append(f"panel still from {panel_last(A):.2f} s")
        if at[i] + want > last_at + LAST_FACE:
            want = last_at + LAST_FACE - at[i]; why.append("last sentence")
        j = next((k for k in range(i + 1, n) if not _pill(specs[k])), None)
        if j is not None and starts[j] != "END":
            gap = at[j] - (at[i] + dur0)
            room = FACE_MIN if gap > 0.15 else -0.05  # a face beat kept, or back to back (the cut's 0.05 s overlap)
            if at[i] + want + room > at[j]:
                # the next card moves only as far as this one needs to pass (its pieces stay as near their words as can be)
                d, stop = max_later(j, at[i] + min(want, max(dur0, gate + 0.03)) + room - at[j])
                if d: later(j, d, A["id"])
                if at[i] + want + room > at[j] + 1e-6:
                    if stop: why.append(stop)
                    if room > 0 and at[i] + gate + room > at[j] and gate <= at[j] + 0.05 - at[i] <= cap_panel:  # the face beat cannot stay: join
                        want = at[j] + 0.05 - at[i]; log.append(f"hold {A['id']}: joined to {specs[j]['id']} (the face beat between them was < {FACE_MIN:g} s)")
                    else:
                        want = at[j] - room - at[i]
        new = round(max(dur0, want), 3)
        if new < gate - 1e-6:
            log.append(f"HOLD SHORT {A['id']}: finished at {film_check.scene_last_in(A):.2f} s, stays {new - film_check.scene_last_in(A):.2f} s ({'; '.join(why)})")
        if abs(new - dur0) > 0.001:
            log.append(f"hold {A['id']}: {dur0:.2f} -> {new:.2f} s"); A["dur"] = new
    log += opening(specs, at)
    # word_text(word) = the spoken word: the camera closes in only on a piece named while it moves (card_camera
    # move_word_problems, 2026-12-24); without it pace() places its focus as before and card_camera fails a wrong one
    said = None
    if word_text is not None:
        ws = sorted({w for b in thoughts if isinstance(b.get("w"), (list, tuple)) for w in range(b["w"][0], b["w"][1] + 1)})
        said = [(film_t(w), str(word_text(w))) for w in ws]
    log += pace(specs, at, spans, said)
    return leads, log


# ---- the opening and the pace of a short (2026-12-19, style_diff on a series of shorts) ----
# hook.first_overlay_change_s (refs p10/p50/p90 0.1/0.1/0.64): a short opens on its hook title drawn from frame 1
# (scene_check: no bare card); when nothing else comes in by OPEN_BY s the first movement came with the first piece on its
# word (0.7 s, 1.3 s; an underline ring at 0.2 s is too thin to register). opening() pops the title's *part* in at
# OPEN_POP s (scene_lib head "accent_at"): the hook's key words land as he starts the sentence they are on.
# change_major.interval_s.p50 (refs 0.70/1.2/2.61): a big change (>= 3 % of the frame in 0.1 s) comes only with a card
# switch or a piece coming in with the grow camera's reframe; a flip, a field set, a lit row stay under it (3-4 s
# still on cards of 4-7 s with every piece in by 0.1 s). pace() fills a stretch of a "cam": "grow" card longer than PACE s
# with a camera focus (scene_lib "focus"): on a word of a thought the camera closes onto that thought's piece and goes back
# to the whole card FOCUS_D s later (Kamil N68: the camera moves onto one element, on the word that names it; no new piece,
# no new words). A piece the focus may cut is past its read window (scene_check hiddenWhileRead: 0.5 + READ_S s after it
# came in); the focus keeps out of the grow camera's own moves. Since 2026-12-24 (card_camera.py) one focus a card, after
# its last grow stop, so the way back is its last move: two beats on one piece looped the camera.
OPEN_BY = 0.3  # s: a piece coming in by then (a fan at 0.1 s) already moves the picture
OPEN_POP = 0.15  # s: in the refs' 0.1-0.3 s band, not on frame 1 (measured on the 0.1 s step after it)
OVERLAY = card_camera.OVERLAY  # marks on a piece: no reframe of their own
PACE = 2.4  # s: the longest stretch without a big change (refs p90 2.61)
FOCUS_MOVE = 0.35  # scene_lib frameStops FOCUS.move
FOCUS_D = 1.5  # s the camera stays on the piece
FOCUS_MIN = 0.75  # s: a shorter focus is a twitch; the refs' p10 between two big changes is 0.702 s
FOCUS_WIDE = 0.8  # a piece this share of the widest piece on the card (its "w") fills the frame already: no focus onto it
FOCUS_SPACE = 0.75  # s between one focus's out move and the next one's in move (the same floor)
SEEN_FIRST = 0.6  # s: the piece is on screen this long before the camera goes to it
END_AIR = 0.9  # s: the camera is back on the whole card this long before it ends (2026-12-19: back 0.05 s before the
# next card came in, two big changes at once = a jerk)
READ_FREE = 0.5 + 1.5 + 0.05  # scene_check hiddenWhileRead: a piece is read 0.5 .. 0.5 + READ_S s after it comes in
GROW_GAP, GROW_MOVE = 0.6, 0.55  # scene_lib frameStops grow: entrances closer than GAP share a stop, its move <= MOVE s


def opening(specs: list[dict], at: list[float]) -> list[str]:
    """the first card's hook title pops its *part* in at OPEN_POP s when no piece comes in by OPEN_BY s"""
    i = min(range(len(specs)), key=lambda k: at[k], default=None)
    if i is None or at[i] > 0.05 or specs[i].get("type") != "scene": return []
    els = [e for e in specs[i].get("els") or [] if isinstance(e, dict)]
    head = next((e for e in els if e.get("k") == "head" and e.get("hook") and "*" in str(e.get("title") or "")
                 and float(e.get("at") or 0) <= 0.05), None)
    moves = [float(e["at"]) for e in els if isinstance(e.get("at"), (int, float)) and 0.05 < e["at"] <= OPEN_BY and e.get("k") not in OVERLAY]
    if head is None or moves: return []
    head["accent_at"] = OPEN_POP
    return [f"opening {specs[i]['id']}: the title's *part* pops in at {OPEN_POP:g} s (no piece in by {OPEN_BY:g} s)"]


def _entrances(sp: dict) -> list[float]:
    """card seconds the grow camera reframes (a piece in, a big word growing on its verb), grouped as scene_lib groups them"""
    ts = sorted({float(e["at"]) for e in sp.get("els") or [] if isinstance(e, dict) and isinstance(e.get("at"), (int, float))
                 and 0.05 < e["at"] < sp["dur"] and e.get("k") not in OVERLAY}
                | {float(e["verb_at"]) for e in sp.get("els") or [] if isinstance(e, dict) and isinstance(e.get("verb_at"), (int, float))})
    groups: list[list[float]] = []
    for t in ts:
        if groups and t - groups[-1][1] < GROW_GAP: groups[-1][1] = t
        else: groups.append([t, t])
    return [g[0] for g in groups]


def focus_beats(sp: dict, words: list[tuple[float, list[str]]], spoken: list[tuple[float, str]] | None = None) -> list[list[float]]:
    """[[t, piece index, d]] for a "cam": "grow" card: words = [(card second, ids of the pieces of its thought)].
    Kamil 2026-12-24 (the camera went to a drawing, back, to it again and back, and hid the row being said; card_camera.py
    holds the rule): one focus a card, in the stretch after its last grow stop (its way back to
    the whole card is the card's last move), onto the piece the word is about (card_camera.said_pieces: the most recent
    change of its thought's pieces), and back before a word about another piece"""
    els = sp.get("els") or []
    dur = float(sp["dur"])
    idx = {e.get("id"): n for n, e in enumerate(els) if isinstance(e, dict) and e.get("id")}
    t_in = {n: max(0.0, float(e.get("at") or 0)) for n, e in enumerate(els) if isinstance(e, dict)}
    gone = {n: float(e["gone"]) for n, e in enumerate(els) if isinstance(e, dict) and isinstance(e.get("gone"), (int, float))}
    ent = _entrances(sp)
    cur, limit = max([0.0, *ent]), dur - END_AIR  # the last stretch; the camera is back on the whole card END_AIR s before the end
    if dur - cur <= PACE: return []
    said = [(t, card_camera.said_pieces(els, ids, t)) for t, ids in sorted(words)]
    for k, (t, about) in enumerate(said):
        if t < cur + FOCUS_MOVE + FOCUS_SPACE or t + FOCUS_MIN > limit: continue  # the earliest word that can take it
        if any(abs(t - FOCUS_MOVE - g) < 0.1 for g in ent): continue
        up = [n for n in t_in if t_in[n] <= t and gone.get(n, 1e9) > t + FOCUS_D and els[n].get("k") not in OVERLAY]
        if len(up) < 2 or any(t - FOCUS_MOVE < t_in[n] + READ_FREE for n in up): continue  # alone: no move; cut while read
        if len(about) != 1 or about[0] not in idx: continue  # the camera goes to ONE piece the word is about
        n = idx[about[0]]
        if n not in up or t_in[n] > t - SEEN_FIRST: continue
        if spoken is not None and not card_camera.named_between(els[n], spoken, t - FOCUS_MOVE, t): continue  # not named now: hold
        wide = max((float(els[u].get("w") or 0) for u in up), default=0.0)
        if wide and float(els[n].get("w") or 0) >= FOCUS_WIDE * wide: continue  # as wide as the drawing: no close-up to make
        other = next((u for u, a in said[k + 1:] if a and a != about), 1e9)  # back on the whole card by the next piece's word
        d = round(min(FOCUS_D, limit - t, gone.get(n, 1e9) - t - 0.05, other - t), 2)
        if d < FOCUS_MIN: continue  # a twitch
        return [[round(t, 2), n, d]]
    return []


def pace(specs: list[dict], at: list[float], spans: dict[str, dict[str, list[float]]],
         said: list[tuple[float, str]] | None = None) -> list[str]:
    """camera focus beats on every "cam": "grow" card with a stretch > PACE s without a big change (sets "focus" in place)"""
    log = []
    for sp, a in zip(specs, at):
        if sp.get("type") != "scene" or sp.get("cam") != "grow" or a >= 1e8: continue
        sp.pop("focus", None)
        by_t: dict[float, list[str]] = {}
        for pid, ts in spans.get(sp["id"], {}).items():
            for t in ts:
                if a <= t <= a + sp["dur"]: by_t.setdefault(round(t - a, 3), []).append(pid)
        mine = None if said is None else [(t - a, w) for t, w in said if a <= t <= a + sp["dur"]]
        beats = focus_beats(sp, sorted(by_t.items()), mine)
        if beats:
            sp["focus"] = beats
            log.append(f"pace {sp['id']}: camera onto " + ", ".join(f"{sp['els'][n]['id']} at {t:.2f} s for {d:.2f} s" for t, n, d in beats))
        left = [b - c for c, b in pairwise([0.0, *sorted([*_entrances(sp), *(x for t, _, d in beats for x in (t - FOCUS_MOVE / 2, t + d - FOCUS_MOVE / 2))]), sp["dur"]])]
        if left and max(left) > PACE + 0.2:
            log.append(f"PACE {sp['id']}: still {max(left):.1f} s without a big change (no word of a piece on screen and read to focus on)")
    return log


def last_sentence_word(words: list[dict], keeps: list) -> int:
    """the first word of the cut's last sentence (film_check.last_sentence_at): the kept word after the last kept one that
    ends a sentence"""
    kept = [i for a, b in keeps for i in range(a, b + 1)]
    k = max((n for n in range(len(kept) - 1) if words[kept[n]]["text"].strip()[-1:] in ".?!…"), default=-1)
    return kept[k + 1]


def emph(specs: list[dict], edl_path, words: list, film_t, keeps: list, beats: list, gap: float = 5.5) -> list[dict]:
    """punch-ins (plan "emph") where his face is free: a sentence start or a detected beat whose film time t has no side box
    and no separate screen from t - 0.3 to t + 2.4 s (build_edl skips a punch under a box), at least `gap` s apart
    (Kamil 4.11 'pominąłeś np. zoomy': long.punch >= 2 a minute)"""
    if not edl_path.exists(): return []
    by = {s["id"]: s for s in specs}
    boxes = [(o["at"], o["at"] + o["dur"]) for o in json.loads(edl_path.read_text()).get("overlays", [])
             if (sp := by.get(o["id"])) and ((sp.get("type") in gfx_types.SIDE_BOX and not gfx_types.beside(sp)) or gfx_types.is_full(sp))]
    beat_words = {b["word"] for b in beats}
    cands = [i for a, b in keeps for i in range(a + 1, b + 1)
             if i in beat_words or words[i - 1]["text"].strip()[-1:] in ".?!"]
    out, last = [], -1e9
    for i in cands:
        t = film_t(i)
        if t - last < gap or any(a < t + 2.4 and z > t - 0.3 for a, z in boxes): continue
        out.append({"word": i, "amt": 0.12}); last = t
    return out
