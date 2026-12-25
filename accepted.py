#!/usr/bin/env python3
"""accepted.py <work dir>: the shorts loop's regression gate. Every look Kamil accepted or corrected is a rule here, checked on
plan.json, edl.json, gfx_specs.json and captions.ass BEFORE the render, so a later iteration cannot quietly undo it (Kamil
2026-12-05 "jak upewnimy się, żeby nie było regresu", after i3 brought back as-said captions, zoom under split cards and
pieces that clash or flash). Each rule names its style/NOTES_LOG.md row; changing a rule = a new NOTES_LOG row with Kamil's
words, then the rule here. Exit 1 with every broken rule named; 0 when clean. run_short.sh runs it after build_edl.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path

import limits  # style/limits.json
import terms  # the words as the captions write them
from card_camera import OVERLAY  # marks on other pieces, not content

SPLIT_ZOOM = 1.0  # framing.flat_under_cards: the face under a split card is never zoomed
TOUCH_S = 1 / 60  # half a frame at 30 fps: two times closer than this touch, they do not overlap
PROP_MAX_W = 420  # world px: "nie lubię, że jest taki jebitnie duży" (props ~220-340, guru 170)
CAP_MAX_CHARS = 18  # build_edl groups at most 18 characters: one line at Montserrat 92 on 1080 px


def _caps(ass: str) -> list[tuple[str, str]]:
    """(position tag or '', bare text) of every caption line (style Cap)"""
    out = []
    for ln in ass.splitlines():
        if ln.startswith("Dialogue:") and ",Cap," in ln:
            txt = ln.split(",", 9)[9]
            pos = re.search(r"\\pos\(540,(\d+)\)", txt)
            out.append((pos.group(1) if pos else "", re.sub(r"\{[^}]*\}", "", txt)))
    return out


def r_case(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    return [f"caption_case {plan['caption_case']!r}: captions are CAPS (v13)"] if plan.get("caption_case", "upper") != "upper" else []


def r_one_level(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    if plan.get("caption_level") is None:
        return ["no plan caption_level: the captions follow each layout's own height (one level for the whole short)"]
    ys = {y for y, _ in _caps(ass)}
    return [] if ys == {str(plan["caption_level"])} else [f"captions at heights {sorted(ys)}, plan caption_level {plan['caption_level']}"]


CAP_BAND = (864, 1190)  # 45-62 % of 1920: refs' caption band (audit C2-G5: 45-56 % over a card, 66-70 % over a face) cut at
# the platforms' bottom UI (title, buttons, progress bar cover the lowest ~third on TikTok / Reels / Shorts)


def r_level_visible(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    lv = plan.get("caption_level")
    return [f"caption_level {lv}: outside {CAP_BAND[0]}..{CAP_BAND[1]}, under the platforms' UI or off the refs' band"] if lv is not None and not CAP_BAND[0] <= lv <= CAP_BAND[1] else []


def r_one_line(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    bad = [t for _, t in _caps(ass) if "\\N" in t or len(t) > CAP_MAX_CHARS]
    return [f"{len(bad)} caption lines break or exceed {CAP_MAX_CHARS} characters, e.g. {bad[0]!r}"] if bad else []


def r_three_formats(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """face full screen (no overlay), speaker cut out at the bottom (split_full + breakout), full-screen explanation (no face)"""
    out = []
    for o in edl.get("overlays", []):
        sp = next((s for s in specs if s.get("id") == o["id"]), {})
        if sp.get("type") == "end":
            continue
        if o.get("split") and not (o.get("layout") == "split_full" and o.get("breakout")):
            out.append(f"{o['id']}: a split card without the cut-out speaker (layout split_full + breakout)")
        if o.get("corner"):
            out.append(f"{o['id']}: the face in a corner circle is not one of the three formats")
    return out


FACE_GAP_MAX = 100  # px between the card (top 960) and the top of the cut-out head (face_box y - breakout); every accepted
                   # short has 40-100 (face_box [90, 1400, 900, 520], breakout 340-400): the captions sit there


def r_face_under_card(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """split card: the face box goes down to the bottom edge and the cut-out head starts right under the card"""
    out = []
    for o in edl.get("overlays", []):
        if not o.get("split") or o.get("layout") != "split_full" or not o.get("face_box"):
            continue
        _, y, _, h = o["face_box"]
        if y + h < 1920:
            out.append(f"{o['id']}: the face box ends at {y + h} px, {1920 - y - h} px above the bottom edge")
        gap = y - int(o.get("breakout", 0)) - 960
        if gap > FACE_GAP_MAX:
            out.append(f"{o['id']}: {gap} px empty between the card and the head (max {FACE_GAP_MAX})")
    return out


def r_no_zoom_under_split(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    wins = [(o["at"], o["at"] + o["dur"]) for o in edl.get("overlays", []) if o.get("split")]
    t, out = 0.0, []
    for s in edl.get("segments", []):
        d = s["out"] - s["in"]
        z = s.get("zoom", 1.0)
        zmax = max(float(z.get("a", 1.0)), float(z.get("b", 1.0))) if isinstance(z, dict) else float(z)  # a ramp: {"a", "b", "t0", "t1"}
        # a card ending ON the cut is not over the next piece: film seconds summed from source pieces miss by float dust
        # (short "bramka" i2: card end 30.26 vs piece start 30.259999 read as an overlap); half a frame of slack
        under = [(a, b) for a, b in wins if a < t + d - TOUCH_S and t < b - TOUCH_S]
        if isinstance(z, dict) and z.get("keys") and under:
            # keyed moves (a punch on the face that goes back before the card, build_edl emph): the zoom while a card is on
            # = the highest key from the card's start on, and the level held into it from the last key before it
            for a, b in under:
                ks = z["keys"]; ca = a - t
                held = [float(v) for kt, v in ks if kt <= ca + TOUCH_S][-1:] or [float(ks[0][1])]
                zon = max(held + [float(v) for kt, v in ks if ca + TOUCH_S < kt < b - t])
                if zon > SPLIT_ZOOM: out.append(f"segment at {t:.2f} s zoom {zon:g} under a split card")
        elif zmax > SPLIT_ZOOM and under:
            out.append(f"segment at {t:.2f} s zoom {zmax:g} under a split card")
        t += d
    return out


def r_flat_props(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    out = []
    for sp in specs:
        for e in sp.get("els", []):
            if e.get("k") != "prop":
                continue
            src = str(e.get("src", ""))
            if src.startswith("file:") and not src.endswith(".svg"):
                out.append(f"{sp['id']}.{e.get('id')}: prop {src} is not a flat SVG (no rendered 3D)")
            if float(e.get("w", 0)) > PROP_MAX_W:
                out.append(f"{sp['id']}.{e.get('id')}: prop w {e['w']} > {PROP_MAX_W} (too big)")
    return out


def r_no_mascot(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05: "wywalmy tę maskotkę, ona jest wsadzona na siłę" (guru props from gfx/guru_rig.mjs, g/*.svg)"""
    return [f"{sp['id']}.{e.get('id')}: mascot prop {e.get('src')}" for sp in specs for e in sp.get("els", [])
            if e.get("k") == "prop" and (str(e.get("id", "")).startswith("guru") or "/g/" in str(e.get("src", "")) or str(e.get("src", "")).startswith("file:g/"))]


