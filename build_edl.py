#!/usr/bin/env python3
"""build_edl.py plan.json -> edl.json
plan: {"words": "x.cw.json", "sil": "x.sil", "src": "/path.mp4", "keeps": [[w0, w1, {"t0":opt,"t1":opt}], ...],
       "gfx": [{"id":..., "word": idx, "lead": 0.0}], "gfx_lead": -0.12, "gfx_dir": "...", "gfx_specs": "...", "face": [x,y], "zooms": [1.0, 1.15]}
plan2 cards (gfx/cards_lib.mjs, all opt-in): a gfx entry's "item_words" [idx, ...] times a "list" card's items (L8: overlay
delays / items_said / item_lead); "note", "lower" + "define", "chap" + "chap_style" are held to their rules here (L9, L12,
L21); each such overlay gets "variant" (roadmap | part_tag | define | note | upto | stack). Beats: plan "beat_opt_in" (beats.py)."""
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import color_ref
import cut_fix
import cuts
import edges
import edl_guard
import framing
import gfx_events
import kind
import meme_ledger
import news_frame
import terms
import themes
import timeline
import title_check  # its STOP words: the caption key word (S9) is never one of them
from gfx_types import CORNER, DEFINE, NOTE, SIDE_BOX, SPLIT, SPLIT_FULL, beside, has_pip

# keys of the face box under a 9:16 card (assemble.py): caption line y in px, face point in the box height, picture scale
# (< 1 = smaller picture on its blurred copy; 0 divides by zero in assemble.py, film 2 review 2026-11-04)
SAFE_H = {"corner": 1010, "full": 1170, "split_full": 760, None: 930}  # = gfx/scene_lib.mjs sceneSafe (tests/test_accepted.py)
SCENE_GAP = 40  # px between a drawing's bottom and the caption line
CHIN_AIR = 60  # px between the chin and a breakout tile's bottom edge (NOTES_LOG 186)
CAP_HALF, HEAD_UP, CHIN = 50, 300, 250  # px: half a caption line (Montserrat 92, outline 7); the head above / below the face point
BOX_KEYS = (("caption_y", 0, 1920), ("face_anchor", 0.0, 1.0), ("face_zoom", 0.4, 1.0), ("breakout", 0, 400))  # breakout: assemble.py + breakout.py

P = json.loads(Path(sys.argv[1]).read_text())
if P.get("caption_level") is not None and not (type(P["caption_level"]) is int and 100 <= P["caption_level"] <= 1820):
    sys.exit(f"caption_level: whole px 100..1820, got {P['caption_level']!r}")
# one person or two (content_kind.py measured the recording, Kamil 2026-11-22): a plan without "podcast" follows the
# measurement, so a two-person talk gets the podcast rules (podcast.py framing, word punches) without a hand key
if (said := kind.from_plan(P)) is not None: print(f"kind: {'talk' if said else 'solo'} (plan key \"podcast\")")
elif kind.is_talk(P, Path.cwd()): P["podcast"] = True; print("kind: talk (content_kind.json): podcast rules")
else: print("kind: solo (content_kind.json or not measured): one-person rules")
# the words as the captions show them: style/terms.json, then plan "word_fix" (terms.caption_texts), before any caption is built
_heard = json.loads(Path(P["words"]).read_text())["transcription"]
try:
    W = [(x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000, t) for x, t in zip(_heard, terms.caption_texts(_heard, P.get("word_fix")), strict=True)]
except ValueError as e:
    sys.exit(f"build_edl: {e}")
v = [float(x) for x in re.findall(r"silence_(?:start|end): ([0-9.]+)", Path(P["sil"]).read_text())]
SIL = [(v[i], v[i + 1]) for i in range(0, len(v) - 1, 2)]
PRE, POST, MINGAP, KEEP_L, KEEP_R = 0.10, 0.16, 0.45, 0.15, 0.12
# plan key "pads" (optional): more air at cuts, e.g. {"pre": 0.18, "post": 0.28, "keep_l": 0.28, "keep_r": 0.22, "mingap": 0.7}
# pre/post = sound kept before the first / after the last word of a keep; keep_l/keep_r = pause kept after / before speech
# where a long pause inside a keep is shortened; mingap = only pauses longer than this are shortened. Absent = defaults above.
# the long: only named mistakes are cut, and pauses keep their air (cuts.py, Kamil 2026-11-15); its default pads
# are the breathing ones
LONG = Path(sys.argv[1]).name == "plan_long.json"  # the long of a recording (run_v4.sh: plan_<film>.json); shorts and tests are other plans
if not LONG and not P.get("vertical") and Path(sys.argv[1]).name.startswith("plan_"):  # a long under another name skips cuts.py
    print(f"build_edl: WARN {Path(sys.argv[1]).name} is a horizontal film not named plan_long.json: cuts.py (named cuts, "
          f"breathing pads) does not hold it; run_v4.sh and accept.py also know the long by the name long", file=sys.stderr)
_order = cuts.order(P.get("keeps") or [])
if _order: sys.exit("keeps out of order: " + "; ".join(_order))
if LONG:
    _cut = cuts.problems(P, len(W))
    if _cut: sys.exit("long cut: " + "; ".join(_cut))
_pads = P.get("pads", cuts.LONG_PADS if LONG else None)
if _pads is not None:
    if not isinstance(_pads, dict) or set(_pads) - {"pre", "post", "keep_l", "keep_r", "mingap"}:
        sys.exit(f"pads: object with keys pre, post, keep_l, keep_r, mingap, got {_pads!r}")
    for _k, _v in _pads.items():
        if isinstance(_v, bool) or not isinstance(_v, (int, float)) or not 0 <= _v <= 2: sys.exit(f"pads.{_k}: seconds 0..2, got {_v!r}")
    PRE, POST, MINGAP, KEEP_L, KEEP_R = (_pads.get(k, d) for k, d in (("pre", PRE), ("post", POST), ("mingap", MINGAP), ("keep_l", KEEP_L), ("keep_r", KEEP_R)))
    # a shortened pause is longer than mingap and keeps keep_l + keep_r of it: more than mingap would let the next piece start
    # before the previous one ends (the same sound twice)
    if KEEP_L + KEEP_R >= MINGAP: sys.exit(f"pads: keep_l + keep_r ({KEEP_L:g} + {KEEP_R:g}) must be below mingap ({MINGAP:g})")
ranges = []
EF = edges.options(P); ENERGY = None; moved = 0  # plan key "edge_fix" (edges.py): dead air / loud cuts at keep edges
# on by default when the recording's wav is there (Kamil 2026-12-14: 14:03 "rynek prac-", 16:42 a letter left; 6 of the 11
# koszt AI shorts had a cut in speech too); "edge_fix": false in the plan turns it off
if EF is None and "edge_fix" not in P and edges.wav_path(P, {}) is not None: EF = edges.options({"edge_fix": {"dips": True}})
if EF is not None and EF["dips"]:
    wav = edges.wav_path(P, EF)
    if wav is None: sys.exit("edge_fix.dips: no 16-bit wav of the recording (set edge_fix.wav)")
    try: ENERGY = edges.Energy(wav)
    except edges.BAD_WAV as e: sys.exit(f"edge_fix.dips: {wav}: {e}")
for k in P["keeps"]:
    a, b = k[0], k[1]; o = k[2] if len(k) > 2 else {}
    t0 = o.get("t0", W[a][0] - PRE); t1 = o.get("t1", W[b][1] + POST)
    # the cut word before ends where the keep may start; an end that runs into the kept word is whisper stretching it over
    # a retake (2026-12-16: the cut word ran 1.8 s into the second go and the keep lost 1.9 s of speech): ignored
    prev_end = W[a - 1][1] if a > 0 and W[a - 1][1] <= W[a][0] else W[a][0] - PRE  # touching words: the old rule
    if a > 0 and "t0" not in o: t0 = max(t0, prev_end + 0.02)
    if b + 1 < len(W) and "t1" not in o: t1 = min(t1, max(W[b + 1][0] - 0.03, W[b][1] + 0.05))
    f0 = EF is None or "t0" not in o; f1 = EF is None or "t1" not in o  # with edge_fix an explicit t0/t1 is final
    # if a real silence sits right at the boundary, snap into it (cleaner cut)
    for ss, se in SIL:
        if f0 and ss - 0.3 < t0 < se and se - t0 < 0.4: t0 = max(t0, se - 0.08)
        if f1 and ss < t1 < se + 0.3 and t1 - ss < 0.4: t1 = min(t1, ss + 0.12)
    # drop leftover blips: keep that starts with <0.35 s of sound then a long pause starts after the pause (and mirror for the end)
    for ss, se in SIL:
        if f0 and se - ss > 0.4 and t0 <= ss < t0 + 0.35 and se < t1 - 0.5: t0 = se - 0.08
        if f1 and se - ss > 0.4 and t1 - 0.35 < se <= t1 and ss > t0 + 0.5: t1 = ss + 0.12
    if EF is not None:
        e0, e1 = t0, t1
        t0, t1 = edges.trim_dead_air(t0, t1, SIL, f0, f1)
        if ENERGY is not None:  # a cut in loud speech -> nearest energy dip, never past the neighbouring words
            # the words' own times may be off by a syllable (16:42: the kept word "started" inside the cut word before
            # it): the quiet frame may lie up to INTO_WORD inside the kept word; words_check then proves no word was lost
            if f0: t0 = edges.snap_loud(t0, prev_end - 0.06 if a > 0 else 0.0, min(W[a][0] + edges.INTO_WORD, t1 - 0.3), ENERGY, EF)
            if f1: t1 = edges.snap_loud(t1, max(W[b][1] - edges.INTO_WORD, t0 + 0.3), W[b + 1][0] + 0.06 if b + 1 < len(W) else t1 + EF["win"], ENERGY, EF)
        inside = f0 and bool(ranges) and ranges[-1][2] < a and ranges[-1][1] > t0
        if inside: t0 = ranges[-1][1]  # never play the same sound twice
        if t1 - t0 < 0.05:
            why = "it lies inside the previous keep" if inside else "check its t0/t1"
            sys.exit(f"edge_fix: keep {k[:2]} ends before it starts ({t0:.2f}-{t1:.2f} s): {why}")
        moved += (t0, t1) != (e0, e1)
    ranges.append([max(0.0, t0), t1, a])
