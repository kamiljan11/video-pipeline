#!/usr/bin/env python3
"""scene_map.py plan.json  -> drawing drawn from what is said, checked (Kamil 2026-12-04: "zeby on realnie sluchal i rysowal
do tego co mowil, a nie mial sztywne 2-3 sposoby rysowania").

The plan's "scene_map" file lists the thoughts of the film (a thought = the words of one idea, any length; not a GLOSSARY
"beat", which is 1-2 s with one picture change): the words of one thought, the shape of that thought and the scene
pieces that draw it. The editor writes it BEFORE the specs (transcript -> idea per thought -> pieces), this script holds the
specs to it:
  {"thoughts": [{"w": [first, last], "shape": "proof", "idea": "fake rulings marked one by one", "card": "<scene id>",
              "pieces": ["<piece id>", ...]}, ...]}      a thought with "card": null = the face alone (no drawing)
Checks (exit 1 on any):
  - shape is one of SHAPES and every piece kind fits it (README "Dobor typu ekranu do tresci zdania"; HELPERS fit any shape;
    in a contrast/compare thought any kind drawn twice fits: a pair of the same thing is the comparison)
  - every piece of every mapped scene belongs to exactly one thought (nothing drawn that nobody said)
  - sync: a piece comes in within SYNC_EARLY..SYNC_LATE s of a word of its thought (card time = word time - card start)
  - no drawing ahead: a piece comes in at most AHEAD s before the first word of its thought (Kamil 2026-12-14);
    a board (the drawn card) starts at most AHEAD s before its first mention, the first word of its first thought (K133);
    `scene_map.py plan.json --on-word` moves early pieces onto their words in the specs file (run after gen, before the checks)
  - variety: at least MIN_KINDS main piece kinds per film, no two thoughts in a row with the same shape and main kind
  - every drawn thought names its "picture" (what the sentence makes you see) and "device" (object/comparison/metaphor/literal)
  - a drawn thought about a thing the speaker saw or read (SOURCE_CUES: "widziałem", "post", "artykuł", "zrzut"...) shows the
    REAL screen: "source" = the screenshot file one of its panel/post pieces shows, or "source": null + "source_why" (Kamil
    2026-12-05, KFC clone: "to jest realny screen od autora ... powinieneś wskazać ekran, bo to źródło"; NOTES_LOG 104)
  - a drawn thought stating a fact (FACT_CUES: "100 razy", "30%", "badanie", "raport") shows its source screen zoomed ("crop")
    or marked (ring/tag/arrow/stamp), or "source": null + "source_why" (Kamil K29: "pokazac nagranie ekranu ... i podkreslic zoomwac fakty")
  - a drawn thought whose words go back (BACK_CUES: "z powrotem", "od nowa", "w kółko") draws a flow "back" arrow, or
    "back_why" (Kamil K39, NOTES_LOG 116: "powinna być strzałka, która jest rysowana")
  - a thought (drawn or face) naming a product of style/names.json shows its official logo file (plan "logos": {name: file}) on
    one of its pieces, or "logo_why" (Kamil K11, NOTES_LOG 84: "nazwę własną obsydian ... logo wstawić")
Prints the metrics: thoughts, distinct ideas, sync %, template drawings % (main piece a chart/diagram template that draws
any sentence: bars, stat, chip...; lower = drawn from the story), devices, main kinds, face-only thoughts.
"""
from __future__ import annotations

import itertools
import json
import os
import re
import sys
from pathlib import Path

import data_research  # next to this script: numbers a thought calls for, researched and shown with their sources
import own_screen  # next to this script: his own tool is shown as the real, recorded screen

# thought shape -> main piece kinds that draw it (gfx/scene_lib.mjs kinds)
SHAPES = {
    "title": {"head", "text", "say", "big"},
    "quantity": {"big", "stat", "grid", "bars"},
    "sequence": {"flow", "steps", "timeline"},
    "relation": {"node", "you", "line"},
    "list": {"steps", "chip", "check", "toggle", "flow", "fan"},  # fan: numbered option cards (NOTES_LOG 105)
    "compare": {"bars", "table", "quiz"},
    "time": {"timeline", "steps"},
    "choice": {"quiz", "toggle"},
    # phone: a drawn phone with real screenshots of his app (gfx/scene_lib.mjs PHONE, NOTES_LOG 212): the app is the thing
    "thing": {"form", "panel", "post", "win", "file", "code", "chat", "term", "table", "yt", "phone"},
    "proof": {"panel", "quote", "file", "post", "chat", "table", "code", "stat", "yt", "phone"},
    "contrast": {"chip", "bars", "text", "check", "say", "big"},
}
# chart/diagram templates: they draw ANY sentence of a shape; the rest draw a thing from the story (a filing, a chat, a quote)
TEMPLATE_KINDS = {"bars", "stat", "grid", "chip", "head", "text", "say", "big", "steps", "flow", "timeline", "node", "toggle", "quiz"}
DEVICES = {"object", "comparison", "metaphor", "literal"}  # how the picture comes from the sentence (the editor's "picture" line)
PAIR_SHAPES = {"contrast", "compare"}  # two pieces of one kind, side by side, draw these whatever the kind
HELPERS = {"stamp", "ring", "tag", "line", "check", "cursor", "arrow"}  # mark another piece, fit any shape
ANY_SHAPE = {"prop"}  # a metaphor object (gfx/prop_lib.mjs) draws whatever the sentence pictures: its "picture" line decides
SYNC_EARLY, SYNC_LATE = 0.6, 1.2  # s before / after a word of the thought
# no drawing ahead (Kamil 2026-12-14 "nie rysowac do przodu tylko wtedy maja elementy wchodzic jak jest na to moment bo o tym
# mowie"; long koszt AI: 36 of 144 pieces came in before their thought, a table 15.8 s early): a piece comes in at most
# AHEAD s before the first word of its own thought; on_word() moves an early one to ON_WORD_LEAD s before that word
AHEAD, ON_WORD_LEAD = 1.0, 0.3
# timed lists whose rows start with the second they show on screen (grid fill, flow lit / fail / packet, timeline head,
# table state / set_cell, read-along, big "set", code "mark")
TIMED_ROWS = frozenset({"set", "mark", "fill", "lit", "fail", "packet", "head", "show", "state", "set_cell", "read_along"})