def _words(t: str) -> list[str]:
    return re.findall(r"\w+", str(t).replace("*", "").lower())


def r_drawn_title(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 (D1, D2 preview): "już nie potrzebny jest tytuł na czarno ... zamienić na fajnie sformatowane jak na
    przykładach": a short's hook title is drawn in its first card (head with "hook": true, the words of hook_text), and
    no black caption box (ASS style Hook) is written over the picture"""
    hook = plan.get("hook_text")
    if not hook: return []
    bad = []
    if re.search(r"^Dialogue: [^\n]*,Hook,", ass, re.MULTILINE): bad.append("the black title box is still written (plan \"hook_title\": \"card\")")
    by = {sp.get("id"): sp for sp in specs}
    first = min((o for o in edl.get("overlays", [])), key=lambda o: o.get("at", 0), default=None)
    heads = [e for e in by.get(first["id"], {}).get("els", []) if e.get("k") == "head" and e.get("hook") is True] if first and first.get("at", 0) <= 0.05 else []
    if not heads: bad.append("the first card has no drawn title (a head with \"hook\": true at second 0)")
    elif _words(heads[0].get("title", "")) != _words(hook): bad.append(f"the drawn title {heads[0].get('title')!r} is not the hook {hook!r}")
    return bad


SPIN_ACTS = {"roll", "spin"}  # gfx/prop_acts.mjs: a jump with a 720° turn, a 360° turn


def r_no_spin(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 i5: "ten znak się obraca 360, to jest strasznie chujowe ... wygląda strasznie kiczowato" (the question
    prop's roll). No prop turns around itself; it does the spoken verb (enter, move, hop, strike, shake) and holds."""
    return [f"{sp['id']}.{e.get('id')}: act {a.get('do')!r} turns the prop around (kitsch)" for sp in specs for e in sp.get("els", [])
            for a in e.get("acts", []) if a.get("do") in SPIN_ACTS]




def _num(v: object) -> bool:
    return type(v) in (int, float)


def r_full_earned(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 i5: "może nie trzeba aż full screena dawać, jak nie masz tyle do przekazania", "pustą tarczę na cały
    ekran". A full-screen explanation (9:16 scene, layout full) draws above AND under the caption band (spec caption_band,
    fixed camera: a piece's y = frame px); with nothing for one of the two, the speaker tile (split_full) is the format."""
    out = []
    for sp in specs:
        if sp.get("type") != "scene" or sp.get("canvas") != "v" or sp.get("layout") != "full":
            continue
        band = sp.get("caption_band")
        if not (isinstance(band, list) and len(band) == 2):
            out.append(f"{sp['id']}: a full screen without caption_band draws only over the captions: fill both bands or use the tile")
            continue
        # frame y = (world y - cam y) * cam z, as gfx/scene_check.mjs bandProblems; a piece or camera without numbers cannot be
        # placed, and a gate never passes what it cannot measure (pg-review 2026-12-05 r2)
        cam = sp.get("cam")
        c = cam[0] if isinstance(cam, list) and len(cam) == 1 and isinstance(cam[0], dict) else None
        if c is None or not all(_num(c.get(k)) for k in ("x", "y", "z")):
            out.append(f"{sp['id']}: caption_band needs one fixed camera stop {{t, x, y, z}}, the pieces cannot be placed")
            continue
        pieces = [e for e in sp.get("els", []) if e.get("k") not in OVERLAY]
        if bad := [str(e.get("id")) for e in pieces if not _num(e.get("y"))]:
            out.append(f"{sp['id']}: pieces {', '.join(bad)} have no number y, their side of the captions cannot be measured")
            continue
        ys = [(e["y"] - c["y"]) * c["z"] for e in pieces]
        if not any(y < band[0] for y in ys) or not any(y >= band[1] for y in ys):
            out.append(f"{sp['id']}: full screen with pieces on one side of the captions only: too little to say, use the tile")
    return out


FFMPEG_S = 60  # s: one tail of audio decodes in well under a second; a hung ffmpeg must not stall the run
WORD_S, END_QUIET_S = 0.2, 0.15  # s: a voiced run this long that ends this long before the cut is a finished word
TAIL_S, GAP_S = 0.8, 0.25  # s: the end of a cut looked at; a pause this long followed by voice = a new word begins


def tail_onsets(rms: list[float], step: float, quiet: float) -> float | None:
    """rms per step over the last TAIL_S before a cut: the time from the end at which voice starts again after a pause of at
    least GAP_S (the cut keeps the start of the next word), or None"""
    run = 0.0
    for i, v in enumerate(rms):
        if v < quiet:
            run += step
        elif run >= GAP_S - 1e-9:
            # a whole short word after a breath is not a cut-in word: the voice lasted WORD_S and the cut itself falls in
            # quiet (D1 from zero 2026-12-05: "skąd ... to wie." ended 0.2 s before the cut, read as a new word)
            voiced = sum(1 for x in rms[i:] if x >= quiet) * step
            end_quiet = all(x < quiet for x in rms[-round(END_QUIET_S / step):])
            if end_quiet and voiced >= WORD_S - 1e-9:
                return None
            return round((len(rms) - i) * step, 2)
        else:
            run = 0.0
    return None


def _words_file(wf: Path) -> list[tuple[float, float, str]]:
    """the words file as (from s, to s, text) per word; raises OSError / ValueError / KeyError / TypeError when unreadable
    (each rule names what it then cannot check)"""
    return [(w["offsets"]["from"] / 1000, w["offsets"]["to"] / 1000, w["text"].strip()) for w in _heard(wf)]


def _heard(wf: Path) -> list[dict]:
    return json.loads(wf.read_text())["transcription"]


def _rms(src: str, t0: float, d: float, step: float = 0.05) -> list[float]:
    import numpy as np
    a = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{d:.3f}", "-i", src, "-ac", "1", "-ar", "16000",
                        "-f", "s16le", "-"], capture_output=True, check=True, timeout=FFMPEG_S).stdout
    x = np.frombuffer(a, np.int16).astype(float)
    n = int(16000 * step)
    return [float(np.sqrt((x[i:i + n] ** 2).mean())) for i in range(0, len(x) - n + 1, n)]


