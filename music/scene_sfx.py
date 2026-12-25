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
import re
import sys

MIN_GAP = 0.14  # s between two kept sounds
SPARSE_GAP = 0.8  # s between two sounds in sparse mode (the refs are nearly silent: a sound a moment, not a rattle)
MAX_PER_S = 2.2  # average density cap over the scene
# kind -> sound when it comes in (None = silent: helpers that ride on another element's sound)
ENTER = {
    "win": "window", "term": "window", "form": "window", "panel": "window", "table": "window", "code": "window",
    "file": "card", "post": "card", "quote": "paper", "chat": "pop", "chip": "click", "tag": "click", "check": "click",
    "toggle": "toggle", "stat": "glass", "big": "drop", "head": "paper", "text": "pop", "say": "pop", "node": "select",
    "you": "select", "grid": "select", "line": "pencil", "flow": "scroll", "steps": "scroll", "timeline": "scroll",
    "bars": "stack", "bar": "stack", "quiz": "question", "stamp": "drop", "ring": "pencil", "cursor": "click", "prop": None,
    "fan": "scatter",  # cards dealt on the table; each turned card sounds "card" (_el_events). 2026-12-18: a fan came in and turned four cards in silence (film_check sfx_nature)
}
# a drawn thing (prop) comes in and leaves with the sound of what it is made of, not one whoosh for all (Kamil 2026-12-14
# "masz realnie na krzyz 3 fx, same szzz ... mysl jakie fx do jakiego elementu": 141 of the 143 props of the koszt AI films
# came in on the same swoosh). First match on the prop's id / name wins; its can may name it outright ("sfx": {"enter": ..})
MATERIAL = (
    (r"monet|pieni|skarbon|portfel|kasa|sejf|zlot|grosz|dolar|euro|budzet|rachun", "coins"),
    (r"kart|ofert|zeszyt|kalendarz|metk|banknot|zamowien|faktur|umow|dokument|raport|notat|list|plan|gazet|ksiaz|papier|koper|bilet|paragon|cennik|miesiac", "paper"),
    (r"laptop|terminal|player|yt(?![a-z])|system|baza|telefon|ekran|apk|okienk|komputer|monitor|serwer|chmur|robot|ai(?![a-z])|bot(?![a-z])|czat|mail|stron|www", "window"),
    (r"sloik|klepsydr|okno|butel|szklan|lup|zarow|lustr|okular|termometr|fasad", "glass"),
    (r"klucz|zamek|klod|sejf|tarcz|brama", "lock"),
    (r"wag|podnosnik|tor|licznik|stoper|zegar|kompas|niszczark|silnik|narzedz|auto|woz|maszyn|trybik|zebat|mlot|srub|bateri|dzwig|kotwic|rura", "metal"),
    (r"polk|drogowskaz|skrzyn|pudel|biurk|drzwi|stol|krzesl|tablic|most|plot|dom|drabin|beczk", "wood"),
    (r"klien|ludz|team|szef|pracownik|osob|zespol|elk|kamil|czlowiek|mechanik|ksiegow", "pop"),
    (r"stos|sterta|kupk|wiez|klock|cegl", "stack"),
)
MATERIAL_REST = ("paper", "card", "stack", "wood")  # a thing no word names: paper cut-outs slide in on paper, turn by turn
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
    # a thing moved by hand or by its own mechanism sounds of what it is made of (a scale swings in metal, a page turns in
    # paper); only what really goes through the air whooshes (Kamil 2026-12-14 "same szzz")
    (("open", "swing", "turn", "flip", "slide", "pull", "push", "carry", "lift", "rise", "raise", "tilt", "lower"), "@material"),
    (("fly", "wave", "sweep", "roll", "spin", "throw", "toss"), "swoosh"),
)


