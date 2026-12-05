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
    d = json.loads(path.read_text(encoding="utf-8"))
    return {k.lower(): v for k, v in d.items() if not k.startswith("_") and isinstance(v, str)}


def fix(token: str, terms: dict[str, str] | None = None) -> str:
    """' obsydianę,' -> ' Obsydiana,'; a word not in the table comes back unchanged"""
    m = _WORD.match(token)
    if not m:
        return token
    new = (table() if terms is None else terms).get(m.group(2).lower())
    return token if new is None else f"{m.group(1)}{new}{m.group(3)}"