def r_clean_ends(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05: "uciąłeś na końcu słowo czyli, to psuje autonomiczność shorta" (ASR glued "czyli" to the last word,
    the cut kept its start). Every cut ends on silence or the tail of a word, never on a new word after a pause."""
    out, srcs = [], edl.get("sources", {})
    for k, s in enumerate(edl.get("segments", [])):
        src = srcs.get(s.get("src"))
        # a cut that cannot be measured is a broken rule, never a pass (pg-review 2026-12-05 r2: missing source passed silently)
        if not src or not Path(src).exists():
            out.append(f"segment {k}: source {src!r} missing, its end cannot be checked")
            continue
        tail = min(TAIL_S, s["out"] - s["in"])
        try:
            rms = _rms(src, s["out"] - tail, tail)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            out.append(f"segment {k}: ffmpeg could not read {src} at {s['out']:.2f} s ({type(e).__name__})")
            continue
        if len(rms) < int(GAP_S / 0.05) + 1:
            out.append(f"segment {k}: {len(rms)} audio steps read before {s['out']:.2f} s (no audio?), its end cannot be checked")
            continue
        quiet = max(300.0, 0.08 * max(rms))
        if (back := tail_onsets(rms, 0.05, quiet)) is not None:
            out.append(f"segment {k} (source {s['in']:.2f}-{s['out']:.2f} s) ends {back:.2f} s into a new word after a pause: "
                       "end the keep earlier (fix the word's end in the words file)")
    return out


LAST_WORD_S = 0.6  # s: a word ending this close to a cut is the segment's last word


def r_last_word_voiced(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 (D1 preview note 85f3a9e302): "cos uciete jest w transkrypcie nie poprawnie ta koncowka": whisper
    put "wie." 0.9 s early, on silence, so the keep ended before the word was said. The last word of every segment must be
    voiced at its words-file time; a silent window = a wrong time (fix it in the work dir's words file from the audio)"""
    if not plan.get("words"):
        return []
    wf = WORK / plan["words"]
    try:
        ws = _words_file(wf)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"words file {wf} unreadable ({type(e).__name__}): the last words of the cuts cannot be checked"]
    out, srcs = [], edl.get("sources", {})
    for k, s in enumerate(edl.get("segments", [])):
        last = [w for w in ws if w[0] >= s["in"] - 0.05 and s["out"] - LAST_WORD_S <= w[1] <= s["out"] + 0.05]
        src = srcs.get(s.get("src"))
        if not last or not src or not Path(src).exists():
            continue  # no word ends at this cut; a missing source is r_clean_ends' finding
        a, b, text = max(last, key=lambda w: w[1])
        t0 = max(s["in"], s["out"] - 1.5)
        try:
            rms = _rms(src, t0, s["out"] - t0)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            out.append(f"segment {k}: ffmpeg could not read {src} at {s['out']:.2f} s ({type(e).__name__})")
            continue
        if not rms:  # pg-review 2026-12-06 code-2: a rule that cannot measure says so, never passes
            out.append(f"segment {k}: no audio read before {s['out']:.2f} s, its last word {text!r} cannot be checked")
            continue
        quiet = max(300.0, 0.08 * max(rms))
        win = rms[max(0, int((a - 0.05 - t0) / 0.05)):max(1, int((min(b, s["out"]) + 0.05 - t0) / 0.05) + 1)]
        if win and all(v < quiet for v in win):
            out.append(f"segment {k}: its last word {text!r} ({a:.2f}-{b:.2f} s) is silence in the audio: the words file has it at the "
                       "wrong time and the cut may end before it is said; set its time from the audio")
    return out