if EF is not None: print("edge_fix moved", moved, "keep edges")
# tighten long pauses inside kept ranges using measured silence
if "seg_exact" in P and type(P["seg_exact"]) is not bool: sys.exit(f"seg_exact: true or false, got {P['seg_exact']!r}")  # assemble.py reads bool(): "false" would turn it on
MIN_SEG = P.get("min_seg")  # s: no piece shorter than this between two cuts (a 0.7 s flash reads as a double cut)
if MIN_SEG is not None and (type(MIN_SEG) not in (int, float) or not 0 < MIN_SEG <= 3): sys.exit(f"min_seg: seconds 0..3, got {MIN_SEG!r}")
segs = []
for t0, t1, a in ranges:
    cur = t0; rs = []
    for ss, se in SIL:
        if ss > cur + 0.3 and se < t1 - 0.3 and se - ss > MINGAP:
            rs.append([cur, ss + KEEP_L, "pause"]); cur = se - KEEP_R
    rs.append([cur, t1, "end"])
    while MIN_SEG and len(rs) > 1:  # keep the shorter of the two pauses around a too-short piece (merge across it)
        k = next((i for i, r in enumerate(rs) if r[1] - r[0] < MIN_SEG), None)
        if k is None: break
        j = k - 1 if k == len(rs) - 1 or (k > 0 and rs[k][0] - rs[k - 1][1] < rs[k + 1][0] - rs[k][1]) else k
        rs[j:j + 2] = [[rs[j][0], rs[j + 1][1], rs[j + 1][2]]]
    segs += rs
if "cut_fix" in P:  # cut edges moved by hand on the Kdenlive timeline (cut_fix.py, kden_import.py)
    _before = [(s[0], s[1]) for s in segs]
    try:
        print("cut_fix moved", cut_fix.apply(segs, P["cut_fix"]), "cut edges")
        cut_fix.same_words(_before, segs, W, {i for k in P["keeps"] for i in range(k[0], k[1] + 1)})
    except cut_fix.CutFixError as e: sys.exit(str(e))
# zoom: toggle only on real jump cuts (removed > 0.8 s of source) -> hides the jump
zs = P.get("zooms", [1.0, 1.15]); zi = 0; out = []; prev_end = None
EXACT = bool(P.get("seg_exact"))  # assemble.py cuts whole frames then: film times come from timeline.py, never from EDL lengths
try:  # plan "zoom_every_s" / "part_framing" (ledger L10, "second camera from one"): framing.py decides every level then
    FRAMING = framing.options(P, Path(sys.argv[1]).resolve().parent, len(W))
except framing.FramingError as e:
    sys.exit(str(e))
FRAMING_REPORT = None
if FRAMING is None:
    for s0, s1, kind in segs:
        if prev_end is not None and (s0 - prev_end > 0.8 or P.get("zoom_every_cut")): zi = (zi + 1) % len(zs)
        out.append({"src": "A", "in": round(s0, 3), "out": round(s1, 3), "zoom": zs[zi]}); prev_end = s1
else:
    out, FRAMING_REPORT = framing.assign(framing.part_pieces(segs, W, FRAMING["parts"]), W, zs, FRAMING, EXACT, bool(P.get("zoom_every_cut")))
def src2out(t):
    return timeline.src2out(t, out, EXACT)
total = timeline.total(out, EXACT)
specs = {s["id"]: s for s in json.loads(Path(P["gfx_specs"]).read_text())} if P.get("gfx_specs") else {}
ovs = []
def side_box(gid):  # a 16:9 side box covers the face, so no zoom under it; a 9:16 top card (canvas "v") sits above the face
    sp = specs.get(gid, {})
    # a 9:16 "float" in its own screen (layout split/corner): the face sits in a box or circle, a zoom there only jumps
    if sp.get("canvas") == "v" and sp.get("type") in ("float", "scene") and sp.get("layout") in ("split", "corner", "split_full"): return True
    if sp.get("canvas") == "v" and sp.get("face_corner"): return True  # a full card with the face in the corner circle
    # a 9:16 "web" card with the face in a box under it: a punch-in there shows the face far too close (Kamil 2026-10-31, c2)
    if sp.get("canvas") == "v" and sp.get("type") == "web" and sp.get("layout", "split") in ("split", "split_full"): return True
    if sp.get("canvas") == "v" and sp.get("type") == "meme" and sp.get("layout", "split") in ("split", "corner", "split_full"): return True
    return sp.get("type") in SIDE_BOX and sp.get("canvas") != "v" and not beside(sp)  # beside the head: zoom allowed
if P.get("gfx") and not (P.get("gfx_specs") and P.get("gfx_dir")):
    sys.exit("gfx: the plan places graphics, so it needs \"gfx_specs\" (cards file) and \"gfx_dir\" (their .mov folder)")
_lead = P.get("gfx_lead", 0.0)  # seconds a graphic enters before its word; film_check wants -0.5..-0.1
if isinstance(_lead, bool) or not isinstance(_lead, (int, float)) or not -2 <= _lead <= 0:
    sys.exit(f"gfx_lead: seconds before the word, -2..0 (film_check wants -0.5..-0.1), got {_lead!r}")
ITEM_EARLY, ITEM_LATE, ITEM_HOLD = 0.05, 0.3, 1.5  # s: an item never shows before it is said (+ lead); later than 0.3 s = WARN


def list_timing(g, sp, at, lead):
    """plan gfx "item_words" (ledger plan2:L8): the word that names each item shown on a "list" card -> when each item
    may come in. The card's .mov is drawn before this step (run_v4.sh), so the spec's "delays" must already say it: an
    item on screen before its word (+ the card's lead) stops the build with the delays to put in gfx_specs.json"""
    gid, iw, items = g["id"], g["item_words"], sp.get("items")
    if sp.get("type") != "list": sys.exit(f"{gid}: item_words is for a \"list\" card, this one is {sp.get('type')!r}")
    if not (isinstance(items, list) and items): sys.exit(f"{gid}: a list with item_words needs \"items\"")
    n = sp.get("upto", len(items)); stacked = "upto" not in sp
    if type(n) is not int or not 1 <= n <= len(items): sys.exit(f"{gid}: upto = a whole number 1..{len(items)}, got {n!r}")
    d = sp.get("delays") or []
    if not (isinstance(d, list) and all(v is None or (type(v) in (int, float) and v >= 0) for v in d)):
        sys.exit(f"{gid}: delays = seconds >= 0 or null per item, got {d!r}")
    kept = {i for k in P["keeps"] for i in range(k[0], k[1] + 1)}
    if not (isinstance(iw, list) and len(iw) == n and all(type(i) is int and i in kept for i in iw) and iw == sorted(iw)):
        sys.exit(f"{gid}: item_words = {n} kept word indexes in order (one per item shown), got {iw!r}")
    said = [src2out(W[i][0]) for i in iw]
    need = [max(0.0, t + lead - at) for t in said]  # earliest delay of each item
    first = 0 if stacked else n - 1  # an "upto" card: the earlier items stand still from its start
    if any(t + lead > at + ITEM_EARLY for t in said[:first]):
        sys.exit(f"{gid}: \"upto\" {n}: items 1..{n - 1} are on the card from its start, so their words come before it")
    # the delay the renderer uses (gfx/cards_lib.mjs listHtml): the spec's, else i s in a stack, 0.3 s for an "upto" card
    moving = range(first, n)
    timed = {i: float(d[i]) if i < len(d) and d[i] is not None else float(i if stacked else 0.3) for i in moving}
    want = [None] * first + [round(need[i] + 0.02, 2) for i in moving]
    early = [i + 1 for i in moving if timed[i] < need[i] - ITEM_EARLY]
    if early:
        sys.exit(f"{gid}: item(s) {early} on screen before they are said; set \"delays\": {json.dumps(want)} in {P['gfx_specs']} and render the card again")
    late = [i + 1 for i in moving if timed[i] > need[i] + ITEM_LATE]
    if late: print(f"WARN {gid}: item(s) {late} come in more than {ITEM_LATE} s after their word; delays from item_words: {json.dumps(want)}")
    if sp["dur"] < timed[n - 1] + ITEM_HOLD:
        sys.exit(f"{gid}: dur {sp['dur']} s: the last item needs {ITEM_HOLD} s on screen (dur >= {timed[n - 1] + ITEM_HOLD:.2f})")
    return {"delays": [timed.get(i) for i in range(n)], "items_said": [round(t, 3) for t in said], "item_lead": lead}


def card_variant(sp):
    """the plan2 card a spec draws (gfx/cards_lib.mjs), written to the EDL so a checker sees which features a film uses"""
    t = sp.get("type")
    if t == "chap" and sp.get("chap_style") in ("roadmap", "part_tag"): return sp["chap_style"]
    if t == "lower" and sp.get("define") is True: return "define"
    if t == "note": return "note"
    if t == "list" and "upto" in sp: return "upto"
    if t == "list" and "dim_done" in sp: return "stack"
    return None


# memes are off unless the plan says "memes": true (Kamil 2026-11-23 on the Dworak podcast: "nie uzywaj memow bo nie
# umiesz ... w innych filmach"): the picking repeated templates and missed the joke; a meme card in the plan is left out, said
if not isinstance(P.get("memes", False), bool): sys.exit(f"memes: true or false, got {P['memes']!r}")
# a long burns no captions (Kamil 2026-11-23 on 8803: "napisy ciagle na longu nikt tak nie robi"): checked before any output is written
if P.get("ass_out") and not P.get("vertical"):
    sys.exit("ass_out: burned captions are for a short (\"vertical\": true); a long uploads its captions as srt_out")