def nature_sound(act: str, can, e: dict | None = None) -> str | None:
    """the sound of a drawing's own act: the can's own "sfx" map, else by its verb (NATURE); "@material" = the sound of
    what the thing e is made of (material). A map that says "swoosh" for an act that is no flight (a drawer's lazy default:
    29 of 37 mapped acts in three koszt AI shorts, Kamil 2026-12-14 "same szzz") is read by the verb / the material instead;
    "swoosh!" in the map keeps the whoosh on purpose"""
    name = act.lower().replace("-", "_")
    words = name.split("_")
    hit = lambda k: ("_" in k and f"_{k}_" in f"_{name}_") or any(  # set_down: the whole phrase in the name
        w == k or (len(k) >= 4 and w.startswith(k)) for w in words)  # drops, opening; on / led / tip only as a word (not online, ledge)
    by_verb = next((snd for keys, snd in NATURE if any(hit(k) for k in keys)), None)
    mapped = next((c["sfx"][act] for c in (can if isinstance(can, list) else [can])
                   if isinstance(c, dict) and isinstance(c.get("sfx"), dict) and isinstance(c["sfx"].get(act), str)), None)
    if mapped == "swoosh!":
        return "swoosh"
    if mapped and not (mapped == "swoosh" and by_verb != "swoosh"):
        return known(mapped, e or {})
    snd = by_verb or ("@material" if mapped else None)
    return material(e or {}) if snd == "@material" else snd


def own_acts(e: dict) -> list[tuple[float, str]]:
    """(time, sound) of the acts a drawing's can defines (its moving parts), each with its nature's sound"""
    can = e.get("can")
    names = {k for c in (can if isinstance(can, list) else [can]) if isinstance(c, dict) for k in (c.get("acts") or {})}
    out = []
    for a in e.get("acts") or []:
        if isinstance(a, dict) and _num(a.get("at")) and a.get("do") in names and (snd := nature_sound(a["do"], can, e)):
            out.append((float(a["at"]), snd))
    return out


# who wins a clash or a crowded minute: lower = keep. A whoosh goes first (it only says "something moved"), a hit stays
RANK = {"impact": 0, "drop": 1, "coins": 1, "error": 1, "ok": 1, "metal": 2, "wood": 2, "lock": 2, "scatter": 2, "glass": 3,
        "question": 3, "stack": 3, "pen": 3, "window": 4, "card": 4, "scroll": 4, "select": 4, "paper": 5, "swoosh": 9}


# every sound name a scene may ask for (= keys of make_beds.CARD_SFX, tests/test_sfx_audible.py holds the two together)
SOUNDS = frozenset(("pop", "whoosh", "ding", "pen", "pencil", "tick", "type", "click", "riser", "impact", "paper", "swoosh", "drop",
                    "scatter", "coins", "error", "ok", "toggle", "glitch", "roar", "window", "window_close", "card", "select", "scroll",
                    "question", "stack", "glass", "lock", "metal", "wood"))


class UnknownSound(Exception):
    """a drawing asks for a sound that does not exist: a wrong name in the plan stops the film. Not a ValueError: events()
    skips a malformed element, and the drawing would go out silent"""


def known(sound: str, e: dict) -> str:
    """a sound named in a drawing's own "sfx" map: "swoosh!" is a whoosh on purpose, an unknown name is said with the drawing"""
    sound = "swoosh" if sound == "swoosh!" else sound
    if sound not in SOUNDS:
        raise UnknownSound(f"drawing {e.get('id') or e.get('name') or '?'}: its \"sfx\" map names {sound!r}; known sounds: {', '.join(sorted(SOUNDS))}")
    return sound


# sfx_audible ROLE_SHARE_MAX / ROLES_FROM / TEXTURE (the gate): one family at most this share of a film with this many sounds
FAMILY_SHARE_MAX, FAMILY_FROM, TEXTURE = 0.3, 12, ("keytick",)
# the library role a drawn name is played as (make_beds.py: pen = _lib("pencil"), ding = "ok", thud = "drop", typing samples
# "keytick", whoosh = _lib("swoosh"); riser and roar are synthesised, no role): the gate counts roles, not names (2026-12-19:
# 'ok' and 'ding' were two families here and one at the gate). A name not listed plays as its own role
NAME_ROLE: dict[str, str | None] = {"ok": "ding", "pen": "pencil", "tick": "keytick", "type": "keytick", "whoosh": "swoosh",
                                    "riser": None, "roar": None}