def _words(text: str) -> list[str]:
    """the words of a text of 4+ letters, lower case, Polish letters folded"""
    fold = str.maketrans("ąćęłńóśźż", "acelnoszz")
    return [w for w in (x.translate(fold) for x in re.findall(r"[a-ząćęłńóśźż]{4,}", text.lower())) if w not in VALUE_STOP]


def same_word(a: str, b: str) -> bool:
    """one word in two forms: a common start of >= 4 letters and >= half the shorter word (stawki ~ stawek,
    przypominania ~ przypomnienia; przypominania != przynajmniej, which share only "przy")"""
    n = len(os.path.commonprefix([a, b]))
    return n >= max(4, min(len(a), len(b)) / 2)


VALUE_STOP = frozenset({"jest", "sobie", "tego", "tylko", "albo", "przez", "jako", "kiedy", "który", "ktory", "jeszcze", "bardzo"})


def _values(text: str) -> list[str]:
    """what a value says: its words (_words) and its numbers ("50 h" -> "50", "1 200 zł" -> "1200")"""
    return _words(text) + [n.replace(" ", "") for n in re.findall(r"\d+(?: \d{3})*", text)]


def _same_value(a: str, b: str) -> bool:
    return a == b if a.isdigit() or b.isdigit() else same_word(a, b)


def shown_values(e: dict) -> list[tuple[float, str]]:
    """(card second, text) of every value a piece puts on screen: its timed rows with text, a stat's or a big's own "value"
    at its entrance and a count's target number when the count starts (2026-12-14: a counter stood on screen 2.3 s before
    its number was said)"""
    out = [(float(r[0]), r[1]) for key in TIMED_ROWS for r in e.get(key) or []
           if isinstance(r, list) and len(r) >= 2 and isinstance(r[0], (int, float)) and isinstance(r[1], str)]
    at = e.get("at")
    if isinstance(at, (int, float)) and isinstance(e.get("value"), str):
        out.append((float(at), e["value"]))
    c = e.get("count")
    if isinstance(c, dict) and isinstance(c.get("to"), (int, float)):
        to = c["to"]  # plain digits, never 1.2e+06 (:g), so a million still meets its spoken number
        out.append((float(c.get("at", at if isinstance(at, (int, float)) else 0.0)), str(int(to)) if float(to).is_integer() else str(to)))
    return out


def value_lead_problems(tag: str, pid: str, e: dict, said: list[tuple[float, str]]) -> list[str]:
    """a value a piece writes on screen (shown_values: timed rows, a stat's value, a count's target) comes in at most
    SYNC_EARLY s before the first word of its thought that says it (Kamil 2026-12-14 "nie rysowac do przodu tylko wtedy maja
    elementy wchodzic jak jest na to moment bo o tym mowie"; a value stood 1.4 s before its word). Words match in two forms (same_word), numbers exactly. said = (card second, word) of the thought.
    A value no word of the thought says is not judged here (marker_problems)"""
    out = []
    for t0, text in shown_values(e):
        vals = _values(text)
        hits = [t for t, w in said if any(_same_value(v, x) for v in vals for x in _values(w))]
        if hits and t0 < min(hits) - SYNC_EARLY:
            out.append(f"{tag}: piece {pid!r} shows {text!r} at {t0:.2f} s, {min(hits) - t0:.1f} s before he says it "
                       f"({min(hits):.2f} s): a value comes in at most {SYNC_EARLY:g} s before its word (merge the card with "
                       f"the next or drop the value, never draw it ahead)")
    return out


def change_times(e: dict) -> list[float]:
    """every second a piece changes what it shows (orch-long-empty-boards 2026-12-06: a piece in with the card meets its
    thought when it changes on its word): its entrance, its timed rows, any "<x>_at" and the "at" of its parts (acts,
    items, steps, segments, rows). A pulse only stresses what is already there, so "pulse_at" is not a change"""
    out: list[float] = []

    def walk(v) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, (int, float)) and not isinstance(x, bool) and (k == "at" or (k.endswith("_at") and k != "pulse_at")):
                    out.append(float(x))
                elif k in TIMED_ROWS and isinstance(x, list):
                    out.extend(float(r[0]) for r in x if isinstance(r, list) and r and isinstance(r[0], (int, float)))
                elif isinstance(x, (dict, list)) and k != "pulse_at":
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(e)
    return out

MIN_KINDS = 4
# words of a thing seen or read: its card is the real screenshot, not a redrawn replica (NOTES_LOG 104)
SOURCE_CUES = re.compile(r"\b(widzia\w*|zobaczy\w*|przeczyta\w*|napisa[łl]\w*|wpis\w*|post\w*|tweet\w*|artyku\w*|zrzut\w*|screen\w*)",
                         re.IGNORECASE)
SOURCE_KINDS = {"panel", "post"}


def word_times(cw: dict) -> list[float]:
    return [w["offsets"]["from"] / 1000 for w in cw["transcription"]]


def word_texts(cw: dict) -> list[str]:
    return [w["text"] for w in cw["transcription"]]


# a "source_why" that names an outside work (a paper, a post, an article, a report, a repo or issue): that source exists, so it
# is shown, never excused (Kamil 2026-12-06: "jak jest jakis research albo cos co wymaga pokazania ekranu nagranego ... np na
# github ... czy nagrywasz ekran i pokazujesz? ... to tez musi byc bramka"; the long excused Lemkin's posts, a Princeton
# arXiv paper and a UK institute study as "no screenshot exists in the work dir")
OUTSIDE_WHY = re.compile(r"arxiv|https?://|\b(?:a|the|his|its|their|\w+'s) (?:\w+ )?(?:paper|study|report|article)\b|\binstitute\b|"
                         r"\bposts? on x\b|\btweets?\b|\bgithub\b|\bissues?\b|\brepo\b|\bfortune\b|\bdocs? page\b", re.IGNORECASE)
# ("no study behind it" is an imagined case: an article of a named work, "a Princeton paper", "the institute's study", is a source)


