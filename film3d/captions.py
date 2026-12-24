"""Captions: short pieces of the script at the times the words were heard, and the gate that reads them off the page.

The page itself is the source of what the viewer can read (`browser.mjs read` writes it every 0.1 s), so the gate also
catches a caption that lies under something else, wrapped onto two lines or pushed to the edge.
"""
from __future__ import annotations

import re
from itertools import pairwise

from film3d.voice import norm, same

MAX_WORDS, MAX_CHARS = 4, 25
LINGER_S = 0.5              # a caption leaves half a second after its last word
SLACK_S = 0.25              # around the middle of a word: a caption that changes a frame early or late still counts
BAND = (0.45, 0.62)         # centre of a caption, share of the height: clear of the buttons of the platforms
LEVEL_TOL = 0.01            # all captions at one height, within 1 %
MARGIN = 0.08               # letters stay this far from the sides, share of the width
MIN_LETTERS_PX = 24         # on a page of 1080 x 1920
PAGE_W = 1080


def split(phrase: list[dict]) -> list[list[dict]]:
    """a phrase in as few pieces as fit, all about equally long: no single word left alone at the end"""
    for count in range(1, len(phrase) + 1):
        cut = [round(k * len(phrase) / count) for k in range(count + 1)]
        parts = [phrase[a:b] for a, b in pairwise(cut)]
        if all(len(p) <= MAX_WORDS and len(" ".join(w["word"] for w in p)) <= MAX_CHARS for p in parts):
            return parts
    return [[w] for w in phrase]                 # one word longer than a line: the page gate says so


def pieces(words: list[dict]) -> list[dict]:
    """[{"from", "to", "words": [...]}]: at most four words and 25 characters, never across a comma or the end of a sentence"""
    phrases: list[list[dict]] = [[]]
    for w in words:
        phrases[-1].append(w)
        if re.search(r"[.!?,:;]$", w["word"]):
            phrases.append([])
    groups = [g for phrase in phrases if phrase for g in split(phrase)]
    out = []
    for g, following in zip(groups, [*groups[1:], None], strict=True):
        end = g[-1]["to"] + LINGER_S
        out.append({"from": g[0]["from"], "to": round(min(end, following[0]["from"]) if following else end, 3), "words": g})
    return out


def on_screen(word: str, texts: list[str]) -> bool:
    w = norm(word)
    return not w or any(same(w, norm(token)) for text in texts for token in text.split())


def unread(frames: list[dict], words: list[dict]) -> list[dict]:
    """spoken words that neither a caption nor a card shows while they are said"""
    bad = []
    for w in words:
        mid = (w["from"] + w["to"]) / 2
        texts = [x for f in frames if abs(f["t"] - mid) <= SLACK_S for x in [f["caption"], *f["cards"]] if x]
        if not on_screen(w["word"], texts):
            bad.append(w)
    return bad


def overlaps(texts: list[dict]) -> list[tuple[str, str]]:
    return [(a["id"], b["id"]) for i, a in enumerate(texts) for b in texts[i + 1:]
            if min(a["x1"], b["x1"]) > max(a["x0"], b["x0"]) and min(a["y1"], b["y1"]) > max(a["y0"], b["y0"])]


def problems(frames: list[dict], words: list[dict]) -> list[str]:
    """every broken rule once, with the first moment it happens"""
    found: dict[str, str] = {}

    def say(rule: str, t: float, what: str) -> None:
        found.setdefault(rule, f"{t:.2f} s: {what}")

    for w in unread(frames, words):
        say("unread", w["from"], f"{w['word']!r} is said, but no caption or card shows it")
    centres = [f["captionY"] for f in frames if f["captionY"] is not None]
    for f in frames:
        t = f["t"]
        if f["captionY"] is not None:
            if abs(f["captionY"] - centres[0]) > LEVEL_TOL:
                say("level", t, f"captions stand at two heights ({centres[0]:.3f} and {f['captionY']:.3f} of the frame)")
            if not BAND[0] <= f["captionY"] <= BAND[1]:
                say("band", t, f"the caption's centre is at {f['captionY']:.2f} of the height, allowed {BAND[0]} to {BAND[1]}")
            if f["captionCovered"]:
                say("covered", t, f"the caption {f['caption']!r} lies under #{f['captionCovered']}")
            if f["captionLines"] > 1:
                say("lines", t, f"the caption {f['caption']!r} stands on {f['captionLines']} lines")
        shown = {norm(x) for x in f["caption"].split()} - {""}
        for card in f["cards"]:
            if shown and shown <= {norm(x) for x in card.split()}:
                say("twice", t, f"the caption repeats the card: {f['caption']!r}")
        for x in f["texts"]:
            if x["x0"] < MARGIN * PAGE_W or x["x1"] > PAGE_W * (1 - MARGIN):
                say("margin", t, f"#{x['id']} comes closer than {MARGIN:.0%} to the side of the frame")
            if x["font"] < MIN_LETTERS_PX:
                say("small", t, f"#{x['id']} has letters of {x['font']:g} px, the smallest allowed is {MIN_LETTERS_PX}")
        for a, b in overlaps(f["texts"]):
            say("overlap", t, f"#{a} and #{b} lie on each other")
    return [f"{rule}: {what}" for rule, what in found.items()]
