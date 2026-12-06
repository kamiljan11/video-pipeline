"""scene_sfx.py: the sounds a drawn scene makes, read from its own spec (engine-stack 2026-12-05: the last short had 4 sounds
in 57 s while every element, act and mark of the scene was known to the frame; the refs put a sound on each visual event).

events(spec) -> [(t, name)]: t = seconds from the scene's start, name = a key of make_beds.CARD_SFX. Pure: no audio here.
- an element coming in: kind -> sound (UI cards slide in on paper, chips/tags click, big numbers land with a drop ...)
- prop acts: enter/exit/spin = swoosh, strike = impact on the hit, roll = scatter on the landing, hop = pop on the landing
- marks drawn over an element: rows marked, highlights, sweeps, strikes, rings, stamps -> pen / pencil / drop
- code typed (cps) and form fields set -> typing
Too many sounds is noise: events closer than MIN_GAP to the previous kept one are dropped (the first one wins), at most
MAX_PER_S per second on average over the scene. A spec with "sfx_auto": false makes none (its own "sfx" list still plays).
sparse=True (plan "sfx_density": "sparse", ref study 2026-12-05 cause 10: the refs are nearly silent, <= 0.7 sounds per 10 s):
one pop when the scene's first element comes in, then only physical hits (strike impacts, drops of big numbers / stamps).
"""
from __future__ import annotations

import math
import sys

MIN_GAP = 0.14  # s between two kept sounds
SPARSE_GAP = 0.8  # s between two sounds in sparse mode (the refs are nearly silent: a sound a moment, not a rattle)
MAX_PER_S = 2.2  # average density cap over the scene
# kind -> sound when it comes in (None = silent: helpers that ride on another element's sound)
ENTER = {
    "win": "paper", "file": "paper", "term": "paper", "chat": "pop", "form": "paper", "quote": "paper", "panel": "paper",
    "post": "paper", "table": "paper", "code": "paper", "chip": "click", "tag": "click", "check": "click", "toggle": "click",
    "stat": "pop", "big": "drop", "head": "swoosh", "text": "pop", "say": "pop", "node": "pop", "you": "pop", "line": "pencil",
    "flow": "swoosh", "steps": "swoosh", "timeline": "pencil", "grid": "pop", "bars": "swoosh", "bar": "swoosh", "quiz": "pop",
    "stamp": "drop", "ring": "pencil", "cursor": "click", "prop": None,
}
ACT_AT = {"strike": (0.7, "impact"), "roll": (0.8, "scatter"), "hop": (0.85, "pop"), "enter": (0.0, "swoosh"),
          "exit": (0.0, "swoosh"), "spin": (0.0, "swoosh"), "shake": (0.0, "click")}
ACT_DUR = {"enter": 0.6, "move": 0.6, "hop": 0.45, "strike": 0.5, "roll": 0.9, "shake": 0.4, "spin": 0.6, "exit": 0.5}  # = gfx/prop_acts.mjs DUR


# a drawing's own act sounds like what the thing does (Kamil 2026-12-06 "fx sa jedne i te same a rozne przeciez sa animacje i
# elementy wiec tez powinno to wdl ich natury reagowac"): its can may name the sound ("sfx": {act: sound}); else the act's
# verb picks it. First match wins; an act matching nothing stays silent
NATURE = (
    (("crack", "break", "smash", "crash", "hit", "slam", "bang", "knock"), "impact"),
    (("drop", "fall", "sink", "land", "stamp", "seal", "tip", "weigh", "thud", "plant", "set_down"), "drop"),
    (("close", "shut", "lock", "click", "snap", "snip", "cut", "press", "toggle", "latch", "clip"), "click"),
    (("write", "cross", "mark", "draw", "sign", "tick", "circle", "underline", "scribble"), "pencil"),
    (("pour", "drip", "fill", "spill", "scatter", "spray", "rain", "sand", "grow"), "scatter"),
    (("ring", "beep", "buzz", "alarm", "led", "light", "blink", "flash", "glow", "on", "off"), "tick"),
    (("open", "swing", "turn", "flip", "slide", "pull", "push", "carry", "fly", "wave", "sweep", "roll", "spin", "lift", "rise"), "swoosh"),
)


def nature_sound(act: str, can) -> str | None:
    """the sound of a drawing's own act: the can's own "sfx" map, else by its verb (NATURE)"""
    for c in can if isinstance(can, list) else [can]:
        if isinstance(c, dict) and isinstance(c.get("sfx"), dict) and isinstance(c["sfx"].get(act), str):
            return c["sfx"][act]
    name = act.lower().replace("-", "_")
    words = name.split("_")
    hit = lambda k: ("_" in k and f"_{k}_" in f"_{name}_") or any(  # set_down: the whole phrase in the name
        w == k or (len(k) >= 4 and w.startswith(k)) for w in words)  # drops, opening; on / led / tip only as a word (not online, ledge)
    for keys, snd in NATURE:
        if any(hit(k) for k in keys):
            return snd
    return None