# words telling the viewer to do something on a screen (write a comment, type in the chat, click, subscribe): the thought
# shows that screen being used, a comment box written into, not a drawing (Kamil 2026-12-06 "mowisz napisz w komentarzu to
# przeciez mozna bylo zrobic taki jak by niby nagranie z yt")
# (the imperative only: "napisz / zostaw komentarz", "kliknij", "subskrybuj"; a story about a comment someone left is not an
# action asked of the viewer, pg-review r2 2026-12-06)
UI_CUES = re.compile(r"\b(?:napisz|wpisz|zostaw)(?:cie)? (?:\w+ ){0,3}(?:w |pod )?(?:komentarz\w*|czac\w*|okienk\w*|okn\w*)|"
                     r"\bkliknij(?:cie)?\b|\b(?:za)?subskrybuj(?:cie)?\b", re.IGNORECASE)
UI_KINDS = {"post", "chat", "form", "term", "code", "win", "yt"}


# comments under the film (Kamil 2026-12-14, 20:41 of the koszt AI long, NOTES_LOG 211: "te komentarze ... mogles zasymulowac
# wyglad youtuba pod filmem czyli ze jest filmik ... przewija sie ekran na dol i sa komentarze ... to moze byc inna bramka
# bo czasami mowie o tych komentarzach"): the thought shows the watch page (scene piece "yt": the film on top, the page
# scrolls down to the comments), not drawn slips of paper. A comment on someone else's post or repo is that post, not YouTube
YT_CUES = re.compile(r"\b(?:w|pod|do|z|na|wasz\w*|twoi\w*|swoi\w*) komentarz(?:u|ach|e|y|em|ami)?\b(?! (?:na|w|pod) (?:linkedin\w*|github\w*|x\b|reddit\w*|facebook\w*))|"
                     r"\bkomentarz\w* pod (?:tym |moim |naszym |każdym )?(?:film\w*|odcink\w*|materiał\w*|wideo)", re.IGNORECASE)


def yt_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """the words speak of the comments under the film and the thought is drawn: one of its pieces is the YouTube page"""
    if not (cue := YT_CUES.search(said)):
        return None
    pieces = [els[p] for p in b.get("pieces", []) if p in els]
    if not pieces or any(e.get("k") == "yt" for e in pieces):
        return None
    return (f"{tag}: the words speak of the comments under the film ({cue.group(0)!r}): show the YouTube page (piece \"yt\": the film "
            f"on top, the page scrolls down to the comments, the comment typed), not a drawing of {'/'.join(sorted({str(e.get('k')) for e in pieces}))}")


# "at the same time" (Kamil 2026-12-14, 15:57 of the koszt AI long, NOTES_LOG 206: "mowisz rownolegle ale nie rozumiesz slowa
# rownolegle bo rownolegle znaczy ze te autka sie razem ruszaja w tym samym czasie na tej samej plaszczyznie"; the two carts
# rolled one after the other, 2.3 s apart): when the words say things happen together, two of the thought's moves start
# together (within TOGETHER_S): two acts of a drawing, two pieces coming in, two rows changing
TOGETHER_CUES = re.compile(r"\brównoleg\w+|\bjednocześnie\b|\bnaraz\b|\bw tym samym (?:czasie|momencie)\b|\bw tej samej chwili\b", re.IGNORECASE)
TOGETHER_S = 0.12


def together_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """the words say "at the same time": two moves of the thought's pieces start in the same moment"""
    if not (cue := TOGETHER_CUES.search(said)):
        return None
    pieces = [els[p] for p in b.get("pieces", []) if p in els]
    if not pieces:
        return None
    # each piece's entrance once (a prop's "enter" act is that entrance), then what it does after
    ts = sorted(t for e in pieces for t in [float(e.get("at") or 0.0), *later_changes(e)])
    if any(y - x <= TOGETHER_S for x, y in itertools.pairwise(ts)):
        return None
    gap = min((y - x for x, y in itertools.pairwise(ts)), default=None)
    return (f"{tag}: the words say things happen together ({cue.group(0)!r}) and nothing in the picture starts together "
            f"({'its moves are ' + format(gap, '.1f') + ' s apart at the closest' if gap is not None else 'one move only'}): start two of "
            f"them in the same moment (two acts with one \"at\"), side by side")


def ui_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """the words ask for an action on a screen: one of the thought's pieces is that screen (a post / chat / form / terminal /
    window), or a screenshot of it (a panel or post "img")"""
    if not (cue := UI_CUES.search(said)):
        return None
    pieces = [els[p] for p in b.get("pieces", []) if p in els]
    if any(e.get("k") in UI_KINDS or (e.get("k") in SOURCE_KINDS and e.get("img")) for e in pieces):
        return None
    return (f"{tag}: the words ask for an action on a screen ({cue.group(0)!r}): show that screen being used (a comment written "
            f"into a post, a message typed in a chat, a click in a window: {'/'.join(sorted(UI_KINDS))} or a screenshot panel)")


def outside_problem(tag: str, b: dict) -> str | None:
    """a thought excused from its screen by a reason that itself names an outside source: capture that source"""
    why = b.get("source_why")
    if b.get("source") is not None or not isinstance(why, str) or not (m := OUTSIDE_WHY.search(why)):
        return None
    return (f"{tag}: \"source_why\" names an outside source ({m.group(0)!r}): it exists, so show it: capture the page "
            f"(gfx/webshot.mjs: url + find, crop away what must not show) into a panel/post piece with \"source\" = that file")


def source_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """a thought about a thing seen/read: the real screenshot on one of its panel/post pieces, or a stated reason why not"""
    cue = SOURCE_CUES.search(said)
    if not cue:
        return None
    src = b.get("source")
    if src is None and isinstance(b.get("source_why"), str) and b["source_why"].strip():
        return None
    shown = [str(els[p].get("img") or els[p].get("src") or "") for p in b.get("pieces", []) if p in els and els[p].get("k") in SOURCE_KINDS]
    if isinstance(src, str) and src and any(src in x for x in shown):
        return None
    return (f"{tag}: the words say a thing seen or read ({cue.group(0)!r}): \"source\" = the real screenshot shown by one of its "
            f"{'/'.join(sorted(SOURCE_KINDS))} pieces, or \"source\": null + \"source_why\" (no real screen exists, a redraw is meant)")