CUT_STEP = 0.025  # s: the audio step around a cut (a 50 ms step blurs the last syllable into the pause after it)


def r_cut_in_voice(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 (D1): "otwierasz strone i szukasz cytatu (bez chamskiego uciecia)": whisper ended 'cytatu.' 0.4 s
    early, the cut fell inside its last syllable and the word was chopped. r_last_word_voiced only asks whether the word's
    window has any voice; this asks the cut itself: a cut (not the seam of two touching pieces) never falls while the voice
    still sounds, i.e. loud both in the step before and the step after it"""
    out, srcs, segs = [], edl.get("sources", {}), edl.get("segments", [])
    for k, s in enumerate(segs):
        nxt = segs[k + 1] if k + 1 < len(segs) else None
        if nxt and nxt.get("src") == s.get("src") and abs(nxt["in"] - s["out"]) < 0.02:
            continue  # one continuous take, no cut here
        src = srcs.get(s.get("src"))
        if not src or not Path(src).exists():
            continue  # r_clean_ends names a missing source
        t0 = max(s["in"], s["out"] - 1.5)
        try:
            rms = _rms(src, t0, s["out"] + 2 * CUT_STEP - t0, CUT_STEP)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            out.append(f"segment {k}: ffmpeg could not read {src} at {s['out']:.2f} s ({type(e).__name__})")
            continue
        i = round((s["out"] - t0) / CUT_STEP)  # the first step after the cut
        if len(rms) < 2:  # pg-review 2026-12-06 code-2: nothing decoded before the cut, the cut cannot be checked
            out.append(f"segment {k}: {len(rms)} audio steps read around {s['out']:.2f} s (no audio?), its cut cannot be checked")
            continue
        if i < 1 or i >= len(rms):
            continue  # the source ends at the cut: nothing sounds after it
        quiet = max(300.0, 0.15 * max(rms))
        if rms[i - 1] >= quiet and rms[i] >= quiet:
            out.append(f"segment {k} (source {s['in']:.2f}-{s['out']:.2f} s) is cut while the voice still sounds (RMS "
                       f"{rms[i - 1]:.0f} before, {rms[i]:.0f} after, quiet < {quiet:.0f}): the word goes on after the cut; set the "
                       "last word's end from the audio in the words file")
    return out


SENTENCE_END = re.compile(r"[.?!:…]+[\"”»)]*$")


def r_sentence_start(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 (D1): "co tam pare sekund dalej to albo utnij calkiem albo tak zrob zeby nie bylo chamskich przeskokow":
    the last piece began at 'te miejsca' of 'I tam te miejsca, gdzie on nie wie...'. A keep that does not follow the one
    before it starts where a sentence starts (the word before it ends one), or the plan says why in "mid_sentence_ok"
    {"<word index>": "<why, >= 20 chars>"}"""
    if not plan.get("words") or not plan.get("keeps"):
        return []
    wf = WORK / plan["words"]
    try:
        ws = [w[2] for w in _words_file(wf)]
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"words file {wf} unreadable ({type(e).__name__}): the starts of the keeps cannot be checked"]
    ok = plan.get("mid_sentence_ok") or {}
    out, prev = [], None
    for k in plan["keeps"]:
        a = k[0]
        if 0 < a <= len(ws) and (prev is None or prev + 1 != a) and not SENTENCE_END.search(ws[a - 1]):
            why = ok.get(str(a))
            if not (isinstance(why, str) and len(why.strip()) >= 20):
                out.append(f"keep {k[0]}-{k[1]} starts mid-sentence at {ws[a].strip() if a < len(ws) else '?'!r} (the word before it, "
                           f"{ws[a - 1]!r}, ends no sentence): start it where the sentence starts, or give the reason in plan "
                           f"\"mid_sentence_ok\": {{\"{a}\": \"why\"}}")
        prev = k[1]
    return out


