#!/usr/bin/env python3
"""film_check.py: is everything in the film that has to be there (style/checklist.json)?

  python3 film_check.py <work> <film> [<film> ...]   before the render: plan_<film>.json + its EDL (after build_edl.py)
  python3 film_check.py <work> --out <out>           after the render: the out folder (films, YouTube texts, thumbnails, posts)
  --json                                              the report as JSON on stdout

Exit 0 = every item met or skipped with a reason, 1 = something missing (listed with why), 2 = bad usage or input.
Why: film 2026-11-04 lost half of the pipeline's features (chapters, scenes, text behind, zooms, music, thumbnails) because
nothing checked that they were used. A plan skips an item only by naming why: "skip": {"long.behind": "no wall behind me"}.
Outputs (story.json, clips.json, posts.json) come from the editorial team, team/RUNBOOK.md.
"""
from __future__ import annotations

import bisect
import datetime
import hashlib
import importlib
import inspect
import itertools
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

import article_check  # the kamiljan.com blog article made from the film
import capabilities  # every feature: used, skipped with a reason, or named as unused
import channel_avatar  # the subscribe card's avatar is the channel's own (Kamil 2026-12-16)
import count_check  # the count he says is the count on the card
import desc_check  # the YouTube descriptions (round 2 Y0-Y5, S2-S3)
import gfx_events  # when a piece comes in inside a scene (prompt_shown_at)
import gfx_types  # next to this script: which card types are a separate screen
import hook_check  # the 6 hook killers
import ig_check  # the Instagram carousels and Reel captions (round 2 IG1-IG6)
import kind as content_kind  # one person or two: which rule set (content_kind.py)
import manifest  # which pipeline commit made each film and material
import meme_ledger  # which meme templates the last films showed
import post_check  # the LinkedIn post graphic alone (OCR) and the text habits
import publish_check  # the publish step after the upload, proven in <out>/publish.json
import research_gate  # research for thumbnails must be in them
import retakes  # the same words said twice: a retake the cut kept (also retake_check.py on the cut itself)
import scene_map as scene_map_check  # the drawing held to the thoughts it draws
import thumb_check  # the long thumbnails as the feed shows them
import timeline  # film time of a source time: the one place (frame-exact pieces)
import title_check  # the A/B/C titles of the long
import transcript_check  # a long cuts only what the recording's audio proves is a mistake
import waivers  # Kamil's own words for a rule he set aside (short end_card)

ROOT = Path(__file__).resolve().parent
CHECKLIST = ROOT / "style" / "checklist.json"
BRAND = ROOT / "style" / "brand.json"
LEDGER = ROOT / "render" / "music_ledger.json"


def utc_time(when: object, where: str) -> str:
    """a publish time in the one form music_repeat can compare as text, "" for none; anything else is named and stops (exit 2):
    a zone or a space in it sorted wrong without a word, a number was a TypeError"""
    if when is None or when == "": return ""
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", str(when)): raise ValueError
        datetime.datetime.strptime(str(when), "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        bad_input(f"{where}: {when!r} is not a UTC time YYYY-MM-DDTHH:MM:SSZ")
    return str(when)


def _publish_at(entry: dict) -> str:
    """the publish date of a film in the music ledger: the file "publish_at" in its work dir (one UTC time; for a schedule kept
    outside the plan, which gen.py writes anew on every run), else "publish_at" in its plan; "" when none"""
    work = Path(str(entry.get("work") or "/nowhere"))
    try:
        when = (work / "publish_at").read_text().strip()
    except OSError:
        when = ""
    if when: return utc_time(when, str(work / "publish_at"))
    for name in ("plan.json", "plan_short.json", "plan_long.json"):  # the first plan that names a date
        try:
            when = json.loads((work / name).read_text()).get("publish_at")
        except FileNotFoundError:
            continue
        except (OSError, ValueError, AttributeError) as e:  # an old film's plan is no reason to stop this one, but nobody may miss it
            print(f"film_check: {work / name} cannot be read ({e}): its publish time is not known", file=sys.stderr)
            continue
        if when: return utc_time(when, f"{work / name} \"publish_at\"")
    return ""


def music_repeat(eng, pal: dict, others: list[dict], publish_at: str | None, scheduled: Sequence[str] = ()) -> tuple[bool, str]:
    """music_palette_new's comparison: (ok, why). A plan with "publish_at" is compared with its neighbours in the publish
    schedule, the dated film right before it and right after it (2026-12-16: "the last ledger entry" was the last dry run,
    and three shorts failed against a short published days apart). A plan without a date, or a ledger with no date at all, keeps
    the old rule: the last film written to the ledger."""
    if not others: return True, ""
    no_dates = ""
    dated = [v for v in others if v.get("publish_at")]
    if publish_at and dated:
        before = [v for v in dated if v["publish_at"] < publish_at]
        after = [v for v in dated if v["publish_at"] > publish_at]
        near = ([max(before, key=lambda v: v["publish_at"])] if before else []) + ([min(after, key=lambda v: v["publish_at"])] if after else [])
        # a film with a day between it and ours is no neighbour, even when that day's short is not rendered yet and so not in
        # the ledger; `scheduled` = every dated short of the series
        near = [n for n in near if not any(min(n["publish_at"], publish_at) < d < max(n["publish_at"], publish_at) for d in scheduled)]
        where = "its neighbour in the publish schedule"
    else:
        near, where = [max(others, key=lambda v: v.get("at", ""))], "the last film"
        no_dates = ", no film of the ledger has a publish time" if publish_at else ""
    for n in near:
        if isinstance(eng, dict) and eng.get("name") == "ace" and n.get("caption"):
            # an ACE bed is made from its caption; the synth palette under it is only the fallback (make_beds ledger "caption")
            if str(eng.get("caption", "")).strip().lower() == str(n["caption"]).strip().lower():
                return False, f"same ACE caption as {where} ({n.get('work')}, {n.get('film')}){no_dates}"
        elif (n.get("name"), n.get("key", 0)) == (pal.get("name"), pal.get("key", 0)):
            return False, f"same palette and key as {where} ({n.get('work')}, {n.get('film')}){no_dates}"
    return True, "a new ACE caption" if isinstance(eng, dict) and eng.get("name") == "ace" else ""
EXPLAINERS = ("scene", "float", "slide", "web")
SKIP_MIN = 10  # a reason shorter than this is not a reason
CHAP_LEAD, CHAP_LAG = 1.0, 3.0  # a chapter card counts for a part when it comes in this close to the part's first word


def bad_input(msg: str) -> NoReturn:
    """a missing or broken input file: named on stderr, exit 2 (not 1, which means items missing)"""
    print(f"film_check: {msg}", file=sys.stderr)
    raise SystemExit(2)


def load(p: Path, what: str):
    try:
        return json.loads(p.read_text())
    except FileNotFoundError:
        bad_input(f"{what} not found: {p}")
    except ValueError as e:
        bad_input(f"{what} is not JSON ({p}): {e}")


TEXT_CARDS = ("kw", "lower", "maxim", "cta")  # words only: a sticker or meme carries a picture (judged in content_review)
# = gfx/cards_lib.mjs LOOK_TYPES: the text cards a long draws on paper (long.card_look)
SUB_GAP_S, SUB_NEAR_S = 180.0, 4.0  # subscribe cards: never closer than this; a card this near the spoken invitation answers it
LOOK_TYPES = ("kw", "count", "lower", "cta", "end", "chap")
# "on", "owner", "extends": piece / film / scene ids (a camera stop "on": ["au"]), not words: a new camera is not a new text (2026-11-08)
TEXT_SKIP_KEYS = {"id", "type", "file", "icon", "bg", "tone", "anim", "k", "src", "url", "photo", "layout", "who", "mark", "head", "font",
                  "on", "owner", "extends", "from", "to", "sfx", "look"}  # "from"/"to": a line or cursor attached to piece ids (gfx/anchor_lib.mjs)
# "sfx" (a can's act -> sound map, a card's own sounds) and "look" ("paper") are heard / the style, never words on screen: in
# the text a card's content review was hashed on, so a sound added after the review asked for a new one (S1 2026-12-13)

# motion and style values a spec holds as strings: how a card moves and looks, never a word the viewer reads. Out of the
# key of a review: a change of pace or of the camera must not throw away the content reviews and the stranger's read, only a change of
# what is said or shown in words does (2026-12-19)
STYLE_KEYS = {"canvas", "motion", "cam", "shape", "verb", "dir", "fill", "img", "lang", "idle", "airborne_why", "do", "ease",
              "enter", "exit", "align"}


def says_nothing(title: str, sub: str) -> bool:
    """one word (or none), no sub line, no digit, not a name: "Najwiecej" yes; "GitHub", "kamiljan.com", "92%" no"""
    words = re.findall(r"\w+", title)
    if len(words) > 1 or sub.strip() or re.search(r"\d", title): return False
    is_name = bool(words) and (any(c.isupper() for c in words[0][1:]) or "." in title)  # GitHub, iPhone, kamiljan.com
    return not is_name


def html_words(html: str) -> str:
    """the words a float card's html shows: tags, styles and animation times out (2026-11-15: retime_cards moved the
    delays of 11 floats to the new long cut and every one came back to be read again, words unchanged)"""
    import html as h
    return " ".join(h.unescape(re.sub(r"<[^>]*>", " ", re.sub(r"<(style|script)\b.*?</\1>", " ", html, flags=re.DOTALL))).split())


def card_texts(spec: dict) -> list[str]:
    """every word a card shows: strings anywhere in its spec, not file names, icons, colours or timing"""
    out: list[str] = []
    def walk(v, key=""):
        if key == "sfx": return  # sounds, a whole map or list of them (TEXT_SKIP_KEYS)
        if isinstance(v, str) and key == "html": out.append(html_words(v))
        elif isinstance(v, str) and key not in TEXT_SKIP_KEYS and key not in STYLE_KEYS: out.append(v)
        elif isinstance(v, dict):
            for k, x in sorted(v.items()): walk(x, k)
        elif isinstance(v, list):
            for x in v: walk(x, key)
    walk(spec)
    return out


def card_text_hash(spec: dict) -> str:
    """the key of content_review_<film>.json: a card whose words change must be read again"""
    import hashlib
    return hashlib.sha256("\n".join(card_texts(spec)).encode()).hexdigest()[:16]


def review_problems(f: Path, specs: dict, how: str) -> list[str]:
    """content_review.py verdicts in f for every spec: missing, changed after the review (card_text_hash), not "ok", or
    "ok" without a reason = a problem. how = the content_review.py arguments that make the sheet"""
    if not f.exists(): return [f"no {f.name}: read every text for meaning (python3 content_review.py {how})"]
    rev, bad = load(f, f.name), []
    for i, sp in specs.items():
        r = rev.get(i) if isinstance(rev, dict) else None
        if not isinstance(r, dict): bad.append(f"{i} not reviewed")
        elif r.get("hash") != card_text_hash(sp): bad.append(f"{i} changed after the review")
        elif r.get("verdict") != "ok": bad.append(f"{i} judged {r.get('verdict')!r}: {r.get('why', '')[:60]}")
        elif len(str(r.get("why", "")).strip()) < SKIP_MIN: bad.append(f"{i} ok without a reason")
    return bad


STANDALONE_KEY = "__standalone__"  # content_review_<short>.json: the whole short read by a stranger (NOTES_LOG 55)
STANDALONE_FIELDS = ("hook", "thought", "payoff", "why", "reader")


def spoken_hash(text: str) -> str:
    """the key of the stranger's read: a cut that keeps other words must be read again"""
    import hashlib
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


def standalone_log(work: Path, name: str) -> list[dict]:
    """content_review_<short>.standalone.jsonl: every stranger's read, in order (content_review.py standalone appends).
    It proves a recorded read of this cut, not an honest one: the brief forbids writing it by hand"""
    p = work / f"content_review_{name}.standalone.jsonl"
    if not p.exists(): return []
    out = []
    for n, x in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not x.strip(): continue
        try:
            e = json.loads(x)
        except json.JSONDecodeError as err:
            sys.exit(f"film_check: {p.name} line {n} is not JSON ({err}); the log is written only by content_review.py standalone")
        if isinstance(e, dict): out.append(e)
    return out


def read_key(hashes: dict) -> str:
    """one key for the cut's words and every card's text (content_review.sheet's hashes): a new read after either changed"""
    return hashlib.sha256(json.dumps(sorted(hashes.items())).encode()).hexdigest()[:16]


def first_read(log: list[dict], key: str) -> dict | None:
    """the read that counts for one cut + cards: the first one. Asking again with other words until the answer
    was "ok" let a short pass that should have been cut; a new read comes only with a new cut or card, which changes the key"""
    return next((e for e in log if e.get("key") == key), None)


def standalone_problem(r, h: str, log: list[dict] | None = None, key: str | None = None) -> str:
    """the stranger's read of a whole short (content_review.py): "" when it holds, else what is missing. The reader sees only
    the words of the cut (no plan, no long film) and names the hook, the one complete thought and the payoff in their own
    words; "ok" with a field shorter than SKIP_MIN is not a read. "reader" names who read it (a fresh-context subagent given
    only content_review_<short>.md, RUNBOOK); the gate proves a named read of this exact cut, not the reader's independence"""
    if not isinstance(r, dict): return f"not read as a stranger ({STANDALONE_KEY} in content_review)"
    if r.get("hash") != h: return "the cut changed after the stranger's read"
    if log is not None and not r.get("read_key"):
        return "the read is not in the log (content_review_<short>.standalone.jsonl): record it with content_review.py standalone (one read per cut)"
    if key is not None and r.get("read_key") != key: return "a card changed after the stranger's read: read it again"
    if log is not None:
        first = first_read(log, str(r.get("read_key") or ""))
        if first is None: return "the read is not in the log (content_review_<short>.standalone.jsonl): record it with content_review.py standalone (one read per cut)"
        if first.get("verdict") != r.get("verdict"):
            return f"the first read of this cut said {first.get('verdict')!r}, the entry says {r.get('verdict')!r}: the first read counts"
    if r.get("verdict") != "ok": return f"the stranger judged it {r.get('verdict')!r}: {str(r.get('why', ''))[:60]}"
    thin = [k for k in STANDALONE_FIELDS if len(str(r.get(k, "")).strip()) < SKIP_MIN]
    return f"read without {', '.join(thin)}" if thin else ""


THUMB_TEXT = ("big", "sub", "tag")


def thumb_texts(spec: dict) -> dict:
    """{"long_A": {big, sub, tag}, "cover_s01": {...}}: the words on every thumbnail and Short cover (content_review thumbs)"""
    out = {f"long_{v['id']}": {**{k: v[k] for k in THUMB_TEXT if v.get(k)},
                               **({"panel": w} if (w := thumb_check.thumb_words({"panel": v.get("panel")}).strip()) else {})}
           for v in spec.get("long", [])}
    out.update({f"cover_{v['id']}": {k: v[k] for k in THUMB_TEXT if v.get(k)} for v in spec.get("shorts", [])})
    return out


def word_times(words_file: Path) -> list[float]:
    d = load(words_file, "words")
    return [w["offsets"]["from"] / 1000 for w in d["transcription"]]


NUMBER_WORDS = {"dwa": 2, "dwie": 2, "dwóch": 2, "trzy": 3, "trzech": 3, "cztery": 4, "czterech": 4, "pięć": 5, "pięciu": 5,
                "sześć": 6, "sześciu": 6, "siedem": 7, "siedmiu": 7, "osiem": 8, "ośmiu": 8, **{str(i): i for i in range(2, 11)}}


norm_word = retakes.norm_word  # one normalisation for every word comparison


def in_order(want: list[str], heard: list[str]) -> int:
    """how many of `want` occur in `heard` in the same order (greedy; a word not heard is skipped, the place kept)"""
    pos, n = 0, 0
    for w in want:
        if w in heard[pos:]: pos += heard[pos:].index(w) + 1; n += 1
    return n


def src2out(segments: list[dict], t: float, exact: bool = False) -> float:
    """source time -> film time (timeline.py: whole-frame pieces with seg_exact); a time inside a cut maps to the start
    of the next kept piece"""
    return timeline.src2out(t, segments, exact)


def exact(edl: dict) -> bool:
    return bool(edl.get("seg_exact"))


def body_len(edl: dict) -> float:
    return timeline.total(edl["segments"], exact(edl))


# the film's own look, wanted from start to end; web shots, memes and stickers follow what is said (measured on the
# 2026-11-04 long: web 3/0/2 per third with nothing to show in the middle), so they are not judged
SPREAD_TYPES = ("float", "kw", "scene")
SPREAD_ALL, SPREAD_MIN_S = 4, 180.0
SPREAD_NAMES = ("first", "middle", "last")


def punches(edl: dict) -> list[float]:
    """film times of punch-in zooms: an animated zoom inside a piece (build_edl emph) or an editing-grammar punch"""
    out = []
    for s, acc in zip(edl["segments"], timeline.starts(edl["segments"], exact(edl)), strict=True):
        z = s.get("zoom")
        if isinstance(z, dict) and z.get("keys"):  # keyed moves (beat grammar, podcast word punches): every quick push in
            out += [acc + t0 for (t0, v0), (t1, v1) in itertools.pairwise(z["keys"]) if v1 > v0 + 0.05 and t1 - t0 <= 1.0]
            continue
        # inside the piece, or a fast punch right on its cut (build_edl emph on a word that opens the piece: t0 = 0,
        # 0.3 s; 2026-11-08 s09 counted 1 of its 3 punches); a slow drift over the whole piece is not a punch
        if isinstance(z, dict) and z.get("b", 0) > z.get("a", 0) + 0.1 and (
                z.get("t0", 0) > 0.01 or z.get("t1", 1e9) - z.get("t0", 0) <= 1.0):
            out.append(acc + z.get("t0", 0))
    out += [r["at"] for r in edl.get("beat_fx", []) if r.get("fx") == "punch"]
    out += [t for o in edl.get("overlays", []) for t in o.get("zooms", [])]  # round 2 L17: a canvas zoom inside a scene is a punch
    return sorted(out)


def zoom_steps(edl: dict) -> list[float]:
    """film times where the framing jumps (a jump cut to another zoom level): a picture change too"""
    out, prev = [], None
    for s, acc in zip(edl["segments"], timeline.starts(edl["segments"], exact(edl)), strict=True):
        z = s.get("zoom"); level = z.get("a", 1.0) if isinstance(z, dict) else float(z or 1.0)
        if prev is not None and abs(level - prev) >= 0.08: out.append(acc)
        prev = level if not isinstance(z, dict) else z.get("b", level)
    return out


NOT_READ = {"id", "type", "icon", "tone", "k", "bg", "anim", "file", "owner", "layout", "cam", "img", "src", "sfx", "font", "mark",
            "edl", "words", "behind", "hl", "acc", "theme", "logo", "url", "shot", "meme", "canvas", "side", "on", "from", "to", "icons", "bookend",
            "channel"}  # not read text ("channel": his own name and face beside the subscribe button, known at a glance; an avatar file)


def read_words(spec) -> int:
    """words a viewer reads on a card: every string in the spec except the NOT_READ keys; html loses its tags first"""
    if isinstance(spec, str):  # html: no css, inline tags joined (a word drawn letter by letter is one word), others split
        t = re.sub(r"<style.*?</style>", " ", spec, flags=re.DOTALL)
        t = re.sub(r"</?(span|b|i|em|strong)\b[^>]*>", "", t)
        return len(re.sub(r"<[^>]*>|&[a-z]+;", " ", t).split())
    if isinstance(spec, list): return sum(read_words(v) for v in spec)
    if isinstance(spec, dict): return sum(read_words(v) for k, v in spec.items() if k not in NOT_READ)
    return 0


def reading_need(sp: dict, per_word=1.2, head_words=4, per_more=0.35, minimum=2.5, scene_min=6.0) -> float:
    """seconds a card needs on screen: a text card max(minimum, per_word x its first head_words words + per_more x the
    rest: Negacz's 1.5 s a word holds for his 3-word cards, a long line is read at about 3 words a second); a picture card
    (scene drawn piece by piece, web shot, slide: narrated, looked at rather than read) scene_min. Reference: Negacz text
    cards 1.5 s a word (n 92), drawn scenes 23 s median (n 101), style/REF-long-negacz.md L3, L4. The plan builder uses it too"""
    if sp.get("type") in ("scene", "web", "slide") or sp.get("drawn") is True:  # "drawn": a card written word by word on
        return max(scene_min, typed_need(sp))  # the spoken words (film 2 shorts' paper cards, 2026-11-15), looked at like a scene
    n = read_words(sp)
    return max(minimum, per_word * min(n, head_words) + per_more * max(n - head_words, 0), typed_need(sp))


SCENE_HOLD = 2.5  # s a drawn screen stays whole after its last piece came in (Kamil 2026-12-14 "jak juz narysujesz wszystko na
# danym ekranie i to znika ... czasami znika za szybko": the long of 2026-12-14 held 46 of 73 scenes < 2.5 s, many 0.7 s)


def still_gaps(ts: list[float], dur: float) -> list[tuple[float, float]]:
    """(length, start) of each still stretch between drawing moves; the final one (ending at dur) is the finished screen
    held on purpose (scene_hold) and is exempt up to SCENE_HOLD + 1.5 s"""
    return [(b - a, a) for a, b in itertools.pairwise(ts) if not (b >= dur - 0.01 and b - a <= SCENE_HOLD + 1.5)]


ACT_DUR = {"enter": 0.6, "move": 0.6, "hop": 0.45, "strike": 0.5, "roll": 0.9, "shake": 0.4, "spin": 0.6, "exit": 0.5}  # gfx/prop_acts.mjs DUR
ACT_DEFAULT = 0.6  # an act prop_acts has no length for
# piece lists whose rows start with the card second they change on ([[s, ...]]): what gfx/scene_lib.mjs times (scene_fit.shift)
TIMED_LISTS = ("set", "state", "set_cell", "mark", "lit", "fail", "packet", "show", "fill", "pick", "head", "read_along", "steps")
ROW_DRAW = 0.6  # s a written or lit row takes to land


def scene_last_in(sp: dict) -> float:
    """s from a scene's start to the end of its last drawing move: a piece coming in ("at"), an act ("at" + its length:
    "d", else gfx/prop_acts.mjs DUR for its kind), a row of any timed list (set, lit, fail, steps ...) + ROW_DRAW. Until
    2026-12-14 every act counted 0.4 s and only "set" rows counted, so a 0.9 s roll or a step lit late let a screen go
    sooner than SCENE_HOLD after it was finished"""
    t = 0.0
    for e in sp.get("els") or []:
        t = max(t, float(e.get("at") or 0))
        for a in e.get("acts") or []:
            if isinstance(a, dict) and a.get("do") not in ("exit", "leave", "out"):
                t = max(t, float(a.get("at") or 0) + float(a.get("d") or ACT_DUR.get(str(a.get("do")), ACT_DEFAULT)))
        for key in TIMED_LISTS:
            rows = e.get(key)
            for x in rows if isinstance(rows, list) else []:
                if isinstance(x, dict) and isinstance(x.get("at"), (int, float)): t = max(t, float(x["at"]) + ROW_DRAW)
                elif isinstance(x, list) and x and isinstance(x[0], (int, float)) and not isinstance(x[0], bool):
                    t = max(t, float(x[0]) + ROW_DRAW)  # [at, value]
    return t


MAXIM_CHAR_MAX = 0.045  # = gfx/maxim_lib.mjs CHAR_MAX (tests/test_maxim_typed_hold.py checks both match)
TYPED_READ = 1.5  # s the finished sentence stays after its last letter (Kamil 24.11 dry8 23:16: "napis nie dokonczyl sie pisac a juz zniknal")


def typed_need(sp: dict) -> float:
    """a maxim typed on the spoken words ("at" = start of each word): the card must outlive its last letter by TYPED_READ s,
    else it is gone mid-word (maxim_lib wordTimes squeezes late words into the last 0.3 s). 0 for any other card"""
    at = sp.get("at")
    words = [t.replace("*", "") for t in str(sp.get("text", "")).split() if t.strip("*")]  # = maxim_lib maximWords
    if sp.get("type") != "maxim" or not isinstance(at, list) or not at or len(at) != len(words): return 0.0
    times = [float(x) for x in at if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)]
    if len(times) != len(at): return 0.0  # maxim_lib wordTimes then types at an even pace and leaves 40 % of the card to read
    return round(max(times) + MAXIM_CHAR_MAX * len(words[-1]) + TYPED_READ, 2)