# a fact (a number with its unit, a study, a report): its real source screen, zoomed or marked on the fact (Kamil K29, readiness_kamil.json)
FACT_CUES = re.compile(r"\d+\s*(razy|procent\w*|%|x\b|tys\w*|mln|milion\w*|miliard\w*)|\b(badani\w*|raport\w*|według\s+(?:badań|badania|raportu|danych|statystyk\w*|naukowc\w*|GUS\w*)|statystyk\w*|naukowc\w*)",
                       re.IGNORECASE)
MARKS = {"ring", "tag", "arrow", "stamp"}  # helper pieces that point at the fact on the screenshot
# a way back (a step returns, a loop, start again): drawn as a flow "back" arrow, not only said (Kamil K39, NOTES_LOG 116)
BACK_CUES = re.compile(r"\b(wraca\w*|z powrotem|cofa\w*|cofn\w*|od nowa|od początku|w kółko|pętl\w*|zawraca\w*|zawróci\w*)",
                       re.IGNORECASE)


NAMES_FILE = Path(__file__).resolve().parent / "style" / "names.json"
LOGO_KEYS = ("img", "src", "icon", "logo")  # piece fields that can show a logo file


def name_cues(path: Path = NAMES_FILE) -> dict[str, re.Pattern]:
    return {k: re.compile(r"\b(" + v["say"] + r")", re.IGNORECASE) for k, v in json.loads(path.read_text())["names"].items()}


LOGO_STORE = Path(__file__).resolve().parent / "style" / "logos"  # official logo files kept between films: <name>.svg|png
NO_FILE = re.compile(r"\bno\b[^.;]{0,30}\blogo\b[^.;]{0,12}\bfile|\bwithout a brand\b", re.IGNORECASE)


def stored_logo(name: str) -> Path | None:
    return next((f for f in sorted(LOGO_STORE.glob(f"{name}.*")) if f.suffix in (".svg", ".png")), None)


def logo_problem(tag: str, b: dict, els: dict, said: str, logos: dict, cues: dict[str, re.Pattern]) -> str | None:
    """a named product said: one of the thought's pieces shows its official logo file (plan "logos"[name]), or a "logo_why"
    reason; a missing file is no reason when style/logos holds it (K137, Kamil 2026-12-07 "miales w shorcie realnie logo
    uzywales": a long drew YouTube unbranded for want of a file while a short of the same film showed its logo)"""
    why = b.get("logo_why")
    if isinstance(why, str) and why.strip():
        if NO_FILE.search(why):
            for name, rx in cues.items():
                if (cue := rx.search(said)) and (f := stored_logo(name)):
                    return (f"{tag}: the words name {name!r} ({cue.group(0)!r}) and \"logo_why\" blames a missing file, but "
                            f"{f.relative_to(LOGO_STORE.parent.parent)} is the official one: copy it to the work dir, list it in "
                            f"the plan's \"logos\" and show it on a piece at the word (K137)")
        return None
    for name, rx in cues.items():
        if not (cue := rx.search(said)):
            continue
        f = logos.get(name)
        # the thought's pieces, or another piece of its card: overlapping thoughts share one logo on screen (three
        # thoughts hear one name, the second one's piece shows it)
        shown = [str(e.get(k) or "") for e in els.values() for k in LOGO_KEYS]
        if isinstance(f, str) and f and any(f in x for x in shown):
            continue
        return (f"{tag}: the words name {name!r} ({cue.group(0)!r}): show its official logo at the word (plan \"logos\": "
                f"{{\"{name}\": \"<file in the work dir>\"}} on a piece's img/src/icon), or \"logo_why\" (Kamil K11, NOTES_LOG 84)")
    return None


def fact_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """a fact said over a drawing: the source screenshot (panel/post with "source") and on it a zoom ("crop") or a mark piece"""
    cue = FACT_CUES.search(said)
    if not cue or (b.get("source") is None and isinstance(b.get("source_why"), str) and b["source_why"].strip()):
        return None
    if isinstance(b.get("data"), str):  # researched numbers written with their sources (data_research.thought_problem checks them)
        return None
    pieces = [els[p] for p in b.get("pieces", []) if p in els]
    src = b.get("source")
    shot = [e for e in pieces if e.get("k") in SOURCE_KINDS and isinstance(src, str) and src and src in str(e.get("img") or e.get("src") or "")]
    if shot and (any(isinstance(e.get("crop"), list) for e in shot) or any(e.get("k") in MARKS for e in pieces)):
        return None
    return (f"{tag}: the words state a fact ({cue.group(0)!r}): show its source screen (\"source\" on a "
            f"{'/'.join(sorted(SOURCE_KINDS))} piece) zoomed (\"crop\") or marked ({', '.join(sorted(MARKS))}) on the fact, "
            f"or \"source\": null + \"source_why\" (no source exists: say so)")


def back_problem(tag: str, b: dict, els: dict, said: str) -> str | None:
    """a way back said over a drawing: one of its flow pieces draws the "back" arrow"""
    cue = BACK_CUES.search(said)
    if not cue or (isinstance(b.get("back_why"), str) and b["back_why"].strip()):
        return None
    if any(els[p].get("k") == "flow" and els[p].get("back") for p in b.get("pieces", []) if p in els):
        return None
    return (f"{tag}: the words go back ({cue.group(0)!r}): draw it as a flow with \"back\" (the arrow from the step back to "
            f"where it returns), or \"back_why\" (the words do not mean a way back here)")


def card_second(under: list[float], s: float, step: float = 0.5) -> float | None:
    """card second at which source second `s` is said; under[i] = source second on screen at card second i*step
    (film_clock / gfx_events.source_under). A card over several keeps skips the words cut between them: those return None"""
    for i, a in enumerate(under):
        nxt = under[i + 1] if i + 1 < len(under) else None
        if nxt is not None and abs(nxt - a - step) < 0.02:  # one keep runs from this sample to the next
            if a <= s < nxt: return round(i * step + (s - a), 3)
            continue
        # a cut between the samples (or the last one): the word just before the next sample is timed back from it, the word
        # just after this one forward from it; a word in neither was cut out
        if nxt is not None and nxt - step <= s < nxt: return round((i + 1) * step - (nxt - s), 3)
        if a <= s < a + step: return round(i * step + (s - a), 3)
    return None