if not P.get("memes", False):
    _off = [g.get("id") for g in P.get("gfx", []) if specs.get(g.get("id"), {}).get("type") in meme_ledger.MEME_TYPES
            and specs.get(g.get("id"), {}).get("toon") is None]
    if _off:
        print(f"memes: off (plan \"memes\" is not true): {len(_off)} meme card(s) left out: {', '.join(map(str, _off))} (set \"memes\": true to keep them)", file=sys.stderr)
        P["gfx"] = [g for g in P["gfx"] if g.get("id") not in _off]
for g in P.get("gfx", []):
    if g.get("id") not in specs: sys.exit(f"gfx {g.get('id')!r}: no such card in {P['gfx_specs']}")
    if "find" in g:
        c = [i for i in range(max(0, g["near"] - 25), min(len(W), g["near"] + 25)) if g["find"].lower() in W[i][2].lower()]
        g["word"] = min(c, key=lambda i: abs(i - g["near"]))
    # a graphic comes in a little before its word (Skool CCC A19: entrance ~0.12 s early, so it is up when the word lands);
    # plan "gfx_lead" sets it for the film, a card's own "lead" wins; an old plan without the key keeps 0.0
    at = total if g["word"] == "END" else max(0.0, src2out(W[g["word"]][0]) + g.get("lead", _lead))
    sp = specs[g["id"]]; vert = sp.get("canvas") == "v"
    # layout "split_full" (ledger S19, an A/B option): the face fills the bottom half, the card the top 1080x960, the
    # captions on the seam (gfx_types.SPLIT_FULL); every check below treats it as a "split" card with a bigger box
    full_split = sp.get("layout") == "split_full"
    if full_split:
        if not (vert and sp.get("type") in ("web", "meme", "float", "scene")):
            sys.exit(f"{g['id']}: layout \"split_full\" is for a 9:16 (canvas \"v\") \"web\", \"meme\", \"float\" or \"scene\" card, got type {sp.get('type')!r}, canvas {sp.get('canvas')!r}")
        sp = {**sp, "layout": "split"}
    if vert and sp.get("type") in ("web", "meme") and not P.get("vertical"):  # a 9:16 card in a 16:9 film: no face box, no PiP = no face
        sys.exit(f"{g['id']}: a \"{sp['type']}\" card with canvas \"v\" belongs to a vertical film (plan \"vertical\": true)")
    if sp.get("type") == "meme" and not vert and P.get("vertical"):  # a 16:9 meme (left of the PiP) in a short: no face
        sys.exit(f"{g['id']}: a \"meme\" card in a vertical film needs canvas \"v\"")
    # 9:16 "web" card: "split" (default) = face in a box under the card (assemble.py), "full" = the card alone; no corner PiP
    # a 9:16 "float" may ask for "layout": "split" too (a full-screen illustration: its own background, the face in the box under it)
    # ... or "corner": the card fills the screen and the face sits in a circle in the corner (gfx_types.CORNER, assemble.py)
    # a 9:16 "scene" (gfx/scene_lib.mjs, the long's animated explainer drawn for a short) must say which: split or corner
    # ... or "full": the scene alone, no face (screen only: 27-37 % of a reference Short's time, C1; house-style 9)
    if vert and sp.get("type") == "scene" and sp.get("layout") not in ("split", "corner", "full"):
        sys.exit(f"{g['id']}: a 9:16 \"scene\" needs layout \"split\" (face box under it), \"corner\" (face circle) or \"full\" (screen only), got {sp.get('layout')!r}")
    if "layout" in sp and not (not vert and sp.get("type") == "scene" and sp["layout"] == "side") and (not vert or sp.get("type") not in ("web", "meme", "float", "scene") or sp["layout"] not in ("split", "full", "corner")
                           or (sp.get("type") == "float" and sp["layout"] not in ("split", "corner"))
                           or (sp.get("type") == "scene" and sp["layout"] not in ("split", "corner", "full"))
                           or (sp.get("type") == "web" and sp["layout"] == "corner")):
        sys.exit(f"{g['id']}: layout = \"side\" on a 16:9 \"scene\", \"split\" or \"full\" on a \"web\" card, \"split\", \"full\" or \"corner\" on a \"meme\", \"split\" or \"corner\" on a \"float\", \"split\", \"corner\" or \"full\" on a \"scene\" (canvas \"v\"), got {sp['layout']!r}")
    o = {"file": f"{P['gfx_dir']}/{g['id']}.mov", "at": round(at, 3), "dur": sp["dur"], "id": g["id"], "pip": has_pip(sp)}
    if vert and ((sp.get("type") in ("web", "meme") and sp.get("layout", "split") == "split") or (sp.get("type") in ("float", "scene") and sp.get("layout") == "split")): o["split"] = True
    if full_split:
        o["layout"] = "split_full"
        if "face_box" not in sp: o["face_box"] = list(SPLIT_FULL["face_box"])  # a card's own box still wins
        if "caption_y" not in sp: o["caption_y"] = SPLIT_FULL["caption_y"]
        if "face_anchor" not in sp: o["face_anchor"] = SPLIT_FULL["face_anchor"]
    if o.get("split") and "face_box" in sp:  # own face box under a short card: [x, y, w, h] inside 1080x1920 (assemble.py)
        fb = sp["face_box"]
        if not (isinstance(fb, list) and len(fb) == 4 and all(isinstance(v, int) for v in fb) and fb[0] >= 0 and fb[1] >= 0
                and fb[2] >= 100 and fb[3] >= 100 and fb[0] + fb[2] <= 1080 and fb[1] + fb[3] <= 1920):
            sys.exit(f"{g['id']}: face_box = [x, y, w, h] in whole px inside 1080x1920, got {fb!r}")
        o["face_box"] = fb
    if o.get("split"):  # the box under the card (own face_box or the default one): named stop on a value ffmpeg cannot use
        for k, lo, hi in BOX_KEYS:
            if k not in sp: continue
            if not (isinstance(sp[k], (int, float)) and not isinstance(sp[k], bool) and lo <= sp[k] <= hi):
                sys.exit(f"{g['id']}: {k} = a number from {lo:g} to {hi:g}, got {sp[k]!r}")
            o[k] = sp[k]
        if o.get("breakout") and (float(o.get("face_zoom", 1.0)) < 1.0 or o["breakout"] > (o.get("face_box") or SPLIT["face_box"])[1]):
            sys.exit(f"{g['id']}: breakout needs face_zoom 1.0 and room above the box (breakout <= face_box y), got {o['breakout']} over {o.get('face_box') or SPLIT['face_box']}")
        # captions never on the face or the hair (Kamil 2026-12-05 short "zrobione" i3: caption_y 1640 sat on the beard in the
        # tile, "znowu regres z napisami"). The head is estimated from the tile geometry: the face point sits at face_anchor of
        # the tall box (face_box y - breakout .. box bottom, framing.tall_crop); the head spans HEAD_UP above it to CHIN below
        # (calibrated on i3: the line at 1640 covered the beard). The caption line (CAP_HALF each way) stays out of it.
        fb_ = o.get("face_box") or SPLIT["face_box"]
        cy_ = P.get("caption_level", o.get("caption_y", SPLIT["caption_y"]))
        top_ = fb_[1] - (o.get("breakout") or 0)
        fp_ = top_ + float(o.get("face_anchor", SPLIT_FULL["face_anchor"])) * (fb_[1] + fb_[3] - top_)
        seam_ = not o.get("breakout") and cy_ <= fb_[1]  # on or above the box's top edge with no breakout: the seam (v13)
        # the chin off the tile's bottom edge (Kamil 2026-12-13 S1 koszt AI, NOTES_LOG 186, face_anchor 0.70 = chin ~1912 of a
        # 1920 tile bottom: "za nisko jest ta broda ... jest miejsce jeszcze w kompozycji"): pull the face up (face_anchor) and
        # the captions with it (caption_level), not the face down to make room for the captions
        if o.get("breakout") and fp_ + CHIN > fb_[1] + fb_[3] - CHIN_AIR:
            sys.exit(f"{g['id']}: the chin sits at the tile's bottom edge (about {fp_ + CHIN:.0f} of {fb_[1] + fb_[3]}, face_anchor "
                     f"{o.get('face_anchor', SPLIT_FULL['face_anchor'])}): want >= {CHIN_AIR} px above it, a lower face_anchor (and the "
                     f"plan caption_level above the head)")
        if not seam_ and fp_ - HEAD_UP < cy_ + CAP_HALF and cy_ - CAP_HALF < fp_ + CHIN:
            sys.exit(f"{g['id']}: captions at y {cy_} sit on the speaker's head (about {fp_ - HEAD_UP:.0f}..{fp_ + CHIN:.0f} in face box "
                     f"{fb_}, breakout {o.get('breakout', 0)}): plan caption_level or the card's caption_y above or below it")
    if vert and sp.get("face_corner") and not o.get("split"): o["corner"] = True  # full card (web "full" or float): face in the corner circle
    if sp.get("no_fade_out"): o["no_fade_out"] = True  # cut, not faded: the face box/circle stays to the last frame too
    if vert and sp.get("type") in ("float", "scene", "meme") and sp.get("layout") == "corner": o["corner"] = True
    if (variant := card_variant(sp)) is not None:
        if vert or P.get("vertical"): sys.exit(f"{g['id']}: a {variant} card is 16:9 only (a Long feature), not in a vertical film")
        o["variant"] = variant
    if "item_words" in g: o.update(list_timing(g, sp, at, g.get("lead", _lead)))
    # what happens inside the card, in film seconds (gfx_events.py): "zooms" (L17), "moves" (S14), "read_along" (L16b), "items"
    # (S11); a plan gfx entry naming the words of its cues ("read_along" / "items": word indexes) is held to them here
    o.update(gfx_events.overlay_fields(sp, o["at"]))
    cue = gfx_events.cue_problems(g, sp, o["at"], lambda w: src2out(W[w][0]), len(W))
    if cue: sys.exit(f"{g['id']}: " + "; ".join(cue))
    ovs.append(o)
# a scene or float timed for another cut (gfx_events.stale): the same spec, the film under it moved by more than 0.3 s
_times_file = Path(P["edl_out"].replace(".json", ".card_times.json"))
try: _timed_for = json.loads(_times_file.read_text()) if _times_file.exists() else {}
except (OSError, ValueError) as _e:  # a broken record would let cards timed for another cut through: stop, name the file
    sys.exit(f"build_edl: cannot read {_times_file} ({_e}): fix or delete it (the stale-card gate starts over without it)")