def role_of(name: str) -> str | None:
    return NAME_ROLE.get(name, name)


def thin(scene_ev: list, put: list[tuple[float, str | None]], cap_per_min: float, total_s: float) -> list[tuple[float, str, float]]:
    """the drawn sounds that are played: (t, name, db) of scene_ev [(t, name, scene's first sound, db)], weightiest first
    (a scene's first sound, then RANK). Two limits: at most cap_per_min / 2 sounds in any 30 s around a sound (put_t, the
    sounds already put as (t, role): cut whooshes, beats, card sounds, count too), and at most cap_per_min * total_s / 60 in the whole
    film. The window alone let a 32 s short through with 13 sounds (2026-12-18: 24.1/min > the gate's 24, sfx_audible
    counts the whole film, a +-15 s window around a sound near the start misses the sounds at the end). Then no family
    (a drawn sound's name, a put sound's role) over FAMILY_SHARE_MAX of a film with >= FAMILY_FROM sounds: the weakest of
    the biggest family goes (2026-12-18: 4 'drop' of 13 = 31 %, sfx_audible ROLE_SHARE_MAX)"""
    put_t = [t for t, _ in put]
    budget = int(cap_per_min * max(total_s, 1.0) / 60) - len(put_t)
    kept: list[tuple[float, str, float]] = []
    for t, name, first, db in sorted(scene_ev, key=lambda e: (-1 if e[2] else RANK.get(e[1], 6), e[0])):
        if len(kept) >= budget:
            break
        near = sum(1 for k, _, _ in kept if abs(k - t) < 15) + sum(1 for x in put_t if abs(x - t) < 15)
        if near < cap_per_min / 2 and all(abs(k - t) >= 0.25 for k, _, _ in kept):
            kept.append((t, name, db))
    put_fam = [str(r).split(":")[0] for _, r in put if r and str(r).split(":")[0] not in TEXTURE]
    while True:
        fams = put_fam + [r for r in (role_of(n) for _, n, _ in kept) if r and r not in TEXTURE]
        if len(fams) < FAMILY_FROM:
            return kept
        top = max(sorted(set(fams)), key=fams.count)  # sorted: a tie goes the same way every run (hash order is random)
        mine = [k for k in kept if role_of(k[1]) == top]
        if fams.count(top) / len(fams) <= FAMILY_SHARE_MAX or not mine:
            return kept
        kept.remove(mine[-1])  # kept is weightiest first: the last of the family is its weakest


def material(e: dict) -> str:
    """the sound family of a drawn thing: its can's "sfx" entry for enter, else MATERIAL by its id / name, else a turn of
    MATERIAL_REST picked by the id (stable: the same thing sounds the same in every scene)"""
    can = e.get("can")
    for c in can if isinstance(can, list) else [can]:
        if isinstance(c, dict) and isinstance(c.get("sfx"), dict) and isinstance(c["sfx"].get("enter"), str):
            return known(c["sfx"]["enter"], e)
    name = " ".join(str(e.get(k, "")) for k in ("id", "name", "art")).lower()
    for pat, snd in MATERIAL:
        if re.search(rf"(?<![a-z])(?:{pat})", name):  # from a word's start: "tor" is no part of "monitor"
            return snd
    return MATERIAL_REST[sum(map(ord, name)) % len(MATERIAL_REST)]

# the situation picks the sound (Kamil 2026-12-14 "dopasowuj do danej sytuacji", NOTES_LOG 190): an element that comes in with
# money in its text rings coins; one marked bad buzzes an error, one marked ok confirms. Kinds that carry a value or a label
# only (a whole window or table keeps its paper sound)
MONEY = re.compile(r"(\d[\d\s.,]*\s?(zł|zl|pln|\$|usd|€|eur|dolar)|\$\s?\d|\b(koszt|cena|abonament|faktur|płac|zapłac|oszczęd)\w*)", re.IGNORECASE)
TIME = re.compile(r"\d\s*(s|sek|min|h|godz|dni|dzień|tyg|mies|lat|rok)\w*\b|\d:\d\d", re.IGNORECASE)
SITUATION_KINDS = {"stat", "big", "chip", "tag", "text", "say", "node", "check", "count"}


