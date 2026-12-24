#!/usr/bin/env python3
"""brief.py: the music brief of a film, from a channel style card, instead of a caption typed by hand in gen.py.

Kamil 2026-12-13 (S1 koszt AI): "styl muzyki tez mega slaby ... pomysl jak generujesz wgl decyzje jaki styl muzyki ... jak
to robia profesjonalnie ludzie". S1's own caption was "soft warm synth pads, slow, no rhythm, no melody up front": a drone.
The research (docs/research/music-for-films.md; ElevenLabs, Lyria and
ACE-Step's own prompt guides) agrees on one recipe:
  * decide the five basics: genre, era, instruments (2-4), texture/production, mood; what is left open comes out as "the
    most average choice" (the amateur sound);
  * BPM, key and structure go in their own fields, not in the caption (ACE-Step tutorial); structure = section tags in the
    lyrics field ("[Intro - sparse] [Main Theme] [Outro - clean ending]");
  * a bed under a voice: steady, sparse, no lead melody up front, room in the voice band; no vocals;
  * one card per film from a small channel palette, picked for the film's story (style_cards.json "fits"), never the card
    of the last films (music_palette ledger).
build(card, seconds, fmt, wpm) -> the music_engine fields; lint(caption) -> what makes a caption weak (the gate's words).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CARDS = Path(__file__).with_name("style_cards.json")
# words that ask for a drone or leave the five basics open (S1's caption had three of them)
DRONE = ("no rhythm", "no beat", "no drums", "drone", "pads only", "ambient pad", "slow pads", "very slow")
INSTRUMENTS = ("piano", "rhodes", "electric piano", "synth", "pluck", "marimba", "bells", "guitar", "bass", "strings",
               "pizzicato", "drums", "kick", "snare", "hi-hat", "hats", "percussion", "claps", "808", "brass", "organ",
               "vibraphone", "glockenspiel", "cello", "violin", "arp")
STRUCTURE = {"short": "[Intro - sparse] [Main Theme - steady groove] [Build - fuller] [Outro - clean ending]",
             "long": "[Intro - sparse] [Main Theme - steady groove] [Breakdown - lighter] [Main Theme - full] [Outro - fade out]"}


def cards_doc() -> dict:
    return json.loads(CARDS.read_text())


def cards() -> dict:
    return {c["id"]: c for c in cards_doc()["cards"]}


def never() -> list[str]:
    """the sounds Kamil does not want in any bed (style_cards.json "never"; NOTES_LOG 191 and the 2026-12-14 A/B)"""
    return [w.lower() for w in cards_doc().get("never", {}).get("words", [])]


def asked(caption: str) -> str:
    """the caption without what it rules out ("no pads, no choir"): only what it asks for"""
    return ", ".join(x for x in (p.strip() for p in caption.lower().split(",")) if not re.match(r"(no|without|never)\b", x))


def lint(caption: str) -> list[str]:
    """why a caption is weak (empty = fine)"""
    c = caption.lower()
    out = [f"asks for a drone: {w!r}" for w in DRONE if w in c]
    out += [f"asks for {w!r}: on Kamil's never-list (music/style_cards.json)" for w in never() if re.search(rf"\b{re.escape(w)}", asked(caption))]
    n = sorted({i for i in INSTRUMENTS if re.search(rf"\b{re.escape(i)}", c)})
    if len(n) < 2:
        out.append(f"names {len(n)} instrument(s) {n}: want >= 2 (genre + instruments + texture + mood, or the model picks the average)")
    if re.search(r"\b\d{2,3}\s*bpm\b|\b[a-g](#|b)?\s+(minor|major)\b", c):
        out.append("BPM/key in the caption: they go in their own fields (ACE-Step tutorial)")
    return out


def mood_words() -> set[str]:
    """the closed list of mood tags (style_cards.json "mood_tags"): a card's "tags" and a film's brief "mood" use it"""
    return set(cards_doc().get("mood_tags", {}).get("words", []))


def reason_problems(music_brief: object, card_ids: object) -> list[str]:
    """why the film's music brief does not justify its style card (empty = fine). Kamil 2026-12-13: "styl trzeba dobierac do
    video zaleznie od tego co chcemy w tym video robic ... jaki klimat nadac": the plan carries
    "music_brief": {"style_reason": text, "mood": [tags from the script]}; a card (one id or a list) must share >= 1 tag with it"""
    if not isinstance(music_brief, dict):
        return ['no "music_brief": {"style_reason", "mood"} in the plan: why this style for this film is not written down']
    out: list[str] = []
    reason = music_brief.get("style_reason")
    if not (isinstance(reason, str) and len(reason.split()) >= 8):
        out.append('music_brief.style_reason: the reason for the style, from the film\'s script (>= 8 words)')
    vocab, mood = mood_words(), music_brief.get("mood")
    if not (isinstance(mood, list) and mood and all(isinstance(m, str) for m in mood)):
        return out + [f'music_brief.mood: a list of mood tags from the script, from {sorted(vocab)}']
    unknown = sorted(set(mood) - vocab)
    if unknown:
        out.append(f"music_brief.mood: unknown tag(s) {unknown}, the list is {sorted(vocab)} (style_cards.json mood_tags)")
    ids = [card_ids] if isinstance(card_ids, str) else card_ids if isinstance(card_ids, list) else []
    cs = cards()
    for i in ids:
        if i in cs and not set(cs[i].get("tags", [])) & set(mood):  # an unknown id is build()'s error, not this one
            out.append(f"card {i!r} (tags {cs[i].get('tags', [])}) shares no mood tag with the brief {sorted(set(mood))}: pick a card that fits the film")
    return out


def build(card_id: str, seconds: float, fmt: str = "short", wpm: float | None = None, seed: int = 11) -> dict:
    """a card -> music_engine fields for ace_bed (caption, bpm, key, structure); the tier/lm/device come from the plan"""
    cs = cards()
    if card_id not in cs:
        raise ValueError(f"music card {card_id!r}: one of {', '.join(cs)}")
    c = cs[card_id]
    if c.get("verdict") in ("rejected", "unheard"):  # only what Kamil heard and accepted plays (2026-12-14)
        how = "was rejected by Kamil" if c["verdict"] == "rejected" else "was never heard by Kamil (make an A/B first)"
        raise ValueError(f"music card {card_id!r} {how} ({c.get('verdict_why', 'no reason written')}): pick an accepted card")
    lo, hi = c["bpm"]
    bpm = hi if wpm and wpm >= 170 else lo if wpm and wpm <= 140 else round((lo + hi) / 2)  # a faster talker, a faster bed
    # a card Kamil heard and accepted keeps the caption he heard ("caption"); a draft card is built from its five basics
    caption = c.get("caption") or ", ".join([c["genre"], c["era"], *c["instruments"], c["texture"], c["production"], c["mood"],
                                             "instrumental, no vocals, no lead, no melody, steady dynamics, leaves space for a voice-over"])
    problems = lint(caption)
    if problems:
        raise ValueError(f"card {card_id}: {'; '.join(problems)}")
    return {"caption": caption, "bpm": int(bpm), "key": c["keys"][seed % len(c["keys"])], "seed": seed,
            "structure": c.get("structure") or STRUCTURE["long" if fmt == "long" else "short"], "card": card_id}


def resolve(eng: dict, seconds: float, edl: dict) -> dict:
    """music_engine with a "card" -> the same fields make_beds generates and film_check checks (one place, so the gate and
    the bed never differ): the card writes caption, bpm, key and structure; the plan keeps tier, lm, device and seed"""
    if not eng.get("card"):
        return eng
    fmt = edl.get("music_format", "long" if seconds > 120 else "short")
    dflt = cards_doc().get("engine_default", {})
    if not isinstance(dflt, dict) or set(dflt) - {"tier", "lm", "device", "steps"} - {k for k in dflt if k.startswith("_")}:
        raise ValueError(f"style_cards.json engine_default: an object of tier, lm, device, steps, got {dflt!r}")
    base = {k: v for k, v in dflt.items() if not k.startswith("_")}
    keep = {k: v for k, v in eng.items() if k not in ("caption", "bpm", "key", "structure", "sections")}
    ids = eng["card"]
    if isinstance(ids, list):  # a long bed of several styles, one per part in this order (Kamil 2026-12-14: T1, T2, T5, T4 for the long)
        if not (2 <= len(ids) <= 8 and all(isinstance(i, str) for i in ids) and len(set(ids)) == len(ids)):
            raise ValueError(f"music_engine.card: one card id, or a list of 2-8 different ones, got {ids!r}")
        built = [build(i, seconds, fmt, edl.get("music_wpm"), eng.get("seed", 11)) for i in ids]
        secs = [{k: b[k] for k in ("caption", "bpm", "key", "structure")} for b in built]
        return {**base, **built[0], **keep, "sections": secs}
    return {**base, **build(ids, seconds, fmt, edl.get("music_wpm"), eng.get("seed", 11)), **keep}


if __name__ == "__main__":
    import sys
    print(json.dumps(build(sys.argv[1], float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "short"), ensure_ascii=False, indent=1))