def problems(smap: dict, specs: list[dict], plan: dict, times: list[float],
             words: list[str] | None = None, under: dict[str, list[float]] | None = None,
             research: dict[str, dict] | None = None) -> tuple[list[str], dict]:
    """under: card id -> film-to-source clock of the last cut (build_edl); without it a card is timed in source seconds.
    research: the work folder's data research items (data_research.load): numbers a thought's words call for"""
    out: list[str] = []
    by_id = {s["id"]: s for s in specs}
    start = {}  # card id -> source second of its first frame (word + lead, as build_edl times it)
    lead = plan.get("gfx_lead", 0.0)
    for g in plan.get("gfx", []):
        if isinstance(g.get("word"), int) and g["id"] in by_id:
            if not 0 <= g["word"] < len(times):
                out.append(f"plan gfx {g['id']!r}: word {g['word']} is not in the transcript ({len(times)} words)"); continue
            start[g["id"]] = times[g["word"]] + g.get("lead", lead)
    owner: dict[tuple[str, str], int] = {}
    demos = own_screen.demos_of(plan)  # his own tools recorded as demo source windows
    cues = name_cues() if words is not None else {}
    raw_logos = plan.get("logos")
    logos: dict = raw_logos if isinstance(raw_logos, dict) else {}
    synced = timed = ahead = 0
    mains: list[str] = []
    thoughts = smap.get("thoughts", [])
    for n, b in enumerate(thoughts):
        tag = f"thought {n} (w {b.get('w')})"
        w = b.get("w")
        if not (isinstance(w, list) and len(w) == 2 and all(isinstance(i, int) for i in w) and 0 <= w[0] <= w[1] < len(times)):
            out.append(f"{tag}: \"w\" = [first word, last word] of the transcript"); mains.append(""); continue
        card = b.get("card")
        by_card = {e.get("id"): e for e in by_id[card].get("els", []) if e.get("id")} if card in by_id else {}
        if words is not None and (lp := logo_problem(tag, b, by_card, "".join(words[w[0]:w[1] + 1]), logos, cues)):
            out.append(lp)
        if card is None:  # said to the camera: words that call for data still need it on a screen (or "data_why")
            if words is not None and b.get("data") is None and (dp := data_research.thought_problem(tag, b, {}, "".join(words[w[0]:w[1] + 1]), {})):
                out.append(dp)
            if b.get("data") is not None:  # a research id with no scene to write it: the number would never be shown
                out.append(f"{tag}: \"data\" {b['data']!r} on a thought said to the camera: no piece writes it "
                           "(give the thought a card that shows the numbers, or \"data\": null with \"data_why\")")
            if words is not None and (op := own_screen.thought_problem(tag, b, {}, "".join(words[w[0]:w[1] + 1]), demos)):
                out.append(op)
            mains.append("face"); continue
        if b.get("shape") not in SHAPES:
            out.append(f"{tag}: \"shape\" = one of {', '.join(SHAPES)}, got {b.get('shape')!r}"); mains.append(""); continue
        if not (isinstance(b.get("picture"), str) and b["picture"].strip()) or b.get("device") not in DEVICES:
            out.append(f"{tag}: \"picture\" = the picture this sentence makes (from its meaning, not a menu of modes) and "
                       f"\"device\" = one of {', '.join(sorted(DEVICES))}")
        if card not in by_id or card not in start:
            out.append(f"{tag}: card {card!r} is not a scene the plan places on a word"); mains.append(""); continue
        els = {e.get("id"): e for e in by_id[card].get("els", []) if e.get("id")}
        if words is not None and (sp := source_problem(tag, b, els, "".join(words[w[0]:w[1] + 1]))):
            out.append(sp)
        if op := outside_problem(tag, b):
            out.append(op)
        if words is not None:
            said = "".join(words[w[0]:w[1] + 1])
            out += [p for p in (fact_problem(tag, b, els, said), back_problem(tag, b, els, said), ui_problem(tag, b, els, said), yt_problem(tag, b, els, said),
                                    together_problem(tag, b, els, said), data_research.thought_problem(tag, b, els, said, research or {}),
                                    own_screen.thought_problem(tag, b, els, said, demos)) if p]
        main = ""
        # a pair of the same thing side by side (two quotes, two forms) draws any contrast/compare: the thought decides, not a menu
        kinds = [els[p].get("k") for p in b.get("pieces", []) if p in els]
        pairs = {k for k in kinds if kinds.count(k) >= 2} if b["shape"] in PAIR_SHAPES else set()
        for pid in b.get("pieces", []):
            e = els.get(pid)
            if e is None:
                out.append(f"{tag}: piece {pid!r} is not in scene {card!r}"); continue
            if (card, pid) in owner:
                out.append(f"{tag}: piece {pid!r} of {card!r} is already drawn by thought {owner[(card, pid)]}"); continue
            owner[(card, pid)] = n
            k = e.get("k")
            if k not in HELPERS:
                if k not in SHAPES[b["shape"]] and k not in pairs and k not in ANY_SHAPE:
                    out.append(f"{tag}: a {k!r} does not draw a {b['shape']!r} thought (use {', '.join(sorted(SHAPES[b['shape']]))})")
                main = main or k
            if isinstance(e.get("at"), (int, float)):
                timed += 1
                if under and card in under:  # film seconds: a card spanning keeps (card_clock) loses the cut words' time
                    said = [t for i in range(w[0], w[1] + 1) if (t := card_second(under[card], times[i])) is not None]
                else:
                    said = [times[i] - start[card] for i in range(w[0], w[1] + 1)]
                # a piece in with the card that changes on its word (K107: the big word in as a question, "set" to the answer)
                # lands when it changes: its entrance, each "set", its verb, an act, an item or a mark is a moment it can meet its thought
                lands = change_times(e)
                if words is not None:
                    pairs = [(card_second(under[card], times[i]) if under and card in under else times[i] - start[card], words[i])
                             for i in range(w[0], w[1] + 1)]
                    out += value_lead_problems(tag, pid, e, [(t, x) for t, x in pairs if t is not None])
                if said and e["at"] < min(said) - AHEAD:
                    ahead += 1
                    out.append(f"{tag}: piece {pid!r} comes in at {e['at']:.2f} s, {min(said) - e['at']:.1f} s before the first word of its "
                               f"thought ({min(said):.2f} s): bring it in on its word (at most {AHEAD:g} s before; scene_map.py --on-word "
                               f"moves it) or map it to the thought whose words it first draws; a board bare until then is framed by "
                               f"\"cam\": \"grow\" or starts later")
                if any(-SYNC_LATE <= s - t <= SYNC_EARLY for s in said for t in lands):
                    synced += 1
                else:
                    out.append(f"{tag}: piece {pid!r} comes in at {e['at']:.2f} s and changes at no word of its thought (said "
                               f"{e['at'] - SYNC_LATE:.2f} to {e['at'] + SYNC_EARLY:.2f} s of the card; a piece lands or changes up to {SYNC_EARLY:g} s before its word or {SYNC_LATE:g} s after)")
        mains.append(main)
    out += board_problems(thoughts, start, times, under)
    for card in {b.get("card") for b in thoughts if b.get("card")}:
        for e in by_id.get(card, {}).get("els", []):
            if (card, e.get("id")) not in owner:
                out.append(f"{card}: piece {e.get('id')!r} ({e.get('k')}) belongs to no thought: map it to the words it draws or drop it")
    for n in range(1, len(thoughts)):
        a, b = thoughts[n - 1], thoughts[n]
        if a.get("card") and b.get("card") and mains[n] and (a.get("shape"), mains[n - 1]) == (b.get("shape"), mains[n]):
            out.append(f"thought {n}: same shape {b.get('shape')!r} and piece {mains[n]!r} as the thought before: draw this thought another way")
    kinds = {m for m in mains if m and m != "face"}
    if len(kinds) < MIN_KINDS:
        out.append(f"only {len(kinds)} main piece kinds ({', '.join(sorted(kinds))}), at least {MIN_KINDS}: the drawing repeats one trick")
    ideas = {(b.get("shape"), b.get("idea")) for b in thoughts if b.get("card")}
    drawn = [m for m in mains if m and m != "face"]
    metrics = {"template_pct": round(100 * sum(m in TEMPLATE_KINDS for m in drawn) / len(drawn), 1) if drawn else None,
               "devices": sorted({b.get("device") for b in thoughts if b.get("card") and b.get("device") in DEVICES}),
               "thoughts": len(thoughts), "ideas": len(ideas), "sync_pct": round(100 * synced / timed, 1) if timed else None, "ahead": ahead,
               "main_kinds": sorted(kinds), "face_thoughts": sum(1 for m in mains if m == "face")}
    return out, metrics