SRCWIN_PREFIX = "srcwin:"  # a source window seen as a web card (Film._add_source_windows)


def demo_marks(demo) -> list[str]:
    """what a recorded walk through his own tool marks (own_screen.py: a demo window has no "marks", "its steps mark what is
    said"): the "highlight" steps that land on a word (EDL "t"), named by what they mark. A click, a hover or typed text
    shows the tool working, it marks nothing to read; a walk without a highlight on a word marks nothing (web_marked then
    asks for one, as it asks a cited page for a mark)."""
    if not isinstance(demo, dict): return []
    out = []
    for s in demo.get("steps") or []:
        h = s.get("highlight") if isinstance(s, dict) else None
        if not isinstance(h, dict) or not isinstance(s.get("t"), (int, float)): continue
        what = h.get("text") or h.get("selector")
        if isinstance(what, str) and what.strip(): out.append(what.strip())
    return out
UNTIMED = ("lower", "end", "chap")  # cards held to their own length, not to a reading time (screen_grammar uses the same)


def full_spans(edl: dict, specs: dict) -> list[tuple[float, float]]:
    """time on a separate screen (gfx_types.is_full: the speaker is gone or sits in the corner), overlaps merged"""
    spans: list[list[float]] = []
    for a, b in sorted((o["at"], o["at"] + o["dur"]) for o in edl.get("overlays", [])
                       if gfx_types.is_full(specs.get(o["id"], {}))):
        if spans and a <= spans[-1][1] + 0.05: spans[-1][1] = max(spans[-1][1], b)  # back to back = one screen (frame rounding)
        else: spans.append([a, b])
    return [(a, b) for a, b in spans]