def own_acts(e: dict) -> list[tuple[float, str]]:
    """(time, sound) of the acts a drawing's can defines (its moving parts), each with its nature's sound"""
    can = e.get("can")
    names = {k for c in (can if isinstance(can, list) else [can]) if isinstance(c, dict) for k in (c.get("acts") or {})}
    out = []
    for a in e.get("acts") or []:
        if isinstance(a, dict) and _num(a.get("at")) and a.get("do") in names and (snd := nature_sound(a["do"], can)):
            out.append((float(a["at"]), snd))
    return out


RANK = {"impact": 0, "drop": 1, "scatter": 2, "pen": 3, "swoosh": 4, "paper": 5}  # who wins a clash: lower = keep


def _num(x) -> bool:
    return type(x) in (int, float) and math.isfinite(x)


def _f(x) -> float | None:
    return float(x) if _num(x) else None


def _el_events(e: dict) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    at = _f(e.get("at"))
    if at is not None:
        snd = ENTER.get(str(e.get("k")))
        if snd:
            out.append((at, snd))
    for a in e.get("acts") or []:
        if not isinstance(a, dict) or not _num(a.get("at")) or a.get("do") not in ACT_AT:
            continue
        frac, snd = ACT_AT[a["do"]]
        d = _f(a.get("d")) or ACT_DUR[a["do"]]
        out.append((float(a["at"]) + d * frac, snd))
    out += own_acts(e)
    for r in e.get("rows") or []:
        if isinstance(r, dict):
            if _num(r.get("mark_at")): out.append((r["mark_at"], "pen"))
            if _num(r.get("hl_at")): out.append((r["hl_at"], "pencil"))
    for key, snd in (("strike_at", "pencil"), ("sweep_at", "pencil")):
        if _num(e.get(key)): out.append((e[key], snd))
    for m in e.get("mark") or []:  # code marks: [t, line, phrase]
        if isinstance(m, list) and m and _num(m[0]): out.append((m[0], "pencil"))
    for f in e.get("fields") or []:
        for s in (f.get("set") or []) if isinstance(f, dict) else []:
            if isinstance(s, list) and s and _num(s[0]): out.append((s[0], "type"))
    note = e.get("note")
    if isinstance(note, dict) and _num(note.get("at")): out.append((note["at"], "pop"))
    if e.get("k") == "code" and at is not None:  # typing while the lines are typed (cps letters per second), a tick per ~0.6 s
        letters = sum(len(x) for x in e.get("lines") or [] if isinstance(x, str))
        cps = _f(e.get("cps")) or 18.0
        span = letters / max(1.0, cps)
        out += [(at + 0.3 + k * 0.6, "type") for k in range(int(span / 0.6))]
    return out


HITS = ("impact", "drop")  # the only sounds sparse mode keeps after the scene's opening pop


def events(spec: dict, sparse: bool = False) -> list[tuple[float, str]]:
    if spec.get("type") != "scene" or spec.get("sfx_auto") is False:
        return []
    if sparse:  # the opening pop, the hits and what each drawing does by its nature (its own acts), one a SPARSE_GAP at most
        full = events(spec)
        own = {(round(t, 3), n) for e in spec.get("els") or [] if isinstance(e, dict) for t, n in own_acts(e)}
        kept: list[tuple[float, str]] = [(full[0][0], "pop")] if full else []
        for t, n in full[1:]:
            if (n in HITS or (t, n) in own) and (not kept or t - kept[-1][0] >= SPARSE_GAP):
                kept.append((t, n))
        return kept
    raw = []
    for e in spec.get("els") or []:
        if not isinstance(e, dict):
            continue
        try:
            raw += _el_events(e)
        except (TypeError, ValueError) as err:  # a malformed element loses its sounds, never the render (pg-review 2026-12-05)
            print(f"scene_sfx: skipped sounds of element {e.get('id', '?')} ({e.get('k', '?')}) in scene {spec.get('id', '?')}: {err}", file=sys.stderr)
    dur = _f(spec.get("dur"))
    raw = sorted((t, n) for t, n in raw if t >= 0 and (dur is None or t < dur))
    kept: list[tuple[float, str]] = []
    for t, n in raw:
        if kept and t - kept[-1][0] < MIN_GAP:
            if RANK.get(n, 9) < RANK.get(kept[-1][1], 9):  # an impact beats a click that came just before it
                kept[-1] = (round(t, 3), n)
            continue
        kept.append((round(t, 3), n))
    if dur and len(kept) > dur * MAX_PER_S:  # too dense: keep the loudest kinds first (impacts, drops), then in time order
        cap = int(dur * MAX_PER_S)
        kept = sorted(sorted(kept, key=lambda x: RANK.get(x[1], 9))[:cap])
    return kept
