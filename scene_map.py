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
  - variety: at least MIN_KINDS main piece kinds per film, no two thoughts in a row with the same shape and main kind
  - every drawn thought names its "picture" (what the sentence makes you see) and "device" (object/comparison/metaphor/literal)
  - a drawn thought about a thing the speaker saw or read (SOURCE_CUES: "widziałem", "post", "artykuł", "zrzut"...) shows the
    REAL screen: "source" = the screenshot file one of its panel/post pieces shows, or "source": null + "source_why" (Kamil
    2026-12-05, KFC clone: "to jest realny screen od autora ... powinieneś wskazać ekran, bo to źródło"; NOTES_LOG 104)
Prints the metrics: thoughts, distinct ideas, sync %, template drawings % (main piece a chart/diagram template that draws
any sentence: bars, stat, chip...; lower = drawn from the story), devices, main kinds, face-only thoughts.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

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
    "thing": {"form", "panel", "post", "win", "file", "code", "chat", "term", "table"},
    "proof": {"panel", "quote", "file", "post", "chat", "table", "code", "stat"},
    "contrast": {"chip", "bars", "text", "check", "say", "big"},
}
# chart/diagram templates: they draw ANY sentence of a shape; the rest draw a thing from the story (a filing, a chat, a quote)
TEMPLATE_KINDS = {"bars", "stat", "grid", "chip", "head", "text", "say", "big", "steps", "flow", "timeline", "node", "toggle", "quiz"}
DEVICES = {"object", "comparison", "metaphor", "literal"}  # how the picture comes from the sentence (the editor's "picture" line)
PAIR_SHAPES = {"contrast", "compare"}  # two pieces of one kind, side by side, draw these whatever the kind
HELPERS = {"stamp", "ring", "tag", "line", "check", "cursor", "arrow"}  # mark another piece, fit any shape
ANY_SHAPE = {"prop"}  # a metaphor object (gfx/prop_lib.mjs) draws whatever the sentence pictures: its "picture" line decides
SYNC_EARLY, SYNC_LATE = 0.6, 1.2  # s before / after a word of the thought
MIN_KINDS = 4
# words of a thing seen or read: its card is the real screenshot, not a redrawn replica (NOTES_LOG 104)
SOURCE_CUES = re.compile(r"\b(widzia\w*|zobaczy\w*|przeczyta\w*|napisa[łl]\w*|wpis\w*|post\w*|tweet\w*|artyku\w*|zrzut\w*|screen\w*)",
                         re.IGNORECASE)
SOURCE_KINDS = {"panel", "post"}


def word_times(cw: dict) -> list[float]:
    return [w["offsets"]["from"] / 1000 for w in cw["transcription"]]


def word_texts(cw: dict) -> list[str]:
    return [w["text"] for w in cw["transcription"]]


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


def problems(smap: dict, specs: list[dict], plan: dict, times: list[float],
             words: list[str] | None = None) -> tuple[list[str], dict]:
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
    synced = timed = 0
    mains: list[str] = []
    thoughts = smap.get("thoughts", [])
    for n, b in enumerate(thoughts):
        tag = f"thought {n} (w {b.get('w')})"
        w = b.get("w")
        if not (isinstance(w, list) and len(w) == 2 and all(isinstance(i, int) for i in w) and 0 <= w[0] <= w[1] < len(times)):
            out.append(f"{tag}: \"w\" = [first word, last word] of the transcript"); mains.append(""); continue
        card = b.get("card")
        if card is None:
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
                said = [times[i] - start[card] for i in range(w[0], w[1] + 1)]
                if any(-SYNC_LATE <= s - e["at"] <= SYNC_EARLY for s in said):
                    synced += 1
                else:
                    out.append(f"{tag}: piece {pid!r} comes in at {e['at']:.2f} s, no word of its thought is said from "
                               f"{e['at'] - SYNC_LATE:.2f} to {e['at'] + SYNC_EARLY:.2f} s of the card (a piece lands up to {SYNC_EARLY:g} s before its word or {SYNC_LATE:g} s after)")
        mains.append(main)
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
               "thoughts": len(thoughts), "ideas": len(ideas), "sync_pct": round(100 * synced / timed, 1) if timed else None,
               "main_kinds": sorted(kinds), "face_thoughts": sum(1 for m in mains if m == "face")}
    return out, metrics


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print((__doc__ or "").strip().splitlines()[0]); return 2
    plan_p = Path(argv[1]); d = plan_p.parent
    plan = json.loads(plan_p.read_text())
    if "scene_map" not in plan:
        print(f"{plan_p}: no \"scene_map\" in the plan"); return 1
    smap = json.loads((d / plan["scene_map"]).read_text())
    specs = json.loads((d / plan["gfx_specs"]).read_text())
    cw = json.loads((d / plan["words"]).read_text())
    bad, m = problems(smap, specs, plan, word_times(cw), word_texts(cw))
    for b in bad: print("SCENE_MAP", b)
    print(f"scene_map: {m['thoughts']} thoughts, {m['ideas']} ideas, sync {m['sync_pct']} %, template drawings {m['template_pct']} %, "
          f"devices {', '.join(m['devices'])}, main kinds {len(m['main_kinds'])} "
          f"({', '.join(m['main_kinds'])}), face-only thoughts {m['face_thoughts']}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