_now, _stale = {}, []
for o in ovs:
    sp = specs[o["id"]]
    if sp.get("type") not in ("scene", "float"): continue
    key = hashlib.sha256(json.dumps(sp, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    under = gfx_events.source_under(out, o["at"], o["dur"])
    was = _timed_for.get(o["id"])
    off = gfx_events.stale(was["under"], under) if isinstance(was, dict) and was.get("spec") == key else None
    if off: _stale.append(f"{o['id']}: from card second {off[0]:g} the film under it runs {abs(off[1]):.2f} s {'further on' if off[1] > 0 else 'back'} "
                          f"than when its pieces were timed (a cut {'made' if off[1] > 0 else 'undone'} under the card): move the pieces after that by {-off[1]:+.2f} s in {P['gfx_specs']}")
    _now[o["id"]] = was if off else {"spec": key, "under": under}
if _stale: sys.exit("cards timed for another cut: " + "; ".join(_stale))
_times_file.write_text(json.dumps(_now, ensure_ascii=False))
# one card at a time (gfx_events.overlap_problems): side-box and full-screen cards, not a sticker or a "side" scene
_both = gfx_events.overlap_problems(ovs, lambda o: specs[o["id"]].get("type") in SIDE_BOX and not beside(specs[o["id"]]), P.get("overlap_ok"))
if _both: sys.exit("cards on screen together: " + "; ".join(_both))
# plan2 cards held to their time (gfx_types NOTE / DEFINE): reading time (film_check.reading_need, the one rule) or the
# minimum; one note per NOTE["every"] s, so it stays a pointer and not a caption track; a note and a lower third share the
# bottom-left corner, so never both at once; every roadmap card of a film is one drawing (the same "parts")
_timed = [(o, specs[o["id"]]) for o in ovs if o.get("variant") in ("note", "define")]
if _timed:  # film_check loaded only here: a film without these cards does not need the checker
    from film_check import reading_need
    for o, sp in _timed:
        need = max(reading_need(sp), NOTE["min_dur"] if o["variant"] == "note" else DEFINE["min_dur"])
        if sp["dur"] < need - 1e-6: sys.exit(f"{o['id']}: a {o['variant']} card needs {need:.1f} s on screen (reading time), dur is {sp['dur']}")
_notes = sorted(o["at"] for o in ovs if o.get("variant") == "note")
for _a, _b in itertools.pairwise(_notes):
    if _b - _a < NOTE["every"]: sys.exit(f"notes at {_a:.1f} s and {_b:.1f} s: at most one note per {NOTE['every']:.0f} s")
for o in ovs:
    if o.get("variant") != "note": continue
    hit = [q["id"] for q in ovs if specs[q["id"]].get("type") == "lower" and q["at"] < o["at"] + o["dur"] and o["at"] < q["at"] + q["dur"]]
    if hit: sys.exit(f"{o['id']}: a note and the lower third {hit} share the bottom-left corner at once")
_maps = {json.dumps(specs[o["id"]].get("parts"), ensure_ascii=False) for o in ovs if o.get("variant") in ("roadmap", "part_tag")}
if len(_maps) > 1: sys.exit(f"roadmap / part_tag cards with different \"parts\" in one film ({len(_maps)} lists): one roadmap, one drawing")
# no punch-in while a side box is on screen (box would cover the face)
acc = 0.0
for sg in out:
    d = timeline.piece_len(sg, EXACT)
    for o in ovs:
        if side_box(o["id"]) and acc < o["at"] + o["dur"] and acc + d > o["at"]:
            sg["zoom"] = 1.0
    acc += d
# ---- animated zooms: slow drift on long shots, quick punch on emphasis words ----
EMPH = P.get("emph", []); BEAT_FX = None
PUNCH_GAP_S = 0.9  # a punch holds at least ~0.55 s at its level before it goes back for a card
if "beats" in P:  # intent grammar (style/grammar.json): every punch comes from a detected moment, see beatfx.py
    from beatfx import plan_beat_fx
    EMPH, BEAT_FX = plan_beat_fx(P, W, out, ovs, specs, src2out)
boxed = set(); acc = 0.0
for k, sg in enumerate(out):
    d = timeline.piece_len(sg, EXACT)
    for o in ovs:
        if side_box(o["id"]) and acc < o["at"] + o["dur"] and acc + d > o["at"]:
            boxed.add(k)
    acc += d
# a long breathes (Kamil 2026-12-14 "lekkiego pulsowania ekranu 0%-5%-7% w te i spowrotem ... malo zauwazalnego okiem ale
# bardziej wciaga"): over every piece of him on screen the picture eases to the next level of BREATH (0, +5 %, +7 %, +5 %,
# back to 0 ...), each piece one step, so the camera never stops and never jumps (a piece starts where the last one ended;
# a piece under 3 s holds its level). film_check long.zoom_breath measures it. The old "drift" (one 5 % ramp a piece,
# 197 of the long's 1252 s on 2026-12-14) stays for shorts and for a plan that sets "drift" and no "breath".
BREATH = P.get("breath", [0.0, 0.05, 0.07, 0.05] if not P.get("vertical") and "drift" not in P else None)
if BREATH is not None and not (isinstance(BREATH, list) and len(BREATH) >= 2 and all(type(x) in (int, float) and 0 <= x <= 0.12 for x in BREATH)):
    sys.exit(f"breath: a list of >= 2 zoom levels 0..0.12 (e.g. [0, 0.05, 0.07, 0.05]), got {BREATH!r}")
DRIFT = P.get("drift", 0.05); flip = 0; step = 0
for k, sg in enumerate(out):
    d = timeline.piece_len(sg, EXACT); base = sg["zoom"]
    if k in boxed or DRIFT <= 0 and BREATH is None: continue
    if BREATH is not None:
        lv = BREATH[step % len(BREATH)]
        if d < 3.0:
            sg["zoom"] = round(base + lv, 3); continue
        nx = BREATH[(step + 1) % len(BREATH)]; step += 1
        sg["zoom"] = {"a": round(base + lv, 3), "b": round(base + nx, 3), "t0": 0.0, "t1": round(d, 3)}
        continue
    if d < 3.0: continue
    a, b = (base, base + DRIFT) if flip % 2 == 0 else (base + DRIFT, base)
    sg["zoom"] = {"a": round(a, 3), "b": round(b, 3), "t0": 0.0, "t1": round(d, 3)}; flip += 1
PUNCHED = set()
# podcast (ADR-0031): podcast.py cuts the few long segments into pieces at speaker turns and puts the punches on the
# pieces itself (a segment holds one zoom, and a punch held to the end of a 10 min segment would hit every later card):
# here only their film times (word_punches) and the spans of the cards no zoom may run under (punch_off)
PODCAST_PUNCH = P.get("podcast", False) is not False
WORD_PUNCHES: list[dict] = []
# a 16:9 talk keeps no punch-in on words (research/podcast/VISUAL-LONG.md VL4: 8/9 channels lock their singles, none of 9
# punches on a word; Kamil 2026-11-22 "zoomy przy gadaniu we dwie osoby ... purposefully"): the picture changes by the cut
# to who speaks. 9:16 shorts keep them (VISUAL-SHORTS.md VS5: hard jumps on the same shot)
if PODCAST_PUNCH and not P.get("vertical") and EMPH:
    print(f"emph: {len(EMPH)} word punch(es) left out: a 16:9 talk cuts to the speaker instead (VISUAL-LONG VL4)"); EMPH = []
for em in sorted(EMPH, key=lambda e: e.get("word", e.get("near", 0))) if BEAT_FX is not None else EMPH:
    if "word" in em: c = [em["word"]]
    else: c = [i for i in range(max(0, em["near"] - 30), min(len(W), em["near"] + 30)) if em["find"].lower() in W[i][2].lower()]
    if not c: print("emph not found", em); continue
    t_src = W[min(c, key=lambda i: abs(i - em.get("near", c[0])))][0]
    acc_e = 0.0
    for k, sg in enumerate(out):
        if sg["in"] <= t_src <= sg["out"]:
            t_out = acc_e + t_src - sg["in"]; seg_end = acc_e + timeline.piece_len(sg, EXACT)
            if PODCAST_PUNCH:
                WORD_PUNCHES.append({"t": round(max(acc_e, t_out - 0.12), 3), "amt": em.get("amt", 0.2), "speed": em.get("speed", 0.3)})
                print("emph", em.get("find", em.get("word")), "film", round(t_out, 2), "(podcast)"); break
            hits = [o for o in ovs if side_box(o["id"]) and o["at"] < seg_end and o["at"] + o["dur"] > t_out - 0.2]
            base = sg["zoom"]["a"] if isinstance(sg["zoom"], dict) else sg["zoom"]
            t0 = max(0.0, t_src - sg["in"] - 0.12, em.get("min_t0", 0.0))  # min_t0: hook never on the first frame (beatfx)
            # a face beat and its card in one shot (one keep, a pause under plan pads mingap): the punch goes in on the word and
            # back to the shot's level before the card comes (D1 2026-12-05: every face beat shared its shot with a card, 0
            # punches); a card already on screen, a shot with its own zoom move or under PUNCH_GAP_S to the card: skipped
            box_at = min((o["at"] for o in hits), default=None)
            if box_at is not None and not isinstance(sg["zoom"], dict) and box_at - acc_e >= t0 + em.get("speed", 0.3) + PUNCH_GAP_S:
                # the face under a split card is never zoomed (framing.flat_under_cards): the punch starts and ends at 1.0
                base = 1.0 if P.get("vertical") and not P.get("zoom_on_split") else base
                top, back = round(min(base + em.get("amt", 0.2), 1.38), 3), round(box_at - acc_e - 0.05, 3)
                sg["zoom"] = {"a": base, "b": top, "t0": round(t0, 3), "t1": round(t0 + em.get("speed", 0.3), 3),
                              "keys": [[0.0, base], [round(t0, 3), base], [round(t0 + em.get("speed", 0.3), 3), top], [round(back - 0.35, 3), top], [back, base]]}
                PUNCHED.add(k)
                print("emph", em.get("find", em.get("word")), "seg", k, "(back before", hits[0]["id"] + ")"); break
            if hits: print("emph skipped (box on screen)", em.get("find", em.get("word")), [o["id"] for o in hits]); break
            if BEAT_FX is not None and k in PUNCHED:
                # the next moment in the same long shot pushes in a step from where the camera is; it never snaps back to the
                # shot's level and punches again: that dip-and-punch read as the screen pulsing (Kamil 2026-12-06 "tez bylo
                # pulsowanie ekranu"; film_check zoom_pulse). At the cap the moment gets no move of its own
                if not framing.push_on(sg["zoom"], t0, em.get("speed", 0.3)):
                    print("emph", em.get("find", em.get("word")), "seg", k, "(at the zoom cap: no move)"); break
                print("emph", em.get("find", em.get("word")), "seg", k, em.get("beat", "manual"), "(+push)"); break
            sg["zoom"] = {"a": base, "b": round(min(base + em.get("amt", 0.2), 1.38), 3), "t0": round(t0, 3), "t1": round(t0 + em.get("speed", 0.3), 3)}
            PUNCHED.add(k)
            print("emph", em.get("find", em.get("word")), "seg", k, *([em["beat"]] if "beat" in em else [])); break
        acc_e += timeline.piece_len(sg, EXACT)
# plan "hook_pos" (ledger S8): "top" (default) = the hook title in the top band as before; "mid" = the title at 0.45 H
# (HOOK_MID_Y, inside the 0.40-0.50 H of the study, above the CORNER face circle at y 1300) and a picture change when it
# leaves (framing.hook_punch, at hook_dur +-0.25 s)
HOOK_POS = P.get("hook_pos", "top")
if HOOK_POS not in ("top", "mid"): sys.exit(f"hook_pos: \"top\" or \"mid\", got {HOOK_POS!r}")
HOOK_MID_Y = 864  # px of 1920: a 2-line hook (2 x 84 px in its box) spans about 760-970, never into the corner circle
# plan "hook_y" (fraction of H, wf2:shorts:alex-hormozi:1): the 0.45 H of the study is the chest in a wide shot; our shorts
# open on a tight face (2026-11-15: 0.45 H = Kamil's mouth in all 18 shorts), so the plan can lift the title over the hair
_hy = P.get("hook_y")
if _hy is not None:
    if isinstance(_hy, bool) or not isinstance(_hy, (int, float)) or not 0.06 <= _hy <= 0.6:
        sys.exit(f"hook_y: a fraction of the height 0.06..0.6 (above the corner circle at y 1300, inside the frame), got {_hy!r}")
    if HOOK_POS != "mid": sys.exit("hook_y moves the mid hook: set hook_pos \"mid\" too")
    HOOK_MID_Y = round(1920 * _hy)
HOOK_PUNCH = None
if HOOK_POS == "mid":
    if not (P.get("vertical") and P.get("hook_text") and P.get("ass_out")):
        sys.exit("hook_pos: \"mid\" moves the hook title of a short: the plan needs \"vertical\": true, \"hook_text\" and \"ass_out\"")
    _hd = P.get("hook_dur", 3.0)
    if isinstance(_hd, bool) or not isinstance(_hd, (int, float)) or not 0.5 <= _hd <= 10:
        sys.exit(f"hook_dur: seconds 0.5..10, got {_hd!r}")
    HOOK_PUNCH = framing.hook_punch(out, boxed, float(_hd), EXACT)
    print("hook punch", HOOK_PUNCH)
# manual per-segment zoom from the editing panel: {"<source in, 2 decimals>": zoom}; face_track still clamps to zmax
framing.apply_seg_zoom(out, P.get("seg_zoom", {}))  # a punch on the shot keeps its push from the new base
# a 9:16 card that comes in a moment after a cut starts ON the cut: the word sits 0.07 s into its keep and the first frames
# showed the bare face before the card (Kamil 2026-12-05 i4b: "0.25 s jest moja gęba, źle się zaczyna")
SNAP_S = 0.15  # s: a card start / end this close to a cut moves onto it (a shorter face shot only flashes)
# not in a podcast short: its card spans follow the word punches (tests/test_podcast.py), both people stay on screen anyway
if P.get("vertical") and P.get("podcast", False) is False:
    _snapped = framing.snap_to_cuts(out, ovs, SNAP_S, EXACT)
    if _snapped: print(f"card start / end moved onto its cut (< {SNAP_S} s from it; a moved start brings its pieces that much earlier):", " ".join(_snapped))
# face zoom only while the face is full screen (Kamil 2026-12-05 "zoomy na podzielonym ekranie ... nikt tak nie robi"; refs C5 G6:
# the push-in is a face-only camera): a segment that a split / split_full / corner card covers keeps zoom 1.0
_flat = [] if P.get("zoom_on_split") else framing.flat_under_cards(out, ovs)
if _flat: print("face zoom 1.0 under a split card (zoom only on the full-screen face):", " ".join(_flat))
# the zoom grammar of the face shots last, over every pass above (framing.tidy_moves; Kamil 2026-12-07 long review: punch
# then a cut out, cut out then punch in again, zoom back and in again). The long only for now: the shorts' punch and spread
# gates were tuned on the passes above (next: the shorts, with their own check)
if not P.get("vertical"):
    _tidy = framing.tidy_moves(out, ovs, EXACT)
    if _tidy: print(f"zoom grammar ({len(_tidy)} shots):", " ".join(_tidy))
    if BREATH is not None:  # last: a face shot that would stand still eases in (film_check long.zoom_breath)
        _on = framing.breathe_on(out, ovs, EXACT)
        if _on: print(f"breath on still face shots ({len(_on)}):", " ".join(_on))
BROLL = None
if "broll" in P:  # stock b-roll (broll.py): full-frame cutaways from their anchor words, never under a graphic
    from broll import place
    BROLL = place(P["broll"], W, out, ovs, exact=EXACT)
# the cited pages as live windows with the speaker in the corner circle (source_window.py, Kamil 2026-12-11): never under a
# card or a b-roll clip; an entry that cannot be placed stops the film by name (a source the film cites must not vanish)
import source_window

_busy = ovs + [{"at": b["at"], "dur": b["dur"]} for b in (BROLL[0] if BROLL else [])]
SRCWIN = source_window.for_plan(P, W, out, _busy, Path(sys.argv[1]).resolve().parent,
                                lambda t: timeline.src2out(t, out, EXACT), timeline.total(out, EXACT))
# plan values assemble.py turns into ffmpeg filters: refused here, at plan time, not minutes later in the render
if P.get("progress", False) not in (True, False, "fill"): sys.exit(f"progress: true, false or \"fill\", got {P['progress']!r}")
if "music_duck" in P and not edl_guard.duck_ok(P["music_duck"]):
    sys.exit(f"music_duck: {{\"threshold\": 0.001..1, \"ratio\": 1..20}}, got {P['music_duck']!r}")
if P.get("corner_halo", "picture") not in ("picture", "accent"):  # assemble.py HALO_VF
    sys.exit(f"corner_halo: \"picture\" or \"accent\", got {P['corner_halo']!r}")
if P.get("sfx_source", "library") not in ("library", "synth"): sys.exit(f"sfx_source: \"library\" or \"synth\", got {P['sfx_source']!r}")
if "sfx_duck" in P and not edl_guard.duck_ok(P["sfx_duck"]):
    sys.exit(f"sfx_duck: {{\"threshold\": 0.001..1, \"ratio\": 1..20}}, got {P['sfx_duck']!r}")
_master = P.get("master")  # loudness of the finished mix (master_audio.py); absent = assemble.py as before
if _master is not None and not (isinstance(_master, dict) and set(_master) <= {"lufs", "tp"}
                                and all(isinstance(_master.get(k, v), (int, float)) and not isinstance(_master.get(k, v), bool) for k, v in (("lufs", -14), ("tp", -1.5)))
                                and -24 <= _master.get("lufs", -14) <= -9 and -3 <= _master.get("tp", -1.5) <= -0.5):
    sys.exit(f"master: {{\"lufs\": -24..-9, \"tp\": -3..-0.5}}, got {_master!r}")
_tail = P.get("tail", 0)  # end screen seconds (long: YouTube end screen; short: end card), goes to ffmpeg tpad/apad
if isinstance(_tail, bool) or not isinstance(_tail, (int, float)) or not 0 <= _tail <= 60:
    sys.exit(f"tail: seconds of end screen 0..60, got {_tail!r}")
edl = {"name": P.get("name", "montaz"), "sources": {"A": P["src"]}, "segments": out, "overlays": ovs, "face": P.get("face", [0.5, 0.45]),
       "tail": P.get("tail", 0), "w": 2560, "h": 1440, "out_name": P.get("out_name", "final.mp4"), "gfx_specs": P.get("gfx_specs"), "progress": P.get("progress", False), "music_seed": P.get("music_seed", 7),
       **{k: P[k] for k in ("music_db", "music_duck", "music_dips", "sfx_db", "sfx_duck", "sfx_source", "audio", "grade", "steady_x", "seg_exact", "sfx_style", "sfx_density", "music_moods", "music_palette", "music_engine", "head_track", "gfx_lead", "master", "voice_clean", "mic_raw", "corner_halo", "podcast") if k in P}}  # audio / grade: voice / picture filter chains for assemble.py (edl_guard lists); music_duck, music_dips, sfx_duck: assemble.py; steady_x: face_track; seg_exact: assemble.py; sfx_style, sfx_density, music_moods, music_palette, music_engine: music/make_beds.py; gfx_lead: film_check long/short.gfx_lead; master: assemble.py -> master_audio.py; mic_raw: edl_guard (a cleaning voice chain)
if P.get("news_frame") is not None:  # the news series' film-wide layer (news_frame.py): the bar at the top with its ticker
    _nf, _ends = P["news_frame"], {o["id"] for o in ovs if specs.get(o["id"], {}).get("type") == "end"}
    _bad = news_frame.problems(_nf, [o["id"] for o in ovs if o["id"] not in _ends]) if isinstance(_nf, dict) else ['"news_frame" = an object']
    if not P.get("vertical"): _bad.append('"news_frame" is for a 9:16 short ("vertical": true)')
    if not _bad:  # top_y is a number here (problems)
        _top = _nf.get("top_y", news_frame.TOP_Y) + news_frame.BAR_H
        if isinstance(P.get("caption_level"), int) and P["caption_level"] - CAP_HALF < _top:
            _bad.append(f'"news_frame": the captions (caption_level {P["caption_level"]}) sit on the news bar at the top: >= {_top + CAP_HALF}')
        _plain = [o["id"] for o in ovs if o["id"] not in _ends and specs.get(o["id"], {}).get("news") is not True]
        if _plain:  # a card without the news page starts at y 130, under the bar
            _bad.append(f'"news_frame": cards {_plain} are not news pages ("news": true): their drawing would start under the bar')
    if _bad: sys.exit("; ".join(_bad))
    edl["frames"] = news_frame.frames(ovs, _nf, timeline.total(out, EXACT) + P.get("tail", 0), Path(sys.argv[1]).resolve().parent, _ends)
if "music_dips" in edl:  # a plan's windows may overlap or touch (one per quiet word); assemble needs them apart
    edl["music_dips"] = edl_guard.merge_dips(edl["music_dips"])
if PODCAST_PUNCH:
    edl["word_punches"] = sorted(WORD_PUNCHES, key=lambda x: x["t"])
    edl["punch_off"] = [[round(o["at"], 3), round(o["at"] + o["dur"], 3)] for o in ovs if side_box(o["id"])]
THEME = themes.load()  # work/theme.json (themes.py): accent for captions here, progress bar + PiP frame in assemble.py
if THEME is not None:
    edl["theme"] = THEME
    themes.pip_frame(THEME)  # fail now, not in assemble after the long steps: the theme needs its PiP frame
if BEAT_FX is not None:
    from beatfx import grammar_stamp
    edl["beat_fx"] = BEAT_FX; edl["beat_grammar"] = grammar_stamp()
if SRCWIN is not None:
    edl["srcwin"] = SRCWIN
    for x in SRCWIN: print("source window", x["id"], x["at"], x["dur"])
# one soft switch between two screens, every layer together (switches.py; Kamil 2026-12-14 "zostaja jakies czesci na mili
# sekundy"): the long only, a short's cards follow its own formats (split, corner) and their cuts
if not P.get("vertical"):
    import switches
    _sw = switches.join(edl, [(b["at"], b["at"] + b["dur"]) for b in (BROLL[0] if BROLL else [])])
    if _sw: print(f"screen switches joined ({len(_sw)}):", "; ".join(_sw))
if BROLL is not None:
    edl["broll"], edl["broll_skipped"] = BROLL
    rej = P.get("broll_rejected")  # ADR-0003 metric (beatfx.py): clips the editor took out; plans arrive via Syncthing
    edl["broll_removed"] = sum(isinstance(r, dict) for r in rej) if isinstance(rej, list) else 0
    for b in BROLL[0]: print("broll", b["id"], b["at"])
    for b in BROLL[1]: print("broll skipped word", b["word"], b["reason"])
# research options (ledger L10, S8, S9, S16, S19): each one used leaves its key here, so a checker proves it from the EDL;
# a plan without them gets no key at all (its EDL stays byte for byte as before)
OPTIONS = {k: P[k] for k in ("zoom_every_s", "part_framing", "caption_emph", "caption_emph_scale", "hook_show")
           if k in P and P[k] not in (None, False, "active")}
if HOOK_POS == "mid": OPTIONS["hook_pos"] = "mid"
_split_full = [o["id"] for o in ovs if o.get("layout") == "split_full"]
if _split_full: OPTIONS["split_full"] = _split_full
if FRAMING_REPORT is not None: edl["framing"] = FRAMING_REPORT
if HOOK_POS == "mid": edl.update({"hook_pos": "mid", "hook_y": HOOK_MID_Y, "hook_punch": HOOK_PUNCH})
if P.get("hook_show"):  # beats.py --gfx --write leaves its report in the plan: which hook cards came, which items had no picture
    rep = P.get("hook_show_report")
    edl["hook_show"] = {"cards": [o["id"] for o in ovs if specs.get(o["id"], {}).get("beat") == "hook_show"],
                        **(rep if isinstance(rep, dict) else {"why": "no hook_show_report in the plan: run beats.py --gfx --write"})}
# punch_headroom: what a zoom must keep in frame (face_track.py). "hair" (default): the head with its hair; "face": brow to chin,
# so a punch-in may cut the top of the head (film 2026-11-04: Kamil sits close, the head fills 73 % of the frame and "hair" left
# zooms of about 1.01, 0.6 punch-ins a minute against the checklist's 2)
# podcast (two people, one wide camera, ADR-0031): face_track.py hands the EDL to podcast.py, which needs the words to
# tell who talks; true or an object of style/podcast.json keys for this film
# false = off, the same contract face_track.py reads (an old plan keeps its key and renders as one speaker)
if "podcast" in P and not isinstance(P["podcast"], (bool, dict)):
    sys.exit(f'podcast: true, false or an object of style/podcast.json keys, got {P["podcast"]!r}')
# color_ref.py measured the wall of this recording: assemble.py holds its colour still (a plan's "color_ref": false = off)
if color_ref.current(Path.cwd(), P) is not None: edl["color_ref"] = str(Path("color_ref.json").resolve())
elif P.get("color_ref") is not False: print("color_ref: no gains measured with today's settings (color_ref.py) -> picture as recorded", file=sys.stderr)
if P.get("podcast", False) is not False:
    edl["words"] = P["words"]
    # the corner window follows the speaking head of each piece: the film-wide face point sits between two people
    # (dry4 2026-11-22, 16:04: Arek cut at the window's left edge). A plan may still say "head_track": false
    if "head_track" not in P: edl["head_track"] = True
    pc = P["podcast"]
    if isinstance(pc, dict) and "stack_zoom" in pc: edl["stack_zoom"] = pc["stack_zoom"]  # assemble.py stack_vf reads the EDL
if "punch_headroom" in P:
    if P["punch_headroom"] not in ("hair", "face"):
        sys.exit(f'punch_headroom: "hair" (keep the whole head) or "face" (brow to chin), got {P["punch_headroom"]!r}')
    edl["punch_headroom"] = P["punch_headroom"]
if "face_target_y" in P and not P.get("vertical"):
    print("face_target_y: ignored, only vertical films use it", file=sys.stderr)
if P.get("vertical"):
    # a short has no tail unless its plan asks for one (an end screen card: gfx word "END", e.g. "tail": 3)
    edl.update({"vertical": True, "w": 1080, "h": 1920, "subs": P.get("ass_out"), "tail": P.get("tail", 0)})
    # face_target_y: height of the face centre in the 9:16 frame (assemble.py and face_track.py default 0.40). At zoom 1.0
    # the crop has no vertical room and the face sits where it was recorded, so 0.40 made the head jump between wide and
    # zoomed shots; the head's own height at zoom 1.0 (~0.47 for the 2026-10-22 recording) keeps one level in every shot
    if "face_target_y" in P:
        if type(P["face_target_y"]) not in (int, float) or not 0.3 <= P["face_target_y"] <= 0.6:
            sys.exit(f"face_target_y: 0.3..0.6 (face centre height in the vertical frame), got {P['face_target_y']!r}")
        edl["face_target_y"] = P["face_target_y"]

txt = []
for k in P["keeps"]: txt.append("".join(W[i][2] for i in range(k[0], k[1] + 1)).strip())
Path(P["edl_out"].replace(".json", ".txt")).write_text("\n".join(txt))
print("segments", len(out), "jumpcuts", sum(1 for i in range(1, len(out)) if out[i]["zoom"] != out[i-1]["zoom"]), "duration", round(total, 1), "s")
for o in ovs: print(o["id"], o["at"])
for w in P.get("probe", []): print("probe", w, round(src2out(W[w][0]), 2))

# ---- captions (SRT for long-form upload, ASS burned-in for vertical) ----
FIX = {"porekscytowany": "podekscytowany", "jaj,": "AI,", "zapewniła": "zapełniła", "podescytowany": "podekscytowany",
       "mnie": "mniej" , "czat": "czat", "techniczne": "technicznie"}
def fixw(w):
    k = w.strip(); lk = k.lower()
    return FIX.get(lk, k) if lk in ("porekscytowany", "jaj,", "zapewniła", "podescytowany") else k
kept = []
for k in P["keeps"]:
    for i in range(k[0], k[1] + 1):
        t = W[i][2].strip()
        if not t: continue
        st = src2out(W[i][0]); en = src2out(W[i][1])
        kept.append([st, max(en, st + 0.12), fixw(t)])
def ts(t, sep=","):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", sep)
# plan "caption_ban": no caption word may be a misheard form of a name (e.g. "Cloud" for Claude); fix it in word_fix.
# Checked on the kept words for every film, before any caption file (srt_out or ass_out) is written
_ban = terms.banned([w[2] for w in kept], P.get("caption_ban") or [])
if _ban:
    sys.exit("build_edl: caption_ban: " + "; ".join(f"{w[2].strip()!r} at {w[0]:.2f} s ({p})" for (n, _t, p) in _ban[:20]
                                                     for w in [kept[n]]) + f" ({len(_ban)} in all): add word_fix rows")
if P.get("srt_out"):
    # sentence-ish lines, max ~42 chars
    out_l, cur = [], []
    for w in kept:
        cur.append(w)
        txt = " ".join(x[2] for x in cur)
        if len(txt) > 70 or re.search(r"[.?!]$", w[2]) or (len(txt) > 45 and w[2].endswith(",")):
            out_l.append(cur); cur = []
    if cur: out_l.append(cur)
    def wrap(ws):
        t = " ".join(x[2] for x in ws)
        if len(t) <= 42: return t
        best = None
        for k in range(1, len(ws)):
            a, b2 = " ".join(x[2] for x in ws[:k]), " ".join(x[2] for x in ws[k:])
            sc = max(len(a), len(b2))
            if best is None or sc < best[0]: best = (sc, a + "\n" + b2)
        return best[1] if best else t  # one long word: nothing to split
    with open(P["srt_out"], "w") as f:
        for n, l in enumerate(out_l, 1):
            e = max(l[-1][1] + 0.05, l[0][0] + 0.85)
            if n < len(out_l): e = min(e, out_l[n][0][0] - 0.02)
            f.write(f"{n}\n{ts(l[0][0])} --> {ts(e)}\n{wrap(l)}\n\n")
# a long (16:9) burns no captions: they run under the whole film and cover the people (Kamil 2026-11-23 on a bake-off:
# "napisy ciagle na longu nikt tak nie robi"); the long gets the .srt for YouTube (srt_out), the burned ASS is a short's
if P.get("ass_out"):
    hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,70,130,540,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if type(P.get("caption_box", False)) is not bool: sys.exit(f"caption_box: true/false, got {P['caption_box']!r}")
    if P.get("caption_box"):  # STYL-SHORTOW R2: one line in a box at ~63 % height (under the chin), not bare text at 72 %
        box = themes.ass_color(THEME["ink"], 0) if THEME else "&H00000000"  # BorderStyle 3 box = OutlineColour; opaque: a see-through box doubles where colour runs meet
        hdr = hdr.replace("Style: Cap,Montserrat,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,70,130,540,1",
                          f"Style: Cap,Montserrat,80,&H00FFFFFF,&H00FFFFFF,{box},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,2,70,70,650,1")
    cv = P.get("caption_v")  # MarginV of the captions (px from the bottom of 1920); lower = further from the face
    # podcast 9:16 (ADR-0031): the captions sit on the seam of a "stack" (y ~930-1020), the one place that is no face;
    # on a single shot that is under the chin (face_target_y 0.40). The default 540 lands on the lower person's face
    if cv is None and P.get("podcast", False) is not False: cv = 900
    if cv is not None:
        if type(cv) is not int or not 300 <= cv <= 900: sys.exit(f"caption_v: whole px 300..900, got {cv!r}")
        hdr = re.sub(r"^(Style: Cap,(?:[^,]*,){20})\d+,", rf"\g<1>{cv},", hdr, flags=re.MULTILINE)
    # captions pause under a card in their own zone (a "pill" hook card, STYL-SHORTOW R3): never two texts on one spot
    # one caption level (plan caption_level) is a band no drawing may reach: a 9:16 scene draws from y 130 down 130 + its safe
    # height (gfx/scene_lib.mjs sceneSafe, "safe_h" or the layout's default); the line (CAP_HALF each way) stays under it
    for o in ovs:  # "safe_h" (gfx/scene_lib.mjs sceneSafe): a number 300..1700, else the scene would quietly fall back
        sh = specs.get(o["id"], {}).get("safe_h")
        if sh is not None and not (type(sh) in (int, float) and 300 <= sh <= 1700):
            sys.exit(f"{o['id']}: safe_h = drawing height 300..1700 px, got {sh!r}")
    if P.get("caption_level") is not None:
        for o in ovs:
            sp = specs.get(o["id"], {})
            if sp.get("type") in ("web", "meme") and sp.get("canvas") == "v" and sp.get("layout") == "full":
                # a full-screen page / meme is a picture like a scene: the captions never sit on its text (frame check
                # orch-caption-over-source 2026-12-05: 'W KWIETNIU TEGO' over the study's title, 'RZĄDOWY INSTYTUT' over its
                # button). A web card with "safe_h" draws its window + source line from y 130 within it (gfx/render.mjs WIN_V)
                # and a page kept above the captions leaves the half under them empty, dark paper behind the captions (frame
                # check D6 2026-12-05 19-24 s, same in D1 "strona" and D2 "zrodlo"; Kamil K95: the face or a filled card, no
                # empty half-screens): a 9:16 page or meme in a short with one caption level is "split_full", the cut-out face
                # (face_box + breakout, NOTES_LOG 89) under it
                sys.exit(f"{o['id']}: a full-screen {sp['type']} stops above the captions at {P['caption_level']} and the half under them "
                         "stays empty (Kamil: the face or a filled card, no empty half-screens): use layout \"split_full\" with the face tile")
            if sp.get("type") != "scene" or sp.get("canvas") != "v":
                continue
            cb = sp.get("caption_band")
            if cb is not None:  # row 94: the drawing fills above AND under the captions, around a band scene_check keeps empty
                lo, hi = P["caption_level"] - CAP_HALF - SCENE_GAP, P["caption_level"] + CAP_HALF + SCENE_GAP
                if not (isinstance(cb, list) and len(cb) == 2 and all(type(v) in (int, float) for v in cb) and cb[0] <= lo and cb[1] >= hi):
                    sys.exit(f"{o['id']}: caption_band {cb!r} must cover the caption line with its gap: [<= {lo}, >= {hi}]")
                continue
            news = sp.get("news") is True and sp.get("layout") == "split_full" and "safe_h" not in sp  # = scene_lib.mjs NEWS_SAFE
            sh = news_frame.NEWS_SAFE_H if news else sp["safe_h"] if "safe_h" in sp else SAFE_H.get(sp.get("layout"), SAFE_H[None])
            top = news_frame.NEWS_SAFE_Y if news else 130
            if top + sh > P["caption_level"] - CAP_HALF - SCENE_GAP:
                sys.exit(f"{o['id']}: the drawing reaches y {top + sh:.0f}, the captions sit at {P['caption_level']}: "
                         + (f"a news page needs caption_level >= {top + sh + CAP_HALF + SCENE_GAP}" if news else
                            f"safe_h <= {P['caption_level'] - CAP_HALF - SCENE_GAP - top} keeps a {SCENE_GAP} px gap over the caption band"))
    for o in ovs:  # the pill css exists only for a 9:16 maxim: anything else would silence captions under nothing
        sp = specs.get(o["id"], {})
        if "pill" in sp and (type(sp["pill"]) is not bool or sp["pill"] and (sp.get("type"), sp.get("canvas")) != ("maxim", "v")):
            sys.exit(f"{o['id']}: pill = true/false, only on a maxim with canvas \"v\", got {sp['pill']!r}")
    quiet = [(o["at"], o["at"] + o["dur"]) for o in ovs if specs.get(o["id"], {}).get("pill") is True]
    PILL_MIN_LEFT = 0.3  # s: a shorter rest of a line after the pill leaves would only flash
    split_win = [(o["at"], o["at"] + o["dur"]) for o in ovs if o.get("split") or o.get("corner")]  # under a split "web" card: captions in the gap above the face box
    cap_pos = [(o["at"], o["at"] + o["dur"], CORNER["caption_y"] if o.get("corner") else o.get("caption_y", SPLIT["caption_y"])) for o in ovs if o.get("split") or o.get("corner")]
    ev = []; i = 0
    CAP_ACC = themes.ass_color(THEME["acc"]) if THEME else "&HC4E22D"  # spoken word in the accent colour
    # caption_case "as_said": words as transcribed (sentence case) instead of CAPS; caption_ahead "dim": a word of the line not
    # said yet stands grey and turns white when said (REF-shorts-proof-cards.md, "Napisy"); both default to the old look
    # caption_level: ONE height (\\pos y) for every caption line of the short, whatever the layout (Kamil 2026-12-05: "napisy
    # powinny być w jednej linii na jednym poziomie, inaczej chaos"; ref IVRhHcmFAcE keeps one level). Unset = per layout, as before.
    LEVEL = P.get("caption_level")  # checked where the plan is read
    CASE = P.get("caption_case", "upper")
    if CASE not in ("upper", "as_said"): sys.exit(f"caption_case: \"upper\" or \"as_said\", got {CASE!r}")
    AHEAD = P.get("caption_ahead", "same")
    if AHEAD not in ("same", "dim"): sys.exit(f"caption_ahead: \"same\" or \"dim\", got {AHEAD!r}")
    # caption_pop: a new line pops in (60 % -> 108 % -> 100 % in 0.13 s, the reference shorts' entry); the next words of the
    # same line only change colour, so the line does not jump on every word
    if type(P.get("caption_pop", False)) is not bool: sys.exit(f"caption_pop: true/false, got {P['caption_pop']!r}")
    POP = "{\\fscx60\\fscy60\\t(0,70,\\fscx108\\fscy108)\\t(70,130,\\fscx100\\fscy100)}" if P.get("caption_pop") else ""
    CAP_DIM = "&H8C8C8C"  # grey of a word not said yet: readable on the face, clearly behind the white ones
    # caption_emph (ledger S9): "active" (default) = the word being said in the accent (karaoke, as before); "key" = one
    # content word of each line in the accent for the whole line (a number first, else the longest content word: a noun in
    # most spoken Polish lines; never a preposition or a filler), optional caption_emph_scale (x1.6 in the study) on it.
    # caption_case stays the plan's choice: CAPS is 2/3 of the niche (SYNTH2-shorts S9)
    EMPH_CAP = P.get("caption_emph", "active")
    if EMPH_CAP not in ("active", "key"): sys.exit(f"caption_emph: \"active\" or \"key\", got {EMPH_CAP!r}")
    EMPH_SCALE = P.get("caption_emph_scale")
    if EMPH_SCALE is not None and (EMPH_CAP != "key" or isinstance(EMPH_SCALE, bool) or not isinstance(EMPH_SCALE, (int, float)) or not 1.0 <= EMPH_SCALE <= 2.0):
        sys.exit(f"caption_emph_scale: 1.0..2.0 with caption_emph \"key\", got {EMPH_SCALE!r}")
    if EMPH_CAP == "key" and AHEAD == "dim":  # dim colours every word ahead: the one key word would drown in it
        sys.exit("caption_emph: \"key\" keeps one coloured word a line, it does not go with caption_ahead \"dim\"")
    _fs = re.search(r"^Style: Cap,[^,]*,(\d+),", hdr, flags=re.MULTILINE)
    CAP_FS = int(_fs.group(1)) if _fs else 92
    KEY_ON = "{\\c" + CAP_ACC + "&" + (f"\\fs{round(CAP_FS * EMPH_SCALE)}" if EMPH_SCALE else "") + "}"
    KEY_OFF = "{\\c&HFFFFFF&" + (f"\\fs{CAP_FS}" if EMPH_SCALE else "") + "}"
    NUM_WORD = re.compile(r"\d|^(jed(en|na|no)|dw(a|ie|óch|u)|trz(y|ech)|czter(y|ech)|pięć|pięciu|sześć|siedem|osiem|dziewięć|dziesięć"
                          r"|sto|setk\w*|tysi[ąę]c\w*|milion\w*|miliard\w*|procent\w*|połow\w*)$", re.IGNORECASE)
    KEY_SKIP = title_check.STOP | {"przy", "we", "bo", "też", "także", "tylko", "jeszcze", "bardzo", "bardziej", "właśnie", "naprawdę",
                                   "wtedy", "potem", "kiedy", "dlaczego", "więc", "jeśli", "żeby", "jako", "sobie", "siebie", "tego",
                                   "temu", "tym", "tych", "tutaj", "wszystko", "coś", "ktoś", "może", "można", "trzeba", "jestem",
                                   "jesteś", "będzie", "było", "była", "był", "mamy", "mają", "wiem", "chcę"}
    def key_word(ws):
        """index of the line's key word, None when it has no content word"""
        clean = [re.sub(r"[^\w%]", "", x[2]).lower() for x in ws]
        nums = [k for k, c in enumerate(clean) if c and NUM_WORD.search(c)]
        if nums: return nums[0]
        cands = [(len(c), -k) for k, c in enumerate(clean) if len(c) >= 4 and c not in KEY_SKIP]
        return -max(cands)[1] if cands else None
    keyed = [0, 0]  # lines, lines with a key word (edl "caption_emph")
    def cap_word(x, k, j, key=None):
        t = x[2].strip(",.")
        t = t.upper() if CASE == "upper" else t
        if EMPH_CAP == "key": return KEY_ON + t + KEY_OFF if k == key else t
        if k == j: return "{\\c" + CAP_ACC + "&}" + t + "{\\c&HFFFFFF&}"
        if k > j and AHEAD == "dim": return "{\\c" + CAP_DIM + "&}" + t + "{\\c&HFFFFFF&}"
        return t
    while i < len(kept):
        grp = [kept[i]]; i += 1
        while i < len(kept) and len(grp) < 3 and len(" ".join(x[2] for x in grp + [kept[i]])) <= 18 and not re.search(r"[.?!,:]$", grp[-1][2]):
            grp.append(kept[i]); i += 1
        # a line never ends on the word that opens a quote: '"MAM' alone at the end read as a cut take (D2 frame check 2026-12-05,
        # note 4c8190ed19); it starts the next line instead
        if len(grp) > 1 and re.match(r'^["„«]', grp[-1][2]) and not re.search(r'["”»][.?!,:]*$', grp[-1][2]):
            grp.pop(); i -= 1
        # a quote split over two lines left a dangling closing mark ('"MAM ŚWIETNY' + 'POMYSŁ"', frame check orch-quote-split-d2
        # 2026-12-05): a short quote is kept whole on its line when it fits the 18 characters, else its marks are dropped from
        # the captions (the words stay; the card shows the quote)
        opened = next((k for k, x in enumerate(grp) if re.match(r'^\s*["„«]', x[2])), None)
        if opened is not None and not any(re.search(r'["”»][.?!,:]*$', x[2].strip()) for x in grp[opened:]):
            close = next((j for j in range(i, min(i + 4, len(kept))) if re.search(r'["”»][.?!,:]*$', kept[j][2].strip())), None)
            if close is not None and len(" ".join(x[2].strip() for x in grp + kept[i:close + 1])) <= 18 and len(grp) + close + 1 - i <= 4:
                grp += kept[i:close + 1]; i = close + 1
            elif close is not None:
                grp[opened][2] = re.sub(r'^(\s*)["„«]', r'\1', grp[opened][2])
                kept[close][2] = re.sub(r'["”»]', '', kept[close][2])
        key = key_word(grp) if EMPH_CAP == "key" else None
        keyed[0] += 1; keyed[1] += key is not None
        for j, w in enumerate(grp):  # karaoke-style: current word in accent colour
            last = j + 1 == len(grp)
            end = (kept[i][0] if i < len(kept) else w[1]) if last else grp[j + 1][0]
            txt = " ".join(cap_word(x, k, j, key) for k, x in enumerate(grp))
            # the line stays up from word to word of its own, however long the pause: only its LAST word lets it leave
            # (w[1] + 0.6); a pill takes it off where it comes in
            e = min([end] + ([w[1] + 0.6] if last else []) + [q0 for q0, _ in quiet if q0 > w[0]])
            s = max([w[0]] + [q1 for q0, q1 in quiet if q0 - 0.05 <= w[0] < q1])  # 0.05: card "at" is rounded to ms, the word is not
            if s > w[0] and e - s < PILL_MIN_LEFT: continue  # said under the pill: a line still on when it leaves shows from then, no blank gap
            # where a split card comes or goes the line takes the other spot AT that moment: the word's event is split there,
            # never ended there (2026-12-24: a caption gone for 0.22 s from the card's end to the next word)
            spots = []  # (from, y)
            for a in [s] + sorted({q for sw in split_win for q in sw if s + 0.05 < q < e - 0.05}):
                cy = LEVEL if LEVEL is not None else next((y for q0, q1, y in cap_pos if q0 - 0.05 <= a < q1), None)
                if not spots or spots[-1][1] != cy: spots.append((a, cy))
            for n, (a, cy) in enumerate(spots):
                b = spots[n + 1][0] if n + 1 < len(spots) else e
                pos = f"{{\\an5\\pos(540,{cy})}}" if cy is not None else ""
                ev.append(f"Dialogue: 0,{ts(a, '.')[1:-1]},{ts(b, '.')[1:-1]},Cap,,0,0,0,,{pos}{POP if j == 0 and n == 0 else ''}{txt}")
    # plan "hook_title": "card" = the title is drawn in the first card (a head with "hook": true, accepted.py r_drawn_title);
    # the black caption box is not written (Kamil 2026-12-05: "już nie potrzebny jest tytuł na czarno, stara logika do usunięcia")
    if P.get("hook_title", "box") not in ("box", "card"): sys.exit(f"hook_title: \"box\" or \"card\", got {P.get('hook_title')!r}")
    if P.get("hook_text") and P.get("hook_title") != "card":
        # BorderStyle 3 = opaque box drawn in OutlineColour (libass, like VSFilter); BackColour would only colour a shadow
        box, back = (themes.ass_color(THEME["ink"], 0), "&H00000000") if THEME else ("&H00000000", "&HD8120F0D")  # no theme: as before
        hdr = hdr.replace("[Events]", f"Style: Hook,Montserrat,84,&H00FFFFFF,&H00FFFFFF,{box},{back},-1,0,0,0,100,100,0,0,3,0,0,8,90,130,330,1\n\n[Events]")
        hook_at = f"\\an5\\pos(540,{HOOK_MID_Y})" if HOOK_POS == "mid" else ""  # S8: mid-screen title, see HOOK_MID_Y
        ev.insert(0, f"Dialogue: 1,0:00:00.00,0:00:{P.get('hook_dur', 3.0):05.2f},Hook,,0,0,0,,{{{hook_at}\\fad(0,250)\\bord14}}{P['hook_text']}")
    Path(P["ass_out"]).write_text(hdr + "\n".join(ev) + "\n")
    if EMPH_CAP == "key":
        edl["caption_emph"] = {"mode": "key", "scale": EMPH_SCALE or 1.0, "lines": keyed[0], "keyed": keyed[1]}
if OPTIONS: edl["options_used"] = OPTIONS
# the split face tile framed on its WORST frame (tile_head.py): the recording's face over the card's whole window, a lean-in
# included, sets the card's face_anchor so the chin keeps head_check's air. The estimate above passed a card whose chin was 9 px
# too low in the film (2026-12-19)
if P.get("vertical") and P.get("podcast", False) is False:
    import tile_head
    _before = {o["id"]: o.get("face_anchor") for o in ovs}
    for _n in tile_head.frame_cards(edl, Path(P["edl_out"]).resolve().parent): print(_n)
    for o in ovs:  # a face moved up must not move into the caption line (the check above, on the new face point)
        if o.get("face_anchor") == _before[o["id"]]: continue
        fb_ = o.get("face_box") or SPLIT["face_box"]
        cy_ = P.get("caption_level", o.get("caption_y", SPLIT["caption_y"]))
        top_ = fb_[1] - (o.get("breakout") or 0)
        fp_ = top_ + float(o["face_anchor"]) * (fb_[1] + fb_[3] - top_)
        if not (not o.get("breakout") and cy_ <= fb_[1]) and fp_ - HEAD_UP < cy_ + CAP_HALF and cy_ - CAP_HALF < fp_ + CHIN:
            sys.exit(f"{o['id']}: face_anchor {o['face_anchor']} (set for the chin, tile_head.py) puts the head under the captions at y {cy_}: "
                     f"plan caption_level or the card's caption_y away from {fp_ - HEAD_UP:.0f}..{fp_ + CHIN:.0f}")

Path(P["edl_out"]).write_text(json.dumps(edl, indent=1, ensure_ascii=False))
# the meme templates this film shows: the next films pick others (meme_ledger.py, film_check meme_fresh)
if (_memes := meme_ledger.used(P.get("gfx") or [], specs)):
    try: _bad = meme_ledger.problems(_memes, meme_ledger.recent(Path(P["edl_out"]).resolve().parent))
    except (ValueError, TypeError) as _e: _bad = [str(_e)]
    if _bad: print("WARN memes: " + "; ".join(_bad) + " (pick another template from style/memes.json or no meme; film_check meme_fresh)", file=sys.stderr)
    meme_ledger.record(Path(P["edl_out"]), str(P.get("name") or Path(P["edl_out"]).stem), _memes)