FIRST_WORD_S = 0.1  # s: how much of a keep's first word a piece may start after (a soft onset, a breath)


ECHO_SHARE = 0.6  # this share of a card line's words in the caption shown with it = the card repeats the speech
ECHO_AFTER_S = 1.0  # a caption that follows the line this soon still reads next to it


def _norm_words(t: str) -> list[str]:
    """words of a card line or caption, lower case, markers and punctuation off; one-letter words do not count"""
    t = re.sub(r"\{[^}]*\}|\\N", " ", t).lower()
    return [w for w in re.findall(r"[^\W\d_]+|\d+", t) if len(w) > 1]


def _cap_times(ass: str) -> list[tuple[float, float, set[str]]]:
    """(start, end, words) of every caption line (style Cap)"""
    def sec(x: str) -> float:
        h, m, s_ = x.split(":"); return int(h) * 3600 + int(m) * 60 + float(s_)
    out = []
    for ln in ass.splitlines():
        if ln.startswith("Dialogue:") and ",Cap," in ln:
            f = ln.split(",", 9)
            out.append((sec(f[1]), sec(f[2]), set(_norm_words(f[9]))))
    return out


def r_card_echoes_caption(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """a 9:16 card line (a "say" or "text" piece) is the idea, never the words the caption under it is saying
    (orch-card-echoes-caption-09: finale 09 typed "Więc to AI" while the caption said it)"""
    caps = _cap_times(ass)
    at = {o.get("id"): o.get("at", 0.0) for o in edl.get("overlays", [])}
    out = []
    lined = [sp["id"] for sp in specs if sp.get("type") == "scene" and sp.get("canvas") == "v" and sp.get("id") in at
             and any(e.get("k") in ("say", "text") for e in sp.get("els", []))]
    if not caps:  # nothing measured is not a pass (pg-review 2026-12-06 run4): a short's cards with lines and no caption read
        return [f"cards {', '.join(map(repr, lined))} have lines but no caption (style Cap) was read: the echo cannot be checked"] if lined else []
    for sp in specs:
        if sp.get("type") != "scene" or sp.get("canvas") != "v" or sp.get("id") not in at:
            continue
        for e in sp.get("els", []):
            if e.get("k") == "say" and isinstance(e.get("words"), list) and e["words"]:
                text, t0, t1 = " ".join(str(w[0]) for w in e["words"]), min(w[1] for w in e["words"]), max(w[1] for w in e["words"])
            elif e.get("k") == "text" and isinstance(e.get("t"), str):
                text, t0 = e["t"], float(e.get("at", 0) or 0); t1 = t0
            else:
                continue
            words = set(_norm_words(text))
            if len(words) < 2:
                continue
            win_start, win_end = at[sp["id"]] + t0, at[sp["id"]] + t1 + ECHO_AFTER_S
            # captions were read (caps non-empty), so an empty window is measured: the line sits in a pause of the
            # speech, nothing is said under it and it cannot echo the caption (pg-review run5 code-1)
            said = set().union(*[w for s0, s1, w in caps if s0 < win_end and s1 > win_start])
            share = len(words & said) / len(words)
            if share >= ECHO_SHARE:
                out.append(f"card {sp['id']!r} {e.get('k')} {e.get('id', '')!r}: {text!r} at {win_start:.2f} s repeats the caption "
                           f"({round(share * 100)} % of its words are said under it): draw the idea, not the spoken words")
    return out


def r_first_word_in_cut(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """own D7 review 2026-12-06: whisper stretched 'działa.' (1478) over 'Czasami całą' (1479-1480), build_edl began the last
    piece after the word before it ended, and the short opened its last sentence on 'noc'; no gate saw it, only the
    stranger's text. Each keep's first word starts inside a piece of the cut: a piece that opens later than the word's
    start (by more than FIRST_WORD_S) has cut the word off, or the words file has it at the wrong time"""
    if not plan.get("words") or not plan.get("keeps"):
        return []
    wf = WORK / plan["words"]
    try:
        ws = _words_file(wf)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"words file {wf} unreadable ({type(e).__name__}): the first words of the keeps cannot be checked"]
    segs = [s for s in edl.get("segments", []) if s.get("src", "A") == "A"]  # the keeps and the words file are of source A
    out = []
    for k in plan["keeps"]:
        if not 0 <= k[0] < len(ws):
            out.append(f"keep {k[0]}-{k[1]}: word {k[0]} is not in the words file, its start cannot be checked"); continue
        a, b, text = ws[k[0]]
        if any(s["in"] <= a + FIRST_WORD_S and s["out"] > a for s in segs):
            continue
        later = [s["in"] for s in segs if a < s["in"] < b + 1.0]
        out.append(f"keep {k[0]}-{k[1]}: its first word {text!r} starts at {a:.2f} s but "
                   + (f"the piece opens at {min(later):.2f} s" if later else "no piece holds it")
                   + ": the word is cut off; set the times of it and the word before it from the audio in the words file")
    return out


FLASH_S = 0.5  # s: a format on screen shorter than this is a blink, not a shot


def r_no_flash(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05 i4b: "0.25 s jest moja gęba, źle się zaczyna" (the bare face showed 0.07 s before the first card).
    Every stretch without a card (the full face) between cards, or before the first one, lasts >= FLASH_S."""
    if "overlays" not in edl:
        return ["edl.json has no overlays list: the format changes cannot be checked"]
    total = sum(s["out"] - s["in"] for s in edl.get("segments", []))
    wins = sorted((o["at"], o["at"] + o["dur"]) for o in edl.get("overlays", []))
    out, t = [], 0.0
    for a, b in wins:
        if 1e-3 < a - t < FLASH_S:
            out.append(f"the face alone {t:.2f}-{a:.2f} s ({a - t:.2f} s) before a card: start the card on the cut or keep the face longer")
        t = max(t, b)
    if 1e-3 < total - t < FLASH_S and wins:
        out.append(f"the face alone {t:.2f}-{total:.2f} s at the end")
    return out


def r_end_card(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    ends = {s.get("id") for s in specs if s.get("type") == "end"}
    if not ends:
        return ["no end card (Obejrzyj pełny odcinek + @kamiljan11)"]
    # placed but cut to nothing (D3 2026-12-05: framing.snap_to_cuts took its "at" rounded to ms as past the talk, dur 0)
    short = [f"{o['id']} {o.get('dur', 0)} s" for o in edl.get("overlays", []) if o.get("id") in ends and float(o.get("dur") or 0) < 1.0]
    out = [f"end card on screen under 1 s in the cut ({', '.join(short)}): nobody reads it"] if short else []
    # Kamil 2026-12-13 (S1 koszt AI, NOTES_LOG 185): the end card is its own screen after the words, as the published
    # 02/03 ("tak jak bylo ... osobny ekran"); the face under it (over_face, orch-reopen-black-end-card 2026-12-06,
    # NOTES_LOG 149) is out
    face = [s.get("id") for s in specs if s.get("type") == "end" and s.get("canvas") == "v" and s.get("over_face")]
    return out + [f"end card {i!r} lies over his face: drop \"over_face\", the end screen is its own screen (as the published 02/03)" for i in face]


def r_moving_bg(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05: a subtle moving background (kamiljan.com waves + aurora) under every drawn scene, more dopamine.
    Not on a news page ("news": true): a series has a look of its own (Kamil 2026-12-24), and that of the news is flat paper"""
    return [f"{s['id']}: bg {s.get('bg')!r}, not \"flow\" (subtle waves + aurora behind the drawing)"
            for s in specs if s.get("type") == "scene" and s.get("bg") != "flow" and s.get("news") is not True]


MUSIC_DB_MAX = limits.get("music", "music_db_max", "short")  # dB (style/limits.json): short "bramka" i5 at -9 was "trochę rozpraszająca, lekko za głośna" (Kamil 2026-12-05) -> -12; at -12 the
# night shorts were still too loud (Kamil 2026-12-24: "za glosno muzyke dajemy w shortach", "troche sciszyc") -> 6 dB less
# words of an ACE caption that ask for a busy bed (a tune on top, hits and drops that pull the ear off the voice).
# Kamil 2026-12-13 (NOTES_LOG 188, S1 koszt AI): "styl muzyki tez mega slaby ... jakosci produkcji jak stockowe muzyki":
# the 2026-12-05 list also banned drums, percussion, beat, plucks and hats, so every bed came out a drone of pads. A stock
# underscore keeps a soft groove under the voice; what distracts is a melody on top, glitches, drops and hype. The level
# rule (MUSIC_DB_MAX) stays.
BUSY = ("glitch", "lead", "melody", "solo", "energetic", "bass drop", "drop", "hype", "aggressive", "epic")


def r_calm_music(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """Kamil 2026-12-05: the music distracts and is a bit loud -> quiet (music_db <= MUSIC_DB_MAX) and calm (no busy words)"""
    out, db = [], plan.get("music_db")
    if not isinstance(db, (int, float)) or db > MUSIC_DB_MAX:
        out.append(f"music_db {db!r}: at most {MUSIC_DB_MAX} dB (a quiet bed under the voice)")
    eng = plan.get("music_engine") or {}
    cap = str(eng.get("caption", "")).lower() if isinstance(eng, dict) else ""
    # "no drums" asks for less, not for drums; "no lead melody" rules out both words (the A/B captions Kamil accepted 2026-12-14)
    cap = ", ".join(c for c in (x.strip() for x in cap.split(",")) if not re.match(r"(no|without|bez)\b", c))
    cap = re.sub(r"\b(no|without|bez)\s+[\w-]+", "", cap)
    busy = [w for w in BUSY if w in cap]
    if busy:
        out.append(f"music_engine caption asks for a busy bed ({', '.join(busy)}): a soft groove under the voice, no tune or drops on top")
    return out


LONG_DASH = "\u2014"  # the em dash; Kamil: "bez długich myślników nigdzie, także w tekstach na kartach i hookach"
FORBIDDEN = Path(__file__).resolve().parent / "style" / "forbidden_names.json"
BRAND = Path(__file__).resolve().parent / "style" / "brand.json"
WORK = Path()  # the work dir, set by check(): the plan's words file is relative to it
SPECS_DIR = Path()  # the specs file's folder, set by check(): card logo paths are relative to it


# spec keys a viewer never reads: names, file paths, kinds, enum values (pg-review 2026-12-05: an id "tuv" or a note with a
# dash in it is no text on the screen)
HIDDEN_KEYS = {"id", "k", "type", "src", "icon", "tone", "anim", "motion", "look", "layout", "bg", "canvas", "to", "from",
               "shape", "lang", "note", "notes", "_doc", "extends", "on", "do", "kind", "font", "ease", "side", "theme"}


def spec_strings(v: object) -> list[str]:
    """the string values of a spec tree, outside HIDDEN_KEYS"""
    if isinstance(v, str): return [v]
    if isinstance(v, dict): return [s for k, x in v.items() if k not in HIDDEN_KEYS for s in spec_strings(x)]
    if isinstance(v, list): return [s for x in v for s in spec_strings(x)]
    return []


def shown_text(plan: dict, specs: list, ass: str) -> str:
    """every text a viewer can read in the render: the cards' words, the captions, the plan's hook"""
    return "\n".join([*spec_strings(specs), ass, str(plan.get("hook_text") or "")])


def r_no_long_dash(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """ZASADY-KAMILA-SHORTY (NOTES_LOG 117): no em dash on a card, in a caption or the hook"""
    n = shown_text(plan, specs, ass).count(LONG_DASH)
    return [f"{n} long dash(es) in the shown text: a comma, a colon or a full stop instead"] if n else []


def fold(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def r_forbidden_names(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """ZASADY-KAMILA-SHORTY (NOTES_LOG 118): a name of style/forbidden_names.json appears nowhere in a short"""
    text = fold(shown_text(plan, specs, ass))
    hit = [n for n in json.loads(FORBIDDEN.read_text())["names"] if re.search(rf"(?<!\w){re.escape(fold(n))}(?!\w)", text)]
    return [f"forbidden name(s) in the shown text: {', '.join(hit)}"] if hit else []  # one problem, every name it matched


def spec_files(specs: list) -> list[tuple[str, str, bool]]:
    """(card id, file, is an end-card logo) of every file a card shows: an end-card "logo" and every "file:<path>" source (props, images)"""
    out = []
    def walk(sid: str, v: object) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "logo" and isinstance(x, str): out.append((sid, x, True))
                elif isinstance(x, str) and x.startswith("file:"): out.append((sid, x[5:], False))
                else: walk(sid, x)
        elif isinstance(v, list):
            for x in v: walk(sid, x)
    for s in specs: walk(str(s.get("id", "?")), s)
    return out


def r_brand_logo(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """ZASADY-KAMILA-SHORTY (NOTES_LOG 119, Kamil 2026-10-31): the Cetus logo is the whale with a gear, never the star from
    cetus-automation-logo.zip. Judged by the file's bytes, never its name (pg-review r5 code-1: the star saved as logo.svg
    passed): any file a card shows whose sha256 is a file of that zip fails, and an end-card "logo" passes only when its
    sha256 is approved in style/brand.json cetus_logo.approved_sha256 (fail closed: a new logo is hashed in on purpose)"""
    cfg = json.loads(BRAND.read_text())["cetus_logo"]
    bad = []
    for sid, rel, is_logo in spec_files(specs):
        f = SPECS_DIR / rel
        if not f.is_file():
            continue  # render.mjs and prop_lib stop on a missing file by name
        sha = hashlib.sha256(f.read_bytes()).hexdigest()
        if sha in cfg["forbidden_sha256"]:
            bad.append(f"{sid}: {rel} is the star from cetus-automation-logo.zip, not the Cetus whale with a gear")
        elif is_logo and sha not in cfg["approved_sha256"]:
            bad.append(f"{sid}: logo {rel} (sha256 {sha[:12]}) is not approved: add it to style/brand.json cetus_logo.approved_sha256")
    return bad


CAP_TOL_S = 0.25  # s: a caption group may show a word this much before or after the word is said


def _out_time(segments: list, t: float) -> float | None:
    """output time of a source time, None when the cut leaves it out (segments play one after another)"""
    pos = 0.0
    for s in segments:
        if s["in"] <= t < s["out"]:
            return pos + t - s["in"]
        pos += s["out"] - s["in"]
    return None


def r_captions_complete(plan: dict, edl: dict, specs: list, ass: str) -> list[str]:
    """whole shots of a film went out without captions (2026-12-23): every spoken word that the cut keeps is in a caption shown at
    that moment, or on a card visible then (words of one letter do not count). A repaired word is looked for as the captions write it"""
    if not plan.get("words"):  # same as r_last_word_voiced: a plan without a words file has no speech to cover
        return []
    try:
        words = _words_file(WORK / plan["words"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"words file {plan.get('words')!r} unreadable ({type(e).__name__}): caption coverage cannot be checked"]
    try:
        shown_as = terms.caption_texts(_heard(WORK / plan["words"]), plan.get("word_fix"))
    except ValueError as e:
        return [f"{e}: caption coverage cannot be checked"]
    caps = _cap_times(ass)
    cards = []
    byid = {sp.get("id"): sp for sp in specs}
    for o in edl.get("overlays", []):
        sp = byid.get(o.get("id"))
        if sp is not None:
            cards.append((float(o.get("at", 0)), float(o.get("at", 0)) + float(o.get("dur", 0)), set(_norm_words(" ".join(spec_strings(sp))))))
    missing = []
    for (f, t, _), w in zip(words, shown_as, strict=True):
        mid = _out_time(edl.get("segments", []), (f + t) / 2)
        if mid is None:
            continue
        for n in _norm_words(w):
            shown = any(n in ws for a, b, ws in caps if a - CAP_TOL_S <= mid <= b + CAP_TOL_S) or \
                any(n in ws for a, b, ws in cards if a <= mid <= b)
            if not shown:
                missing.append(f"{n!r} at {mid:.2f} s")
    return [f"{len(missing)} spoken words in no caption or visible card: {', '.join(missing[:12])}"] if missing else []


# (NOTES_LOG row, Kamil's words in short, check)
RULES: list[tuple[int, str, Callable[[dict, dict, list, str], list[str]]]] = [
    (86, "napisy jak w v13 (CAPS)", r_case),
    (89, "napisy w jednej linii na jednym poziomie", r_one_level),
    (89, "napisy w jednej linii", r_one_line),
    (91, "napisy widoczne na każdym social media", r_level_visible),
    (89, "3 formaty: twarz full, wycięty na dole, full tłumaczenie", r_three_formats),
    (85, "zoom tylko na pełnej twarzy", r_no_zoom_under_split),
    (237, "twarz zaraz pod krótką kartą, do dolnej krawędzi, bez pustki", r_face_under_card),
    (82, "bez 3D, nie jebitnie duże", r_flat_props),
    (13, "plansza końcowa; 9:16 nad twarzą jak refy (NOTES_LOG 149)", r_end_card),
    (92, "bez maskotki na siłę", r_no_mascot),
    (128, "tytuł rysowany jak na refach, nie na czarno", r_drawn_title),
    (99, "nic się nie obraca 360 (kicz)", r_no_spin),
    (100, "pełny ekran tylko gdy jest co pokazać nad i pod napisem", r_full_earned),
    (95, "żaden format nie miga (twarz 0.25 s na starcie)", r_no_flash),
    (93, "żadne cięcie nie łapie początku nowego słowa", r_clean_ends),
    (132, "cięcie nie połyka ostatniego słowa (zły czas w transkrypcie)", r_last_word_voiced),
    (134, "cięcie nie ucina słowa w trakcie (bez chamskiego ucięcia)", r_cut_in_voice),
    (135, "kawałek zaczyna się od początku zdania (bez chamskich przeskoków)", r_sentence_start),
    (148, "kawałek nie gubi pierwszego słowa zdania (zły czas w transkrypcie)", r_first_word_in_cut),
    (151, "tekst karty to idea, nie słowa, które mówi napis pod nią", r_card_echoes_caption),
    (238, "każde wypowiedziane słowo jest w napisie albo na widocznej karcie", r_captions_complete),
    (111, "subtelne ruchome tło pod rysunkiem", r_moving_bg),
    (114, "muzyka nie rozprasza, nie za głośna", r_calm_music),
    (117, "bez długich myślników nigdzie", r_no_long_dash),
    (118, "TÜV NORD nie pojawia się nigdzie", r_forbidden_names),
    (119, "logo Cetus to wieloryb z zębatką, nigdy gwiazda z zipa", r_brand_logo),
]


def check(work: Path) -> list[str]:
    plan = json.loads((work / "plan.json").read_text())
    edl = json.loads((work / plan.get("edl_out", "edl.json")).read_text())
    specs = json.loads((work / plan.get("gfx_specs", "gfx_specs.json")).read_text())
    ass = (work / plan["ass_out"]).read_text() if plan.get("ass_out") else ""
    global SPECS_DIR, WORK
    WORK = work
    SPECS_DIR = (work / plan.get("gfx_specs", "gfx_specs.json")).parent  # logo paths are relative to the specs file
    return [f"NOTES_LOG {row} ({why}): {p}" for row, why, fn in RULES for p in fn(plan, edl, specs, ass)]


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: accepted.py <work dir>", file=sys.stderr)
        return 2
    bad = check(Path(argv[0]))
    for b in bad:
        print("REGRESSION", b)
    print(f"accepted: {len(RULES)} rules, {len(bad)} broken")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
