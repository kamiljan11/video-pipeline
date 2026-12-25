#!/usr/bin/env python3
"""limits.py: the limits that belong to a speaker, a microphone and a taste, read in one place.

style/limits.json holds them, with this channel's values. Yours go into a file of your own that has only the keys you change; its
path stands in VP_LIMITS. A key or a value of the wrong kind stops the run by name: a typo must not bring the old limit back
without a word.

    limits.get("music", "under_voice_db", "short")  ->  [24, 31]
    python3 limits.py                               ->  every limit in force and where it comes from
    python3 limits.py --json                        ->  the same as one JSON object, for the programs in gfx/ (gfx/limits.mjs)
"""
from __future__ import annotations

import json
import os
import sys
from functools import cache
from pathlib import Path
from typing import Any

FILE = Path(__file__).resolve().parent / "style" / "limits.json"


def _stop(path: Path, key: str, why: str) -> SystemExit:
    return SystemExit(f"limits: {path}: {key or 'the file'}: {why}")


def _read(path: Path) -> dict:
    try: d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e: raise _stop(path, "", f"cannot be read ({e})") from e
    if not isinstance(d, dict): raise _stop(path, "", "an object with the limits, as style/limits.json")
    return d


def _number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _merge(ours: dict, yours: dict, path: Path, at: str = "") -> dict:
    """ours with the values of `yours`, each checked against the kind it replaces: a number, a pair [at least, at most], a table"""
    out = {k: v for k, v in ours.items() if not k.startswith("_")}
    for k, v in yours.items():
        if k.startswith("_"): continue
        key = f"{at}{k}"
        if k not in out: raise _stop(path, key, f"no such limit (known here: {', '.join(sorted(out))})")
        was = out[k]
        if isinstance(was, dict):
            if not isinstance(v, dict): raise _stop(path, key, f"a table with {', '.join(x for x in was if not x.startswith('_'))}, got {v!r}")
            out[k] = _merge(was, v, path, f"{key}.")
        elif isinstance(was, list):
            if not (isinstance(v, list) and len(v) == 2 and all(map(_number, v)) and v[0] < v[1]): raise _stop(path, key, f"a pair [at least, at most], got {v!r}")
            out[k] = v
        elif not _number(v): raise _stop(path, key, f"a number, got {v!r}")
        else: out[k] = v
    return {k: _merge(v, {}, path) if isinstance(v, dict) else v for k, v in out.items()}


@cache
def load() -> dict:
    ours = _read(FILE)
    own = os.environ.get("VP_LIMITS")
    return _merge(ours, _read(Path(own).expanduser()) if own else {}, Path(own) if own else FILE)


def get(*path: str) -> Any:
    """the value in force; a path nobody wrote down is a mistake in the code"""
    v: Any = load()
    for k in path: v = v[k]
    return v


def main(argv: list[str]) -> int:
    if argv == ["--json"]:
        print(json.dumps(load())); return 0
    own = os.environ.get("VP_LIMITS")
    yours = _read(Path(own).expanduser()) if own else {}

    def show(v: dict, mine: object, at: str = "") -> None:
        for k, x in v.items():
            m = mine.get(k) if isinstance(mine, dict) else None
            if isinstance(x, dict): show(x, m, f"{at}{k}.")
            else: print(f"{at}{k} = {json.dumps(x)}  ({own if m is not None else 'style/limits.json'})")
    show(load(), yours)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