def situational(e: dict, snd: str) -> str:
    """the entering sound of an element by what it says or shows (MONEY, tone)"""
    if str(e.get("k")) not in SITUATION_KINDS:
        return snd
    tone = e.get("tone")
    if tone == "bad":
        return "error"
    if tone == "ok" and e.get("k") in ("check", "chip", "tag"):
        return "ok"
    words = " ".join(str(e.get(k)) for k in ("t", "text", "v", "value", "label", "n", "num", "unit", "pre", "post") if e.get(k) is not None)
    if MONEY.search(words):
        return "coins"
    if e.get("k") in ("big", "stat"):  # what the big value is decides its sound: not one thud for all 72 of a film
        if TIME.search(words): return "tick"
        if "%" in words or re.search(r"\d\s*(x|×|razy)\b", words, re.IGNORECASE): return "glass"
        if not re.search(r"\d", words): return "pop"  # a word, not a number: it appears, it does not land
    return snd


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
            out.append((at, situational(e, snd)))
    for a in e.get("acts") or []:
        if not isinstance(a, dict) or not _num(a.get("at")) or a.get("do") not in ACT_AT:
            continue
        frac, snd = ACT_AT[a["do"]]
        if a["do"] in ("enter", "exit") and e.get("k") == "prop":  # the thing's own material, not a whoosh
            snd = material(e)
        if a.get("sfx") in SOUNDS:  # the act says what it sounds like (a hammer on metal, a stamp on paper)
            snd = a["sfx"]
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
    if e.get("k") == "fan":  # each card turned over on its word (or dealt on its own "at") sounds like a card
        out += [(t, "card") for c in e.get("cards") or [] if isinstance(c, dict) for k in ("at", "flip_at") if (t := _f(c.get(k))) is not None]
    if e.get("k") == "quiz":  # an option picked clicks, the right answer rings
        out += [(m[0], "click") for m in e.get("pick") or [] if isinstance(m, list) and m and _num(m[0])]
        if isinstance(e.get("reveal"), dict) and _num(e["reveal"].get("at")): out.append((e["reveal"]["at"], "ok"))
    note = e.get("note")
    if isinstance(note, dict) and _num(note.get("at")): out.append((note["at"], "pop"))
    if e.get("k") == "code" and at is not None:  # typing while the lines are typed (cps letters per second), a tick per ~0.6 s
        letters = sum(len(x) for x in e.get("lines") or [] if isinstance(x, str))
        cps = _f(e.get("cps")) or 18.0
        span = letters / max(1.0, cps)
        out += [(at + 0.3 + k * 0.6, "type") for k in range(int(span / 0.6))]
    return out


SFX_DB_MIN = -24.0  # dB: an element's "el_sfx_db" goes no lower (quieter than this = leave the sound out with sfx_auto)


def gains(spec: dict) -> dict[float, float]:
    """{t: dB} for the sounds of elements with "el_sfx_db" (a number <= 0; not the plan's global "sfx_db". 2026-12-18:
    a switch came in on a speech pause and its sound sat 1.7 dB over the voice, sfx_audible). t rounded as events() rounds
    it, so the two line up; a time that another element without "el_sfx_db" also sounds on stays at full level (events() may
    have kept that element's sound in the MIN_GAP merge: never lower someone else's sound)"""
    by_t: dict[float, float] = {}
    for e in spec.get("els") or [] if isinstance(spec, dict) else []:
        if not isinstance(e, dict):
            continue
        db = min(0.0, max(SFX_DB_MIN, float(e["el_sfx_db"]))) if _num(e.get("el_sfx_db")) else 0.0
        try:
            ts = [round(t, 3) for t, _n in _el_events(e)]
        except (TypeError, ValueError):
            continue
        for t in ts:
            by_t[t] = max(by_t.get(t, db), db)
    return {t: db for t, db in by_t.items() if db < 0}


HITS = ("impact", "drop", "coins", "error", "ok")  # the only sounds sparse mode keeps after the scene's opening pop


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
