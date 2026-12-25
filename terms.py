"""terms.py: fix the words whisper mishears, from style/terms.json, before captions are built from them.

Kamil 2026-12-05 (short "zrobione"): "musisz upewnić się, że transkrypcja logicznie jest sensowna, bo napisałeś OBSIDIANĘ, a ma
być OBSYDIANA". A word is matched without its punctuation and case; the punctuation and the leading space stay.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path

TERMS = Path(__file__).resolve().parent / "style" / "terms.json"
_WORD = re.compile(r"^(\s*)([\w-]+)(\W*)$")


@cache
def table(path: Path = TERMS) -> dict[str, str]:
    """the word -> form table; ValueError names the file and the bad row (a typo there must stop the build, not go silent)"""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"{path}: cannot read the terms table ({e})") from e
    out: dict[str, str] = {}
    for k, v in d.items():
        if k.startswith("_"):
            continue
        if not isinstance(v, str) or not _WORD.match(k) or k.strip() != k:
            raise ValueError(f"{path}: row {k!r}: the key is one word as heard, the value the form to show (a string)")
        if k.lower() in out:
            raise ValueError(f"{path}: row {k!r}: the same word twice (keys are matched without case)")
        out[k.lower()] = v
    return out


def fix(token: str, terms: dict[str, str] | None = None) -> str:
    """' obsydianę,' -> ' Obsydiana,'; a word not in the table comes back unchanged"""
    m = _WORD.match(token)
    if not m:
        return token
    new = (table() if terms is None else terms).get(m.group(2).lower())
    return token if new is None else f"{m.group(1)}{new}{m.group(3)}"


def caption_texts(words: list[dict], fixes: Mapping[str, object] | None) -> list[str]:
    """THE words of the captions, one for each word of the transcript: style/terms.json first, then the film's own plan "word_fix".
    build_edl.py writes the captions from it and words_check.py counts their tokens, so both call this and nothing else (each
    had its own order until 2026-12-24, and a row on a word the table rewrites could not pass both). A row may name its word as
    whisper wrote it or as the table left it"""
    raw = [w["text"] for w in words]
    return word_fix([fix(t) for t in raw], fixes or {}, raw)


def word_fix(texts: list[str], fixes: Mapping[str, object], heard: list[str] | None = None) -> list[str]:
    """plan "word_fix" {"<word index>": ["<the token as heard>", "<the token as the captions show it>"]}: this film's
    misheard words, each decided in its context (a brand name vs the same sound as an ordinary word, which a context-free
    terms row cannot tell apart). The whole token is replaced, so quotes and dots round it are written as they should show.
    The heard token must still be at that index (stripped), in `texts` or in `heard` (the same words before the table): words
    heard again shift the indices, and a row must never overwrite another word. ValueError names a bad row"""
    out = list(texts)
    for k, v in fixes.items():
        if k.startswith("_"):
            continue
        if not k.isdigit() or not 0 <= int(k) < len(out):
            raise ValueError(f"word_fix row {k!r}: the key is a word index 0..{len(out) - 1}")
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x.strip() for x in v)):
            raise ValueError(f"word_fix row {k!r}: the value is [token as heard, token to show], got {v!r}")
        if v[0].strip() not in (out[int(k)].strip(), heard[int(k)].strip() if heard else None):
            raise ValueError(f"word_fix row {k!r}: expects {v[0].strip()!r} there, the words have {out[int(k)].strip()!r} "
                             f"(words heard again? rebuild the rows)")
        was = out[int(k)]  # the space before a word is the transcript's, not the row's
        out[int(k)] = was[: len(was) - len(was.lstrip())] + v[1].strip()
    return out


def banned(texts: list[str], patterns: list[str]) -> list[tuple[int, str, str]]:
    """plan "caption_ban": regexes (case-insensitive, matched on the word without punctuation) no caption word may match,
    e.g. the misheard forms of a brand; returns (position, token, pattern) for each hit"""
    rx = [(p, re.compile(p, re.IGNORECASE)) for p in patterns]
    hits = []
    for n, t in enumerate(texts):
        w = re.sub(r"[^\w'-]", "", t)
        hits += [(n, t, p) for p, r in rx if r.fullmatch(w)]
    return hits