def merge_spans(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """the union of [a, b) spans, sorted and without overlaps (a second under two cards counts once)"""
    out: list[tuple[float, float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], max(out[-1][1], b))
        elif b > a: out.append((a, b))
    return out


def cover_spans(edl: dict) -> list[tuple[float, float]]:
    """(start, end) of everything the EDL puts over the face: overlays and b-roll"""
    spans = [(o["at"], o["at"] + o["dur"]) for o in edl.get("overlays", [])]
    return spans + [(b["at"], b["at"] + b.get("dur", 0)) for b in edl.get("broll", []) if "at" in b]


PUNCH_ROOM = 1.08  # face_track zmax at or under this: no visible punch fits under the head limit
# the end screen of a short whose plan carries Kamil's "end_card" (short.end): its own screen AFTER his last word, the whole
# frame (no face under it, no paper), END_CARD_TAIL s long. Kamil 2026-12-13 (S1 koszt AI, NOTES_LOG 185): "zrob tak jak bylo
# w shorcie tym co zawsze mial byc osoby ekran sprawdz se na yt" = the published 02/03 (dark board after the words); the
# 2026-12-13 paper-over-the-words try (NOTES_LOG 185) and the face under the board (149, orchestrator 2026-12-06) are out
END_CARD_TAIL = (1.5, 3.0)
END_CARD_EARLY = 0.3  # s the screen may start before the speech ends (the last word's fade), not over words
FACE_MIN_S = 10.0  # under this much punchable face a short has nothing to punch into (ADR-0021)


def covered(spans: list[tuple[float, float]], end: float) -> float:
    """seconds of [0, end] under the union of spans"""
    tot, t = 0.0, 0.0
    for a, b in sorted(spans):
        a, b = max(a, t), min(b, end)
        if b > a: tot += b - a
        t = max(t, b)
    return tot


def max_gap(edl: dict, end: float) -> float:
    """longest stretch of the film with no card on screen, no punch-in, no b-roll and no framing jump"""
    moves = [t for o in edl.get("overlays", []) for k in ("moves", "acts") for t in o.get(k, [])]  # round 2 S14: motion inside a panel (camera, cursor, typing, the drawing acting)
    spans = cover_spans(edl) + [(t, t) for t in punches(edl) + zoom_steps(edl) + moves]
    gap, t = 0.0, 0.0
    for a, b in sorted(spans):
        gap = max(gap, a - t); t = max(t, b)
    return round(max(gap, end - t), 1)



def chap_text(spec: dict) -> str:
    """What a chap card shows (gfx/cards_lib.mjs chapHtml): its "text", else the part it starts, parts[current - 1]
    (v5 2026-11-09: part_tag cards carry no "text", and chapters were compared with "None")"""
    if spec.get("text") is not None: return str(spec["text"])
    parts, k = spec.get("parts"), spec.get("current")
    if isinstance(parts, list) and type(k) is int and 1 <= k <= len(parts): return str(parts[k - 1])
    return ""

MEME_CATALOGUE = Path(__file__).resolve().parent / "style" / "memes.json"


def meme_roles_problems(cid: str, sp: dict, roles) -> list[str]:
    """Kamil 2026-11-15 note 44 ("memy źle dobierane, brakuje zrozumienia memów wg kontekstu"): a picture meme's review
    names, box by box, how its text plays the template's role (style/memes.json "roles", the joke's mechanism), so the
    text follows the joke (2026-11-04: Surprised Pikachu got "Gotowe!" / "Nic nie działa", no self-made cause). One entry
    per box, each >= 12 characters; stickers and our own toons are not templates"""
    if sp.get("type") != "meme" or sp.get("toon") is not None: return []
    tpl = json.loads(MEME_CATALOGUE.read_text(encoding="utf-8")).get(str(sp.get("meme")), {})
    want = tpl.get("roles") or []
    if not want: return [f"{cid}: meme {sp.get('meme')!r} has no \"roles\" in style/memes.json"]
    if not (isinstance(roles, list) and len(roles) == len(want) and all(isinstance(x, str) and len(x.strip()) >= 12 for x in roles)):
        return [f'{cid}: "roles" = {len(want)} lines, how each text plays its role: ' + " / ".join(want)]
    return []


SWALLOW_MIN_S, SWALLOW_PER_LETTER = 1.2, 0.25  # swallowed_words: a kept word this long hides retakes (NOTES_LOG 120)


# gfx/prop_acts.mjs LAZY: a gesture of the whole picture, not the thing doing what it does (scene_beat; scene_check lazyMotion)
GESTURES = frozenset({"hop", "shake", "spin"})
# long.layout_balance (film_check Film.layout_balance): share bands of the long's three states, whole film / each third
LAYOUT_BANDS = {"face": (0.15, 0.30), "screen": (0.25, 0.50), "beside": (0.30, 0.55)}
LAYOUT_THIRD = {"face": (0.05, 0.45), "screen": (0.10, 0.65), "beside": (0.15, 0.70)}

class Film:
    def __init__(self, work: Path, name: str):
        self.name = name
        self.plan = load(work / f"plan_{name}.json", f"plan of {name}")
        self.edl = load(work / self.plan.get("edl_out", f"edl_{name}.json"), f"EDL of {name} (run build_edl.py first)")
        self.specs = {s["id"]: s for s in load(work / self.plan["gfx_specs"], "gfx specs")} if self.plan.get("gfx_specs") else {}
        self.vertical = bool(self.plan.get("vertical"))
        self.fmt = "short" if self.vertical else "long"
        self.warns: list[tuple[str, str]] = []  # (item id, advice): printed as WARN, never a failure
        self.work = work
        self.len = body_len(self.edl)
        self.ovs = self.edl.get("overlays", [])
        self._add_source_windows()

    def _add_source_windows(self) -> None:
        """a source window (source_window.py, ADR-0051: the cited page recorded live, the fact marked) is a real screen of
        the page the speaker names: the gates see it as a full-screen "web" card (named_screens, screen_share,
        layout_balance, max_gap, screen_types, web_marked by its marks). It has no gfx still and no text of ours, so
        stills and meaning skip it (SRCWIN_PREFIX). Without this, the gates read its time as his bare face and asked for
        a web card over a page that is already on screen (long koszt-ai 2026-12-14)"""
        wins = self.edl.get("srcwin") or []
        if not wins: return
        self.ovs = list(self.ovs)
        for e in wins:
            oid = SRCWIN_PREFIX + str(e["id"])
            marks = [m.get("text") for m in e.get("marks") or [] if m.get("text")] or demo_marks(e.get("demo"))
            self.specs[oid] = {"id": oid, "type": "web", "url": e.get("url"), "find": marks[0] if marks else None, "srcwin": True}
            self.ovs.append({"id": oid, "at": e["at"], "dur": e["dur"], "pip": True, "srcwin": e["id"]})
        self.ovs.sort(key=lambda o: o["at"])

    def typ(self, o: dict) -> str:
        return self.specs.get(o["id"], {}).get("type", "")

    def parts(self) -> list[tuple[str, float, float]]:
        """story.json parts as (title, film start, film end); empty when there is no story"""
        p = self.work / "story.json"
        if not p.exists(): return []
        story = load(p, "story.json"); wt = word_times(self.work / self.plan["words"]); segs = self.edl["segments"]
        if not (isinstance(story, dict) and isinstance(story.get("parts", []), list)):
            bad_input('story.json: {"parts": [{"id", "title", "start_word"}, ...]}')
        for pt in story.get("parts", []):
            sw = pt.get("start_word") if isinstance(pt, dict) else None
            if not (isinstance(sw, int) and not isinstance(sw, bool) and 0 <= sw < len(wt)):
                bad_input(f"story.json part {pt.get('id', '?') if isinstance(pt, dict) else pt!r}: start_word = a word index 0..{len(wt) - 1}, got {sw!r}")
        starts = [(pt.get("title", pt.get("id", "?")), src2out(segs, wt[pt["start_word"]], exact(self.edl))) for pt in story.get("parts", [])]
        return [(t, a, starts[i + 1][1] if i + 1 < len(starts) else self.len) for i, (t, a) in enumerate(starts)]

    def no_chap(self) -> set[str]:
        """parts marked "chap": false (the opening: the hook goes there, not a chapter card)"""
        p = self.work / "story.json"
        if not p.exists(): return set()
        return {pt.get("title", pt.get("id", "?")) for pt in load(p, "story.json").get("parts", []) if pt.get("chap") is False}

    # ---- metrics: name -> value (number, bool or a (bool, detail) pair) ----
    def story_parts(self): return len(self.parts())

    def cuts_heard(self):
        """every long cut of >= transcript_check.MIN_WORDS words is heard in the recording: the words are the audio and a
        "retake" is said again in the kept words (Kamil 2026-12-06: only fails and repeats go, never content)"""
        if self.vertical: return True, "shorts are cut for length"
        bad = transcript_check.check(self.work, self.plan)
        return not bad, "; ".join(bad[:4])

    def parts_with_chap_at_start(self):
        chaps = [o["at"] for o in self.ovs if self.typ(o) == "chap"]
        free = self.no_chap()
        miss = [t for t, a, _ in self.parts() if t not in free and not any(a - CHAP_LEAD <= c <= a + CHAP_LAG for c in chaps)]
        return (not miss and bool(self.parts())), f"no chap card at the start of: {', '.join(miss)}" if miss else ""

    def capabilities_missing(self):
        """style/capabilities.json: every "required" feature of the form is in the film or skipped in the plan with a reason
        (`"skip": {"cap.<id>": "why"}`); "report" features not used are WARN (Kamil 2026-11-09: the 2026-11-04 long had no b-roll)"""
        miss, idle = capabilities.coverage(capabilities.load(), self.fmt, capabilities.used(self.plan, self.edl, self.specs, capabilities.default_anims()),
                                           self.plan.get("skip") or {})
        if idle: self.warns.append((f"{self.fmt}.capabilities", f"not used ({len(idle)}): {', '.join(idle)}"))
        bad = capabilities.bad_skips(capabilities.load(), self.plan.get("skip") or {})  # a typo or "ok" waives nothing
        detail = "; ".join(([f"required, not used and not skipped with a reason: {', '.join(miss)}"] if miss else []) + bad)
        return (not miss and not bad), detail

    def parts_with_explainer(self):
        ex = [o["at"] for o in self.ovs if self.typ(o) in EXPLAINERS]
        miss = [t for t, a, b in self.parts() if not any(a <= x < b for x in ex)]
        return (not miss and bool(self.parts())), f"no scene/float/slide/web card in: {', '.join(miss)}" if miss else ""

    def explainers_per_min(self): return round(sum(self.typ(o) in EXPLAINERS for o in self.ovs) / max(self.len / 60, 1e-9), 2)
    def graphics_per_min(self): return round((len(self.ovs) + len(self.edl.get("broll", []))) / max(self.len / 60, 1e-9), 2)
    def max_visual_gap(self): return max_gap(self.edl, self.len)

    def events_first_60s(self):
        ev = [o["at"] for o in self.ovs] + [b.get("at", 1e9) for b in self.edl.get("broll", [])] + punches(self.edl) + zoom_steps(self.edl)
        return sum(0 <= t < 60 for t in ev)

    def punches_per_min(self): return round(len(punches(self.edl)) / max(self.len / 60, 1e-9), 2)

    def punches_per_face_min(self):
        """punches a minute of face on screen with nothing over it: a punch is never made under a card or b-roll
        (build_edl skips emph there), so a short that is 74 % cards (2026-11-08 s09: 34 of 46 s) is judged on the
        12 s it shows the face. Only shots with room for a punch count: face_track's head limit zmax <= PUNCH_ROOM
        means a zoom would cut the head (ADR-0012; 2026-11-08 s17: every shot at zmax 1.0). Under 10 s of such face
        there is nothing to punch into: the card rules judge it."""
        spans = cover_spans(self.edl)
        face = 0.0
        for sg, st in zip(self.edl["segments"], timeline.starts(self.edl["segments"], exact(self.edl)), strict=True):
            if "zmax" in sg and sg["zmax"] <= PUNCH_ROOM:  # no zmax = face_track never limited it: the shot must carry punches
                continue
            end = st + timeline.piece_len(sg, exact(self.edl))
            face += (end - st) - covered([(max(a, st) - st, min(b, end) - st) for a, b in spans if b > st and a < end], end - st)
        if face < FACE_MIN_S: return 99.0, f"{face:.1f} s of face with room for a punch (< {FACE_MIN_S:.0f} s): not judged, the card rules judge this short"
        on_face = [t for t in punches(self.edl) if not any(a <= t < b for a, b in spans)]  # a canvas zoom inside a card is not one
        return round(len(on_face) / (face / 60), 2), ""
    def behind_cards(self): return sum(1 for o in self.ovs if "behind" in self.specs.get(o["id"], {}))

    def no_behind(self):
        """no text behind his head, a drawing may pass behind him (Kamil 2026-12-14 "wywalmy calkowicie te logike z tymi napisami za glowa bo jest mega
        rozleciana"): his strong lines go to the bottom as typed quotes (maxim_quotes)"""
        ids = [o["id"] for o in self.ovs if "behind" in self.specs.get(o["id"], {}) and not self.specs[o["id"]]["behind"].get("drawing")]
        return not ids, f"{len(ids)} text card(s) behind his head: {', '.join(ids[:6])}" if ids else "no text behind his head"

    def maxim_quotes(self, need: int = 2, min_gap_s: float = 90.0):
        """his strongest lines (a conclusion, a golden thought) typed at the bottom as he says them, the old quote format
        (Kamil 2026-12-14 "sensowne mocne wnioski zlote mysli itp pisz pode mna w formie cytatu jak kiedys"): >= need
        maxim cards, each typed on his words ("at" per word), min_gap_s apart so they stay rare"""
        ms = sorted((o for o in self.ovs if self.typ(o) == "maxim"), key=lambda o: o["at"])
        untyped = [o["id"] for o in ms if not isinstance(self.specs.get(o["id"], {}).get("at"), list)]
        close = [f"{a['id']}/{b['id']}" for a, b in itertools.pairwise(ms) if b["at"] - a["at"] < min_gap_s]
        # a quote at the bottom stands alone on his face (Kamil 2026-12-14 on a drawn card already holding a quote at 8:44: "nie
        # mozemy go zamienic na ten pod nami bo by wprowadzil chaos"): no other card on screen while it is typed and read
        busy = [f"{m['id']}+{o['id']}" for m in ms for o in self.ovs
                if o is not m and o["at"] < m["at"] + m["dur"] and m["at"] < o["at"] + o["dur"]]
        ok = len(ms) >= need and not untyped and not close and not busy
        return ok, (f"{len(ms)} quote(s) at the bottom (want >= {need})" + (f"; not typed on his words: {', '.join(untyped)}" if untyped else "")
                    + (f"; closer than {min_gap_s:.0f} s: {', '.join(close)}" if close else "")
                    + (f"; another card on screen with the quote: {', '.join(busy[:6])}" if busy else ""))

    def layout_states(self, a: float, b: float) -> dict[str, float]:
        """share of [a, b) film seconds in each state: screen = a separate full screen, face = nothing on him, the rest beside"""
        span = max(b - a, 1e-9)
        cut = lambda spans: sum(max(0.0, min(y, b) - max(x, a)) for x, y in spans)
        screen = cut(merge_spans(full_spans(self.edl, self.specs)))
        covered = cut(merge_spans(cover_spans(self.edl)))
        return {"screen": screen / span, "face": max(span - covered, 0.0) / span, "beside": max(covered - screen, 0.0) / span}

    def layout_balance(self):
        """the three states of the long hold their bands over the film and in each third of it"""
        bad, parts = [], [("film", 0.0, self.len)] + [(f"third {i + 1}", self.len * i / 3, self.len * (i + 1) / 3) for i in range(3)]
        shown = ""
        for name, a, b in parts:
            st, bands = self.layout_states(a, b), (LAYOUT_BANDS if name == "film" else LAYOUT_THIRD)
            if name == "film": shown = ", ".join(f"{k} {v:.0%}" for k, v in st.items())
            bad += [f"{name}: {k} {st[k]:.0%} (want {lo:.0%}-{hi:.0%})" for k, (lo, hi) in bands.items() if not lo <= st[k] <= hi]
        return not bad, ("; ".join(bad) + f" [film: {shown}]") if bad else shown

    def zoom_breath(self, min_share: float = 0.6, min_amp: float = 0.015, max_amp: float = 0.08, max_rate: float = 0.025):
        """the long breathes (Kamil 2026-12-14 "na full screenie ... lekkiego pulsowania ekranu 0%-5%-7% w te i spowrotem ...
        malo zauwazalnego okiem"; a separate rule from zoom_pulse): of the time his face is on the whole screen in pieces of
        3 s or more (nothing of the EDL over it: under a card the camera stands still on purpose), min_share is spent
        easing between two zoom levels (min_amp..max_amp apart, 2.5 s or longer) no faster than max_rate a second, so it
        moves and is not seen as a zoom. A punch and the hold around it are not breathing; the slow ease after it is."""
        segs = self.edl.get("segments") or []
        spans = cover_spans(self.edl)
        tot = moving = 0.0
        fast = []
        for i, (sg, st) in enumerate(zip(segs, timeline.starts(segs, exact(self.edl)), strict=True)):
            d = timeline.piece_len(sg, exact(self.edl))
            if d < 3.0:
                continue
            face = d - covered([(max(a, st) - st, min(b, st + d) - st) for a, b in spans if b > st and a < st + d], d)
            if face < 3.0:
                continue
            tot += face
            z = sg.get("zoom")
            if not isinstance(z, dict):
                continue
            keys = z.get("keys") or [[0.0, z["a"]], [z["t0"], z["a"]], [z["t1"], z["b"]]]
            slow = 0.0
            for (t0, v0), (t1, v1) in itertools.pairwise(keys):
                amp, dt = abs(v1 - v0), t1 - t0
                if dt >= 2.5 and min_amp <= amp <= max_amp:
                    slow += dt
                    if amp / dt > max_rate:
                        fast.append(f"segment {i} ({amp:.3f} in {dt:.1f} s)")
            moving += min(slow, face)
        share = moving / tot if tot else 0.0
        ok = share >= min_share and not fast
        msg = f"breathing {share:.0%} of {tot:.0f} s of full-screen face (want >= {min_share:.0%})" + (f"; too fast to stay unseen: {', '.join(fast[:4])}" if fast else "")
        return ok, msg

    def zoom_pulse(self, within_s: float = 1.5, step: float = 0.03):
        """the camera never dips back and punches in again inside one shot (Kamil 2026-12-06 "tez bylo pulsowanie ekranu":
        9 dip-and-punch moves of 0.3 s in the long's EDL): zoom keys going down then up again within within_s"""
        bad = []
        for i, sg in enumerate(self.edl.get("segments") or []):
            keys = sg.get("zoom", {}).get("keys") if isinstance(sg.get("zoom"), dict) else None
            for a, b, c in zip(keys or [], (keys or [])[1:], (keys or [])[2:]):
                if b[1] < a[1] - step and c[1] > b[1] + step and c[0] - a[0] <= within_s:
                    bad.append(f"segment {i} at {a[0]:.2f}-{c[0]:.2f} s")
        return not bad, f"{len(bad)} zoom pulses: {', '.join(bad[:6])}" if bad else "no zoom pulse"

    def open_on_face(self, min_s: float = 4.0):
        """the long opens on him: no separate screen (full card or the corner tile) before his first sentence ends, and not
        before min_s (Kamil 2026-12-06 "od razu w pierwszych sekundach robisz od razu przejscie na ekran to jest mega
        rozpraszajace nikt tak nie robi na profesjonalnych filmach": the hook card ch0_baza filled the screen from 0.0 s)"""
        words = self.film_words()
        end = next((t for t, w in words if w.endswith((".", "?", "!"))), None)
        if end is None: return False, "no first sentence end in the film's words: the opening cannot be measured"
        nxt = next((t for t, _ in words if t > end), self.len)  # the hook is over when his next sentence starts
        hold = max(min_s, nxt)
        early = sorted((a, b) for a, b in full_spans(self.edl, self.specs) if a < hold - 0.05)
        first = early[0][0] if early else None
        return not early, (f"a screen at {first:.2f} s, before his first sentence ends ({hold:.2f} s): open on his face"
                           if early else f"on his face until {hold:.2f} s (first sentence said)")

    def tail_live(self, max_s: float = 0.6):
        """no frozen frame at the end (Kamil 2026-12-06 "osstatnie 2 sekundy jest jakis freeze na ekranie"): the EDL "tail"
        is padded with the last frame (ffmpeg tpad), so a tail over max_s holds a still picture of him; let the recording
        play to its end instead (the last kept segment longer) or end on the last word"""
        tail = float(self.edl.get("tail") or 0)
        return tail <= max_s, f"tail {tail:g} s of the last frame frozen (want <= {max_s:g} s: play the recording instead)"

    def card_look(self):
        """every text card of a long (keyword, count, name strap, definition, subscribe, end, chapter roadmap / part tag) wears the paper look of the drawn
        scenes (Kamil 2026-12-06 on a dark keyword box in the long's DRY: "tutaj naleciałość w starym stylu"): spec "look":
        "paper" (gfx/cards_lib.mjs paperLook); the dark panels of the old template are the old style"""
        old = sorted({o["id"] for o in self.ovs if self.typ(o) in LOOK_TYPES and self.specs.get(o["id"], {}).get("look") != "paper"})
        return not old, f"{len(old)} text card(s) in the old dark style (want \"look\": \"paper\"): {', '.join(old[:8])}"

    def music_engine_ace(self):
        """the long's music is made for it by the engine the shorts use (ACE-Step, music/ace_bed.py), not the synth fallback
        (Kamil 2026-12-06 "czy realnie sie generuje unikatowa muzyka z silnikiem ktory mamy na longach?": plan_long had no
        music_engine, so make_beds drew the old synth bed). The caption differs from the last film's: music_palette_new"""
        eng = self.plan.get("music_engine")
        if not (isinstance(eng, dict) and eng.get("name") == "ace"):
            return False, 'no "music_engine": {"name": "ace", "caption", "bpm", "key", "seed"} in the plan: the synth fallback plays'
        if str(ROOT / "music") not in sys.path: sys.path.insert(0, str(ROOT / "music"))
        ace = importlib.import_module("ace_bed")
        brief = importlib.import_module("brief")
        why = brief.reason_problems(self.plan.get("music_brief"), eng.get("card"))  # Kamil 2026-12-13: the style is chosen for the film, and the reason is written
        if why: return False, "; ".join(why)
        if eng.get("card"):  # a style card (music/brief.py) writes the caption, as make_beds does
            try: eng = brief.resolve(eng, self.len + 1, self.edl)  # the same call as make_beds
            except ValueError as e: return False, str(e)
        weak = brief.lint(eng.get("caption", ""))  # Kamil 2026-12-13 "styl muzyki mega slaby": S1's caption asked for a drone
        if weak:
            return False, f"weak music caption ({'; '.join(weak)}): use \"card\" from music/style_cards.json"
        try: req = ace.request(eng, self.len + 1)  # the film's own length, as make_beds asks it (30 s passed a 31-min long)
        except ValueError as e: return False, str(e)
        if eng.get("device") == "gpu":  # the GPU route needs gpu-job and no hang HOLD, or make_beds stops later
            hold = Path(os.environ.get("GPU_JOB_HOLD", str(Path.home() / ".cache" / "gpu-job.HOLD")))
            if not shutil.which("gpu-job"):
                return False, "music_engine.device gpu: no gpu-job on PATH (~/.local/bin/gpu-job)"
            if hold.exists():
                return False, f"music_engine.device gpu: {hold} exists (a GPU hang held the queue): check the GPU, remove the file"
        if not (ace.ACE_HOME / (".venv-rocm" if eng.get("device") == "gpu" else ".venv") / "bin" / "python").exists():
            return False, f"no ACE-Step venv at {ace.ACE_HOME} (set ACE_HOME): make_beds would stop"
        n = len(ace.parts(req))
        return True, f"ACE bed {self.len + 1:.0f} s in {n} run{'s' if n > 1 else ''}: {eng.get('caption', '')[:60]!r}"

    def sfx_variety(self, min_kinds: int = 4, max_share: float = 0.3, min_events: int = 6, many: int = 12, many_kinds: int = 6):
        """the sounds follow what each piece does, not one sound for everything (Kamil 2026-12-06 "fx sa jedne i te same a
        rozne przeciez sa animacje i elementy wiec tez powinno to wdl ich natury reagowac"): the drawn scenes' sounds
        (music/scene_sfx.py, as make_beds plays them) use >= min_kinds sounds and none is more than max_share of them"""
        if str(ROOT / "music") not in sys.path: sys.path.insert(0, str(ROOT / "music"))
        sfx = importlib.import_module("scene_sfx")
        sparse = self.plan.get("sfx_density") == "sparse"
        try: names = [n for _o, sp in self.scene_specs() for _t, n in sfx.events(sp, sparse=sparse)]
        except sfx.UnknownSound as e: return False, str(e)
        if len(names) < min_events: return False, f"{len(names)} sounds over {len(self.scene_specs())} drawn scenes (want >= {min_events})"
        cnt = {n: names.count(n) for n in set(names)}
        top = max(cnt, key=lambda n: cnt[n])
        need = many_kinds if len(names) >= many else min_kinds  # Kamil 2026-12-14 "na krzyz 3 fx, same szzz": a film of many sounds needs many families
        ok = len(cnt) >= need and cnt[top] / len(names) <= max_share
        return ok, f"{len(names)} sounds, {len(cnt)} kinds, {top!r} {cnt[top] / len(names):.0%} (want >= {need} kinds, <= {max_share:.0%} one)"

    def named_screens(self, near_s: float = 5.0):
        """a repo, a site or a tool he names is shown as its real screen (Kamil 2026-12-06 "mowimy higher mind i nie
        pokazujesz nagrania ktore pokazuje to z githuba"): every bible.json "screens" entry {"say": regex, "what"} said in the
        film has, within near_s of its first word, a web card or a drawn scene showing a screenshot (panel/post "img")"""
        bible = self.work / "bible.json"
        screens = (load(bible, "bible").get("screens") if bible.exists() else None)
        if not isinstance(screens, list):  # [] = he names none; the key is there so nobody forgets to list them
            return False, 'no "screens" in bible.json: list every repo / site / tool he names, {"say": regex, "what": url or file}'
        words = self.film_words()
        text = " ".join(w for _, w in words).lower()
        starts = list(itertools.accumulate((len(w) + 1 for _, w in words[:-1]), initial=0))  # char offset of each word
        bad = []
        for sc in screens:
            if not (isinstance(sc, dict) and isinstance(sc.get("say"), str)): bad_input(f'bible.json screens: {{"say": regex, "what"}}, got {sc!r}')
            try: m = re.search(sc["say"], text, re.IGNORECASE) if words else None
            except re.error as e: bad_input(f'bible.json screens: "say" {sc["say"]!r} is not a regex ({e})')
            if not m: continue
            t = words[bisect.bisect_right(starts, m.start()) - 1][0]  # the word the match starts in, even mid-word
            shown = [o["id"] for o in self.ovs if o["at"] - near_s <= t <= o["at"] + o["dur"] + near_s and (
                self.typ(o) == "web" or any(isinstance(e, dict) and e.get("img") for e in self.specs.get(o["id"], {}).get("els") or []))]
            if not shown: bad.append(f"{sc['say']!r} said at {t:.0f} s, no real screen of {sc.get('what', '?')} near it")
        return not bad, "; ".join(bad) or f"{len(screens)} named screens shown"

    def effect_spread(self):
        """every kind of effect the film uses is spread over the film, not spent in its first minutes (Kamil 2026-11-10:
        "na poczatku sa jakies efekty potem juz o nich zapominasz"). Kinds: SPREAD_TYPES cards, cards behind the speaker,
        punch-ins. A kind used >= SPREAD_ALL times must be in every third of the film, used 2-3 times in two thirds; a
        kind used once and a film under SPREAD_MIN_S are not judged."""
        if self.len < SPREAD_MIN_S: return True, ""
        kinds: dict[str, list[float]] = {"punch": punches(self.edl)}
        for o in self.ovs:
            if self.typ(o) in SPREAD_TYPES: kinds.setdefault(self.typ(o), []).append(o["at"])
            if "behind" in self.specs.get(o["id"], {}): kinds.setdefault("behind", []).append(o["at"])
        bad = []
        for kind, at in sorted(kinds.items()):
            if len(at) < 2: continue
            hit = {min(int(t / self.len * 3), 2) for t in at}
            need = 3 if len(at) >= SPREAD_ALL else 2
            if len(hit) < need:
                gone = ", ".join(SPREAD_NAMES[i] for i in range(3) if i not in hit)
                bad.append(f"{kind} ({len(at)}x) missing in the {gone} third")
        return not bad, "; ".join(bad)

    def behind_cover_max(self):
        """the worst share of a "behind" text card the speaker hides (behind.py writes <id>.cover.json next to the card);
        "behind": {"drawing": true} (a drawn object, Kamil 2026-11-05 "narysuj szlaban") is not text and is left out;
        a card with no measure counts as fully hidden (phase "behind": run_v4.sh checks it right after behind.py)"""
        gfx = Path(self.plan.get("gfx_dir") or "gfx")
        gfx = gfx if gfx.is_absolute() else self.work / gfx
        got = []
        for o in self.ovs:
            bh = self.specs.get(o["id"], {}).get("behind")
            if not isinstance(bh, dict) or bh.get("drawing"): continue  # a drawing may hide behind him (depth); the limit is for text
            try: c = float(json.loads((gfx / f"{o['id']}.cover.json").read_text())["covered"])
            except (OSError, ValueError, KeyError, TypeError): c = 1.0
            got.append((c, o["id"]))
        got.sort(reverse=True)  # worst first; the limit is the checklist's value, not repeated here
        return (round(got[0][0], 3) if got else 0.0), ("hidden: " + ", ".join(f"{i} {c:.0%}" for c, i in got)) if got else ""
    def meme_cards(self): return sum(self.typ(o) in ("meme", "sticker") for o in self.ovs)

    def meme_review(self, max_age: int = 8, window: float = 6.0, said_share: float = 0.6):
        """Kamil note 19 (2026-11-05, long v2): a meme must fit the sentence and be current. Every meme/sticker card on screen
        has plan "meme_review" {"<card id>": {"sentence", "why", "year", "source"}}: the sentence is said while the card is up
        (said_share of its words from `window` s before to 2 s after), "why" says why it fits, a picture meme names the year it
        started and a source URL, at most max_age years ago (args in style/checklist.json); our own toon needs no year"""
        cards = [o for o in self.ovs if self.typ(o) in ("meme", "sticker")]
        if not cards: return True, "no meme cards"
        rev, bad, now = self.plan.get("meme_review") or {}, [], datetime.datetime.now(datetime.UTC).year
        if not isinstance(rev, dict): return False, f'plan "meme_review" = {{"<card id>": {{...}}}}, got {type(rev).__name__}'
        for o in cards:
            r, sp, cid = rev.get(o["id"]), self.specs.get(o["id"], {}), o["id"]
            if not isinstance(r, dict): bad.append(f'{cid}: no plan meme_review entry {{"sentence", "why", "year", "source"}}'); continue
            words = [w for w in map(norm_word, str(r.get("sentence", "")).split()) if len(w) >= 3]
            heard = [norm_word(w) for t, w in self.film_words() if o["at"] - window <= t <= o["at"] + self.ov_dur(o) + 2]
            got = in_order(words, heard)  # in the order said, not a bag of common words found anywhere (review 2026-11-09)
            if not words: bad.append(f'{cid}: "sentence" = the line the meme illustrates')
            elif got < said_share * len(words): bad.append(f"{cid}: the sentence is not said while the card is up ({got}/{len(words)} words in order)")
            if len(str(r.get("why", "")).strip()) < 15: bad.append(f'{cid}: "why" = why this meme fits that sentence (>= 15 characters)')
            bad += meme_roles_problems(cid, sp, r.get("roles"))
            if sp.get("toon") is not None: continue  # our own drawing: no age, no source
            y = r.get("year")
            if not (isinstance(y, int) and 1990 <= y <= now): bad.append(f'{cid}: "year" = the year the meme started, got {y!r}')
            elif now - y > max_age: bad.append(f"{cid}: the meme is from {y}, more than {max_age} years old (note 19: change it)")
            if not re.match(r"https?://\S+\.\S+", str(r.get("source", ""))): bad.append(f'{cid}: "source" = a URL for the year (e.g. its knowyourmeme page)')
        return not bad, "; ".join(bad[:6]) or f"{len(cards)} memes reviewed"
    # a separate screen too often "rozprasza" (Kamil 2026-11-05, v2 long: 62 full-screen cards, every 21 s, 63 % of the time)
    def full_screen_share(self):
        sp = full_spans(self.edl, self.specs)
        return round(sum(b - a for a, b in sp) / max(self.len, 1e-9), 3), f"{len(sp)} separate screens, {sum(b - a for a, b in sp):.0f} s of {self.len:.0f} s"

    # the bare face: nothing of the EDL on top of it (course author study CCC, n=1: 18-26 % of a lesson is the bare face)
    def face_full(self):
        """share of the long where no overlay (card, float, sticker, scene, lower, chap, end) and no b-roll is on screen"""
        covered, end = 0.0, 0.0
        for a, b in sorted(cover_spans(self.edl)):
            a, b = max(a, end, 0.0), min(b, self.len)  # union, clipped to the film
            if b > a: covered += b - a
            end = max(end, b)
        bare = max(self.len - covered, 0.0)
        return round(bare / max(self.len, 1e-9), 3), (f"{bare:.0f} s of {self.len:.0f} s with nothing on the face; more cards beside the "
                                                      "face (float, kw, sticker) lower it")

    def full_screen_min_gap(self):
        sp = full_spans(self.edl, self.specs)
        gaps = sorted((b2 - a1, a1) for (_, a1), (b2, _) in itertools.pairwise(sp))  # (gap, where it starts)
        if not gaps: return 999.0, ""
        return round(gaps[0][0], 1), "shortest: " + ", ".join(f"{g:.1f} s at {t:.0f} s" for g, t in gaps[:5])

    def cards_shorter_than_reading(self, skip_types=UNTIMED, **rates):
        """cards on screen for less than their reading time (reading_need; Kamil 2026-11-05: "nie zdąży się przeczytać")"""
        short = []
        for o in self.ovs:
            sp = self.specs.get(o["id"], {})
            if sp.get("type") in skip_types: continue
            need = reading_need(sp, **rates)
            if o["dur"] < need - 1e-6: short.append((need - o["dur"], o["id"], o["dur"], need))
        short.sort(reverse=True)
        return len(short), ", ".join(f"{i} {d:.1f} s < {n:.1f} s" for _, i, d, n in short[:6])

    # Negacz (REF-long-negacz.md L1): as much time under scenes as ours (65 %), but 1.3 switches a minute, a scene block
    # 16 s median, the speaker back for 7 s median (3 s p25); ours v2: 2.9 a minute
    def face_windows_head_tracked(self):
        """the PiP windows and corner circles of this film are cut from the recording around the head (assemble.py
        head_track); an EDL without the key keeps the old crop of the zoomed picture for old films"""
        n = sum(1 for o in self.edl.get("overlays", []) if o.get("pip") or o.get("corner"))
        return (self.edl.get("head_track") is True or n == 0), f"{n} face windows, head_track {self.edl.get('head_track', False)}"

    def gfx_lead_early(self):
        """graphics enter before their word (plan "gfx_lead" <= -0.1 s, build_edl.py); a film without graphics passes"""
        lead = self.edl.get("gfx_lead")
        ok = not self.ovs or (isinstance(lead, (int, float)) and not isinstance(lead, bool) and -0.5 <= lead <= -0.1)
        return ok, f"gfx_lead {lead!r} (want -0.5 to -0.1 s), {len(self.ovs)} cards"

    def counts_match(self):
        """the count he says while a card comes in is the count on the card (count_check.py)"""
        # imported here: viewer_pack pulls OpenCV, which the other items do not need
        from viewer_pack import film_words
        words = load(self.work / self.plan["words"], "words json")["transcription"]
        bad = count_check.problems(self.ovs, self.specs, film_words(words, self.edl["segments"]))
        return not bad, "; ".join(bad[:6]) or f"{len(self.ovs)} cards"

    def screen_switches_per_min(self):
        sp = full_spans(self.edl, self.specs)
        return round(len(sp) / max(self.len / 60, 1e-9), 2), f"{len(sp)} separate screens in {self.len / 60:.1f} min"

    def screen_block_median(self):
        d = sorted(b - a for a, b in full_spans(self.edl, self.specs))
        return (round(d[len(d) // 2], 1), f"blocks {d[0]:.1f}-{d[-1]:.1f} s") if d else (999.0, "")


    def lower_matches_brand(self):
        want = load(BRAND, "style/brand.json")["lower_sub"]
        subs = [self.specs[o["id"]].get("sub", "") for o in self.ovs if self.typ(o) == "lower"]
        ok = want in subs
        return ok, "" if ok else f"lower third sub {subs or 'missing'} != {want!r} (style/brand.json)"

    def music_palette_set(self): return isinstance(self.plan.get("music_palette"), dict)

    def music_palette_new(self):
        pal = self.plan.get("music_palette")
        if not isinstance(pal, dict): return False, "no music_palette in the plan: the old bed, the same in every film"
        # the values make_beds refuses, refused before the render (D7 2026-12-05: "B flat major" + key 9 failed only at beds)
        if type(pal.get("key", 0)) is not int or not -6 <= pal.get("key", 0) <= 6:
            return False, f"music_palette.key: whole semitones -6..6 (music/gen_music.py --key), got {pal.get('key')!r}"
        eng = self.plan.get("music_engine")
        if isinstance(eng, dict) and eng.get("name") == "ace":
            if str(ROOT / "music") not in sys.path: sys.path.insert(0, str(ROOT / "music"))
            ace_bed = importlib.import_module("ace_bed")  # the ACE-Step request make_beds sends: its checks, run before the render
            try:
                if eng.get("card"): eng = importlib.import_module("brief").resolve(eng, self.len + 1, self.edl)  # as make_beds
                ace_bed.request(eng, self.len + 1)  # the film's own length, as make_beds sends it
            except ValueError as e: return False, f"{e} (make_beds stops on it: ACE_FALLBACK=synth only by hand)"
        led = load(LEDGER, "music ledger (render/music_ledger.json, written by make_beds.py)") if LEDGER.exists() else {}
        if not isinstance(led, dict): bad_input(f"music ledger {LEDGER}: an object of entries, got {type(led).__name__}")
        # a fragment test folder is a piece of a film, not the last film (2026-11-14: the fragment of this long refused the long)
        others = [v for v in led.values() if isinstance(v, dict) and v.get("work") != str(self.work.resolve())
                  and not (Path(str(v.get("work") or "/nowhere")) / "FRAGMENT.json").exists()]
        others = [{**v, "publish_at": _publish_at(v)} for v in others]
        # the other dated shorts of this film's series, rendered or not: sibling work dirs with a "publish_at" file, named
        # work_<kind>NN_<date>_<film> with the same <film> (another naming finds none, and only the ledger is compared)
        series = self.work.resolve().name.split("_", 3)[-1]
        scheduled = [_publish_at({"work": str(pf.parent)}) for pf in self.work.resolve().parent.glob(f"work_*_{series}/publish_at")]
        return music_repeat(eng, pal, others, _publish_at({"work": str(self.work)}) or utc_time(self.plan.get("publish_at"), "the plan's \"publish_at\""), scheduled)

    def meme_fresh(self):
        """no meme template twice in the film or in the last meme_ledger.RECENT other films (Kamil 2026-11-22: "te same memy ciagle")"""
        try: seen = meme_ledger.recent(self.work)
        except (ValueError, TypeError) as e: bad_input(str(e))
        bad = meme_ledger.problems(meme_ledger.used(self.plan.get("gfx") or [], self.specs), seen)
        return not bad, "; ".join(bad)

    def music_moods(self): return len(self.plan.get("music_moods") or [])
    def sfx_style_v2(self): return self.plan.get("sfx_style") == "v2"
    def has_end_card(self): return any(self.typ(o) == "end" for o in self.ovs)

    # ---- round 2 long research (creator-study/round2/PLAN2.md L1-L24); each item names its ledger id ----
    def film_word_spans(self) -> list[tuple[float, float]]:
        """(film start, film end) of every kept word, sorted by film time (EDL pieces may play out of source order)"""
        if not hasattr(self, "_fws"):
            raw = load(self.work / self.plan["words"], "words")["transcription"] if self.plan.get("words") else []
            segs, ex = self.edl["segments"], exact(self.edl)
            kept = lambda t: any(sg["in"] <= t <= sg["out"] for sg in segs)
            self._fws = [(src2out(segs, w["offsets"]["from"] / 1000, ex), src2out(segs, w["offsets"]["to"] / 1000, ex)) for w in raw
                         if w.get("text", "").strip() and kept(w["offsets"]["from"] / 1000)]
            self._fws.sort()
        return self._fws

    def film_words(self) -> list[tuple[float, str]]:
        """(film time, word) of every word the cut keeps (its start inside a kept piece)"""
        if not hasattr(self, "_fw"):
            raw = load(self.work / self.plan["words"], "words")["transcription"] if self.plan.get("words") else []
            segs, ex = self.edl["segments"], exact(self.edl)
            kept = lambda t: any(sg["in"] <= t <= sg["out"] for sg in segs)
            self._fw = [(src2out(segs, w["offsets"]["from"] / 1000, ex), w["text"].strip()) for w in raw
                        if w.get("text", "").strip() and kept(w["offsets"]["from"] / 1000)]
        return self._fw

    def scenes_valid(self):
        """the drawn scenes this film shows pass gfx/scene_check.mjs (spec rules, clashes): run_v4.sh stops at that step
        otherwise, after every role signed off (2026-11-09: 8 of 18 short plans had 'canvas_zoom runs into the camera move')"""
        import tempfile
        used = {o["id"] for o in self.ovs}
        scenes = [sp for i, sp in self.specs.items() if i in used and sp.get("type") == "scene"]
        if not scenes: return True, "no drawn scene"
        # the file sits in the work dir: scene_check resolves prop files ("file:pp/barrier.svg") next to the spec file
        # (short "bramka" 2026-12-05: from a temp dir every file prop was "missing")
        with tempfile.NamedTemporaryFile("w", dir=self.work, prefix=".fc-scenes-", suffix=".json", encoding="utf-8") as fh:
            fh.write(json.dumps(scenes, ensure_ascii=False))
            fh.flush()
            try:
                r = subprocess.run(["node", str(ROOT / "gfx" / "scene_check.mjs"), fh.name], capture_output=True, text=True,
                                   timeout=900, check=False)
            except (OSError, subprocess.TimeoutExpired) as e:
                return False, f"gfx/scene_check.mjs did not run: {e}"
        lines = (r.stdout + r.stderr).strip().splitlines()
        msg = next((x for x in lines if x.startswith("Error")), None) or next((x for x in lines if "scene_check:" in x), lines[-1] if lines else "")
        return r.returncode == 0, msg or f"gfx/scene_check.mjs exit {r.returncode}, no output"

    def retakes_left(self, n: int = 4, window: float = 20.0):
        """Kamil 2026-11-09 "jak dwa razy coś mówię, bo się pomyliłem, to wytnij i zostaw lepszą wersję": the same n words
        said twice within `window` s of FILM time = a retake the cut kept (retakes.py; retake_check.py hears the cut itself,
        for a take the source transcript lost). A repeat on purpose is named in plan "retakes_ok", one phrase at a time"""
        bad, wrong = retakes.problems(self.film_words(), self.plan, n, window)
        detail = (["retake kept (cut the worse take, or name it in plan retakes_ok): " + "; ".join(bad[:8])] if bad else []) + wrong
        return not bad and not wrong, "; ".join(detail) or "no phrase said twice"

    def swallowed_words(self, min_s: float = SWALLOW_MIN_S, per_letter: float = SWALLOW_PER_LETTER):
        """Kamil 2026-12-05 (short 1, NOTES_LOG 120): "3 razy mówię i piszę to tym samym": whisper merged three takes into
        one, so retakes_left (same words twice) and retake_check saw nothing; the merged words last far too long ("samym"
        2.18 s, "to" 1.62 s, "pisze" 1.31 s). A kept word >= min_s AND >= per_letter s a letter = takes hidden inside it
        (measured on 805 kept words of our shorts: only those 3 pass both; slow stressed words stay under 0.23 s a letter).
        Fix: find the takes (silencedetect -40 dB 0.12 s on the source), put the words on the best take and cut the rest;
        a word said slowly on purpose = plan "slow_ok" [{"i": index, "word": its text, "why": reason}]; the word must still be
        at that index (a new transcript shifts indexes: the waiver then fails, it never moves to another word; pg-review r3)"""
        if not self.plan.get("words"): return False, "plan has no \"words\": nothing measured (the transcript of the cut is needed)"
        raw = load(self.work / self.plan["words"], "words")["transcription"]
        slow = self.plan.get("slow_ok", [])
        norm = lambda t: re.sub(r"[^\wąćęłńóśźż]", "", str(t), flags=re.IGNORECASE).lower()
        if not isinstance(slow, list): return False, "plan \"slow_ok\" = a list of {\"i\", \"word\", \"why\"}"
        wrong = [f"slow_ok {e!r}: needs i (a word index), word, why (>= 10 chars)" for e in slow
                 if not (isinstance(e, dict) and isinstance(e.get("i"), int) and e.get("word") and len(str(e.get("why", "")).strip()) >= 10)]
        wrong += [f"slow_ok word {e['i']} is {raw[e['i']].get('text', '').strip()!r} now, not {e['word']!r} (new transcript?)" if 0 <= e["i"] < len(raw)
                  else f"slow_ok word {e['i']} is outside the transcript ({len(raw)} words)"
                  for e in slow if isinstance(e, dict) and isinstance(e.get("i"), int) and e.get("word")
                  and not (0 <= e["i"] < len(raw) and norm(raw[e["i"]].get("text", "")) == norm(e["word"]))]
        if wrong: return False, "; ".join(wrong[:6])
        segs = self.edl["segments"]
        ok = {e["i"] for e in slow}
        bad = []
        for i, w in enumerate(raw):
            t0, t1 = w["offsets"]["from"] / 1000, w["offsets"]["to"] / 1000
            letters = len(re.sub(r"[^\wąćęłńóśźż]", "", w.get("text", ""), flags=re.IGNORECASE))
            if i in ok or not letters or not any(sg["in"] <= t0 <= sg["out"] for sg in segs): continue
            if t1 - t0 >= min_s and (t1 - t0) / letters >= per_letter:
                bad.append(f"word {i} {w['text'].strip()!r} lasts {t1 - t0:.2f} s at {t0:.2f} s of the source")
        return not bad, ("takes hidden in a word (whisper merged retakes; cut to the best take, or plan slow_ok): " + "; ".join(bad[:6])) if bad else "no word swallows a take"

    def story(self) -> dict:
        p = self.work / "story.json"
        return load(p, "story.json") if p.exists() else {}

    def word_at(self, i: int) -> float | None:
        """film time of source word index i (None when cut out or out of range)"""
        raw = load(self.work / self.plan["words"], "words")["transcription"] if self.plan.get("words") else []
        if not (isinstance(i, int) and 0 <= i < len(raw)): return None
        t = raw[i]["offsets"]["from"] / 1000
        return src2out(self.edl["segments"], t, exact(self.edl)) if any(sg["in"] <= t <= sg["out"] for sg in self.edl["segments"]) else None

    def pace_flat(self, block_s: float = 300, drift: float = 0.15, pause_s: float = 1.5):
        """L2: no 5-minute block more than 15 % off the film's median words per minute, no pause over 1.5 s with nothing on
        screen (cards, b-roll, punches). No absolute threshold: Polish creators 114-164 wpm (KS, KO, RS), only a reference"""
        fw = self.film_words()
        if len(fw) < 20: return False, "no words of the film (plan \"words\")"
        blocks = [sum(1 for t, _ in fw if k * block_s <= t < (k + 1) * block_s) / (min(block_s, self.len - k * block_s) / 60)
                  for k in range(int(self.len // block_s) + (self.len % block_s > 60))]
        med = sorted(blocks)[len(blocks) // 2] if blocks else 0
        bad = [f"block {k * block_s / 60:.0f}-{(k + 1) * block_s / 60:.0f} min {b:.0f} wpm vs median {med:.0f}" for k, b in enumerate(blocks)
               if med and abs(b - med) / med > drift]
        spans = cover_spans(self.edl) + [(t, t + 0.6) for t in punches(self.edl)]
        for (_, a), (b, _) in itertools.pairwise(self.film_word_spans()):  # a pause = one word's end to the next one's start
            if b - a > pause_s and not any(x <= a + 0.3 and y >= b - 0.3 for x, y in spans):
                bad.append(f"pause {b - a:.1f} s at {a:.0f} s with nothing on screen")
        return not bad, "; ".join(bad[:6]) or f"{len(blocks)} blocks around {med:.0f} wpm"

    def content_parts(self) -> list[tuple[str, float, float]]:
        free = self.no_chap()
        return [p for p in self.parts() if p[0] not in free]

    def roadmap_in_opening(self, within: float = 50):
        """L3: in the first 50 s the number of parts is said and a list card shows that many items (Hormozi, Graham:
        the viewer knows the road). Parts marked "roadmap": true in story.json = the ones the speaker announces ("trzy pomysły"
        in a 13-chapter film, Kamil 2026-11-09: no skip, the road he names is listed); without marks every content part counts"""
        p = self.work / "story.json"
        marked = {pt.get("title", pt.get("id", "?")) for pt in (load(p, "story.json").get("parts", []) if p.exists() else [])
                  if isinstance(pt, dict) and pt.get("roadmap") is True}
        content = {t for t, _, _ in self.content_parts()}
        if marked - content: return False, f'"roadmap": true on a part without a chapter: {", ".join(sorted(marked - content))}'
        n = len(marked) if marked else len(content)
        if n < 2: return False, f"{n} {'announced' if marked else 'content'} parts in story.json"
        said = {NUMBER_WORDS.get(norm_word(w), -1) for t, w in self.film_words() if t <= within}
        lists = [len(self.specs[o["id"]].get("items", [])) for o in self.ovs if o["at"] <= within and self.typ(o) == "list"]
        bad = ([f"the number {n} is not said in the first {within:.0f} s"] if n not in said else []) + \
              ([f"no list card with {n} items in the first {within:.0f} s (got {lists or 'none'})"] if n not in lists else [])
        return not bad, "; ".join(bad) or f"{n} parts said and listed"

    def first_part_at(self):
        """L4: film time where the first content part starts (the bridge sentence ending the intro = its start_word)"""
        cp = self.content_parts()
        return round(cp[0][1], 1) if cp else self.len

    def end_ok(self):
        """L5: plan "end": "platform" = no full card in the last 20 s, tail <= 1 s, the next film named in the last 30 s and
        plan "next_video"; without the key: an end card, as before (long.end)"""
        if self.plan.get("end") != "platform": return self.has_end_card(), "end card" if self.has_end_card() else "no end card"
        full = [o["id"] for o in self.ovs if o["at"] + o["dur"] > self.len - 20 and gfx_types.is_full(self.specs.get(o["id"], {}))]
        tail = float(self.edl.get("tail", 0) or 0)
        said = " ".join(w.lower() for t, w in self.film_words() if t >= self.len - 30)
        bad = ([f"full cards in the last 20 s: {', '.join(full)}"] if full else []) + ([f"tail {tail:.1f} s > 1"] if tail > 1 else []) + \
              ([] if re.search(r"następn\w* (film|odcin)|kolejn\w* (film|odcin)", said) else ["the next film is not named in the last 30 s"]) + \
              ([] if str(self.plan.get("next_video", "")).strip() else ['no plan "next_video"'])
        return not bad, "; ".join(bad) or "platform end"

    def mid_cta(self, lo: float = 0.15, hi: float = 0.85, max_s: float = 45, chap_gap: float = 3):
        """L6: at most one offer CTA in the middle (15-85 % of the film, <= 45 s, carried by a lower card with a URL, ends
        >= 3 s before the next chap card); story.json "cta_after_part": k asks for one right after part k"""
        mids = [o for o in self.ovs if (self.typ(o) == "cta" or self.specs.get(o["id"], {}).get("cta")) and not self.is_subscribe(o)]
        mids = [o for o in mids if lo * self.len <= o["at"] <= hi * self.len]  # a subscribe card is not an offer (subscribe_mid)
        want = self.story().get("cta_after_part")
        bad = [f"{len(mids)} offer CTAs in the middle (max 1)"] if len(mids) > 1 else []
        chaps = sorted(o["at"] for o in self.ovs if self.typ(o) == "chap")
        for o in mids:
            sp, end = self.specs.get(o["id"], {}), o["at"] + o["dur"]
            if o["dur"] > max_s: bad.append(f"{o['id']} {o['dur']:.0f} s > {max_s:.0f}")
            if not re.search(r"https?://|\w+\.(pl|com|dev|io)\b", json.dumps(sp, ensure_ascii=False)): bad.append(f"{o['id']} has no URL")
            nxt = next((c for c in chaps if c > o["at"]), None)
            if nxt is not None and nxt - end < chap_gap: bad.append(f"{o['id']} ends {nxt - end:.1f} s before a chapter")
        if want is not None:
            cp = self.content_parts()
            if not mids: bad.append(f"story.json cta_after_part {want}: no CTA in the middle")
            elif isinstance(want, int) and 0 <= want < len(cp) and not cp[want][2] - 5 <= mids[0]["at"] <= cp[want][2] + 60:
                bad.append(f"{mids[0]['id']} not right after part {want} ({cp[want][0]})")
        return not bad, "; ".join(bad) or f"{len(mids)} mid CTA"

    def recap(self, max_s: float = 10):
        """L7: a recap before the end: a story part of kind "recap"/"combine", or a card with "recap": true (the opening map
        with every item lit, <= 10 s) in the last fifth"""
        if any(isinstance(p, dict) and p.get("kind") in ("recap", "combine") for p in self.story().get("parts", [])): return True, "recap part"
        rc = [o for o in self.ovs if self.specs.get(o["id"], {}).get("recap") and o["at"] >= 0.8 * self.len]
        if not rc: return False, "no recap part or recap card in the last fifth"
        long_ = [o["id"] for o in rc if o["dur"] > max_s]
        return not long_, f"recap cards over {max_s:.0f} s: {', '.join(long_)}" if long_ else f"recap card {rc[0]['id']}"

    def proof_early(self, within: float = 15):
        """L15: the first proof (a web shot, scene, slide or b-roll from the film's own material) within 15 s"""
        ev = [o["at"] for o in self.ovs if self.typ(o) in ("web", "scene", "slide")] + [b.get("at", 1e9) for b in self.edl.get("broll", [])]
        first = min(ev, default=None)
        return first is not None and first <= within, f"first proof at {first:.1f} s" if first is not None else "no web/scene/slide/b-roll"

    def web_marked(self, min_s: float = 6):
        """L16a: a web card on screen >= 6 s marks what to look at (spec "find": the text the marker underlines)"""
        bad = [o["id"] for o in self.ovs if self.typ(o) == "web" and o["dur"] >= min_s and not self.specs[o["id"]].get("find")]
        return not bad, f"web cards >= {min_s:.0f} s without \"find\": {', '.join(bad[:6])}" if bad else "web cards marked"

    def end_bookend(self, span: float = 30):
        """L18: the end shows again a picture from the first 30 s (same card, or a spec "bookend": <first card id>)"""
        def sig(o: dict) -> str:
            sp = self.specs.get(o["id"], {})
            return sp.get("src") or sp.get("img") or sp.get("shot") or sp.get("url") or o["id"]
        first = {sig(o) for o in self.ovs if o["at"] < span} | {o["id"] for o in self.ovs if o["at"] < span}
        last = [o for o in self.ovs if o["at"] >= self.len - span]
        hit = [o["id"] for o in last if sig(o) in first or self.specs.get(o["id"], {}).get("bookend") in first]
        return bool(hit), f"bookend {hit[0]}" if hit else f"no card of the first {span:.0f} s comes back in the last {span:.0f} s"

    def prompt_shown_at(self) -> list[float]:
        """film times a command / prompt comes on screen: a kw or slide card, or a scene's win / term / chat piece (the
        prompt written out where it is used, gfx_events.piece_at)"""
        out = []
        for o in self.ovs:
            if self.typ(o) in ("kw", "slide"): out.append(o["at"])
            elif self.typ(o) == "scene":
                out += [o["at"] + gfx_events.piece_at(e) for e in self.specs.get(o["id"], {}).get("els", [])
                        if isinstance(e, dict) and e.get("k") in ("win", "term", "chat")]
        return out

    def action_words_shown(self, near: float = 2):
        """L23: a story part's "action_word" (where the command / prompt to try is said) has a kw or slide card within 2 s"""
        bad, n = [], 0
        for p in self.story().get("parts", []):
            if not isinstance(p, dict) or "action_word" not in p: continue
            n += 1; t = self.word_at(p["action_word"])
            if t is None: bad.append(f"{p.get('id')}: action_word {p['action_word']} cut out"); continue
            if not any(abs(a - t) <= near for a in self.prompt_shown_at()): bad.append(f"{p.get('id')}: no kw/slide card or prompt piece at {t:.0f} s")
        return n > 0 and not bad, "; ".join(bad) or (f"{n} action words shown" if n else "no part has an \"action_word\"")

    def framing_changes(self, max_still: float = 45):
        """round 2 L10 ("a second camera from one"): plan zoom_every_s / part_framing used (build_edl edl.framing) and no
        stretch longer than 45 s without a framing change, card or punch (the planned value; face_track may soften it)"""
        used = self.edl.get("options_used", {})
        if not ("zoom_every_s" in used or "part_framing" in used): return False, "plan has neither zoom_every_s nor part_framing"
        fr = self.edl.get("framing", {})
        ms = fr.get("max_still")
        return (ms is None or ms <= max_still), f"{fr.get('changes', '?')} framing changes, longest still {ms} s"

    def said_rows(self, o: dict) -> list[str]:
        """rows of a scene's term / win / file pieces that the speaker says while the card is up (>= 2 of the row's words
        of >= 4 letters, or its only one): those are the lines a read-along lights"""
        said = {norm_word(w) for t, w in self.film_words() if o["at"] <= t <= o["at"] + self.ov_dur(o)}
        out = []
        for e in self.specs.get(o["id"], {}).get("els", []):
            if not (isinstance(e, dict) and e.get("k") in ("term", "win", "file")): continue
            for r in [*(e.get("rows") or []), *(e.get("out") or [])]:
                t = r.get("t") if isinstance(r, dict) else r
                if not isinstance(t, str) or t.startswith("~"): continue
                cw = {norm_word(w) for w in t.split() if len(norm_word(w)) >= 4}
                if cw and len(cw & said) >= min(2, len(cw)): out.append(t)
        return out

    def read_along_used(self):
        """round 2 L16b: a code / window line the speaker reads out is lit when said (overlay "read_along"); lines nobody
        says (placeholders, a window he only points at) need none"""
        need = [o for o in self.ovs if self.typ(o) == "scene" and self.said_rows(o)]
        bad = [f"{o['id']} ({self.said_rows(o)[0][:30]!r})" for o in need if not o.get("read_along")]
        return not bad, f"lines said without read_along: {', '.join(bad[:6])}" if bad else f"{len(need)} scenes with said lines read along"

    def ov_dur(self, o: dict) -> float:
        return float(o.get("dur") or self.specs.get(o["id"], {}).get("dur") or 0)

    def list_said(self, near: float = 90):
        """round 2 L8: a list of >= 3 items brings each item on its word (plan "item_words" -> overlay "items_said", or the
        scene item cues "items"), and two list cards within 90 s are one stacked list ("upto" / "dim_done", EDL variant)"""
        lists = sorted((o for o in self.ovs if self.typ(o) == "list"), key=lambda o: o["at"])
        bad = [f"{o['id']}: {len(self.specs[o['id']].get('items', []))} items not timed to their words (plan item_words)"
               for o in lists if len(self.specs[o["id"]].get("items", [])) >= 3 and not (o.get("items_said") or o.get("items"))]
        bad += [f"{a['id']} + {b['id']} {b['at'] - a['at']:.0f} s apart: one stacked list (upto / dim_done)"
                for a, b in itertools.pairwise(lists) if b["at"] - a["at"] <= near and not (a.get("variant") or b.get("variant"))]
        return not bad, "; ".join(bad[:6]) or f"{len(lists)} list cards"

    def chap_roadmap(self):
        """round 2 L9: every part card is the drawing of the opening map (chap_style "roadmap" / "part_tag", EDL variant)"""
        chaps = [o for o in self.ovs if self.typ(o) == "chap"]
        if not chaps: return False, "no chap cards"
        bad = [o["id"] for o in chaps if o.get("variant") not in ("roadmap", "part_tag")]
        return not bad, f"chap cards without chap_style: {', '.join(bad[:6])}" if bad else f"{len(chaps)} chap cards drawn as the map"

    CUE_DEFINE = re.compile(r"^(czyli|znaczy)$", re.IGNORECASE)
    CUE_NOTE = re.compile(r"^(opisie|opisu|zastrze\w*|link(?:i|u|a|iem|ach|ów)?)$", re.IGNORECASE)  # "link", "linku"...; not "LinkedIn"
    SRC_NOTE = re.compile(r"\bw opisie\b", re.IGNORECASE)  # a web card's source line that carries the pointer ("link w opisie"); review 2026-11-10: not "LinkedIn"

    def define_used(self):
        """round 2 L12: a term the speaker explains ("czyli", "to znaczy") gets a define card (lower + "define": term +
        definition >= 6 s); a film that says none of the cues needs none"""
        cues = [t for t, w in self.film_words() if self.CUE_DEFINE.match(w.strip(".,!?"))]
        n = sum(1 for o in self.ovs if o.get("variant") == "define")
        return n > 0 or not cues, f"{n} define cards, {len(cues)} cue words (czyli / to znaczy)"

    def note_used(self, near: float = 10):
        """round 2 L21: a pointer said aloud ("w opisie", "link", "zastrzeżenie") shows a note card (or the cta) within
        10 s, so a viewer who only reads still gets it; a web card whose source line says it ("... · link w opisie", the
        screen of the repo being pointed to, 2026-11-10 w_repo) shows the pointer too"""
        cues = [t for t, w in self.film_words() if self.CUE_NOTE.match(w.strip(".,!?"))]
        shown = [o["at"] for o in self.ovs if o.get("variant") == "note" or self.typ(o) == "cta"
                 or (self.typ(o) == "web" and self.SRC_NOTE.search(str(self.specs.get(o["id"], {}).get("src", ""))))]
        bad = [t for t in cues if not any(abs(a - t) <= near for a in shown)]
        return not bad, f"said without a note card at {', '.join(f'{t:.0f} s' for t in bad[:6])}" if bad else f"{len(cues)} pointers, all shown"

    def is_subscribe(self, o: dict) -> bool:
        """a cta card that asks to subscribe to the channel (its text), not an offer with a link"""
        return self.typ(o) == "cta" and re.search(r"(?i)subskryb|subscribe", str(self.specs.get(o["id"], {}).get("text", ""))) is not None

    def subscribe_said(self) -> list[float]:
        """film seconds at which he invites the viewer to subscribe or follow: "subskrybuj", "zasubskrybujcie", "suba", and
        "obserwować / obserwuj" and "subskrypcji" when the channel, "mnie" or an invitation stands within six words (he also "observes the
        market"); mentions closer than SUB_GAP_S to the one before belong to the same invitation"""
        fw = self.film_words(); out: list[float] = []
        for i, (t, w) in enumerate(fw):
            n = norm_word(w)
            hit = bool(re.match(r"(za)?subskry[bp]|suba$|subie$", n))  # subskrybuj, subskrypcji (not the paid "subskrypcja" of a tool: see near)
            near = " ".join(norm_word(x) for _t, x in fw[max(0, i - 6):i + 7])
            if hit and n.startswith("subskryp"): hit = bool(re.search(r"zaprasz|zach[eę]c|kana[lł]", near))  # "subskrypcja Claude'a" is a bill
            if not hit and re.match(r"(za)?obserw(uj|owa)", n):
                hit = bool(re.search(r"zaprasz|zach[eę]c|kana[lł]|\bmnie\b|profil", near))
            if hit and (not out or t - out[-1] >= SUB_GAP_S): out.append(t)
        return out

    def subscribe_mid(self, lo: float = 0.25, hi: float = 0.7):
        """Kamil 2026-11-15 (note 53): "subskrybowanie kanału gdzieś możesz w jakimś sensownym momencie wrzucić raz": a
        subscribe card (cta whose text asks to subscribe) between lo and hi of the film, after the viewer got something
        (2026-11-04 long: its only one was at 22:02 of 22:24, under the outro).
        Kamil 2026-12-14 (17:16 of the koszt AI long, NOTES_LOG 207): "mowie zapraszam go obserwowac to moglbys ... kamil jan
        miniaturka subscribe i dzwoneczek sie wlacza ... drugie subscription ... z malym odstepem czasu to nie wlaczaj
        subscription pod rzad": every invitation he says gets a subscribe card (within SUB_NEAR_S), unless one was up less
        than SUB_GAP_S before; two cards are never closer than SUB_GAP_S; the card shows the channel (spec "channel": avatar,
        name, the button pressed, the bell)"""
        subs = sorted((o for o in self.ovs if self.is_subscribe(o)), key=lambda o: o["at"])
        mid = [o for o in subs if lo * self.len <= o["at"] <= hi * self.len]
        where = ", ".join(f"{o['id']} at {o['at'] / max(self.len, 1):.0%}" for o in subs) or "none"
        bad = [] if mid else [f"no subscribe card at {lo:.0%}-{hi:.0%} of the film"]
        ends = [o for o in self.ovs if self.typ(o) == "end"]  # the end card carries the subscribe line of the outro
        for t in self.subscribe_said():
            shown = any(o["at"] - SUB_NEAR_S <= t <= o["at"] + self.ov_dur(o) + SUB_NEAR_S for o in [*subs, *ends])
            recent = any(0 <= t - o["at"] < SUB_GAP_S for o in subs)
            if not shown and not recent: bad.append(f"he invites to subscribe at {t // 60:.0f}:{t % 60:02.0f}, no subscribe card there")
        bad += [f"{b['id']} comes {b['at'] - a['at']:.0f} s after {a['id']} (at least {SUB_GAP_S:g} s apart)"
                for a, b in itertools.pairwise(subs) if b["at"] - a["at"] < SUB_GAP_S]
        plain = [o["id"] for o in subs if not isinstance(self.specs.get(o["id"], {}).get("channel"), dict)]
        if plain: bad.append(f"{', '.join(plain)}: a bare button; show the channel (spec \"channel\": {{\"name\", \"avatar\"}}: avatar, name, the button pressed, the bell)")
        for o in subs:  # Kamil 2026-12-16: the channel's own avatar, not a frame of the film (channel_avatar.py)
            ch = self.specs.get(o["id"], {}).get("channel")
            av = ch.get("avatar") if isinstance(ch, dict) else None
            why = channel_avatar.check(self.work / av) if isinstance(av, str) and av else None
            if why: bad.append(f"{o['id']}: {why}")
        stems = load(BRAND, "style/brand.json").get("cta_ambiguous", [])
        for o in subs:  # NOTES_LOG 194: "więcej rachunków" under the button reads as "more bills"
            line = str(self.specs.get(o["id"], {}).get("sub", "")).lower()
            two = [x for x in stems if x in line]
            if two: bad.append(f"{o['id']}: the line under the button ({line!r}) can be read two ways ({', '.join(two)}); say what the viewer gets")
        return not bad, f"subscribe cards: {where}" + (": " + "; ".join(bad[:5]) if bad else "")

    def scene_specs(self) -> list[tuple[dict, dict]]:
        """(overlay, spec) of every drawn scene on screen"""
        return [(o, self.specs.get(o["id"], {})) for o in self.ovs if self.typ(o) == "scene"]

    def scene_whole(self):
        """Kamil 2026-11-15 (note 50): "zoomowanie elementów jak tłumaczymy… bez sensu, gubimy sporo treści": a drawn scene
        stays whole in the frame, no canvas_zoom and no camera stop on one piece (cam "on" other than "*"); replaces
        round 2 L17 (scene_zoom), which Kamil rejected"""
        bad = []
        for o, sp in self.scene_specs():
            if sp.get("canvas_zoom") or o.get("zooms"): bad.append(f"{o['id']}: canvas_zoom")
            raw = sp.get("cam")
            cams: list = raw if isinstance(raw, list) else []  # "cam": "none" = a still camera, nothing to stop on
            on = [c.get("on") for c in cams if isinstance(c, dict) and c.get("on") not in (None, "*")]
            if on: bad.append(f"{o['id']}: camera on {on[0]!r} (use \"on\": \"*\")")
        return not bad, "; ".join(bad[:6]) or "every scene whole in the frame"

    def scene_hold(self, min_s: float = 3.0):
        """Kamil 2026-11-15 (note 45): "czasami za szybko rzeczy znikają co są rysowane": every drawn piece stays >= min_s
        from its "at" to its "gone" or to the end of the scene on screen (the card's own dur or the EDL's, the shorter)"""
        bad = []
        for o, sp in self.scene_specs():
            end_card = min(float(sp.get("dur") or 0) or self.ov_dur(o), self.ov_dur(o))
            for e in sp.get("els") or []:
                at = float(e.get("at") or 0); end = min(float(e["gone"]), end_card) if e.get("gone") is not None else end_card
                if end - at < min_s: bad.append(f"{o['id']}.{e.get('id', e.get('k'))} {end - at:.1f} s")
            # the finished screen stays SCENE_HOLD s after its last drawing move, acts included (Kamil 2026-12-14)
            whole = end_card - scene_last_in(sp)
            if whole < SCENE_HOLD - 0.05: bad.append(f"{o['id']} finished only {whole:.1f} s")
        return not bad, f"pieces up < {min_s:g} s or screens gone right after the last drawing: {', '.join(bad[:8])}" if bad else "every piece stays long enough to read"

    def scene_detail(self, s_per_change: float = 3.0, solo_s: float = 6.0):
        """Kamil 2026-11-15 (note 46): "mało realnie jest rysowane… więcej elementów, strzałek, jakby ktoś realnie to
        tłumaczył": something new happens at least every s_per_change seconds (a piece comes in, or a piece does what it does:
        acts, set, marks, rows, typing; Kamil 2026-12-05 "animate by nature", a pulse or hop does not count), a scene of
        solo_s or more has two or more pieces, and two or more boxes (node, chip, file, win) are joined by a line (arrow)"""
        bad = []
        for o, sp in self.scene_specs():
            els, dur = sp.get("els") or [], self.ov_dur(o)
            n = len({round(t, 1) for t in self.scene_events(sp, gestures=False) if 0 <= t <= dur})
            if dur / max(n, 1) > s_per_change: bad.append(f"{o['id']}: {n} changes in {dur:.0f} s")
            if dur >= solo_s and len(els) < 2: bad.append(f"{o['id']}: {len(els)} piece in {dur:.0f} s")
            if sum(e.get("k") in ("node", "chip", "file", "win") for e in els) >= 2 and not any(e.get("k") == "line" for e in els):
                bad.append(f"{o['id']}: boxes without an arrow")
        return not bad, f"{len(bad)}: " + "; ".join(bad[:8]) if bad else "scenes drawn in detail"

    @staticmethod
    def scene_events(sp: dict, gestures: bool = True) -> list[float]:
        """every moment a drawn scene changes on screen (s from the card start): pieces coming in and leaving, chat messages,
        words, rows marked or lit, values set, code marks, clicks, switches, counts (style/REF-shorts-arjay.md: the panel
        changes on the word, not only when a new piece comes in). gestures=False leaves out a pulse and a whole-picture
        gesture (hop, shake, spin): they stress what is there, the thing does not do what it does
        (Kamil 2026-12-06 "zamiast pulsowania czy skakania ... realnie rzeczy wg swojej natury sie zachowywaly")"""
        def num(v):
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        ts: list[float] = []
        for e in sp.get("els") or []:
            if not isinstance(e, dict):
                continue
            for k in ("at", "gone", "dim", "hl_at", "strike_at", "click_at", "on_at", "back_at", "x_at", "out_at", "out_start", "cmd_at", "packet_at", "type_at", "sweep_at", "crop_at", "follow_at",
                      "scroll_at", "send_at"):  # a "yt" page scrolls down to its comments, the typed comment is sent (scene_lib pieceTimes)
                if (v := num(e.get(k))) is not None: ts.append(v)
            pulse = e.get("pulse_at") if gestures else None
            ts += [v for v in map(num, pulse if isinstance(pulse, list) else [pulse]) if v is not None]
            ts += [v for m in e.get("msgs") or [] if isinstance(m, dict) and (v := num(m.get("at"))) is not None]
            # a prop that acts (hop, move, strike, its own part) and a big word that grows change the picture too (NOTES_LOG 129)
            ts += [v for m in e.get("acts") or [] if isinstance(m, dict) and (gestures or m.get("do") not in GESTURES)
                   and (v := num(m.get("at"))) is not None]
            if (v := num(e.get("verb_at"))) is not None: ts.append(v)
            ts += gfx_events.drawn_acts([e], frozenset() if gestures else GESTURES)  # typed text (each line, each marker), a tick turned X: one list with panel_moves
            for key in ("words", "set", "state", "set_cell", "mark", "read_along", "steps", "lit", "fail", "packet", "show", "fill", "pick", "head"):
                ts += [v for x in e.get(key) or [] if isinstance(x, list) and x and (v := num(x[0] if key != "words" else x[1])) is not None]
            for key in ("steps", "items", "fields", "lanes"):  # round 2 pieces: a step / bar / field / segment lands or changes
                for x in e.get(key) or []:
                    if not isinstance(x, dict): continue
                    ts += [v for k in ("at", "b_at") if (v := num(x.get(k))) is not None]  # b_at: the second dot of a bar
                    ts += [v for y in x.get("set") or [] if isinstance(y, list) and y and (v := num(y[0])) is not None]
                    ts += [v for g in x.get("segs") or [] if isinstance(g, dict) and (v := num(g.get("at"))) is not None]
            for key, sub in (("reveal", "at"), ("note", "at"), ("button", "press_at")):
                if isinstance(e.get(key), dict) and (v := num(e[key].get(sub))) is not None: ts.append(v)
            for r in e.get("rows") or []:
                if isinstance(r, dict):
                    ts += [v for k in ("mark_at", "hl_at") if (v := num(r.get(k))) is not None]
            if isinstance(e.get("count"), dict) and (v := num(e["count"].get("at"))) is not None: ts.append(v)
        return sorted(set(ts))

    def scene_beat(self, max_gap: float = 2.5):
        """style/REF-shorts-arjay.md (2026-11-16): the explainer panel never stands still longer than ~2.3 s (measured on 15
        shorts, median of the longest still stretch); a drawn scene on screen changes something (a piece, a row lit, a
        value set, a word, a mark) at least every max_gap s, counting from the card start to its end"""
        bad = []
        for o, sp in self.scene_specs():
            dur = min(float(sp.get("dur") or 0) or self.ov_dur(o), self.ov_dur(o))
            if dur <= 0: bad.append(f"{o['id']} has no length (no \"dur\" on the card or the scene): nothing measured"); continue
            ts = [0.0, *[t for t in self.scene_events(sp, gestures=False) if 0 <= t <= dur], dur]
            # the finished screen after its last drawing move is held on purpose (scene_hold, Kamil 2026-12-14 "znika za
            # szybko"): that tail may stand up to SCENE_HOLD + 1.5 s
            gap, at = max(still_gaps(ts, dur), default=(0.0, 0.0))
            if gap > max_gap: bad.append(f"{o['id']} still {gap:.1f} s from {at:.1f} s")
        if not self.scene_specs(): return True, "no drawn scene on screen (nothing to measure)"
        return not bad, f"scenes standing still > {max_gap:g} s: {', '.join(bad[:8])}" if bad else "every scene changes on the word"

    TEXT_KINDS = ("chip", "text", "say", "big", "stat", "steps")  # pieces that only write a thing
    TIED_KINDS = ("line", "tag", "ring", "stamp", "check", "cursor")  # pieces placed on another one: not a picture of their own

    def scene_visual(self, max_share: float = 0.5):
        """style/REF-shorts-arjay.md › Gramatyka obrazu (Kamil 2026-11-16: "on bardziej wizualizuje wiecej rzeczy a my tylko
        napisy"): a scene draws the thought (a flow, tiles, bars, a timeline, a quiz, a card, a table, code, a window) and
        writes it only now and then; at most max_share of its own pieces only write (chip, text, say, big, stat, steps)"""
        bad = []
        for o, sp in self.scene_specs():
            # a prop is the thing it draws (its file, or its own inline drawing): six different drawings are not one trick,
            # the same drawing on every card still is (NOTES_LOG 129)
            own = [self.piece_kind(e) for e in sp.get("els") or [] if isinstance(e, dict) and e.get("k") not in self.TIED_KINDS]
            txt = sum(1 for k in own if k in self.TEXT_KINDS)
            if own and txt / len(own) > max_share: bad.append(f"{o['id']} {txt}/{len(own)} pieces only write")
        if not self.scene_specs(): return True, "no drawn scene on screen (nothing to measure)"
        return not bad, "; ".join(bad[:8]) or "scenes draw the thought, not only write it"

    @staticmethod
    def piece_kind(e: dict) -> str:
        if e.get("k") != "prop": return str(e.get("k"))
        if isinstance(e.get("src"), str): return f"prop:{e['src']}"
        art = e.get("svg") or e.get("img")  # a prop that names no drawing is no drawing: never one kind shared by all of them
        return f"prop:{hashlib.sha1(str(art).encode()).hexdigest()[:8]}" if art else "prop:none"

    def own_drawings(self):
        """Kamil 2026-12-05 ("miales rysowac kazde na nowo", "uzywasz tych samych elementow i sposobow i ikon", NOTES_LOG
        131): a film draws its own thoughts. A prop of this film (its file, or its inline drawing) that another film's
        work dir beside this one (work_short*, work_long*: gfx specs) already used is a reused drawing, named with the dir
        it came from. Held on the long too since 2026-12-06 (Kamil: longs "rysowane od zera" like the shorts)"""
        mine = {self.piece_kind(e): o["id"] for o, sp in self.scene_specs() for e in sp.get("els") or []
                if isinstance(e, dict) and e.get("k") == "prop"}
        mine.pop("prop:none", None)
        # a real brand logo from the logo store (style/logos -> logos/, K137 / NOTES_LOG 183) is meant to be the same file in
        # every film that names the tool: it is a fact shown, not a drawing reused
        mine = {k: v for k, v in mine.items() if not k.startswith("prop:file:logos/")}
        if not mine: return True, "no drawn props (nothing to compare)"
        bad, seen = [], 0
        for d in sorted({*self.work.parent.glob("work_short*"), *self.work.parent.glob("work_long*")}):
            f = d / str(self.plan.get("gfx_specs"))
            if d.resolve() == self.work.resolve() or not f.is_file(): continue
            try: other = json.loads(f.read_text())
            except (OSError, ValueError) as err:
                self.warns.append(("own_drawings", f"{f}: unreadable, not compared ({err})")); continue
            seen += 1
            theirs = {self.piece_kind(e) for sp in other if isinstance(sp, dict) for e in sp.get("els") or []
                      if isinstance(e, dict) and e.get("k") == "prop"}
            bad += [f"{mine[k]}: {k} already drawn in {d.name}" for k in sorted(mine.keys() & theirs)]
        return not bad, "; ".join(bad[:6]) or f"{len(mine)} drawings, none in the {seen} other films beside this one"

    def motif_share(self, min_scenes: int = 4, max_share: float = 0.5):
        """Kamil 2026-12-05 ("czy bedzie uparty na obrazki robotow? w serii fajnie ze w jednym filmie trzyma sie stylu", "Yes, add
        the gate"; orchestrator note orch-recycled-robot "rysowal od nowa, chyba ze do kontekstu pasuje", NOTES_LOG 137): the
        robot of paper_art (marked data-motif="robot") is the AI of a story, not the picture of every thought. With >= min_scenes
        drawn scenes, the robot is on at most max_share of them. Plan "motif_exempt": "<why, >= 20 chars>" for a film Kamil
        accepted before the gate"""
        scenes = [(o["id"], sp) for o, sp in self.scene_specs()
                  if any(isinstance(e, dict) and e.get("k") == "prop" for e in sp.get("els") or [])]
        robot = [i for i, sp in scenes if any(isinstance(e, dict) and e.get("k") == "prop" and 'data-motif="robot"' in str(e.get("svg", ""))
                                              for e in sp.get("els") or [])]
        why = self.plan.get("motif_exempt")
        if isinstance(why, str) and len(why.strip()) >= 20: return True, f"exempt: {why.strip()[:120]}"
        if len(scenes) < min_scenes: return True, f"{len(scenes)} drawn scenes < {min_scenes}: not judged (robot on {len(robot)})"
        ok = len(robot) <= max_share * len(scenes)
        return ok, (f"the robot on {len(robot)}/{len(scenes)} drawn scenes ({', '.join(robot)})" + ("" if ok else
                    f" > {max_share:.0%}: draw the other thoughts as what they are (a dial, a coin, a reader), keep the robot for the AI's own moments"))

    def scene_variety(self, min_scenes: int = 4, max_share: float = 0.4, min_kinds: int = 3, max_run: int = 2):
        """Kamil 24.11 dry8 (24:35 "system jest tylko zbudowany na 2 typach ekranow, trzeba to rozbudowac", 28:54 "znowu ten sam
        nudny styl rysowania"; 11 of 15 scenes were a flow of arrows): the main picture of a scene (its most used own piece
        kind) varies over the film. With >= min_scenes scenes: >= min_kinds main kinds, none on more than max_share of the
        scenes (2 always allowed), never more than max_run scenes in a row with the same one. Which kind fits which thought: README "Gramatyka obrazu"
        """
        mains = []
        for o, sp in sorted(self.scene_specs(), key=lambda x: x[0]["at"]):
            # a prop is the thing it draws (its file, or its own inline drawing): six different drawings are not one trick,
            # the same drawing on every card still is (NOTES_LOG 129)
            own = [self.piece_kind(e) for e in sp.get("els") or [] if isinstance(e, dict) and e.get("k") not in self.TIED_KINDS]
            if own: mains.append((o["id"], max(dict.fromkeys(own), key=own.count)))
        if len(mains) < min_scenes: return True, f"{len(mains)} drawn scenes (< {min_scenes}: not judged)"
        count: dict[str, int] = {}
        for _, k in mains: count[k] = count.get(k, 0) + 1
        top, n = max(count.items(), key=lambda kv: kv[1])
        bad = []
        if len(count) < min_kinds: bad.append(f"{len(count)} main kinds < {min_kinds}")
        if n > max(2, max_share * len(mains)): bad.append(f"{top} on {n}/{len(mains)} scenes > {max_share:.0%}")  # 2 of a kind always fine
        run = 1
        for (_, a), (bid, b) in itertools.pairwise(mains):
            run = run + 1 if a == b else 1
            if run == max_run + 1: bad.append(f"{run}+ {b} scenes in a row up to {bid}")
        mix = ", ".join(f"{k} {v}" for k, v in sorted(count.items(), key=lambda kv: -kv[1]))
        return not bad, ("; ".join(bad) + f" (mix: {mix})") if bad else f"scene mix: {mix}"

    def chapters_as_questions(self, max_vs_median: float = 2.0):
        """Kamil 24.11 dry8 23:17 ("rozdzialy powinny bardziej byc napisane jako pytania na ktore odpowiadamy", the last part
        "procesy i premie" took the whole last quarter): every part tag reads as a question (story.json "question", cut to
        40 characters) and no part runs longer than max_vs_median x the median part (an even split of any count passes)"""
        tags = sorted(((o["at"], self.specs.get(o["id"], {})) for o in self.ovs
                       if self.specs.get(o["id"], {}).get("type") == "chap" and self.specs.get(o["id"], {}).get("chap_style") == "part_tag"),
                      key=lambda x: x[0])
        if len(tags) < 2: return True, f"{len(tags)} part tags (not judged)"
        bad = []
        for at, sp in tags:
            parts, k = sp.get("parts") or [], sp.get("current")
            label = sp["text"] if sp.get("text") is not None else (parts[k - 1] if isinstance(k, int) and 0 < k <= len(parts) else "")  # = cards_lib
            if not str(label).rstrip().endswith("?"): bad.append(f"{k}/{len(parts)} \"{label}\" at {at:.0f} s is not a question")
        ends = [a for a, _ in tags[1:]] + [self.len]
        spans = [(e - a, a) for (a, _), e in zip(tags, ends)]
        med = statistics.median(d for d, _ in spans)
        for d, a in spans:
            if d > max_vs_median * med: bad.append(f"part at {a:.0f} s runs {d:.0f} s (> {max_vs_median:g} x median part {med:.0f} s)")
        return not bad, "; ".join(bad[:6]) or f"{len(tags)} parts, all questions, longest {max(d for d, _ in spans):.0f} s"

    def scene_concrete(self, max_share: float = 0.34):
        """style/REF-shorts-arjay.md: the panel shows real things (a row "42 Blue mug 5", a named person, a real command),
        not grey placeholder lines; at most max_share of the rows and messages of a scene are "~" placeholders"""
        bad = []
        for o, sp in self.scene_specs():
            rows = []
            for e in sp.get("els") or []:
                if not isinstance(e, dict): continue
                if e.get("k") in ("win", "file"): rows += e.get("rows") or ["~80", "~55", "~70"]
                if e.get("k") == "chat": rows += [m.get("t") for m in e.get("msgs") or [] if isinstance(m, dict)]
            txt = [r.get("t") if isinstance(r, dict) else r for r in rows]
            sk = sum(1 for t in txt if not isinstance(t, str) or re.fullmatch(r"~\d*", t))
            if txt and sk / len(txt) > max_share: bad.append(f"{o['id']} {sk}/{len(txt)} placeholder rows")
        if not self.scene_specs(): return True, "no drawn scene on screen (nothing to measure)"
        return not bad, "; ".join(bad[:8]) or "scenes show real rows, not placeholders"

    GRID_PX = 120  # coordinates snap to 120 px cells (round(v / 120)); same kind in the same cell = same place (layout twin, C4).
    # Snapping, not a distance test: two pieces a few px apart across a cell edge count as different places (warn gate, observe)

    @classmethod
    def grid_cell(cls, v) -> int | None:
        """a piece coordinate on the 120 px grid; None when it is not a number (checkScene refuses such a spec before render)"""
        return round(float(v) / cls.GRID_PX) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    def scene_unique(self, min_share: float = 0.62, min_scenes: int = 3):
        """Kamil 2026-12-01 ("rama jest podobna ... ale calosc jest unikatowo rysowana", ADR-0035): the frame repeats, the picture
        does not. A scene's composition = its own pieces (kind + place on a 120 px grid); at least min_share of the scenes have
        no layout twin in this film (C4: 87 % p50, 62 % p10 on 8 reference channels), and no headline text is drawn twice"""
        sigs: dict[tuple, list[str]] = {}
        texts: dict[str, list[str]] = {}
        scenes = sorted(self.scene_specs(), key=lambda x: x[0]["at"])
        for o, sp in scenes:
            own = [e for e in sp.get("els") or [] if isinstance(e, dict) and e.get("k") not in self.TIED_KINDS]
            if not own: continue  # a scene of tied pieces only has no picture of its own to compare
            sig = tuple(sorted((str(e.get("k")), self.grid_cell(e.get("x")), self.grid_cell(e.get("y"))) for e in own))
            sigs.setdefault(sig, []).append(o["id"])
            for e in own:
                t = e.get("t") if isinstance(e.get("t"), str) else e.get("text") if isinstance(e.get("text"), str) else None
                if t and len(t.strip()) >= 4: texts.setdefault(t.strip().lower(), []).append(o["id"])
        n = sum(len(ids) for ids in sigs.values())
        if n < min_scenes: return True, f"{n} drawn scenes (< {min_scenes}: not judged)"
        unique = sum(len(ids) for ids in sigs.values() if len(ids) == 1)
        share = unique / n
        bad = []
        if share < min_share:
            twins = [ids for ids in sigs.values() if len(ids) > 1]
            bad.append(f"{unique}/{n} scenes without a layout twin ({share:.0%} < {min_share:.0%}); twins: " + "; ".join("=".join(t) for t in twins[:4]))
        dup = [f"\"{t[:30]}\" in {', '.join(ids)}" for t, ids in texts.items() if len(set(ids)) > 1]
        if dup: bad.append("text drawn twice: " + "; ".join(dup[:4]))
        return not bad, "; ".join(bad) or f"{unique}/{n} scenes unique ({share:.0%}), no text drawn twice"

    def scene_map(self):
        """Kamil 2026-12-04 ("realnie sluchal i rysowal do tego co mowil"): the film's thoughts written before the specs
        (plan "scene_map": words -> shape -> pieces) and every scene held to them by scene_map.py (sync, fit, variety)"""
        if not self.scene_specs(): return True, "no drawn scenes (not judged)"
        if not self.plan.get("scene_map"): return False, "no plan \"scene_map\": write the thoughts (words -> shape -> idea -> pieces) before the specs"
        smap = load(self.work / self.plan["scene_map"], "scene map")
        times = [w["offsets"]["from"] / 1000 for w in load(self.work / self.plan["words"], "words")["transcription"]]
        specs = list(self.specs.values())
        try: under, tf = scene_map_check.film_clock(self.work, self.plan, specs, times)  # film seconds, as scene_map.py (D1 2026-12-05)
        except ValueError as e: return False, str(e)
        bad, m = scene_map_check.problems(smap, specs, self.plan, times, under=under)
        bad += scene_map_check.untimed(smap, specs, under, tf.name)
        stats = f"{m['thoughts']} thoughts, {m['ideas']} ideas, sync {m['sync_pct']} %, {len(m['main_kinds'])} kinds, template drawings {m['template_pct']} %"
        if under is None: stats += ", source clock (no cut yet)"  # said, not silent (pg-review session code-1)
        return not bad, ("; ".join(bad[:4]) + f" ({stats})") if bad else stats

    def said_marks(self):
        """a long's drawing held to the words he says (K137, Kamil 2026-12-07: "upewnij sie ze podkreslasz realnie
        to o czym mowie", "miales w shorcie realnie logo uzywales"): every marker on words said within
        1 s of it (scene_map.marker_problems) and the thoughts checked with their words (a named tool's logo, a fact's
        source, researched numbers: scene_map.problems with the transcript, which long.scene_map runs without)"""
        if not self.scene_specs() or not self.plan.get("scene_map"): return True, "no drawn scenes (not judged)"
        smap = load(self.work / self.plan["scene_map"], "scene map")
        cw = load(self.work / self.plan["words"], "words")
        times, words = scene_map_check.word_times(cw), scene_map_check.word_texts(cw)
        specs = list(self.specs.values())
        try: under, _ = scene_map_check.film_clock(self.work, self.plan, specs, times)
        except ValueError as e: return False, str(e)
        bad, _ = scene_map_check.problems(smap, specs, self.plan, times, words, under, scene_map_check.data_research.load(self.work))
        marks = scene_map_check.marker_problems(specs, self.plan, times, words, under, scene_map_check.name_cues())
        n = sum(len(scene_map_check.marks(e)) for s in specs if s.get("type") == "scene" for e in s.get("els", []) if isinstance(e, dict))
        bad += marks
        return not bad, ("; ".join(bad[:4]) + f" ({len(bad)} problems, {len(marks)} of {n} markers off his words)") if bad else f"{n} markers on his words"

    def list_items(self, min_on: float = 3):
        """round 2 S11: list item cards in a short stay >= 3 s each (build_edl already holds each to <= 0.3 s after its
        numeral, gfx_events.cue_problems)"""
        cards = [o for o in self.ovs if o.get("items")]
        bad = [f"{o['id']} item {k + 1} {b - a:.1f} s" for o in cards for k, (a, b) in enumerate(o["items"]) if b - a < min_on]
        return not bad, "; ".join(bad[:6]) or f"{len(cards)} item cards"

    def panel_moves(self, every: float = 3, panel: float = 4):
        """round 2 S14: a web / scene panel on screen >= 4 s moves (scroll, cursor, typing, camera on the spoken line)
        at least every 3 s (gfx_events overlay "moves")"""
        bad = []
        for o in self.ovs:
            d = self.ov_dur(o)
            if self.typ(o) not in ("web", "scene") or d < panel: continue
            ts = [o["at"], *sorted([*o.get("moves", []), *o.get("acts", [])]), o["at"] + d]  # "acts": the drawing itself moves (NOTES_LOG 129)
            # a finished drawn screen stands still on purpose (scene_hold, NOTES_LOG 197): its last stretch is exempt up to
            # SCENE_HOLD + 1.5 s, as in scene_beat. Before, hold (>= 2.5 s after a 0.6 s move = 3.1 s) and this (<= 3 s)
            # could not both pass, so shorts were bent to shorter moves (2026-12-14)
            rel = [t - o["at"] for t in ts]
            gaps = still_gaps(rel, d) if self.typ(o) == "scene" else [(b - a, a) for a, b in itertools.pairwise(rel)]
            if gaps and (g := max(x for x, _ in gaps)) > every: bad.append(f"{o['id']} still {g:.1f} s")
        return not bad, "; ".join(bad[:6]) or "every panel moves"

    def words_per_min(self):
        """round 2 P0.6 (info, no threshold): kept words per minute of the cut and of the speech (gaps > 1 s out); the PL
        band is set from our own films first (REF-shorts-top PL 166 [156; 174] wpm, n=5), never copied from EN 180-250"""
        fw = self.film_words()
        if len(fw) < 2: return False, "no words"
        ts = [t for t, _ in fw]
        speech = sum(min(b - a, 1.0) for a, b in itertools.pairwise(ts)) or 1e-9
        return True, f"{len(fw) / max(self.len / 60, 1e-9):.0f} wpm of the cut, {(len(fw) - 1) / (speech / 60):.0f} wpm of the speech"

    def opening_pace(self):
        """L24 (info, no threshold): words in the first 30 s and words per minute of the hook vs the body (PL 65-104 words
        in 30 s, KS, KO)"""
        fw = self.film_words()
        if not fw: return False, "no words"
        w30 = sum(1 for t, _ in fw if t < 30)
        body = sum(1 for t, _ in fw if t >= 30) / max((self.len - 30) / 60, 1e-9)
        return True, f"{w30} words in the first 30 s ({w30 * 2} wpm), body {body:.0f} wpm"

    def filler_cards(self):
        """text cards that say nothing: one word, no sub line, no number, no name (Kamil 2026-11-08 on the card
        "Najwiecej": "bez sensu pisac takie cos w takim okienku ... nic to nie wnosi")"""
        bad = []
        for o in self.ovs:
            sp = self.specs.get(o["id"], {})
            if sp.get("type") not in TEXT_CARDS: continue
            title = str(sp.get("title") or sp.get("text") or "").strip()
            if says_nothing(title, str(sp.get("sub") or "")): bad.append(f"{o['id']} \"{title}\"")
        return not bad, ", ".join(bad) or f"{sum(self.specs.get(o['id'], {}).get('type') in TEXT_CARDS for o in self.ovs)} text cards"

    def meaning_reviewed(self):
        """every card's words were read for meaning before the render: work/content_review_<film>.json
        {id: {"verdict": "ok", "why": "what it adds for a viewer who has not seen the film", "hash": <card_text_hash>}}.
        A card changed after the review (hash), missing, judged "cut" but still in the plan, or "ok" without a reason = FAIL.
        Why: Kamil 2026-11-08: "znajdz sobie wiecej takich bez sensownych nic nie wnoszacych rzeczy", the blog cover
        "18% LECI NA SLEPO" had no meaning without the film"""
        ids = sorted({o["id"] for o in self.ovs if o.get("id") in self.specs and not o.get("srcwin")})
        if not ids: return True, "no cards"
        bad = review_problems(self.work / f"content_review_{self.name}.json", {i: self.specs[i] for i in ids}, f"{self.work} {self.name}")
        return not bad, (f"{len(bad)} of {len(ids)}: " + "; ".join(bad[:6])) if bad else f"{len(ids)} cards reviewed"

    def stills_accepted(self):
        """every card of the film has a still Kamil accepted (stills.py, ADR-0018): without this item a film that never made
        a stills sheet would render with no look at its cards; render.mjs checks that the accepted version is the one rendered"""
        import stills  # only here: it pulls OpenCV
        acc = stills.gfx_dir(self.work / f"plan_{self.name}.json", self.edl) / "stills" / "accepted.json"
        ids = sorted({o["id"] for o in self.ovs if o.get("id") in self.specs and not o.get("srcwin")})
        if not ids: return True, "no cards"
        if not acc.exists(): return False, f"no stills sheet yet: python3 stills.py plan_{self.name}.json, Kamil looks, stills.py accept"
        ok = load(acc, "gfx/stills/accepted.json")
        # a still drawn after the acceptance with another key = the card changed since Kamil saw it (the render key itself is
        # JS: a card changed with no new still is stopped by render.mjs, by name)
        newer = lambda i: (k := acc.parent / f"{i}.key").exists() and k.read_text() != ok[i]
        miss = [i for i in ids if i not in ok or newer(i)]
        return not miss, (f"{len(miss)} of {len(ids)} cards without an accepted still of their current version: {', '.join(miss[:6])}" if miss else f"{len(ids)} cards")

    def ends_on_the_last_word(self, tail_max: float):  # tail_max: style/checklist.json short.end args
        """a short stops right after its last word and loops: no end card, no end screen (REF-shorts-top T8: 30/30 top shorts
        end 0.23 s after the last word, none shows an end board)"""
        tail = float(self.edl.get("tail", 0) or 0)
        hold = self.plan.get("end_hold")
        if hold is not None:  # round 2 S5: a 1.0-1.6 s hold only on a scene or maxim in the tail, never a CTA
            last = [self.typ(o) for o in self.ovs if o["at"] + o["dur"] >= self.len + tail - 0.1]
            ok = isinstance(hold, (int, float)) and 1.0 <= hold <= 1.6 and tail <= hold + 0.05 and bool(last) and all(t in ("scene", "maxim") for t in last)
            return ok and not self.has_end_card(), f"end_hold {hold}, tail {tail:.1f} s, cards in the tail {last or 'none'} (want scene/maxim, hold 1.0-1.6 s)"
        said = self.plan.get("end_card")
        if said is not None:  # Kamil 2026-11-15: a short ends on a board pointing to the full film on the channel, in his words
            ends = [o for o in self.ovs if self.typ(o) == "end"]
            end = self.len + tail
            spec = self.specs.get(ends[0]["id"], {}) if len(ends) == 1 else {}
            own = len(ends) == 1 and not spec.get("over_face") and spec.get("look") != "paper"
            ok = (isinstance(said, str) and waivers.SAID.match(said) is not None and own
                  and END_CARD_TAIL[0] <= tail <= END_CARD_TAIL[1] and ends[0]["at"] >= self.len - END_CARD_EARLY
                  and ends[0]["at"] + ends[0]["dur"] >= end - 0.05)
            return ok, (f"end_card ({said!r}): {len(ends)} end card(s), at {ends[0]['at'] if ends else 0:.1f} s of speech "
                        f"{self.len:.1f} s, tail {tail:.1f} s, own screen {own} (want one end card as its own screen after the "
                        f"last word to the end, no over_face, no paper, tail {END_CARD_TAIL[0]}-{END_CARD_TAIL[1]} s, as the "
                        f"published 02/03; plan end_card 'Kamil YYYY-MM-DD: his words')")
        return (tail <= tail_max and not self.has_end_card()), f"tail {tail:.1f} s, end card {self.has_end_card()}"
    def hook_text(self):  # the hook line from the plan (ASS) or a card on screen from the first half second
        return bool(str(self.plan.get("hook_text", "")).strip()) or any(o["at"] <= 0.5 for o in self.ovs)
    def hook_lint(self):
        """the hook on screen from the first frame passes the 6 killers (hook_check.py): the plan's hook_text, else the
        text of a card that is up by 0.5 s"""
        text = str(self.plan.get("hook_text", "")).strip()
        if not text:
            first = next((o for o in sorted(self.ovs, key=lambda o: o["at"]) if o["at"] <= 0.5), None)
            spec = self.specs.get(first["id"], {}) if first else {}
            text = " ".join(str(spec.get(k, "")) for k in ("text", "sub")).strip()
        bad = hook_check.problems(text, on_screen=bool(text))
        return not bad, f"{text!r}: " + "; ".join(bad) if bad else text

    def first_sentence(self) -> str:
        out = []
        for _, w in self.film_words():
            out.append(w)
            if re.search(r"[.?!…]$", w): break
        return " ".join(out)

    def last_sentence_at(self) -> float | None:
        fw = self.film_words()
        if not fw: return None
        k = max((i for i in range(len(fw) - 1) if re.search(r"[.?!…]$", fw[i][1])), default=-1)
        return fw[k + 1][0]

    def hook_echo(self, share: float = 0.5):
        """round 2 S4: the hook on screen says something the title and the first sentence do not: under 50 % of its content
        words shared with the short's title (clips.json title_work) or with its first spoken sentence (WARN)"""
        hook = str(self.plan.get("hook_text", "")).strip()
        if not hook: return True, "no hook_text"
        clips = self.work / "clips.json"
        title = next((str(c.get("title_work", "")) for c in (load(clips, "clips.json").get("items", []) if clips.exists() else []) if c.get("id") == self.name), "")
        key = lambda t: {norm_word(w)[:5] for w in t.split() if len(norm_word(w)) >= 4 or any(ch.isdigit() for ch in w)}
        hk = key(hook)
        if not hk: return True, "hook without content words"
        bad = [f"{name} {len(hk & key(t)) / len(hk):.0%}" for name, t in (("title", title), ("first sentence", self.first_sentence())) if t and len(hk & key(t)) / len(hk) >= share]
        return not bad, f"the hook repeats the {', '.join(bad)} of its words" if bad else "the hook adds to the title and first sentence"

    def standalone_reviewed(self):
        """Kamil 2026-11-28 "musimy mieć shorty, które same w sobie niosą jakąś wartość i są autonomiczne" (NOTES_LOG 55,
        K61/N55): a stranger reads only the words of the cut (content_review.py <work> <short>, the "__standalone__" entry)
        and names its hook, its one complete thought and its payoff; the first sentence does not lean back on a film the
        viewer has not seen (shorts.LEANS_BACK, the clip scout's own rule)"""
        import shorts
        fw = self.film_words()
        if not fw: return False, "no words"
        first = self.first_sentence()
        if shorts.LEANS_BACK.match(first): return False, f"the first sentence leans back on what came before: {first[:60]!r}"
        f = self.work / f"content_review_{self.name}.json"
        if not f.exists(): return False, f"no {f.name}: python3 content_review.py {self.work} {self.name}, then the stranger's read"
        rev = load(f, f.name)
        h = spoken_hash(" ".join(w for _, w in fw))
        cards = {o["id"]: card_text_hash(self.specs[o["id"]]) for o in self.ovs if self.specs.get(o["id"])}
        bad = standalone_problem(rev.get(STANDALONE_KEY) if isinstance(rev, dict) else None, h,
                                 standalone_log(self.work, self.name), read_key({**cards, STANDALONE_KEY: h}))
        return not bad, bad or "a stranger named its hook, thought and payoff"

    def callback_end(self):
        """round 2 S6 (Sinek 3/3): the last sentence comes back to the hook: a number or content word of the first sentence
        (shorts.callback, which also scores the clip choice) or of the hook text (WARN)"""
        import shorts  # the clip scout's own rule, one definition
        fw = self.film_words(); at = self.last_sentence_at()
        if at is None: return False, "no words"
        last = " ".join(w for t, w in fw if t >= at)
        ok = shorts.callback(self.first_sentence() + " " + str(self.plan.get("hook_text", "")), last)
        return ok, "the end comes back to the hook" if ok else f"the last sentence {last[:60]!r} does not come back to the hook"

    def changes_per_min(self, scene_share: float = 0.5):
        """round 2 S7: picture changes a minute (punch-ins + framing jumps + card starts); a short that is >= 50 % scene
        moves inside the scene and is not counted (refutes "never > 6 s of face")"""
        sc = sum(o["dur"] for o in self.ovs if self.typ(o) == "scene") / max(self.len, 1e-9)
        n = len(punches(self.edl)) + len(zoom_steps(self.edl)) + len(self.ovs)
        v = round(n / max(self.len / 60, 1e-9), 1)
        return (v if sc < scene_share else 99.0), f"{n} changes in {self.len:.0f} s" + (f", scene {sc:.0%} (not counted)" if sc >= scene_share else "")

    def one_bed(self):
        """Kamil 2026-12-04 (short feedback): one ambient bed a short, no mood switch inside it (plan "music_moods" holds
        at most one mood)"""
        moods = self.plan.get("music_moods") or []
        kinds = {m[1] for m in moods if isinstance(m, list | tuple) and len(m) > 1}
        return len(kinds) <= 1, f"music moods {sorted(kinds)}" if kinds else "one bed"

    def sfx_nature(self):
        """Kamil 2026-12-13 (S1 koszt AI, NOTES_LOG 184): "nie ma efektow dzwiekowych nie przypilnowales FX - umocnij to
        niektore powinny byc jednolite ale tez powinny byc unikatowe dla elementow wdl ich natury". Replaces R56's sparse rule
        (it muted the card whooshes and every act but the hits): the short plays its full sound (no "sfx_density": "sparse"),
        every act a drawing does sounds by its nature (music/scene_sfx.py nature_sound: the can's "sfx" map or the act's
        verb; an act no verb names needs the map) and every drawn scene makes at least one sound"""
        if str(ROOT / "music") not in sys.path: sys.path.insert(0, str(ROOT / "music"))
        sfx = importlib.import_module("scene_sfx")
        if self.plan.get("sfx_density") == "sparse":
            return False, 'sfx_density "sparse": the short is near silent (want the full sound, Kamil 2026-12-13)'
        mute, silent = [], []
        for o, sp in self.scene_specs():
            try: heard = sfx.events(sp)  # first: it names a sound nobody knows
            except sfx.UnknownSound as err: return False, f"{o['id']}: {err}"
            for e in sp.get("els") or []:
                if not isinstance(e, dict): continue
                can = e.get("can")
                names = {k for c in (can if isinstance(can, list) else [can]) if isinstance(c, dict) for k in (c.get("acts") or {})}
                mute += [f"{o['id']}/{e.get('id', '?')}.{a['do']}" for a in e.get("acts") or []
                         if isinstance(a, dict) and a.get("do") in names and sfx.nature_sound(a["do"], can) is None]
            if not heard and not sp.get("sfx"): silent.append(o["id"])
        ok = not mute and not silent
        return ok, (f"{len(mute)} act(s) without a sound of their nature ({', '.join(mute[:6])}; give the can an \"sfx\" map), "
                    f"{len(silent)} silent scene(s) {silent[:4]}" if not ok else f"{len(self.scene_specs())} scenes, every act sounds")

    def first_word_s(self, at_most: float = 0.3):
        """ref lesson R1 (30 ref shorts: first word at 0.05 s, max 0.22 s): the short starts talking, no silent lead-in"""
        fw = self.film_words()
        if not fw: return False, "no words"
        return fw[0][0] <= at_most, f"first word {fw[0][1]!r} at {fw[0][0]:.2f} s (want <= {at_most} s)"

    def picture_events(self) -> list[float]:
        """film times something new lands on the picture: punch-ins, framing jumps, card starts, the pieces of a drawn scene"""
        ev = punches(self.edl) + zoom_steps(self.edl) + [o["at"] for o in self.ovs]
        for o in self.ovs:  # a chat message, a prop's act and a growing word land on the picture too (NOTES_LOG 129)
            ev += [o["at"] + t for t in self.scene_events(self.specs.get(o["id"], {}))]
        return sorted(ev)

    def layout_runs(self, step: float = 0.1) -> list[tuple[str, float]]:
        """the film's formats from the cut, before any render: "split" (a split / split_full card), "graphic" (a full card or
        the end board), "face" (nothing, or a smaller box, over the face); [(format, seconds)] in film order"""
        marks = []
        for o in self.edl.get("overlays", []):
            sp = self.specs.get(o["id"], {})
            lay = str(sp.get("layout") or "")
            fmt = "split" if lay.startswith("split") else "graphic" if lay == "full" or sp.get("type") == "end" else None
            if fmt: marks.append((o["at"], o["at"] + o["dur"], fmt))
        end = max([self.len] + [b for _, b, _ in marks])
        runs: list[tuple[str, float]] = []
        for i in range(round(end / step)):
            t = (i + 0.5) * step
            on = [m for m in marks if m[0] <= t < m[1]]
            fmt = max(on, key=lambda m: m[0])[2] if on else "face"
            if runs and runs[-1][0] == fmt: runs[-1] = (fmt, runs[-1][1] + step)
            else: runs.append((fmt, step))
        return runs

    def layout_rhythm(self, bands_path: Path = ROOT / "style" / "ref_bands.json"):
        """the layout against the 90 ref shorts BEFORE the render (style_diff.py measures the render 15 min later): format
        changes a minute >= refs p10, median split / face / graphic shot <= refs p90, the last second on the face like 86 %
        of the refs. D2/D5 2026-12-05: every card back to back = one 47 s tile shot, found only by style_diff after the
        render. A metric the plan waives in "style_ok" (same paths and reason rule as style_diff) passes"""
        b = json.loads(bands_path.read_text())["bands"]["all"]
        waive = {k: v for k, v in (self.plan.get("style_ok") or {}).items() if isinstance(v, str) and len(v.strip()) >= 10}
        runs = self.layout_runs()
        if not runs: return False, "no film"
        minutes = sum(d for _, d in runs) / 60
        got = {"layout.switch_per_min": round((len(runs) - 1) / max(minutes, 1e-9), 2)}
        for fmt, key in (("split", "split"), ("face", "full_face"), ("graphic", "graphic")):
            ds = sorted(d for f, d in runs if f == fmt)
            if ds: got[f"layout.state_runs_s.{key}.p50"] = round(ds[len(ds) // 2] if len(ds) % 2 else (ds[len(ds) // 2 - 1] + ds[len(ds) // 2]) / 2, 2)
        # the share of the film in each format (style_diff layout.share_of_time.*): a short passed everything here and failed
        # style_diff after 20 minutes of rendering, on the share of the face tile alone (2026-12-18)
        total = sum(d for _, d in runs)
        for fmt, key in (("split", "split"), ("face", "full_face"), ("graphic", "graphic")):
            got[f"layout.share_of_time.{key}"] = round(sum(d for f, d in runs if f == fmt) / max(total, 1e-9), 3)
        bad = []
        if got["layout.switch_per_min"] < b["layout.switch_per_min"]["p10"] and "layout.switch_per_min" not in waive:
            bad.append(f"{got['layout.switch_per_min']} format changes/min < refs p10 {b['layout.switch_per_min']['p10']}")
        for k, v in got.items():
            if k.endswith(".p50") and v > b[k]["p90"] and k not in waive:
                bad.append(f"{k.split('.')[2]} shot median {v} s > refs p90 {b[k]['p90']} s")
            if ".share_of_time." in k and k in b and v > b[k]["p90"] and k not in waive:
                bad.append(f"{k.split('.')[2]} share of time {v} > refs p90 {b[k]['p90']}")
        last = runs[-1][0]
        if last != "face" and "end_state" not in waive:
            bad.append(f"ends on {last} (refs end on the face {b['end_state']['share']['full_face']:.0%}): end on the face or "
                       "waive \"end_state\" in style_ok")
        txt = ", ".join(f"{k.removeprefix('layout.')} {v}" for k, v in got.items()) + f", ends {last}"
        return not bad, ("; ".join(bad) + f" ({txt}): put face beats between the cards" if bad else txt)

    def attention_reset(self, lo: float = 4.0, hi: float = 5.0):
        """ref lesson R5 (Zack, refs): after the hook an attention reset lands 4-5 s in (a punch, a new graphic or piece)"""
        hit = [round(t, 2) for t in self.picture_events() if lo <= t <= hi]
        return bool(hit), f"picture events at {hit} s" if hit else f"nothing new on the picture between {lo} and {hi} s"

    def card_kind(self, o: dict) -> str:
        """a screen type: the card's type, for a drawn scene the kind of its first element (fan, flow, code, prop, bars...)"""
        sp = self.specs.get(o["id"], {})
        if sp.get("type") != "scene": return sp.get("type") or "?"
        els = [e for e in sp.get("els") or [] if isinstance(e, dict)]
        return f"scene:{els[0].get('k', '?')}" if els else "scene:empty"

    def screen_types(self, min_types: int = 5, max_share: float = 0.43, min_cards: int = 5):
        """ref lesson R38 (120-short catalogue): >= 5 distinct screen types a short, one type <= 43 % of the card time
        (scene_variety, Kamil 24.11, counts the main kinds of drawn scenes in a row; this one weighs the time on screen);
        a short with fewer than min_cards cards is judged by scene_unique alone"""
        if len(self.ovs) < min_cards: return True, f"{len(self.ovs)} cards (< {min_cards}): not judged"
        t: dict[str, float] = {}
        for o in self.ovs:
            k = self.card_kind(o); t[k] = t.get(k, 0.0) + o["dur"]
        tot = sum(t.values()) or 1e-9
        top = max(t, key=lambda k: t[k])
        ok = len(t) >= min_types and t[top] / tot <= max_share
        return ok, f"{len(t)} types ({', '.join(sorted(t))}), {top} {t[top] / tot:.0%} of card time (want >= {min_types}, <= {max_share:.0%})"

    def last_line_on_face(self):
        """round 2 S15: the last sentence is said on the face: no full-screen card or split over it (skip: end_hold)"""
        if self.plan.get("end_hold") is not None: return True, "end_hold: the tail holds a card"
        at = self.last_sentence_at()
        if at is None: return False, "no words"
        # the end board of plan end_card comes after the last word and is checked by short.end, not here
        boards = {o["id"] for o in self.ovs if self.typ(o) == "end"} if self.plan.get("end_card") is not None else set()
        over = [o["id"] for o in self.ovs if o["id"] not in boards and o["at"] + o["dur"] > at + 0.2 and (gfx_types.is_full(self.specs.get(o["id"], {})) or
                self.specs.get(o["id"], {}).get("layout") == "split" or o.get("split"))]
        return not over, f"cards over the last sentence ({at:.1f} s): {', '.join(over)}" if over else "the last sentence on the face"

    def short_options(self):
        """round 2 S8 (hook in the middle band + a punch on its end), S9 (one key word a caption line), S16 (the hook's
        nouns shown, or the producer told why not): the short's EDL options_used / plan hook_show_report"""
        used = self.edl.get("options_used", {})
        bad = ([] if used.get("hook_pos") == "mid" else ["hook_pos is not \"mid\" (S8)"]) + \
              ([] if used.get("caption_emph") == "key" else ["caption_emph is not \"key\" (S9)"])
        rep = self.plan.get("hook_show_report")
        if rep and rep.get("missing"): bad.append(f"hook_show: no asset for {', '.join(map(str, rep['missing']))} (rewrite the hook or add hook_assets)")
        return not bad, "; ".join(bad) or "S8, S9 used"

    def first_overlay_at(self): return 0.0 if self.hook_text() else round(min((o["at"] for o in self.ovs), default=self.len), 2)
    def film_len(self): return round(self.len, 1)  # seconds of the finished film (team/roles/producent-shortow.md: a short 30-55 s)
    def caption_pop(self): return self.plan.get("caption_pop") is True

    def layout_cards(self):
        return sum(1 for o in self.ovs if o.get("split") or o.get("corner") or self.typ(o) in ("web", "meme")
                   or self.specs.get(o["id"], {}).get("layout") in ("split", "corner", "full"))


class Out:
    def __init__(self, work: Path, out: Path):
        self.work, self.out = work, out
        self.warns: list[tuple[str, str]] = []  # (item id, advice): the item's "warnings", printed as WARN, never a failure
        self.story = load(work / "story.json", "story.json") if (work / "story.json").exists() else {}
        self.plan = {"skip": self.story.get("skip", {})}

    def made(self, fname: str) -> list[str]:
        p = self.work / fname
        return [c["id"] for c in load(p, fname).get("items", []) if c.get("make")] if p.exists() else []

    def out_long(self):
        films = sorted((self.out / "long").glob("*.mp4"))
        return bool(films), "" if films else "no out/long/*.mp4"

    def out_shorts_vs_clips(self):
        want = self.made("clips.json")
        if not want: return False, "clips.json has no clip with \"make\": true (shorts scout role)"
        miss = [c for c in want if not (self.out / "shorts" / f"{c}.mp4").exists()]
        return not miss, f"not rendered: {', '.join(miss)}" if miss else ""

    def out_youtube_meta(self):
        """long.md has its A/B/C titles; every description passes desc_check.py (chapters inside the long's description,
        a link to the long in every short, hashtag limits, no template leftovers; its WARN lines go to the report)"""
        p = self.out / "youtube" / "long.md"
        if not p.exists(): return False, "no out/youtube/long.md"
        t = p.read_text()
        need = [h for h in ("## Tytuły", "## Opis") if h not in t]
        titles = len(re.findall(r"^\| *[ABC] *\|", t, re.MULTILINE))
        bad = need + ([f"{titles} titles (want A, B, C rows)"] if titles < 3 else [])
        edl = self.work / "edl_long.json"
        try:
            film_s = body_len(load(edl, "edl_long.json")) if edl.exists() else None
            b, w = desc_check.check(self.out, film_s, self.made("clips.json"), post_check.article_said(self.long_words()))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            return False, f"desc_check failed: {e}"
        self.warns += [("out.youtube", x) for x in w]
        bad += b
        if self.long_words() is None: bad.append('numbers in the descriptions cannot be checked: plan_long.json names no "words" file that exists')  # as out.posts: never a silent skip
        return not bad, "; ".join(bad[:8])

    def out_titles(self):
        """the A/B/C titles (title_check.py): length, the phrase in the first words, a source, the promise said in the first 30 s"""
        p = self.out / "youtube" / "long.md"
        if not p.exists(): return False, "no out/youtube/long.md"
        plan = self.work / "plan_long.json"
        bad = title_check.problems(p.read_text(), title_check.opening_words(plan) if plan.exists() else None)
        self.warns += [("out.titles", w) for w in title_check.warnings(p.read_text())]
        return not bad, "; ".join(bad[:8])

    def out_hooks(self):
        """every short that is made has >= 3 hook variants that pass the 6 killers, the chosen one among them, and the
        hook bank row it started from (hook_check.py, style/hook_bank.json)"""
        p = self.work / "clips.json"
        items = [c for c in load(p, "clips.json").get("items", []) if c.get("make")] if p.exists() else []
        if not items: return False, "clips.json has no clip with \"make\": true"
        try:  # the loop too: a list missing in hook_lint.json is a KeyError only when the first hook is read
            ids, wl = set(hook_check.bank()), hook_check.lists()
            bad = [b for c in items for b in hook_check.clip_problems(c, ids, wl)]
        except (OSError, ValueError, KeyError, TypeError) as e:  # a hand-edited style file with a typo: name it
            return False, f"style/hook_bank.json or style/hook_lint.json cannot be read: {e!r}"
        return not bad, "; ".join(bad[:8]) or f"{len(items)} shorts"

    @staticmethod
    def research_open(form: str) -> list[str]:
        """research_gate.problems for a form; RESEARCH_GATE=off (logged by run_v4) or no ledger on this computer = none"""
        if os.environ.get("RESEARCH_GATE", "on") == "off" or not research_gate.LEDGER.exists(): return []
        return research_gate.problems(research_gate.load(research_gate.LEDGER), form, research_gate.checklist_ids())

    def out_thumbnails(self):
        d = self.out / "thumbnails"
        # research meant for thumbnails must be in them (research_gate.py; Kamil 2026-11-08 "dlaczego nic nie weszlo")
        if rb := self.research_open("thumbs"):
            return False, f"research_gate thumbs: {len(rb)} open: " + "; ".join(rb[:4])
        # one variant = long_<id>.jpg; thumbs.mjs also writes long_<id>_2560.png, which must not count as a second variant
        longs = {f.stem.removeprefix("long_") for f in d.glob("long_*.*") if f.suffix in (".jpg", ".png") and not f.stem.endswith("_2560")}
        miss = [c for c in self.made("clips.json") if not list(d.glob(f"{c}_cover.*"))]
        bad = ([f"{len(longs)} long thumbnail variants (want >= 2 for an A/B test)"] if len(longs) < 2 else []) + [f"no cover for {c}" for c in miss]
        return not bad, "; ".join(bad)

    def out_published(self):
        """phase "publish" (after the long's upload): A/B test, YT posts at the LinkedIn times, queue filled, blog live"""
        bad = publish_check.problems(self.out)
        return not bad, "; ".join(bad)

    def out_thumbs_read(self):
        """the long thumbnails at feed size (thumb_check.py): "big" read by OCR at 320 px, one variant without a face, words
        that complete the titles instead of repeating them"""
        spec = self.work / "thumbs.json"
        if not spec.exists(): return False, "no thumbs.json next to the plans (thumbs.mjs input)"
        md = self.out / "youtube" / "long.md"
        text = md.read_text() if md.exists() else ""
        titles = [r["title"] for r in title_check.titles(text)]
        try:
            sp = load(spec, "thumbs.json")
            bad, warns = thumb_check.check(sp, self.out, titles, title_check.phrase(text))
            bad = thumb_check.pick_problems(sp) + review_problems(self.work / "content_review_thumbs.json", thumb_texts(sp), f"{self.work} thumbs") + bad
            self.warns += [("out.thumbs_read", w) for w in warns]
        except (RuntimeError, OSError, ValueError, ImportError, subprocess.SubprocessError) as e:  # ffmpeg, tesseract, OpenCV
            return False, f"thumb_check failed: {e}"
        return not bad, "; ".join(bad[:8])

    def split_full_ab(self):
        """round 2 S19: layout "split_full" tried on 1-2 shorts as an A/B (split_share observed, never a rule)"""
        n = sum(1 for p in sorted(self.work.glob("edl_*.json")) if (load(p, p.name).get("options_used") or {}).get("split_full"))
        return 1 <= n <= 2, f"{n} shorts with split_full (want 1-2 for the A/B)"

    def thumbs_research(self):
        """round 2 TH4/TH6/TH8 in the thumbnails: every face variant placed by `thumb_check.py --place` ("placed") or with
        a hand "fx", tone "lift" on face variants, and the no-face variant built as layout "object" / a panel (a real object
        at >= 40 % of the height), not a crop of a chart"""
        spec = self.work / "thumbs.json"
        if not spec.exists(): return False, "no thumbs.json"
        longs = load(spec, "thumbs.json").get("long", [])
        face = [v for v in longs if not v.get("no_face") and v.get("layout") != "object"]
        bad = [f"long_{v['id']}: not placed (thumb_check.py --place)" for v in face if not (v.get("placed") or "fx" in v)]
        bad += [f"long_{v['id']}: tone is not \"lift\"" for v in face if v.get("tone") != "lift"]
        if not any(v.get("layout") == "object" or v.get("panel") for v in longs): bad.append("no variant with layout \"object\" or a panel (TH8)")
        return not bad, "; ".join(bad[:6]) or f"{len(longs)} variants use TH4/TH6/TH8"

    def out_manifest(self):
        """every film and material folder made by the current pipeline code (manifest.py)"""
        if not self.out.is_dir(): return False, f"no out folder {self.out}"
        bad = manifest.check(self.out)
        return not bad, f"{len(bad)} part(s): " + "; ".join(bad[:6]) if bad else "every part stamped by the current code"

    def short_titles(self, need: int = 2):
        """plan1 5.3: every short that is made has >= 2 title variants (A/B in its `## Tytuły` table, title_check rows), each
        <= 60 characters; WARN when none follows "Claude Code + <business thing> = <result>" (the niche's best pattern)"""
        bad = []
        for c in self.made("clips.json"):
            p = self.out / "youtube" / "shorts" / f"{c}.md"
            rows = title_check.titles(p.read_text(encoding="utf-8")) if p.exists() else []
            if len(rows) < need: bad.append(f"{c}: {len(rows)} title variants (want >= {need} in ## Tytuły)"); continue
            bad += [f"{c} {r['variant']}: {len(r['title'])} characters" for r in rows if len(r["title"]) > title_check.MAX_LEN]
            if not any(re.search(r"\+.+=", r["title"]) for r in rows): self.warns.append(("out.short_titles", f"{c}: no variant \"<tool> + <thing> = <result>\""))
        return not bad, "; ".join(bad[:6]) or "every short has A/B titles"

    def long_film(self) -> Film | None:
        """the long as film_check reads it before the render (plan_long.json + its EDL), None when not there"""
        p = self.work / "plan_long.json"
        if not p.exists(): return None
        try: return Film(self.work, "long")
        except SystemExit: return None

    def long_md(self) -> str:
        p = self.out / "youtube" / "long.md"
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def chapters_match(self, near: float = 3.0, max_len: int = 60):
        """L1 (Huberman, KO, GI): the description's chapters are the film's chap cards: same count (a 0:00 intro row
        allowed), each card's text in a chapter title starting within 3 s of the card. WARN: a title > 60 characters or
        one that starts with a call to action"""
        f, md = self.long_film(), self.long_md()
        if f is None or not md: return False, "no plan_long.json / out/youtube/long.md"
        desc = md[md.find("Rozdziały:"):] if "Rozdziały:" in md else ""
        rows = [(desc_check.seconds(m), md_line.split(None, 1)[1].strip() if len(md_line.split(None, 1)) > 1 else "")
                for md_line in desc.splitlines() if (m := desc_check.CHAPTER.match(md_line))]
        chaps = sorted((o["at"], chap_text(f.specs[o["id"]])) for o in f.ovs if f.typ(o) == "chap")
        if not rows: return False, "no Rozdziały: block"
        body = [r for r in rows if r[0] > 0] if len(rows) == len(chaps) + 1 else rows
        bad = [f"{len(rows)} chapters vs {len(chaps)} chap cards"] if len(body) != len(chaps) else []
        for (at, text), (t, title) in zip(chaps, body, strict=False):
            if abs(at - t) > near: bad.append(f"chapter {title!r} at {t} s, its card at {at:.0f} s")
            if norm_word(text)[:12] not in norm_word(title): bad.append(f"chapter {title!r} is not the card text {text!r}")
        for _, title in rows:
            if len(title) > max_len: self.warns.append(("out.chapters", f"chapter {title!r}: {len(title)} characters > {max_len}"))
            if re.match(r"(?i)(subskrybuj|kliknij|zapisz|sprawdź|zobacz|obserwuj)\b", title): self.warns.append(("out.chapters", f"chapter {title!r} starts with a call to action"))
        return not bad, "; ".join(bad[:6]) or f"{len(chaps)} chapters = chap cards"

    def resources_given(self):
        """L19 (Nate Herk): when the long says "w opisie" / "do opisu", long.md has `## Zasoby` or `## Prompty` with a link or code"""
        f, md = self.long_film(), self.long_md()
        if f is None or not md: return False, "no plan_long.json / out/youtube/long.md"
        said = " ".join(w.lower() for _, w in f.film_words())
        if not re.search(r"\b(w|do) opisu\b|\bw opisie\b", said): return True, "the film promises nothing in the description"
        sec = desc_check.section(md, "Zasoby") or desc_check.section(md, "Prompty") or ""
        ok = bool(re.search(r"https?://|```", sec))
        return ok, "## Zasoby with a link or code" if ok else 'the film says "w opisie": long.md needs ## Zasoby / ## Prompty with a link or code'

    def sources_listed(self):
        """L20: every verified claim of the long (plan_long.json "verified_claims") has a source URL in plan "sources"
        {id: url} and that URL is in long.md `## Źródła`"""
        f, md = self.long_film(), self.long_md()
        if f is None or not md: return False, "no plan_long.json / out/youtube/long.md"
        claims = [c for c in f.plan.get("verified_claims", []) if any(o["id"] == c for o in f.ovs)]
        if not claims: return True, "no verified claims on screen"
        src, sec = f.plan.get("sources") or {}, desc_check.section(md, "Źródła") or ""
        bad = [c for c in claims if not (isinstance(src.get(c), str) and src[c].startswith("http") and src[c] in sec)]
        return not bad, f"claims without a source in ## Źródła: {', '.join(bad[:6])}" if bad else f"{len(claims)} claims sourced"

    def long_words(self) -> Path | None:
        """the long's whisper words file (plan_long.json "words"), None when it is not named or missing"""
        plan = self.work / "plan_long.json"
        words = load(plan, "plan_long.json").get("words") if plan.exists() else None
        return self.work / words if words and (self.work / words).exists() else None

    def out_posts(self):
        want = self.made("posts.json")
        if not want: return False, "posts.json has no post with \"make\": true (social role)"
        wf = self.long_words()  # numbers in a post must be said in the film (PLAN 4.2), blocking: no words file = FAIL, as out.article
        bad = [] if wf else ['numbers in the posts cannot be checked: plan_long.json names no "words" file that exists']
        for pid in want:
            d = self.out / "posts" / pid
            if not (d / "post.md").exists(): bad.append(f"{pid}: no post.md")
            bad += [f"{pid}: {p}" for p in post_check.problems(d, wf)]
            self.warns += [("out.posts", f"{pid}: {w}") for w in post_check.warnings(d)]  # the graphic alone (OCR, contrast) and the text habits
        bad += self.publish_days(want)
        return not bad, "; ".join(bad)

    def publish_days(self, want: list[str]) -> list[str]:
        """round 2 LI6 (PLAN 4.5): one post a day, so each made post has its own "publish_day" (day after the long's
        premiere, 0 = that day) in posts.json; a missing day is a WARN, two posts on one day fail"""
        items = {i.get("id"): i for i in load(self.work / "posts.json", "posts.json").get("items", []) if isinstance(i, dict)}
        days: dict[int, list[str]] = {}
        bad = []
        for pid in want:
            day = items.get(pid, {}).get("publish_day")
            if day is None: self.warns.append(("out.posts", f"{pid}: no publish_day in posts.json (one post a day, the film spread over >= 5 days)"))
            elif isinstance(day, bool) or not isinstance(day, int) or day < 0: bad.append(f"{pid}: publish_day {day!r} is not a whole number of days >= 0")
            else: days.setdefault(day, []).append(pid)
        return bad + [f"publish_day {d}: {', '.join(p)} (one post a day)" for d, p in days.items() if len(p) > 1]

    YIELD_GAP = 200  # words of the long (~1.5 min) that no post, short or named skip may leave unused

    def content_yield(self) -> tuple[bool, str]:
        """Kamil 2026-12-13 'sprawdzaj moze wyciagniesz wiecej postow short wiecej postow i karuzel z kontentu': every stretch of
        the long over YIELD_GAP words is used by a post (posts.json "words"), a short (shorts_map.md, column 2) or named in
        posts.json "yield_skip": [{"words": "a-b", "why": "..."}] (an outro, a call to subscribe). Word numbers = the long's words file."""
        wf = self.long_words()
        if wf is None: return False, 'plan_long.json names no "words" file that exists: the use of the film cannot be measured'
        raw = json.loads(wf.read_text(encoding="utf-8"))
        n = len(raw.get("transcription") or raw.get("words") or []) if isinstance(raw, dict) else len(raw)
        posts = load(self.work / "posts.json", "posts.json") if (self.work / "posts.json").exists() else {}
        spans: list[str] = [str(i.get("words", "")) for i in posts.get("items", []) if isinstance(i, dict)]
        bad = [f"yield_skip {k.get('words')!r} has no why" for k in posts.get("yield_skip", []) if isinstance(k, dict) and not str(k.get("why", "")).strip()]
        spans += [str(k.get("words", "")) for k in posts.get("yield_skip", []) if isinstance(k, dict) and str(k.get("why", "")).strip()]
        smap = self.work / "shorts_map.md"
        if smap.exists():
            spans += [m.group(1).split("(")[0] for m in re.finditer(r"^\| *S\d+ *\|([^|]*)\|", smap.read_text(encoding="utf-8"), re.MULTILINE)]
        used = [False] * n
        for sp in spans:
            for a, b in re.findall(r"(\d+) *- *(\d+)", sp):
                for k in range(int(a), min(int(b) + 1, n)): used[k] = True
        gaps, start = [], None
        for k in range(n + 1):
            if k < n and not used[k]:
                start = k if start is None else start
            elif start is not None:
                if k - start > self.YIELD_GAP: gaps.append(f"words {start}-{k - 1} ({k - start}) are in no post, no short, no yield_skip")
                start = None
        bad += gaps
        return not bad, "; ".join(bad) or f"{100 * sum(used) // max(n, 1)} % of the long's words used"

    def out_article(self):
        """the blog article for kamiljan.com (team/roles/artykul.md): out/blog/<slug>/article.json passes article_check, numbers
        checked against the long's words (plan_long.json "words"; without them the item fails)"""
        arts = sorted((self.out / "blog").glob("*/article.json"))
        if not arts: return False, "no out/blog/<slug>/article.json (artykul role)"
        wf = self.long_words()
        if wf is None: return False, 'numbers in the article cannot be checked: plan_long.json names no "words" file that exists'
        bad = [f"{a.parent.name}: {p}" for a in arts for p in article_check.problems(a.parent, wf)]
        # a YouTube thumbnail sells a click in the feed; on the blog its words mean nothing (Kamil 2026-11-08, cover
        # "18% LECI NA SLEPO": "bardzo bez sensu i zdjecie i tekst na bloga"): the cover is made for the article
        thumbs = {f.read_bytes() for f in (self.out / "thumbnails").glob("*") if f.is_file()} if (self.out / "thumbnails").is_dir() else set()
        for a in arts:
            cov = a.parent / str((load(a, a.name).get("cover") or {}).get("src", ""))
            if cov.is_file() and cov.read_bytes() in thumbs: bad.append(f"{a.parent.name}: the cover is a copy of a YouTube thumbnail (make one for the article)")
        self.warns += [("out.article", f"{a.parent.name}: {w}") for a in arts for w in article_check.warnings(a.parent)]
        return not bad, "; ".join(bad[:8])


    def out_instagram(self):
        """the Instagram form (team/roles/social.md): out/instagram/<post>/ carousels + reels/<short>.json pass ig_check,
        numbers checked against the long's words (without them the item fails, as out.posts)"""
        wf = self.long_words()
        if wf is None: return False, 'numbers in the Instagram captions cannot be checked: plan_long.json names no "words" file that exists'
        bad, warn = ig_check.check(self.out / "instagram", wf)
        self.warns += [("out.instagram", w) for w in warn]
        return not bad, "; ".join(bad[:8])

FRAGMENT_TAG = "fragment test, whole-film item:"


def fragment_of(work: Path) -> dict | None:
    """the FRAGMENT.json fragment.py wrote in this work folder ({src_work, from_word, to_word, ...}); None for a film"""
    p = work / "FRAGMENT.json"
    if not p.is_file(): return None
    try: rec = json.loads(p.read_text())
    except ValueError: return None
    ok = isinstance(rec, dict) and isinstance(rec.get("src_work"), str) and all(
        isinstance(rec.get(k), int) and not isinstance(rec.get(k), bool) for k in ("from_word", "to_word"))
    return rec if ok else None


def talk(obj) -> bool:
    """two people (kind.is_talk: the plan's "podcast" key, else content_kind.json in the work folder)"""
    work = getattr(obj, "work", None)
    return content_kind.is_talk(obj.plan, work) if work is not None else bool(content_kind.from_plan(obj.plan))


def judge(obj, item: dict) -> tuple[str, str]:
    skip = (obj.plan.get("skip") or {}).get(item["id"])
    # "no_skip": an item that is itself a list of reasons (the capability map) has no off switch: one sentence on
    # long.capabilities waived every required feature at once (pg-review 2026-11-09 code-1); its "no_skip" says what to do
    if item.get("no_skip") and skip is not None: return "FAIL", f'"skip": {{"{item["id"]}": ...}} is not allowed: {item["no_skip"]}'
    if isinstance(skip, str) and len(skip.strip()) >= SKIP_MIN: return "SKIP", skip.strip()
    # "podcast": a conversation of two people (plan "podcast", ADR-0031) is not a solo explainer: {"off": why} = not
    # asked there, {"value": x, "why": ...} = its own threshold (Kamil 2026-11-22: minimal graphics, no drawings)
    pod = item.get("podcast") if talk(obj) else None
    if isinstance(pod, dict) and isinstance(pod.get("off"), str): return "SKIP", f"podcast: {pod['off']}"
    if isinstance(pod, dict) and "value" in pod: item = {**item, "value": pod["value"]}
    # "plan_on": {"key": k, "off": why} = the item is asked only when the plan sets k to true (memes are off unless the
    # plan asks, build_edl drops the cards: Kamil 2026-11-23 "nie uzywaj memow")
    gate = item.get("plan_on")
    if isinstance(gate, dict) and obj.plan.get(gate.get("key")) is not True: return "SKIP", f'plan "{gate.get("key")}" off: {gate.get("off")}'
    fn = getattr(obj, item["metric"], None)
    if fn is None: raise SystemExit(f"film_check: style/checklist.json {item['id']}: unknown metric {item['metric']!r}")
    args = item.get("args", {})  # "args": the metric's own parameters, data like the value
    if not isinstance(args, dict): raise SystemExit(f"film_check: style/checklist.json {item['id']}: \"args\" = an object, got {args!r}")
    try: inspect.signature(fn).bind(**args)  # only the binding: a TypeError inside the metric stays a real traceback
    except TypeError as e: raise SystemExit(f"film_check: style/checklist.json {item['id']}: \"args\" {args!r} do not fit {item['metric']}: {e}") from e
    v = fn(**args)
    detail = ""
    if isinstance(v, tuple): v, detail = v
    op, want = item["op"], item.get("value")
    if op == "true" or want == "all": ok = bool(v)
    elif op == ">=": ok = v >= want
    elif op == "<=": ok = v <= want
    elif op == "==": ok = v == want
    else: raise SystemExit(f"film_check: {item['id']}: op {op!r}")
    shown = detail or (f"{v} {op} {want}" if op not in ("true",) and want != "all" else "")
    # a fragment test (fragment.py, long-lite phase 7) is a few minutes of a long: a count or a place over the whole film
    # (memes >= 3, the name card, the mid CTA, the recap at the end) cannot hold there; it is shown with FRAGMENT_TAG (the
    # report row says "fragment": true, research_gate --report reads that), every other item still fails (Kamil 2026-11-14
    # "chce normalnie dla paru minut tak zeby byl caly proces"). accept.py never accepts a fragment as the long
    if not ok and item.get("whole_film") and fragment_of(obj.work): return "WARN", f"{FRAGMENT_TAG} {shown or f'{v} {op} {want}'}"
    if not ok and item.get("level") == "warn": return "WARN", f"{v} {op} {want}: {shown}"  # observe: advice until the evidence holds
    return ("OK" if ok else "FAIL"), shown


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--json"]; as_json = "--json" in argv
    if len(args) < 2: print(__doc__, file=sys.stderr); return 2
    phase = None
    if "--phase" in args:  # items with a "phase" run only when asked (run_v4.sh: "behind" right after behind.py)
        i = args.index("--phase")
        if i + 1 >= len(args): print("film_check: --phase needs a name", file=sys.stderr); return 2
        phase = args[i + 1]; del args[i:i + 2]
    work = Path(args[0])
    every = load(CHECKLIST, "style/checklist.json")["items"]
    items = [x for x in every if x.get("phase") == phase]
    if phase is not None and not items:  # a typo must not pass a gate with nothing checked
        known = sorted({x["phase"] for x in every if x.get("phase")})
        print(f"film_check: no items with phase {phase!r} in style/checklist.json (known: {', '.join(known) or 'none'})", file=sys.stderr)
        return 2
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args): print("film_check: --out needs a folder", file=sys.stderr); return 2
        targets = [("out", Out(work, Path(args[i + 1])))]
    else:
        targets = [(f, Film(work, f)) for f in args[1:]]
    report, failed = [], 0
    for name, obj in targets:
        fmt = obj.fmt if isinstance(obj, Film) else "out"
        for it in (x for x in items if x["fmt"] == fmt):
            seen = len(getattr(obj, "warns", []))
            st, detail = judge(obj, it)
            failed += st == "FAIL"
            report.append({"film": name, "id": it["id"], "status": st, "detail": detail, "why": it["why"],
                           "fragment": st == "WARN" and detail.startswith(FRAGMENT_TAG),
                           "warnings": [w for _, w in getattr(obj, "warns", [])[seen:]]})  # the checker's own advice for this item
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        for r in report:
            print(f"{r['status']:4} {r['film']:<22} {r['id']:<22} {r['detail']}" + (f"\n       why: {r['why']}" if r["status"] == "FAIL" else ""))
            for w in r["warnings"]: print(f"WARN {r['film']:<22} {r['id']:<22} {w}")
        print(f"film_check: {failed} missing" if failed else "film_check: all items met or skipped with a reason")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
