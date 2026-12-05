"""terms.py: fix the words whisper mishears, from style/terms.json, before captions are built from them.

Kamil 2026-12-05 (short "zrobione"): "musisz upewnić się, że transkrypcja logicznie jest sensowna, bo napisałeś OBSIDIANĘ, a ma
być OBSYDIANA". A word is matched without its punctuation and case; the punctuation and the leading space stay.
"""
from __future__ import annotations

import json
import re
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