MARK_NEAR = 1.0  # K137: a marked word is said this close (s) to its marker
WRITE_CPS = 24  # gfx/scene_lib.mjs WRITE_CPS: letters written on a second


def _num(v, d: float) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d


def marks(e: dict) -> list[tuple[float, float, str]]:
    """(card second its writing starts, card second of its marker, marked text) of each marker a piece draws, timed as gfx/scene_lib.mjs draws it: a quote's / a post's
    *part* swept at max(sweep_at | at + entrance, at + entrance, the end of its writing); each value of a big text with "set"
    (bigSwap), marked once it is written on (the first one from at + 0.2)"""
    at = _num(e.get("at"), 0.0)
    cps = _num(e.get("cps"), WRITE_CPS)
    t: str = e["t"] if isinstance(e.get("t"), str) else ""
    writes = e.get("write") is not False
    if e.get("k") in ("quote", "post") and t:
        lead = 0.4 if e["k"] == "quote" else 0.5
        end = at + lead + (len(t.replace("*", "")) / cps if writes else 0.0)
        ha = max(_num(e.get("sweep_at"), at + lead), at + lead, end)
        return [(at + lead, ha, part) for part in re.findall(r"\*([^*]+)\*", t)]
    if e.get("k") == "big" and isinstance(e.get("set"), list) and e["set"]:
        vals: list[tuple[float, str]] = [(at + 0.2, t)] + [(_num(v[0], at), str(v[1])) for v in e["set"] if isinstance(v, list) and len(v) == 2]
        return [(t0, t0 + (len(raw) / cps if writes else 0.0), raw) for t0, raw in vals if raw.strip()]
    return []


def _stem(w: str) -> str:
    w = re.sub(r"[^\w]", "", w.lower())
    return w if w.isdigit() else w[:4]


def marker_problems(specs: list[dict], plan: dict, times: list[float], words: list[str], under: dict | None,
                    cues: dict[str, re.Pattern] | None = None) -> list[str]:
    """a marker only on words said within MARK_NEAR s (K137, Kamil 2026-12-07: "upewnij sie ze podkreslasz realnie
    to o czym mowie"): of each marked text (a quote's *part*, a big text's value) at least one
    word (3 letters or more, or a number; compared by its first 4 letters: Polish endings change) is said while it is
    written on or within MARK_NEAR s of it and of its marker, in the card's own seconds (the film clock of the cut when
    there is one)"""
    out = []
    start = {g["id"]: times[g["word"]] + g.get("lead", plan.get("gfx_lead", 0.0)) for g in plan.get("gfx", [])
             if isinstance(g.get("word"), int) and 0 <= g["word"] < len(times)}
    for sp in specs:
        card = sp.get("id")
        if sp.get("type") != "scene" or card not in start: continue
        ms = [(e.get("id"), w0, t, txt) for e in sp.get("els", []) if isinstance(e, dict) for w0, t, txt in marks(e)]
        if not ms: continue
        if under and card in under:
            lo, hi = min(under[card]) - 2, max(under[card]) + 2
            said = [(c, words[i]) for i in range(len(times)) if lo <= times[i] <= hi and (c := card_second(under[card], times[i])) is not None]
        else:
            said = [(times[i] - start[card], words[i]) for i in range(len(times))]
        for pid, w0, t, txt in ms:
            want = {_stem(w) for w in re.findall(r"\w+", txt) if len(w) >= 3 or w.isdigit()}
            if not want: continue
            near = [w for c, w in said if min(w0, t) - MARK_NEAR <= c <= t + MARK_NEAR]
            heard = " ".join(near)
            named = any(rx.search(txt) and rx.search(heard) for rx in (cues or {}).values())  # "Obsidian" said "obsydianę"
            if not named and not want & {_stem(w) for w in near}:
                out.append(f"card {card!r}: piece {pid!r} marks \"{txt[:40]}\" at {t:.2f} s, none of its words said from {min(w0, t) - MARK_NEAR:.2f} to {t + MARK_NEAR:.2f} s "
                           f"(said: \"{' '.join(w.strip() for w in near)[:60]}\"): mark the words he says when he says them (K137)")
    return out


def board_problems(thoughts: list[dict], start: dict, times: list[float], under: dict | None) -> list[str]:
    """a board starts at its first mention (K133, Kamil 2026-12-07: "te tablice zostawiasz ją wczesniej a nawet
    nie byl na to czas zeby to wspomniec"): a drawn card's first frame comes at most AHEAD s before
    the first word of the earliest thought it draws. A card in earlier stands bare (the empty-board gate, scene_check
    EMPTY) or gets its pieces pulled ahead of their words (the AHEAD rule above): measured from the mention, both hold"""
    first: dict[str, float] = {}
    for b in thoughts:
        card, w = b.get("card"), b.get("w")
        if not card or card not in start or not (isinstance(w, list) and len(w) == 2 and all(isinstance(i, int) for i in w)
                                                    and 0 <= w[0] <= w[1] < len(times)):
            continue
        said = said_at(b, card, times, start, under)
        if said: first[card] = min(first.get(card, said[0]), *said)
    return [f"card {c!r}: the board is up {t:.1f} s before its first mention (the first word of its first thought, at most "
            f"{AHEAD:g} s): start the card on that word (plan gfx \"word\")" for c, t in sorted(first.items()) if t > AHEAD]


def film_clock(d: Path, plan: dict, specs: list[dict], times: list[float]) -> tuple[dict[str, list[float]] | None, Path]:
    """the film-to-source clock of each drawn card, from the cut itself (<edl>: segments + the card's "at") and the card's
    CURRENT length, so a card lengthened after the cut still has a clock to its end (pg-review session data-1). None: no cut
    yet. ValueError: no readable cut, or a cut from other keeps than the plan's (stale: run build_edl). scene_map.py and
    film_check.py both time pieces on it"""
    import gfx_events
    edl_p = d / plan.get("edl_out", "edl.json")
    if not edl_p.exists(): return None, edl_p
    try: edl = json.loads(edl_p.read_text()); segs, ovs = edl["segments"], edl.get("overlays", [])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"cannot read {edl_p} ({e}): run build_edl again") from e
    keeps = plan.get("keeps") or []
    try:
        if keeps and segs:  # every keep has a piece of the cut and every piece sits in a keep, or the cut is from other keeps
            # a keep is [w0, w1] or [w0, w1, {"t0", "t1"}] (build_edl.py): an explicit edge is where the cut is (pg-review fix data-1)
            span = [((k[2] if len(k) > 2 else {}).get("t0", times[k[0]]) - 1.0,
                     (k[2] if len(k) > 2 else {}).get("t1", times[k[1] + 1] if k[1] + 1 < len(times) else times[k[1]] + 2.0) + 0.5)
                    for k in keeps]
            hit = lambda g, k: min(g["out"], k[1]) > max(g["in"], k[0])
            if any(not any(hit(g, k) for g in segs) for k in span) or any(not any(hit(g, k) for k in span) for g in segs):
                raise ValueError(f"{edl_p.name} was cut from other keeps than plan.json: run build_edl again")
        dur = {s["id"]: s.get("dur") for s in specs if s.get("type") == "scene"}
        return {o["id"]: gfx_events.source_under(segs, o["at"], float(dur[o["id"]] or o.get("dur", 0)))
                for o in ovs if o.get("id") in dur and isinstance(o.get("at"), (int, float))}, edl_p
    except (IndexError, KeyError, TypeError, AttributeError) as e:  # keeps past the words, a segment without in/out (pg-review fix code-1)
        raise ValueError(f"{edl_p.name} does not fit plan.json ({type(e).__name__}: {e}): run build_edl again") from e


def said_at(b: dict, card: str, times: list[float], start: dict, under: dict | None) -> list[float]:
    """card seconds at which the words of thought b are said (film clock when the cut exists, else source seconds)"""
    w = b["w"]
    if under and card in under: return [t for i in range(w[0], w[1] + 1) if (t := card_second(under[card], times[i])) is not None]
    return [times[i] - start[card] for i in range(w[0], w[1] + 1)] if card in start else []


def later_changes(e: dict) -> list[float]:
    """the seconds a piece does something after it came in: its changes without the entrance and its "enter" act"""
    enter = {e.get("at")} | {a.get("at") for a in e.get("acts") or [] if isinstance(a, dict) and a.get("do") == "enter"}
    return sorted(t for t in change_times(e) if t not in enter)


def with_piece(e: dict, old: float, new: float) -> None:
    """the parts of a piece that came in WITH it (a chat's first bubble, a list's first item: their "at" is the piece's old
    entrance) come in with it at its new one; left behind they are on before their piece (long koszt AI ch2_skala: the first
    bubble at 0.05 s of a chat moved to 4.41 s, read by scene_check as on screen from 0.05)"""
    def walk(v) -> None:
        if isinstance(v, dict):
            if isinstance(v.get("at"), (int, float)) and not isinstance(v["at"], bool) and v["at"] == old: v["at"] = new
            for x in v.values(): walk(x)
        elif isinstance(v, list):
            for x in v: walk(x)
    for x in e.values(): walk(x)


def on_word(smap: dict, specs: list[dict], plan: dict, times: list[float], under: dict | None = None) -> list[tuple]:
    """Move every piece that comes in more than AHEAD s before its thought to ON_WORD_LEAD s before the thought's first word
    (specs and smap changed in place; its "enter" act and the parts that came in with it move with it). A piece that already does something on the words of an
    earlier thought of the same card (a table filled row by row, mapped to the thought of its last row) belongs to that
    thought: it is mapped there first. A piece still changing before its thought is left: the gate names it. A card that
    got a late piece and names no camera is framed by "cam": "grow" with "grow_alone" (full frame or beside him), so the
    piece that waits alone fills the free area (scene_check EMPTY) and eases back to its place when the late one comes in on
    its word. Returns [(card, piece, old, new)]"""
    by_id = {s["id"]: s for s in specs}
    start = {g["id"]: times[g["word"]] + g.get("lead", plan.get("gfx_lead", 0.0)) for g in plan.get("gfx", [])
             if isinstance(g.get("word"), int) and 0 <= g["word"] < len(times)}
    ok = lambda b: (b.get("card") in by_id and isinstance(b.get("w"), list) and len(b["w"]) == 2
                    and all(isinstance(i, int) for i in b["w"]) and 0 <= b["w"][0] <= b["w"][1] < len(times))
    thoughts = [b for b in smap.get("thoughts", []) if ok(b)]
    said = {id(b): said_at(b, b["card"], times, start, under) for b in thoughts}
    moved = []
    for b in thoughts:
        card = b["card"]
        els = {e.get("id"): e for e in by_id[card].get("els", []) if e.get("id")}
        for pid in list(b.get("pieces", [])):
            e = els.get(pid); mine = said[id(b)]
            if e is None or not mine or not isinstance(e.get("at"), (int, float)) or e["at"] >= min(mine) - AHEAD: continue
            home = b; later = later_changes(e)
            if later and later[0] < min(mine) - ON_WORD_LEAD:  # it already draws an earlier thought of this card: its home
                first = [t for t in thoughts if t is not b and t["card"] == card and said[id(t)] and min(said[id(t)]) < min(mine)
                         and any(-SYNC_LATE <= x - later[0] <= SYNC_EARLY for x in said[id(t)])]
                k = e.get("k")  # only a thought this kind of piece can draw (the shape rule of problems())
                first = [t for t in first if k in HELPERS or k in ANY_SHAPE or k in SHAPES.get(t.get("shape"), ())]
                if not first: continue
                home = min(first, key=lambda t: min(said[id(t)]))
                b["pieces"].remove(pid); home.setdefault("pieces", []).append(pid)
            anchor = min(said[id(home)])
            if e["at"] >= anchor - AHEAD: continue
            new = round(max(0.0, anchor - ON_WORD_LEAD), 2)
            if later and later[0] < new: continue
            for a in e.get("acts") or []:
                if isinstance(a, dict) and a.get("do") == "enter": a["at"] = new
            with_piece(e, e["at"], new)
            moved.append((card, pid, e["at"], new)); e["at"] = new
            sp = by_id[card]
            if "cam" not in sp and "canvas_zoom" not in sp: sp["cam"] = "grow"
            # the piece left alone until this one's word fills the free area and eases back to make room (scene_lib GROW_ALONE)
            if sp.get("cam") == "grow": sp["grow_alone"] = True
    return moved


def untimed(smap: dict, specs: list[dict], under: dict | None, name: str) -> list[str]:
    """the cut exists: every drawn scene card has its film clock, or it is timed for nothing"""
    if under is None: return []
    return [f"card {s['id']!r}: not in {name} (build_edl did not place it): run build_edl again"
            for s in specs if s.get("type") == "scene" and s["id"] not in under and any(t.get("card") == s["id"] for t in smap.get("thoughts", []))]


def main(argv: list[str]) -> int:
    fix = "--on-word" in argv  # move early pieces onto their words in the specs file, then check
    argv = [a for a in argv if a != "--on-word"]
    if len(argv) != 2:
        print((__doc__ or "").strip().splitlines()[0]); return 2
    plan_p = Path(argv[1]); d = plan_p.parent
    plan = json.loads(plan_p.read_text())
    if "scene_map" not in plan:
        print(f"{plan_p}: no \"scene_map\" in the plan"); return 1
    smap = json.loads((d / plan["scene_map"]).read_text())
    specs = json.loads((d / plan["gfx_specs"]).read_text())
    cw = json.loads((d / plan["words"]).read_text())
    try: under, tf = film_clock(d, plan, specs, word_times(cw))
    except ValueError as e:
        print(f"scene_map: {e}"); return 1
    if under is None:  # said out loud, not silent: before the first cut there is no film clock (pg-review smap code-1)
        print(f"scene_map: no {tf.name} yet: cards timed in source seconds (a card over several keeps may read off; run build_edl first)")
    if fix:
        was = [list(b.get("pieces") or []) for b in smap.get("thoughts", []) if isinstance(b, dict)]
        moved = on_word(smap, specs, plan, word_times(cw), under)
        for card, pid, old, new in moved: print(f"scene_map: {card}/{pid} in at {old:.2f} -> {new:.2f} s (on its word)")
        # a piece mapped to the thought it first draws needs no move when it is already on that thought's words: the map alone
        # changed, and it is written too (2026-12-14: a map changed in memory and lost, so the check right after named the piece
        # "before the first word")
        now = [list(b.get("pieces") or []) for b in smap.get("thoughts", []) if isinstance(b, dict)]
        homed = [(n, pid) for n, (a, c) in enumerate(zip(was, now)) for pid in c if pid not in a]
        for n, pid in homed: print(f"scene_map: piece {pid!r} mapped to thought {n}, the first whose words it draws")
        if moved:
            (d / plan["gfx_specs"]).write_text(json.dumps(specs, ensure_ascii=False, indent=1))
        if moved or homed:
            (d / plan["scene_map"]).write_text(json.dumps(smap, ensure_ascii=False, indent=1))
        print(f"scene_map: {len(moved)} pieces moved onto their words")
        return 0
    bad, m = problems(smap, specs, plan, word_times(cw), word_texts(cw), under, data_research.load(d))
    bad += untimed(smap, specs, under, tf.name)
    # K137 in every format (NOTES_LOG 183 was said on a long and cites a short)
    bad += marker_problems(specs, plan, word_times(cw), word_texts(cw), under, name_cues())
    for b in bad: print("SCENE_MAP", b)
    print(f"scene_map: {m['thoughts']} thoughts, {m['ideas']} ideas, sync {m['sync_pct']} %, template drawings {m['template_pct']} %, "
          f"devices {', '.join(m['devices'])}, main kinds {len(m['main_kinds'])} "
          f"({', '.join(m['main_kinds'])}), face-only thoughts {m['face_thoughts']}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
